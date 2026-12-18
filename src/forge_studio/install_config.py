"""Register Forge Studio in an MCP client's config (Claude Desktop) without clobbering anything.

Safety rules: the default is a dry run; an existing file is parsed first and refused if it is not
valid JSON; every write makes a timestamped backup next to the original; other servers and
unknown keys are preserved byte-for-value; the new file is written atomically.
"""

from __future__ import annotations

import json
import os
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from forge_studio.errors import ConfigError
from forge_studio.security.paths import atomic_write_text

DEFAULT_SERVER_NAME = "forge-studio"
CLAUDE_DESKTOP_FILENAME = "claude_desktop_config.json"
# Environment variables that are safe and useful to bake into a client config. Never secrets:
# a client config is a plain-text file that other tools may read.
FORWARDABLE_ENV = ("FORGE_HOME", "FORGE_BLENDER_PATH", "FORGE_BPY_PYTHON", "FORGE_LOG_LEVEL")


def default_config_path(
    platform: str | None = None, env: Mapping[str, str] | None = None, home: Path | None = None
) -> Path:
    """Claude Desktop's config location per OS (Linux has no official build: community path)."""
    platform = platform or sys.platform
    env = os.environ if env is None else env
    home = home or Path.home()
    if platform.startswith("win"):
        appdata = env.get("APPDATA")
        base = Path(appdata) if appdata else home / "AppData" / "Roaming"
        return base / "Claude" / CLAUDE_DESKTOP_FILENAME
    if platform == "darwin":
        return home / "Library" / "Application Support" / "Claude" / CLAUDE_DESKTOP_FILENAME
    xdg = env.get("XDG_CONFIG_HOME")
    return (Path(xdg) if xdg else home / ".config") / "Claude" / CLAUDE_DESKTOP_FILENAME


def build_server_entry(
    python: Path | str | None = None, env: Mapping[str, str] | None = None
) -> dict[str, Any]:
    """The ``mcpServers`` entry. Uses an absolute interpreter so GUI apps need no PATH setup."""
    interpreter = str(Path(python).absolute()) if python else str(Path(sys.executable).absolute())
    source = os.environ if env is None else env
    forwarded = {k: source[k] for k in FORWARDABLE_ENV if source.get(k)}
    entry: dict[str, Any] = {"command": interpreter, "args": ["-m", "forge_studio", "serve"]}
    if forwarded:
        entry["env"] = forwarded
    return entry


def load_existing(path: Path) -> dict[str, Any]:
    """Parse an existing config, or ``{}`` when the file is absent/empty. Refuses invalid JSON."""
    if not path.exists():
        return {}
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ConfigError(f"Cannot read {path}: {exc}") from exc
    if not text.strip():
        return {}
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ConfigError(
            f"{path} is not valid JSON ({exc}); refusing to modify it.",
            hint="Fix or move the file, then run install-config again. Nothing was changed.",
        ) from exc
    if not isinstance(data, dict):
        raise ConfigError(
            f"{path} must contain a JSON object at the top level; refusing to modify it."
        )
    return data


@dataclass(frozen=True)
class MergeResult:
    config: dict[str, Any]
    action: str  # "added" | "updated" | "unchanged"
    other_servers: list[str]


def merge_server(existing: Mapping[str, Any], name: str, entry: Mapping[str, Any]) -> MergeResult:
    """Return a copy of ``existing`` with ``mcpServers[name] = entry``; touch nothing else."""
    config: dict[str, Any] = json.loads(
        json.dumps(existing)
    )  # deep copy, JSON-safe by construction
    servers = config.get("mcpServers")
    if servers is None:
        servers = {}
    if not isinstance(servers, dict):
        raise ConfigError(
            "'mcpServers' in the existing config is not an object; refusing to modify it."
        )
    previous = servers.get(name)
    action = "added" if previous is None else ("unchanged" if previous == entry else "updated")
    servers[name] = dict(entry)
    config["mcpServers"] = servers
    return MergeResult(config, action, sorted(k for k in servers if k != name))


def render(config: Mapping[str, Any]) -> str:
    return json.dumps(config, indent=2, ensure_ascii=False) + "\n"


def write_with_backup(
    path: Path, config: Mapping[str, Any], now: datetime | None = None
) -> Path | None:
    """Write ``config`` atomically; return the backup path (``None`` when there was no file)."""
    backup: Path | None = None
    if path.exists():
        stamp = (now or datetime.now(UTC)).strftime("%Y%m%dT%H%M%SZ")
        backup = path.with_name(f"{path.name}.bak-{stamp}")
        counter = 1
        while backup.exists():
            counter += 1
            backup = path.with_name(f"{path.name}.bak-{stamp}-{counter}")
        backup.write_bytes(path.read_bytes())
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_text(path, render(config), overwrite=True)  # backup above; user confirmed
    return backup
