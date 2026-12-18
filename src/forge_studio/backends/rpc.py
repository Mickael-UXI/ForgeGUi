"""Server side of the worker protocol: length-prefixed JSON-RPC 2.0 over asyncio streams.

The matching runtime implementation lives in ``blender_runtime/protocol.py``. The two are kept
in sync by a test that round-trips frames between them.
"""

from __future__ import annotations

import asyncio
import json
import struct
from typing import Any

HEADER = struct.Struct(">I")
DEFAULT_MAX_FRAME = 64 * 1024 * 1024


class FrameError(Exception):
    """Oversized frame, truncated frame or invalid JSON."""


def encode_frame(message: dict[str, Any], max_frame: int = DEFAULT_MAX_FRAME) -> bytes:
    body = json.dumps(message, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    if len(body) > max_frame:
        raise FrameError(f"outgoing frame of {len(body)} bytes exceeds limit {max_frame}")
    return HEADER.pack(len(body)) + body


async def read_frame(
    reader: asyncio.StreamReader, max_frame: int = DEFAULT_MAX_FRAME
) -> dict[str, Any] | None:
    """Read one frame; ``None`` means the peer closed cleanly between frames."""
    try:
        header = await reader.readexactly(HEADER.size)
    except asyncio.IncompleteReadError as exc:
        if not exc.partial:
            return None
        raise FrameError("connection closed inside a frame header") from exc
    (length,) = HEADER.unpack(header)
    if length > max_frame:
        raise FrameError(f"incoming frame of {length} bytes exceeds limit {max_frame}")
    try:
        body = await reader.readexactly(length) if length else b""
    except asyncio.IncompleteReadError as exc:
        raise FrameError("connection closed inside a frame body") from exc
    try:
        message = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise FrameError(f"invalid JSON frame: {exc}") from exc
    if not isinstance(message, dict):
        raise FrameError("frame is not a JSON object")
    return message


async def write_frame(
    writer: asyncio.StreamWriter, message: dict[str, Any], max_frame: int = DEFAULT_MAX_FRAME
) -> None:
    writer.write(encode_frame(message, max_frame))
    await writer.drain()
