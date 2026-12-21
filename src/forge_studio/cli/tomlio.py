"""A tiny TOML writer for the user's ``forge.toml``.

Reading uses the standard library (``tomllib``). The standard library cannot write TOML, and the
config only ever holds scalars, lists of scalars and nested tables, so a ~40 line writer is enough
and avoids a dependency. Comments in an edited file are not preserved; the caller makes a backup.
"""

from __future__ import annotations

import json
import re
from typing import Any

from forge_studio.errors import ConfigError

_BARE_KEY = re.compile(r"^[A-Za-z0-9_-]+$")


def _key(name: str) -> str:
    return name if _BARE_KEY.match(name) else json.dumps(name, ensure_ascii=False)


def _scalar(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int | float):
        return repr(value)
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, list):
        return "[" + ", ".join(_scalar(v) for v in value) + "]"
    raise ConfigError(f"Cannot write a value of type {type(value).__name__} to TOML.")


def dumps(data: dict[str, Any]) -> str:
    """Render nested dicts as TOML: top-level scalars first, then one table per dict."""
    lines: list[str] = []
    _emit(data, (), lines)
    return "\n".join(lines).strip("\n") + "\n"


def _emit(table: dict[str, Any], path: tuple[str, ...], lines: list[str]) -> None:
    scalars = {k: v for k, v in table.items() if not isinstance(v, dict)}
    children = {k: v for k, v in table.items() if isinstance(v, dict)}
    if path and (scalars or not children):
        lines.append("")
        lines.append("[" + ".".join(_key(p) for p in path) + "]")
    for name, value in scalars.items():
        lines.append(f"{_key(name)} = {_scalar(value)}")
    for name, child in children.items():
        _emit(child, (*path, name), lines)
