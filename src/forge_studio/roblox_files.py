"""Reads Roblox models and places (rbxm, rbxl and their XML forms): the tree, texts and scripts.

Written from the public description of the format at https://dom.rojo.space/binary.html. Only what
helps to understand a file is read: classes, names, parents, and properties that hold text. The
files come from outside, so every length is checked and nothing in them ever runs.
"""

from __future__ import annotations

import io
import struct
import xml.etree.ElementTree as ET
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass, field

import numpy as np
import zstandard

MAGIC = b"<roblox!\x89\xff\r\n\x1a\n"
MOST_BYTES = 256 * 2**20  # unpacked
MOST_INSTANCES = 500_000
SCRIPTS = frozenset(["Script", "LocalScript", "ModuleScript"])
TOLD = (
    "MeshId", "TextureID", "TextureId", "Texture", "Image", "SoundId", "AnimationId", "Text",
    "Value",
)  # fmt: skip
_WANTED = frozenset(["Name", "Source", *TOLD])
_STRING = 1


class Unreadable(ValueError):
    """Not a Roblox file, or a damaged one."""


@dataclass(eq=False)
class Instance:
    kind: str
    name: str = ""
    texts: dict[str, str] = field(default_factory=dict)
    children: list[Instance] = field(default_factory=list)


class _Bytes:
    def __init__(self, data: bytes) -> None:
        self._data, self._at = data, 0

    def take(self, count: int) -> bytes:
        piece = self._data[self._at : self._at + count]
        if count < 0 or len(piece) != count:
            raise Unreadable("the file ends too early")
        self._at += count
        return piece

    def number(self) -> int:
        return int.from_bytes(self.take(4), "little")

    def text(self) -> str:
        return self.take(self.number()).decode("utf-8", "replace")

    def referents(self, count: int) -> list[int]:
        """Whole numbers, stored byte by byte across all of them, each as a step from the last."""
        rows = np.frombuffer(self.take(4 * count), np.uint8).reshape(4, count)
        packed = np.ascontiguousarray(rows.T).view(">u4").reshape(count).astype(np.int64)
        return [int(v) for v in np.cumsum((packed >> 1) ^ -(packed & 1))]


def _lz4(data: bytes, size: int) -> bytes:
    """One LZ4 block. Python has no LZ4 of its own."""
    out = bytearray()
    at, end = 0, len(data)
    while at < end:
        token = data[at]
        at += 1
        count = token >> 4
        if count == 15:
            more = 255
            while more == 255:
                more = data[at]
                at += 1
                count += more
        out += data[at : at + count]
        at += count
        if at >= end:
            break
        back = data[at] | data[at + 1] << 8
        at += 2
        count = token & 15
        if count == 15:
            more = 255
            while more == 255:
                more = data[at]
                at += 1
                count += more
        count += 4
        start = len(out) - back
        if back == 0 or start < 0 or len(out) + count > size:
            raise Unreadable("a damaged part")
        if back >= count:
            out += out[start : start + count]
        else:
            piece = bytes(out[start:])
            out += (piece * (count // back + 1))[:count]
    if len(out) != size:
        raise Unreadable("a damaged part")
    return bytes(out)


def _chunks(data: bytes) -> Iterator[tuple[bytes, bytes]]:
    source = _Bytes(data[32:])
    total = 0
    while True:
        name = source.take(4)
        packed, size, _ = source.number(), source.number(), source.take(4)
        total += size
        if total > MOST_BYTES:
            raise Unreadable("it is too large")
        content = source.take(packed or size)
        if name == b"END\0":
            return
        if name not in (b"INST", b"PROP", b"PRNT"):
            continue
        if not packed:
            yield name, content
        elif content[:4] == b"\x28\xb5\x2f\xfd":
            with zstandard.ZstdDecompressor().stream_reader(io.BytesIO(content)) as reader:
                plain = reader.read(size)
            if len(plain) != size:
                raise Unreadable("a damaged part")
            yield name, plain
        else:
            yield name, _lz4(content, size)


def _binary(data: bytes) -> list[Instance]:
    groups: dict[int, list[Instance]] = {}
    known: dict[int, Instance] = {}
    roots: list[Instance] = []
    for name, content in _chunks(data):
        part = _Bytes(content)
        if name == b"INST":
            group, kind, _service, count = part.number(), part.text(), part.take(1), part.number()
            if count + len(known) > MOST_INSTANCES:
                raise Unreadable("it holds too many instances")
            groups[group] = [Instance(kind) for _ in range(count)]
            known.update(zip(part.referents(count), groups[group], strict=True))
        elif name == b"PROP":
            group, title = part.number(), part.text()
            if title in _WANTED and part.take(1)[0] == _STRING:
                for one in groups.get(group, []):
                    one.texts[title] = part.text()
        else:
            part.take(1)
            count = part.number()
            children, parents = part.referents(count), part.referents(count)
            for child, parent in zip(children, parents, strict=True):
                if child not in known:
                    raise Unreadable("a part of it belongs to nothing")
                (known[parent].children if parent in known else roots).append(known[child])
    return roots


def _xml(data: bytes) -> list[Instance]:
    if b"<!DOCTYPE" in data or b"<!ENTITY" in data:
        raise Unreadable("it holds XML that Roblox never writes")
    roots: list[Instance] = []
    above: list[Instance] = []
    count = 0
    try:
        # Nothing is declared in it, as checked above, so no name can grow into gigabytes.
        for event, node in ET.iterparse(io.BytesIO(data), ("start", "end")):  # noqa: S314
            if node.tag == "Item":
                if event == "end":
                    above.pop()
                    node.clear()
                    continue
                count += 1
                if count > MOST_INSTANCES:
                    raise Unreadable("it holds too many instances")
                one = Instance(node.get("class", "?"))
                (above[-1].children if above else roots).append(one)
                above.append(one)
            elif node.tag == "Properties" and event == "end" and above:
                for value in node:
                    if (title := value.get("name", "")) in _WANTED:
                        text = "".join(value.itertext())
                        above[-1].texts[title] = text if title == "Source" else text.strip()
    except ET.ParseError as exc:
        raise Unreadable("its XML is damaged") from exc
    return roots


def read(data: bytes) -> list[Instance]:
    """The instances at the top, with everything below them."""
    try:
        if data.startswith(MAGIC):
            roots = _binary(data)
        elif data.lstrip()[:8] == b"<roblox ":
            roots = _xml(data)
        else:
            raise Unreadable("it is no Roblox file")
    except (struct.error, IndexError, ValueError, zstandard.ZstdError) as exc:
        if isinstance(exc, Unreadable):
            raise
        raise Unreadable("a damaged part") from exc
    for one, _ in walk(roots):
        one.name = one.texts.pop("Name", "") or one.kind
    return roots


def walk(roots: list[Instance]) -> Iterator[tuple[Instance, int]]:
    """Every instance with its depth, parents first. A loop in a damaged file ends."""
    seen: set[int] = set()
    waiting = [(one, 0) for one in reversed(roots)]
    while waiting:
        one, depth = waiting.pop()
        if id(one) in seen:
            continue
        seen.add(id(one))
        yield one, depth
        waiting += [(child, depth + 1) for child in reversed(one.children)]


def scripts(roots: list[Instance]) -> dict[str, str]:
    """The source of every script, by its path. Two with the same path get a number."""
    found: dict[str, str] = {}
    above: list[str] = []
    for one, depth in walk(roots):
        above[depth:] = [one.name.replace("/", "_")]
        if one.kind in SCRIPTS and one.texts.get("Source"):
            path = name = "/".join(above)
            number = 2
            while path in found:
                path, number = f"{name} ({number})", number + 1
            found[path] = one.texts["Source"]
    return found


def counts(roots: list[Instance]) -> Counter[str]:
    return Counter(one.kind for one, _ in walk(roots))


def tree(roots: list[Instance], most: int = 400) -> list[str]:
    """One line for each instance. Equal neighbours without children share a line."""
    lines: list[str] = []
    last: tuple[str, int] | None = None
    for one, depth in walk(roots):
        told = [f"{k}={one.texts[k][:80]!r}" for k in TOLD if one.texts.get(k)]
        size = len(one.texts.get("Source", ""))
        told += [f"{size} characters of code"] if size else []
        line = "  " * depth + f"{one.name} ({one.kind})" + (f" {', '.join(told)}" if told else "")
        if last and last[0] == line and not one.children:
            last = (line, last[1] + 1)
            lines[-1] = f"{line} x{last[1]}"
            continue
        if len(lines) == most:
            lines.append("[there is more]")
            break
        lines.append(line)
        last = None if one.children else (line, 1)
    return lines
