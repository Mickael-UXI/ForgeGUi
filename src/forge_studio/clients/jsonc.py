"""Change one entry of a JSON or JSONC file and leave every other byte alone.

Client configs are edited by hand: they have comments, trailing commas and personal formatting.
Parsing and dumping the file would destroy all of that and make the diff unreadable, so the text is
scanned for positions and only the entry itself is replaced, inserted or cut out. The result is
parsed again and compared with the intended data; any difference is an error, not a write.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from json.decoder import scanstring  # type: ignore[attr-defined]
from typing import Any

MAX_DEPTH = 200
_GAP = re.compile(r"(?:\s+|//[^\n]*|/\*.*?\*/)*", re.S)
_SCALAR = re.compile(r"-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?|true|false|null")


class JsoncError(ValueError):
    """The text is not JSON/JSONC, or has a shape that must not be edited."""


@dataclass
class Member:
    key: str
    start: int
    value: Node
    comma: int | None = None  # position of the comma after the value


@dataclass
class Node:
    start: int
    end: int
    data: Any
    members: list[Member] = field(default_factory=list)  # objects only

    def find(self, key: str) -> Member | None:
        found = [m for m in self.members if m.key == key]
        if len(found) > 1:
            raise JsoncError(f"the key {key!r} appears more than once")
        return found[0] if found else None


class _Scanner:
    def __init__(self, text: str) -> None:
        self.text = text

    def fail(self, what: str, at: int) -> JsoncError:
        return JsoncError(f"{what} at line {self.text.count(chr(10), 0, at) + 1}")

    def gap(self, at: int) -> int:
        match = _GAP.match(self.text, at)
        return match.end() if match else at

    def document(self) -> Node:
        node = self.value(self.gap(0), 0)
        end = self.gap(node.end)
        if end != len(self.text):
            raise self.fail("unexpected text", end)
        return node

    def string(self, at: int) -> tuple[str, int]:
        if self.text[at : at + 1] != '"':
            raise self.fail("expected a quoted name", at)
        try:
            value, end = scanstring(self.text, at + 1, True)
        except json.JSONDecodeError as exc:
            raise self.fail("invalid string", at) from exc
        return str(value), int(end)

    def value(self, at: int, depth: int) -> Node:
        if depth > MAX_DEPTH:
            raise self.fail("nested too deeply", at)
        char = self.text[at : at + 1]
        if char == '"':
            text, end = self.string(at)
            return Node(at, end, text)
        if char in ("{", "["):
            return self.container(at, depth, closing="}" if char == "{" else "]")
        match = _SCALAR.match(self.text, at)
        if not match:
            raise self.fail("invalid value", at)
        return Node(at, match.end(), json.loads(match.group()))

    def container(self, start: int, depth: int, *, closing: str) -> Node:
        is_object = closing == "}"
        members: list[Member] = []
        at = self.gap(start + 1)
        while self.text[at : at + 1] != closing:
            if members and members[-1].comma is None:
                raise self.fail("expected a comma or the end of the list", at)
            key, key_start = "", at
            if is_object:
                key, at = self.string(at)
                at = self.gap(at)
                if self.text[at : at + 1] != ":":
                    raise self.fail("expected ':'", at)
                at = self.gap(at + 1)
            member = Member(key, key_start, self.value(at, depth + 1))
            members.append(member)
            at = self.gap(member.value.end)
            if self.text[at : at + 1] == ",":
                member.comma = at
                at = self.gap(at + 1)
        if is_object:
            return Node(start, at + 1, {m.key: m.value.data for m in members}, members)
        return Node(start, at + 1, [m.value.data for m in members])


def _scan(text: str) -> Node:
    root = _Scanner(text).document()
    if not isinstance(root.data, dict):
        raise JsoncError("the top level is not an object")
    return root


def parse(text: str) -> dict[str, Any]:
    """The data of a JSON/JSONC object; an empty text is an empty object."""
    if not text.strip():
        return {}
    data: dict[str, Any] = _scan(text).data
    return data


def _section(root: Node, name: str) -> Member | None:
    member = root.find(name)
    if member is not None and not isinstance(member.value.data, dict):
        raise JsoncError(f"{name!r} is not an object")
    return member


class _Layout:
    """How this particular file is indented."""

    def __init__(self, text: str, root: Node) -> None:
        self.text = text
        self.newline = "\r\n" if "\r\n" in text else "\n"
        inner = self.of(root.members[0].start) if root.members else ""
        self.unit = inner.removeprefix(self.of(root.start)) or "  "

    def of(self, at: int) -> str:
        """Indentation of the line that holds position ``at``."""
        line = self.text[self.text.rfind("\n", 0, at) + 1 : at]
        return line[: len(line) - len(line.lstrip())]

    def render(self, value: Any, indent: str) -> str:
        text = json.dumps(value, indent=self.unit, ensure_ascii=False)
        return text.replace("\n", self.newline + indent)


def _insert(text: str, parent: Node, key: str, value: Any, layout: _Layout) -> str:
    """Add ``key`` as the last member of ``parent``."""
    outer = layout.of(parent.start)
    close = parent.end - 1
    comma = ""
    if parent.members:
        last = parent.members[-1]
        indent = layout.of(last.start) if layout.of(last.start) != outer else outer + layout.unit
        head = last.value.end
        comma = "," if last.comma is None else ""
    else:
        indent, head = outer + layout.unit, parent.start + 1
    between = text[head:close]
    kept = between.rstrip()
    tail = between[len(kept) :]
    if "\n" not in tail:
        tail = layout.newline + outer
    entry = f"{json.dumps(key, ensure_ascii=False)}: {layout.render(value, indent)}"
    return f"{text[:head]}{comma}{kept}{layout.newline}{indent}{entry}{tail}{text[close:]}"


def set_entry(text: str, section: str, name: str, value: dict[str, Any]) -> str:
    """``text`` with ``section[name] = value``; everything else stays byte for byte."""
    if not text.strip():
        return json.dumps({section: {name: value}}, indent=2, ensure_ascii=False) + "\n"
    root = _scan(text)
    layout = _Layout(text, root)
    expected = json.loads(json.dumps(root.data))
    holder = _section(root, section)
    if holder is None:
        result = _insert(text, root, section, {name: value}, layout)
    elif (entry := holder.value.find(name)) is not None:
        if entry.value.data == value:
            return text
        shown = layout.render(value, layout.of(entry.start))
        result = text[: entry.value.start] + shown + text[entry.value.end :]
    else:
        result = _insert(text, holder.value, name, value, layout)
    expected.setdefault(section, {})[name] = value
    return _checked(result, expected)


def remove_entry(text: str, section: str, name: str) -> str:
    """``text`` without ``section[name]``. Unchanged when the entry is not there."""
    if not text.strip():
        return text
    root = _scan(text)
    holder = _section(root, section)
    entry = holder.value.find(name) if holder else None
    if holder is None or entry is None:
        return text
    members = holder.value.members
    index = members.index(entry)
    # Cut back to the previous token or comment, so the entry's own line disappears with it.
    before = members[index - 1].value.end if index else holder.value.start + 1
    if index and (previous_comma := members[index - 1].comma) is not None:
        before = previous_comma + 1
    cut_from = before + len(text[before : entry.start].rstrip())
    if entry.comma is not None:
        cut_to = entry.comma + 1
        if text[cut_to:].split("\n", 1)[0].strip():  # more on the same line: keep the line start
            cut_from = entry.start
            cut_to += len(text[cut_to:]) - len(text[cut_to:].lstrip(" \t"))
        result = text[:cut_from] + text[cut_to:]
    else:
        result = text[:cut_from] + text[entry.value.end :]
        if index and (comma := members[index - 1].comma) is not None:
            result = result[:comma] + result[comma + 1 :]
    expected = json.loads(json.dumps(root.data))
    del expected[section][name]
    return _checked(result, expected)


def _checked(result: str, expected: dict[str, Any]) -> str:
    if parse(result) != expected:
        raise JsoncError("the file has a layout that cannot be edited safely")
    return result
