from __future__ import annotations

import asyncio
import json
import socket
import threading
from pathlib import Path

import pytest

from blender_runtime import protocol as runtime_protocol
from forge_studio.backends import rpc as server_rpc
from forge_studio.export.magic import check_magic

MESSAGES = [
    {"jsonrpc": "2.0", "id": 1, "method": "rpc.hello", "params": {"token": "t"}},
    {
        "jsonrpc": "2.0",
        "id": 2,
        "result": {"unicode": "caf\u00e9 \u2603 \U0001f600", "n": [1, 2.5]},
    },
    {"jsonrpc": "2.0", "method": "forge.progress", "params": {"fraction": 0.5}},
    {"big": "x" * 200_000},
]


@pytest.mark.parametrize("message", MESSAGES)
def test_both_implementations_produce_identical_bytes(message: dict[str, object]) -> None:
    assert server_rpc.encode_frame(message) == runtime_protocol.encode_frame(message)


async def test_server_reader_parses_runtime_frames() -> None:
    reader = asyncio.StreamReader()
    for message in MESSAGES:
        reader.feed_data(runtime_protocol.encode_frame(message))
    reader.feed_eof()
    for message in MESSAGES:
        assert await server_rpc.read_frame(reader) == message
    assert await server_rpc.read_frame(reader) is None  # clean EOF between frames


def test_runtime_reader_parses_server_frames() -> None:
    left, right = socket.socketpair()
    try:
        for message in MESSAGES:
            # sendall from a thread: the 200 kB frame exceeds the socket buffer
            threading.Thread(target=left.sendall, args=(server_rpc.encode_frame(message),)).start()
            assert runtime_protocol.read_frame(right) == message
        left.close()
        assert runtime_protocol.read_frame(right) is None
    finally:
        right.close()


async def test_server_reader_rejects_oversized_truncated_and_invalid_frames() -> None:
    big = asyncio.StreamReader()
    big.feed_data(server_rpc.HEADER.pack(1000) + b"x")
    with pytest.raises(server_rpc.FrameError, match="exceeds limit"):
        await server_rpc.read_frame(big, max_frame=100)

    truncated = asyncio.StreamReader()
    truncated.feed_data(server_rpc.HEADER.pack(50) + b"{}")
    truncated.feed_eof()
    with pytest.raises(server_rpc.FrameError, match="closed inside a frame body"):
        await server_rpc.read_frame(truncated)

    half_header = asyncio.StreamReader()
    half_header.feed_data(b"\x00\x00")
    half_header.feed_eof()
    with pytest.raises(server_rpc.FrameError, match="header"):
        await server_rpc.read_frame(half_header)

    for body in (b"not json", b"[1,2]", b"\xff\xfe"):
        bad = asyncio.StreamReader()
        bad.feed_data(server_rpc.HEADER.pack(len(body)) + body)
        with pytest.raises(server_rpc.FrameError):
            await server_rpc.read_frame(bad)


def test_encode_rejects_oversized_outgoing_frame() -> None:
    with pytest.raises(server_rpc.FrameError):
        server_rpc.encode_frame({"x": "y" * 1000}, max_frame=100)
    with pytest.raises(runtime_protocol.FrameError):
        runtime_protocol.encode_frame({"x": "y" * 1000}, max_frame=100)


def test_error_codes_match_between_server_and_runtime() -> None:
    from forge_studio.backends import headless

    for name in (
        "ERR_UNKNOWN_COMMAND",
        "ERR_INVALID_PARAMS",
        "ERR_COMMAND_FAILED",
        "ERR_CANCELLED",
    ):
        if hasattr(headless, name):
            assert getattr(headless, name) == getattr(runtime_protocol, name)
    assert json.loads(json.dumps(runtime_protocol.make_error(1, -32000, "m", "X")))["error"][
        "data"
    ] == {"forge_code": "X"}


# ---- magic bytes ------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("fmt", "content", "ok"),
    [
        ("glb", b"glTF\x02\x00\x00\x00" + b"\x00" * 40, True),
        ("glb", b"<html>not a glb</html>", False),
        ("gltf", json.dumps({"asset": {"version": "2.0"}}).encode(), True),
        ("gltf", b'{"meshes": []}', False),
        ("gltf", b"not json", False),
        ("fbx", b"Kaydara FBX Binary  \x00\x1a\x00", True),
        ("fbx", b"; FBX 7.4.0 project file\n", True),
        ("fbx", b"garbage", False),
        ("obj", b"# Blender\nv 0 0 0\nv 1 0 0\nf 1 2 2\n", True),
        ("obj", b"hello world", False),
        ("stl", b"solid cube\nfacet normal 0 0 1\n", True),
        ("stl", b"\x00" * 80 + (1).to_bytes(4, "little") + b"\x00" * 50, True),  # 1 triangle
        ("stl", b"\x00" * 80 + (2).to_bytes(4, "little") + b"\x00" * 50, False),  # truncated
        ("blend", b"BLENDER-v400" + b"\x00" * 30, True),
        ("blend", b"\x28\xb5\x2f\xfd" + b"\x00" * 30, True),
        ("blend", b"PK\x03\x04", False),
    ],
)
def test_check_magic(tmp_path: Path, fmt: str, content: bytes, ok: bool) -> None:
    path = tmp_path / f"file.{fmt}"
    path.write_bytes(content)
    assert check_magic(path, fmt)[0] is ok


def test_check_magic_rejects_empty_and_missing_files(tmp_path: Path) -> None:
    empty = tmp_path / "e.glb"
    empty.write_bytes(b"")
    ok, reason = check_magic(empty, "glb")
    assert not ok and "empty" in reason
    ok, reason = check_magic(tmp_path / "missing.glb", "glb")
    assert not ok and "cannot read" in reason
