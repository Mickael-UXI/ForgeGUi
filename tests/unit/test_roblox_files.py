"""The reader of Roblox files, with files that another program (Lune, from rbx-dom) wrote."""

from __future__ import annotations

import struct
from pathlib import Path

import pytest

from forge_studio import roblox_files
from forge_studio.roblox_files import MAGIC, Unreadable

DATA = Path(__file__).parents[1] / "data"


@pytest.mark.parametrize("name", ["castle.rbxm", "castle.rbxmx"])
def test_the_tree_the_texts_and_the_scripts(name: str) -> None:
    roots = roblox_files.read((DATA / name).read_bytes())
    assert roblox_files.tree(roots) == [
        "Castelo É (Model)",
        "  Wall (Part) x40",
        "  Code (Folder)",
        "    Main (ModuleScript) 6014 characters of code x2",
        "    Note (StringValue) Value='olá'",
        "  SpecialMesh (SpecialMesh) MeshId='rbxassetid://123'",
    ]
    codes = roblox_files.scripts(roots)
    assert list(codes) == ["Castelo É/Code/Main", "Castelo É/Code/Main (2)"]
    assert codes["Castelo É/Code/Main"].startswith("-- 1\nlocal x = 1\n")
    assert codes["Castelo É/Code/Main (2)"].endswith("return {}")
    assert roblox_files.counts(roots)["Part"] == 40


def test_long_trees_are_cut() -> None:
    roots = roblox_files.read((DATA / "castle.rbxm").read_bytes())
    assert roblox_files.tree(roots, most=3)[-1] == "[there is more]"


def _chunk(name: bytes, content: bytes, size: int | None = None) -> bytes:
    packed = 0 if size is None else len(content)
    return name + struct.pack("<III", packed, len(content) if size is None else size, 0) + content


def _file(*chunks: bytes) -> bytes:
    return MAGIC + struct.pack("<HiiQ", 0, 1, 1, 0) + b"".join(chunks) + _chunk(b"END\0", b"")


PART = _chunk(b"INST", struct.pack("<II4sBI", 0, 4, b"Part", 0, 1) + b"\0\0\0\0")


@pytest.mark.parametrize(
    "data",
    [
        b"",
        b"hello",
        MAGIC,
        _file(PART)[:-20],
        # says that it holds four thousand million instances
        _file(_chunk(b"INST", struct.pack("<II4sBI", 0, 4, b"Part", 0, 2**32 - 1))),
        # says that it becomes one gigabyte
        _file(_chunk(b"PROP", b"\x10a\0\0", 2**30)),
        # LZ4 that copies from before its beginning
        _file(_chunk(b"PROP", b"\x10a\xff\xff\0", 40)),
        # a parent for something that is not there
        _file(PART, _chunk(b"PRNT", struct.pack("<BI", 0, 1) + b"\0\0\0\x08" + b"\0\0\0\x01")),
        b'<!DOCTYPE x [<!ENTITY a "b">]><roblox version="4"></roblox>',
        b'<roblox version="4"><!ENTITY a "b"></roblox>',
        b'<roblox version="4"><Item class="Part"></roblox>',
    ],
)
def test_damaged_files_are_refused(data: bytes) -> None:
    with pytest.raises(Unreadable):
        roblox_files.read(data)


def test_a_loop_in_a_damaged_file_ends() -> None:
    two = _chunk(b"INST", struct.pack("<II4sBI", 0, 4, b"Part", 0, 2) + b"\0\0\0\0\0\0\0\x02")
    # each of the two says that the other one is above it, and the first one also stands alone
    links = (
        struct.pack("<BI", 0, 3)
        + b"\0\0\0\0\0\0\0\0\0"
        + b"\0\x02\x01"
        + b"\0" * 9
        + b"\x02\x01\x03"
    )
    roots = roblox_files.read(_file(two, _chunk(b"PRNT", links)))
    assert len(list(roblox_files.walk(roots))) <= 2
