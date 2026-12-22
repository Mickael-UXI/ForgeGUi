"""Small helpers shared by Blender-backed tests."""

from __future__ import annotations

import json
import struct
import zlib
from pathlib import Path
from typing import Any

import pytest

from forge_studio.context import AppContext
from forge_studio.tools.registry import discover_tools
from forge_studio.tools.runner import run_tool

_BY_NAME = {t.name: t for t in discover_tools()}


async def call(app: AppContext, tool: str, **arguments: Any) -> Any:
    """Run a registered tool exactly as the MCP adapter does and return the envelope."""
    definition = _BY_NAME[tool]
    return await run_tool(definition, app, definition.input_model(**arguments))


def skip_if_the_addon_is_incomplete(result: Any) -> None:
    """Some distributions ship an exporter without options; refusing it cleanly is the contract."""
    error = result.error
    if error and error.code == "UNSUPPORTED_FORMAT" and error.details.get("missing_options"):
        pytest.skip(error.message)


def tool_names() -> set[str]:
    return set(_BY_NAME)


def write_png(
    path: Path, width: int, height: int, rgba: tuple[int, int, int, int] = (128, 128, 128, 255)
) -> Path:
    """Write a solid-colour PNG without any imaging library, so tests need no extra dependency."""
    row = b"\x00" + bytes(rgba) * width  # filter byte 0 (none) + pixels

    def chunk(tag: bytes, data: bytes) -> bytes:
        body = tag + data
        return (
            struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)
        )

    header = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)  # 8-bit RGBA
    payload = zlib.compress(row * height)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", payload)
        + chunk(b"IEND", b"")
    )
    return path


def png_size(path: Path) -> tuple[int, int]:
    """Width and height read from the IHDR chunk."""
    head = path.read_bytes()[:24]
    assert head[:8] == b"\x89PNG\r\n\x1a\n", f"{path} is not a PNG"
    width, height = struct.unpack(">II", head[16:24])
    return width, height


def run_of(skill: Path) -> list[dict[str, Any]]:
    """The calls under "A run that works" of a shipped skill."""
    part = skill.read_text(encoding="utf-8").split("## A run that works")
    if len(part) < 2:
        return []
    steps: list[dict[str, Any]] = json.loads(part[1].split("```json\n")[1].split("```")[0])
    return steps
