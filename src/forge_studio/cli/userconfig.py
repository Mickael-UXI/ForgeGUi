"""Read and edit the per-user ``forge.toml``: validated before writing, backed up, atomic."""

from __future__ import annotations

import json
import re
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from forge_studio.cli.exitcodes import Exit
from forge_studio.cli.runner import CliError
from forge_studio.cli.tomlio import dumps
from forge_studio.config import ForgeSettings, user_config_path
from forge_studio.errors import ConfigError
from forge_studio.fileops import write_text_with_backup

_SECRET_KEYS = re.compile(r"(token|secret|password|api_?key|credential)", re.I)


@dataclass(frozen=True)
class Change:
    path: Path
    backup: Path | None
    key: str
    old: Any
    new: Any

    @property
    def changed(self) -> bool:
        return bool(self.old != self.new)


def read_user_config() -> dict[str, Any]:
    path = user_config_path()
    if not path.is_file():
        return {}
    try:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise ConfigError(
            f"Cannot read {path}: {exc}", hint="Fix it with `forge config edit`."
        ) from exc


def lookup(data: Any, key: str) -> Any:
    """Value at a dotted key; raises :class:`KeyError` when it is not there."""
    for part in key.split("."):
        if not isinstance(data, dict) or part not in data:
            raise KeyError(key)
        data = data[part]
    return data


def unknown_key(key: str) -> CliError:
    return CliError(
        "UNKNOWN_KEY",
        f"There is no setting called {key!r}.",
        hint="Run `forge config list` to see every key.",
        exit_code=Exit.NOT_FOUND,
    )


def parse_value(raw: str) -> Any:
    """``true``, ``12``, ``["a"]`` are read as JSON; anything else is text."""
    try:
        value = json.loads(raw)
    except json.JSONDecodeError:
        return raw
    return raw if value is None or isinstance(value, dict) else value


def _write(key: str, old: Any, new: Any, data: dict[str, Any]) -> Change:
    try:
        ForgeSettings.model_validate(data)
    except ValidationError as exc:
        problems = "; ".join(
            f"{'.'.join(str(p) for p in e['loc'])}: {e['msg']}" for e in exc.errors()
        )
        if any(e["type"] == "extra_forbidden" for e in exc.errors()):
            raise unknown_key(key) from exc
        raise CliError(
            "INVALID_VALUE",
            f"{problems}. Nothing was written.",
            hint=f"`forge config get {key}` shows the current value.",
            exit_code=Exit.USAGE,
        ) from exc
    path = user_config_path()
    if old == new:
        return Change(path, None, key, old, new)
    return Change(path, write_text_with_backup(path, dumps(data)), key, old, new)


def set_value(key: str, value: Any) -> Change:
    """Set one key. Secrets are refused: this file is plain text."""
    if _SECRET_KEYS.search(key.rsplit(".", 1)[-1]):
        raise CliError(
            "SECRET_REFUSED",
            f"{key} is a secret and is never stored in the config file.",
            hint="Set it in the environment instead (FORGE_HTTP_TOKEN for http.token).",
            exit_code=Exit.REFUSED,
        )
    data = read_user_config()
    try:
        old = lookup(data, key)
    except KeyError:
        old = None
    parts = key.split(".")
    node = data
    for part in parts[:-1]:
        child = node.setdefault(part, {})
        if not isinstance(child, dict):
            raise unknown_key(key)
        node = child
    node[parts[-1]] = value
    return _write(key, old, value, data)


def unset_value(key: str) -> Change:
    data = read_user_config()
    try:
        old = lookup(data, key)
    except KeyError:
        return Change(user_config_path(), None, key, None, None)
    parts = key.split(".")
    node = data
    for part in parts[:-1]:
        node = node[part]
    del node[parts[-1]]
    return _write(key, old, None, data)
