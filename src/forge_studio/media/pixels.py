"""An RGBA picture in plain Python: soft shapes on it, and PNG files from it."""

from __future__ import annotations

import math
import struct
import zlib
from array import array

Color = tuple[float, float, float]


def parse_hex(text: str) -> tuple[int, int, int, int]:
    raw = text.lstrip("#")
    if len(raw) not in (6, 8):
        raise ValueError(f"'{text}' is not a colour like #RRGGBB")
    values = [int(raw[i : i + 2], 16) for i in range(0, len(raw), 2)]
    r, g, b, a = (*values, 255)[:4]
    return r, g, b, a


def png(width: int, height: int, rgba: bytes) -> bytes:
    if len(rgba) != width * height * 4:
        raise ValueError("the number of pixels does not fit the size")

    def chunk(tag: bytes, data: bytes) -> bytes:
        checked = tag + data
        return struct.pack(">I", len(data)) + checked + struct.pack(">I", zlib.crc32(checked))

    row = width * 4
    lines = b"".join(b"\x00" + rgba[y * row : (y + 1) * row] for y in range(height))
    head = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", head) + chunk(b"IDAT", zlib.compress(lines, 9))
        + chunk(b"IEND", b"")
    )  # fmt: skip


def mix(a: Color, b: Color, part: float) -> Color:
    part = min(1.0, max(0.0, part))
    return (a[0] + (b[0] - a[0]) * part, a[1] + (b[1] - a[1]) * part, a[2] + (b[2] - a[2]) * part)


class Canvas:
    """Square, with light and cover added up. Positions run from -1 to 1, y points up."""

    def __init__(self, size: int) -> None:
        self.size = size
        self._light = array("d", bytes(8 * size * size * 3))
        self._cover = array("d", bytes(8 * size * size))

    def _box(self, x: float, y: float, reach: float) -> tuple[range, range, float]:
        half = self.size / 2
        cx, cy, r = (x + 1) * half, (1 - y) * half, reach * half
        xs = range(max(0, int(cx - r)), min(self.size, int(cx + r) + 2))
        ys = range(max(0, int(cy - r)), min(self.size, int(cy + r) + 2))
        return xs, ys, half

    def _add(self, index: int, color: Color, light: float, solid: float) -> None:
        """``solid`` 0 only adds light, 1 hides what is behind."""
        at = index * 3
        keep = 1 - light * solid
        self._light[at] = self._light[at] * keep + color[0] * light
        self._light[at + 1] = self._light[at + 1] * keep + color[1] * light
        self._light[at + 2] = self._light[at + 2] * keep + color[2] * light
        self._cover[index] = 1 - (1 - self._cover[index]) * (1 - light)

    def dot(
        self, x: float, y: float, r: float, color: Color, light: float, *, hard: float = 0.0,
        solid: float = 0.0,
    ) -> None:  # fmt: skip
        """A round spot. ``hard`` 0 fades from the middle, 1 has a sharp edge."""
        if r <= 0 or light <= 0:
            return
        xs, ys, half = self._box(x, y, r)
        for py in ys:
            dy = 1 - (py + 0.5) / half - y
            for px in xs:
                dx = (px + 0.5) / half - 1 - x
                far = math.sqrt(dx * dx + dy * dy) / r
                if far < 1:
                    fade = 1.0 if far < hard else (1 - far) / (1 - hard + 1e-9)
                    amount = light * fade * fade * (3 - 2 * fade)
                    self._add(py * self.size + px, color, min(1.0, amount), solid)

    def ring(self, x: float, y: float, r: float, width: float, color: Color, light: float,
             squash: float = 1.0) -> None:  # fmt: skip
        if light <= 0 or r <= 0:
            return
        xs, ys, half = self._box(x, y, r + width)
        for py in ys:
            dy = (1 - (py + 0.5) / half - y) / squash
            for px in xs:
                dx = (px + 0.5) / half - 1 - x
                off = abs(math.sqrt(dx * dx + dy * dy) - r) / width
                if off < 1:
                    fade = 1 - off
                    self._add(py * self.size + px, color, min(1.0, light * fade * fade), 0.0)

    def line(
        self, x0: float, y0: float, x1: float, y1: float, width: float, color: Color, light: float,
        *, taper: bool = False,
    ) -> None:  # fmt: skip
        if light <= 0:
            return
        length = math.hypot(x1 - x0, y1 - y0) or 1e-6
        xs, ys, half = self._box((x0 + x1) / 2, (y0 + y1) / 2, length / 2 + width)
        ux, uy = (x1 - x0) / length, (y1 - y0) / length
        for py in ys:
            y = 1 - (py + 0.5) / half - y0
            for px in xs:
                x = (px + 0.5) / half - 1 - x0
                along = min(length, max(0.0, x * ux + y * uy))
                wide = width * (along / length if taper else 1.0)
                far = math.hypot(x - ux * along, y - uy * along) / max(wide, 1e-6)
                if far < 1:
                    self._add(py * self.size + px, color, min(1.0, light * (1 - far)), 0.0)

    def rgba(self) -> bytes:
        """Straight alpha, which is what engines expect of a PNG."""
        out = bytearray(self.size * self.size * 4)
        for index, cover in enumerate(self._cover):
            r, g, b = self._light[index * 3 : index * 3 + 3]
            alpha = min(1.0, max(cover, r, g, b))
            if alpha < 1 / 255:
                continue
            at = index * 4
            for k, value in enumerate((r, g, b)):
                out[at + k] = min(255, round(value / alpha * 255))
            out[at + 3] = round(alpha * 255)
        return bytes(out)


def sheet(frames: list[bytes], width: int, height: int, columns: int) -> tuple[int, int, bytes]:
    """Frames of the same size side by side, row after row."""
    rows = math.ceil(len(frames) / columns)
    full = bytearray(columns * width * rows * height * 4)
    stride = columns * width * 4
    for index, frame in enumerate(frames):
        left, top = index % columns * width * 4, index // columns * height
        for y in range(height):
            at = (top + y) * stride + left
            full[at : at + width * 4] = frame[y * width * 4 : (y + 1) * width * 4]
    return columns * width, rows * height, bytes(full)
