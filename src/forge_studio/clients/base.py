"""The contract every AI client adapter fulfils, and the shared implementation for config files.

``detect`` -> ``plan`` (a diff, no side effects) -> ``apply`` (backup, atomic write) -> ``verify``
-> ``remove``. A plan holds the exact new text of the file, so a dry run shows precisely what a real
run writes. Only Forge's own entry is ever added, changed or removed.
"""

from __future__ import annotations

import difflib
import os
import re
import shutil
import sys
from abc import ABC, abstractmethod
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any, ClassVar, Literal

from forge_studio.clients import jsonc, tomldoc
from forge_studio.errors import ClientConfigError
from forge_studio.fileops import list_backups, write_text_with_backup
from forge_studio.security.secrets import REDACTED

SERVER_NAME = "forge-studio"
Scope = Literal["user", "project"]
Action = Literal["add", "update", "remove", "none"]
MAX_CONFIG_BYTES = 20 * 1024 * 1024


@dataclass(frozen=True)
class Host:
    """The machine as adapters see it. Tests build their own, so no adapter reads globals."""

    platform: str
    home: Path
    env: Mapping[str, str]
    project_dir: Path
    which: Callable[[str], str | None]

    @classmethod
    def current(cls) -> Host:
        return cls(sys.platform, Path.home(), dict(os.environ), Path.cwd(), shutil.which)

    def app_config_dir(self) -> Path:
        """Where desktop programs keep their settings on this OS."""
        if self.platform == "win32":
            return Path(self.env.get("APPDATA") or self.home / "AppData" / "Roaming")
        if self.platform == "darwin":
            return self.home / "Library" / "Application Support"
        return Path(self.env.get("XDG_CONFIG_HOME") or self.home / ".config")


@dataclass(frozen=True)
class ServerSpec:
    """The command a client has to run."""

    command: str
    args: tuple[str, ...]
    env: Mapping[str, str] = field(default_factory=dict)

    def entry(self) -> dict[str, Any]:
        entry: dict[str, Any] = {"command": self.command, "args": list(self.args)}
        if self.env:
            entry["env"] = dict(self.env)
        return entry


@dataclass(frozen=True)
class Detection:
    installed: bool | None  # None: there is no way to tell
    path: Path | None
    config_exists: bool
    connected: bool
    entry: dict[str, Any] | None = None
    program: str | None = None
    problem: str | None = None


@dataclass(frozen=True)
class Plan:
    client: str
    scope: Scope
    path: Path
    action: Action
    old_text: str | None  # None: the file does not exist yet
    new_text: str
    entry: dict[str, Any] | None
    argv: tuple[str, ...] = ()  # set when the client's own program makes the change

    @property
    def changes(self) -> bool:
        return self.action != "none"

    def diff(self) -> str:
        """Unified diff. Values that look like other programs' secrets are masked."""
        lines = difflib.unified_diff(
            (self.old_text or "").splitlines(),
            self.new_text.splitlines(),
            fromfile=str(self.path) if self.old_text is not None else "(new file)",
            tofile=str(self.path),
            lineterm="",
            n=2,
        )
        return "\n".join(_mask(line) for line in lines)


@dataclass(frozen=True)
class Applied:
    path: Path
    backup: Path | None


_SECRET_LINE = re.compile(
    r"""(?ix) ( ["']? [\w.-]* (?:key|token|secret|passw|auth|credential|cookie) [\w.-]* ["']?
        \s* [:=] \s* ) ( "(?:[^"\\]|\\.)*" | '[^']*' | [^\s,}\]"']+ )"""
)
_INLINE_SECRET = re.compile(r"(?i)\b(bearer\s+|sk-|gh[pousr]_|xox[a-z]-)[\w.\-]{6,}")


def _mask(line: str) -> str:
    line = _SECRET_LINE.sub(lambda m: f"{m.group(1)}{REDACTED}", line)
    return _INLINE_SECRET.sub(lambda m: f"{m.group(1)}{REDACTED}", line)


class ClientAdapter(ABC):
    """One AI client. Third parties add their own through the ``forge_studio.clients`` entry point."""

    id: ClassVar[str]
    display_name: ClassVar[str]
    transport: ClassVar[Literal["stdio", "http", "remote-https", "manual"]] = "stdio"
    docs_url: ClassVar[str]
    # When the format was checked against the vendor's own documentation or program; None: never.
    docs_verified_on: ClassVar[date | None] = None
    evidence: ClassVar[str]
    after: ClassVar[str] = ""  # what the person has to do for the client to notice the change
    scopes: ClassVar[tuple[Scope, ...]] = ("user",)

    @property
    def verified(self) -> bool:
        return self.docs_verified_on is not None

    @abstractmethod
    def detect(self, host: Host, scope: Scope = "user") -> Detection: ...

    @abstractmethod
    def plan(self, host: Host, server: ServerSpec, scope: Scope = "user") -> Plan: ...

    @abstractmethod
    def plan_removal(self, host: Host, scope: Scope = "user") -> Plan: ...

    @abstractmethod
    def plan_restore(self, host: Host, scope: Scope = "user") -> Plan: ...

    @abstractmethod
    def apply(self, host: Host, plan: Plan) -> Applied: ...

    @abstractmethod
    def instructions(self, server: ServerSpec) -> str:
        """What to do by hand, for when the file cannot be edited."""


class FileClient(ClientAdapter):
    """A client configured by one JSON/JSONC or TOML file."""

    section: ClassVar[str] = "mcpServers"
    syntax: ClassVar[Literal["json", "toml"]] = "json"
    program: ClassVar[str | None] = None

    @abstractmethod
    def config_path(self, host: Host, scope: Scope) -> Path: ...

    def installed(self, host: Host) -> bool:
        if self.program and host.which(self.program):
            return True
        return self.config_path(host, "user").parent.is_dir()

    def make_entry(self, server: ServerSpec) -> dict[str, Any]:
        return server.entry()

    # --- reading ----------------------------------------------------------------------------

    def _check_scope(self, scope: Scope) -> None:
        if scope not in self.scopes:
            raise ClientConfigError(
                f"{self.display_name} has no {scope} configuration.",
                hint=f"Available: {', '.join(self.scopes)}.",
            )

    def _read(self, path: Path) -> str | None:
        """File text with its line ends and byte-order mark intact, or None if there is no file."""
        if not path.exists():
            return None
        try:
            if path.stat().st_size > MAX_CONFIG_BYTES:
                raise ClientConfigError(f"{path} is unexpectedly large; refusing to edit it.")
            return path.read_bytes().decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ClientConfigError(f"{path} is not UTF-8 text; refusing to edit it.") from exc
        except OSError as exc:
            raise ClientConfigError(f"Cannot read {path}: {exc.strerror or exc}.") from exc

    def _entry_in(self, text: str | None, path: Path) -> dict[str, Any] | None:
        body = (text or "").removeprefix("\ufeff")
        try:
            data = jsonc.parse(body) if self.syntax == "json" else tomldoc.parse(body)
        except ValueError as exc:
            raise self._refusal(path, exc) from exc
        section = data.get(self.section, {})
        if not isinstance(section, dict):
            raise self._refusal(path, ValueError(f"{self.section!r} is not an object"))
        entry = section.get(SERVER_NAME)
        return entry if isinstance(entry, dict) else None

    def _refusal(self, path: Path, why: Exception) -> ClientConfigError:
        return ClientConfigError(
            f"{path} cannot be edited safely: {why}. Nothing was changed.",
            hint=f"Fix the file, or add the entry by hand: forge connect {self.id} --print",
        )

    def detect(self, host: Host, scope: Scope = "user") -> Detection:
        self._check_scope(scope)
        path = self.config_path(host, scope)
        program = host.which(self.program) if self.program else None
        entry, problem = None, None
        try:
            entry = self._entry_in(self._read(path), path)
        except ClientConfigError as exc:
            problem = exc.message
        if problem is None and path.exists() and not os.access(path, os.W_OK):
            problem = f"{path} is read-only."
        return Detection(
            installed=self.installed(host),
            path=path,
            config_exists=path.exists(),
            connected=entry is not None,
            entry=entry,
            program=program,
            problem=problem,
        )

    # --- planning ---------------------------------------------------------------------------

    def _merged(self, previous: dict[str, Any] | None, wanted: dict[str, Any]) -> dict[str, Any]:
        """Keep what the user added to our entry (timeouts, trust flags, extra variables)."""
        if previous is None or "command" not in previous:
            return wanted
        merged = {**previous, **wanted}
        env = {**(previous.get("env") or {}), **(wanted.get("env") or {})}
        if env:
            merged["env"] = env
        return merged

    def _edit(self, path: Path, text: str | None, entry: dict[str, Any] | None) -> str:
        body = text or ""
        mark = "\ufeff" if body.startswith("\ufeff") else ""
        body = body.removeprefix(mark)
        remove = jsonc.remove_entry if self.syntax == "json" else tomldoc.remove_entry
        insert = jsonc.set_entry if self.syntax == "json" else tomldoc.set_entry
        try:
            if entry is None:
                return mark + remove(body, self.section, SERVER_NAME)
            return mark + insert(body, self.section, SERVER_NAME, entry)
        except ValueError as exc:
            raise self._refusal(path, exc) from exc

    def plan(self, host: Host, server: ServerSpec, scope: Scope = "user") -> Plan:
        self._check_scope(scope)
        path = self.config_path(host, scope)
        old = self._read(path)
        previous = self._entry_in(old, path)
        entry = self._merged(previous, self.make_entry(server))
        if previous == entry:
            return Plan(self.id, scope, path, "none", old, old or "", entry)
        action: Action = "add" if previous is None else "update"
        return Plan(self.id, scope, path, action, old, self._edit(path, old, entry), entry)

    def plan_removal(self, host: Host, scope: Scope = "user") -> Plan:
        self._check_scope(scope)
        path = self.config_path(host, scope)
        old = self._read(path)
        if self._entry_in(old, path) is None:
            return Plan(self.id, scope, path, "none", old, old or "", None)
        return Plan(self.id, scope, path, "remove", old, self._edit(path, old, None), None)

    def plan_restore(self, host: Host, scope: Scope = "user") -> Plan:
        """Put the newest backup back. The current version gets a backup of its own first."""
        self._check_scope(scope)
        path = self.config_path(host, scope)
        backups = list_backups(path)
        if not backups:
            raise ClientConfigError(
                f"There is no backup of {path}.", hint="forge disconnect " + self.id
            )
        old, new = self._read(path), self._read(backups[-1]) or ""
        entry = self._entry_in(new, backups[-1])
        return Plan(self.id, scope, path, "none" if old == new else "update", old, new, entry)

    # --- writing ----------------------------------------------------------------------------

    def apply(self, host: Host, plan: Plan) -> Applied:
        if not plan.changes:
            return Applied(plan.path, None)
        if self._read(plan.path) != plan.old_text:
            raise ClientConfigError(
                f"{plan.path} changed while you were deciding. Nothing was changed.",
                hint="Run the command again to see the new difference.",
            )
        backup = self._write(host, plan)
        if self._entry_in(self._read(plan.path), plan.path) != plan.entry:
            raise ClientConfigError(
                f"{plan.path} does not contain the expected entry after writing it.",
                hint=f"The previous version is at {backup}." if backup else None,
            )
        return Applied(plan.path, backup)

    def _write(self, host: Host, plan: Plan) -> Path | None:
        try:
            return write_text_with_backup(plan.path, plan.new_text)
        except OSError as exc:
            raise ClientConfigError(f"Cannot write {plan.path}: {exc.strerror or exc}.") from exc

    def instructions(self, server: ServerSpec) -> str:
        return self._edit(Path(), None, self.make_entry(server)).rstrip()
