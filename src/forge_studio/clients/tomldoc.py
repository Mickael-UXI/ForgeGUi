"""The TOML counterpart of :mod:`jsonc`, on top of tomlkit (which keeps comments and layout)."""

from __future__ import annotations

import tomllib
from collections.abc import MutableMapping
from typing import Any

import tomlkit
from tomlkit.exceptions import TOMLKitError
from tomlkit.items import InlineTable, Table


class TomlEditError(ValueError):
    """The text is not TOML, or has a shape that must not be edited."""


def parse(text: str) -> dict[str, Any]:
    try:
        return tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        raise TomlEditError(str(exc)) from exc


def _dumps(document: tomlkit.TOMLDocument, original: str) -> str:
    """tomlkit ends the lines it adds with LF; a file that uses CRLF throughout must stay so."""
    result = tomlkit.dumps(document)
    if "\r\n" in original and original.count("\n") == original.count("\r\n"):
        result = result.replace("\r\n", "\n").replace("\n", "\r\n")
    return result


def _checked(result: str, expected: dict[str, Any]) -> str:
    try:
        same = tomllib.loads(result) == expected
    except tomllib.TOMLDecodeError:
        same = False
    if not same:
        raise TomlEditError("the file has a layout that cannot be edited safely")
    return result


def _table(value: dict[str, Any], *, inline: bool) -> Table | InlineTable:
    table = tomlkit.inline_table() if inline else tomlkit.table()
    for key, item in value.items():
        if isinstance(item, dict):
            table[key] = _table(item, inline=True)
        else:
            table[key] = item
    return table


def set_entry(text: str, section: str, name: str, value: dict[str, Any]) -> str:
    expected = parse(text)
    holder = expected.setdefault(section, {})
    if not isinstance(holder, dict):
        raise TomlEditError(f"{section!r} is not a table")
    if holder.get(name) == value:
        return text
    holder[name] = value
    try:
        document = tomlkit.parse(text)
        if section not in document:
            document[section] = tomlkit.table(is_super_table=True)
        servers = document[section]
        if not isinstance(servers, MutableMapping):
            raise TomlEditError(f"{section!r} is not a table")
        if name in servers:
            del servers[name]
        servers[name] = _table(value, inline=isinstance(servers, InlineTable))
        return _checked(_dumps(document, text), expected)
    except (TOMLKitError, ValueError) as exc:
        raise TomlEditError(str(exc)) from exc


def remove_entry(text: str, section: str, name: str) -> str:
    expected = parse(text)
    holder = expected.get(section)
    if not isinstance(holder, dict) or name not in holder:
        return text
    del holder[name]
    try:
        document = tomlkit.parse(text)
        servers = document[section]
        if not isinstance(servers, MutableMapping):
            raise TomlEditError(f"{section!r} is not a table")
        del servers[name]
        if not holder:  # an empty section is noise, and tomlkit may drop its header anyway
            del document[section]
            del expected[section]
        return _checked(_dumps(document, text), expected)
    except (TOMLKitError, ValueError) as exc:
        raise TomlEditError(str(exc)) from exc
