"""Wire protocol shared (by specification, not by import) with ``forge_studio.backends.rpc``.

Framing: 4-byte big-endian unsigned length followed by that many bytes of UTF-8 JSON.
Messages are JSON-RPC 2.0. Command results use the ``result`` member; failures use ``error``
with ``data.forge_code`` carrying a stable code. Extension member ``meta`` on requests carries
the correlation id and the command version the caller expects.
"""

from __future__ import annotations

import json
import socket
import struct
from typing import Any

JSONRPC = "2.0"
HEADER = struct.Struct(">I")
DEFAULT_MAX_FRAME = 64 * 1024 * 1024

# JSON-RPC reserved codes plus Forge's server-defined range (-32000..-32099).
ERR_PARSE = -32700
ERR_INVALID_REQUEST = -32600
ERR_UNKNOWN_COMMAND = -32601
ERR_INVALID_PARAMS = -32602
ERR_INTERNAL = -32603
ERR_COMMAND_FAILED = -32000
ERR_CANCELLED = -32001
ERR_FORBIDDEN_PATH = -32002
ERR_NOT_FOUND = -32003


class FrameError(Exception):
    """Raised for oversized frames, truncated frames and invalid JSON."""


def encode_frame(message: dict[str, Any], max_frame: int = DEFAULT_MAX_FRAME) -> bytes:
    body = json.dumps(message, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    if len(body) > max_frame:
        raise FrameError("outgoing frame of %d bytes exceeds limit %d" % (len(body), max_frame))
    return HEADER.pack(len(body)) + body


def _recv_exactly(sock: socket.socket, count: int) -> bytes | None:
    chunks: list[bytes] = []
    remaining = count
    while remaining:
        chunk = sock.recv(min(remaining, 1 << 20))
        if not chunk:
            if remaining == count:
                return None  # clean EOF between frames
            raise FrameError("connection closed in the middle of a frame")
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)


def read_frame(sock: socket.socket, max_frame: int = DEFAULT_MAX_FRAME) -> dict[str, Any] | None:
    """Read one frame; return ``None`` on clean EOF."""
    header = _recv_exactly(sock, HEADER.size)
    if header is None:
        return None
    (length,) = HEADER.unpack(header)
    if length > max_frame:
        raise FrameError("incoming frame of %d bytes exceeds limit %d" % (length, max_frame))
    body = _recv_exactly(sock, length) if length else b""
    if body is None:
        raise FrameError("connection closed before frame body")
    try:
        message = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise FrameError("invalid JSON frame: %s" % exc) from exc
    if not isinstance(message, dict):
        raise FrameError("frame is not a JSON object")
    return message


def make_result(msg_id: Any, result: dict[str, Any]) -> dict[str, Any]:
    return {"jsonrpc": JSONRPC, "id": msg_id, "result": result}


def make_error(
    msg_id: Any, code: int, message: str, forge_code: str, data: dict[str, Any] | None = None
) -> dict[str, Any]:
    payload = {"forge_code": forge_code}
    if data:
        payload.update(data)
    return {
        "jsonrpc": JSONRPC,
        "id": msg_id,
        "error": {"code": code, "message": message, "data": payload},
    }


def make_notification(method: str, params: dict[str, Any]) -> dict[str, Any]:
    return {"jsonrpc": JSONRPC, "method": method, "params": params}
