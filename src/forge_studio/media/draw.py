"""Shapes, letters and light for interface parts and thumbnails, drawn with soft edges.

Shapes are distance fields: every pixel knows how far it is from the edge, so borders, glows and
shadows of any width come from one formula. Pictures are arrays (height, width, 4) of floats from 0
to 1 with colours that are not multiplied by alpha.
"""

from __future__ import annotations

import io
from functools import lru_cache
from itertools import pairwise
from pathlib import Path
from typing import Any, Literal

import numpy as np
import numpy.typing as npt
from PIL import Image, ImageDraw, ImageFilter, ImageFont

Pixels = npt.NDArray[np.float64]
Color = tuple[float, float, float]
FONTS = Path(__file__).parent / "fonts"
FontName = Literal[
    "Fredoka", "LilitaOne", "Bungee", "RussoOne", "Cinzel", "PressStart2P", "Creepster", "Inter"
]
# The axes of the fonts that have some, in the order of the file.
_AXES: dict[str, tuple[float, ...]] = {
    "Fredoka": (600, 100), "Cinzel": (800,), "Inter": (24, 650)
}  # fmt: skip


def color_of(text: str) -> Color:
    """From '#RRGGBB'."""
    value = text.lstrip("#")
    return (int(value[:2], 16) / 255, int(value[2:4], 16) / 255, int(value[4:6], 16) / 255)


def hex_of(color: Color) -> str:
    return "#" + "".join(f"{round(min(1, max(0, c)) * 255):02X}" for c in color)


def mixed(a: Color, b: Color, part: float) -> Color:
    return (a[0] + (b[0] - a[0]) * part, a[1] + (b[1] - a[1]) * part, a[2] + (b[2] - a[2]) * part)


def lighter(color: Color, part: float) -> Color:
    return mixed(color, (1, 1, 1), part) if part >= 0 else mixed(color, (0, 0, 0), -part)


def _linear(value: float) -> float:
    return value / 12.92 if value <= 0.04045 else float(((value + 0.055) / 1.055) ** 2.4)


def brightness(color: Color) -> float:
    r, g, b = (_linear(c) for c in color)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: Color, b: Color) -> float:
    """From 1 to 21, after WCAG 2."""
    one, two = sorted((brightness(a), brightness(b)))
    return (two + 0.05) / (one + 0.05)


def readable_on(back: Color, *wanted: Color, least: float = 4.5) -> Color:
    """The first of ``wanted`` that can be read on ``back``, or white or a near black."""
    for color in wanted:
        if contrast(color, back) >= least:
            return color
    dark: Color = (0.07, 0.06, 0.09)
    return max(((1.0, 1.0, 1.0), dark), key=lambda c: contrast(c, back))


# --- pictures ------------------------------------------------------------------------------------


def empty(width: int, height: int) -> Pixels:
    return np.zeros((height, width, 4))


def filled(width: int, height: int, top: Color, bottom: Color | None = None) -> Pixels:
    """One colour, or a run from ``top`` to ``bottom``."""
    part = np.linspace(0, 1, height)[:, None, None]
    out = np.ones((height, width, 4))
    out[..., :3] = np.array(top) * (1 - part) + np.array(bottom or top) * part
    return out


def over(back: Pixels, front: Pixels, x: int = 0, y: int = 0, alpha: float = 1.0) -> None:
    """Lay ``front`` on ``back``, in place. What sticks out is cut."""
    high, wide = back.shape[:2]
    left, top = max(0, x), max(0, y)
    right, low = min(wide, x + front.shape[1]), min(high, y + front.shape[0])
    if right <= left or low <= top:
        return
    a = front[top - y : low - y, left - x : right - x]
    b = back[top:low, left:right]
    seen = a[..., 3] > 0  # a word on a large picture: only its own corner is worked on
    rows, columns = np.flatnonzero(seen.any(axis=1)), np.flatnonzero(seen.any(axis=0))
    if not rows.size:
        return
    part = np.s_[rows[0] : rows[-1] + 1, columns[0] : columns[-1] + 1]
    a, b = a[part], b[part]
    cover = a[..., 3:] * alpha
    whole = cover + b[..., 3:] * (1 - cover)
    with np.errstate(invalid="ignore", divide="ignore"):
        rgb = (a[..., :3] * cover + b[..., :3] * b[..., 3:] * (1 - cover)) / whole
    b[..., :3] = np.where(whole > 0, rgb, 0)
    b[..., 3:] = whole


def add_light(back: Pixels, mask: Pixels, color: Color, strength: float = 1.0) -> None:
    """Make brighter, as light does (screen)."""
    light = np.clip(mask * strength, 0, 1)[..., None] * np.array(color)
    back[..., :3] = 1 - (1 - back[..., :3]) * (1 - light)


def tinted(mask: Pixels, color: Color) -> Pixels:
    """A mask from 0 to 1 as a picture in one colour."""
    out = np.empty((*mask.shape, 4))
    out[..., :3] = color
    out[..., 3] = np.clip(mask, 0, 1)
    return out


def blurred(mask: Pixels, radius: float) -> Pixels:
    if radius <= 0:
        return mask
    image = Image.fromarray((np.clip(mask, 0, 1) * 255).astype(np.uint8), "L")
    return np.asarray(image.filter(ImageFilter.GaussianBlur(radius)), dtype=np.float64) / 255


def image_of(pixels: Pixels) -> Image.Image:
    return Image.fromarray(np.rint(np.clip(pixels, 0, 1) * 255).astype(np.uint8), "RGBA")


def pixels_of(image: Image.Image) -> Pixels:
    return np.asarray(image.convert("RGBA"), dtype=np.float64) / 255


def opened(path: Path) -> Pixels:
    """A picture file. Only the kinds that this program writes are read, and nothing enormous."""
    with Image.open(path, formats=("PNG", "JPEG", "WEBP")) as image:
        if image.width * image.height > 40_000_000:
            raise ValueError("the picture is too large")
        return pixels_of(image)


def resized(pixels: Pixels, width: int, height: int, *, sharp: bool = False) -> Pixels:
    how = Image.Resampling.NEAREST if sharp else Image.Resampling.LANCZOS
    # Premultiplied while it is resized, so that no dark rim appears.
    flat = pixels.copy()
    flat[..., :3] *= flat[..., 3:]
    small = pixels_of(image_of(flat).resize((max(1, width), max(1, height)), how))
    cover = small[..., 3:]
    small[..., :3] = np.where(cover > 0, np.minimum(1, small[..., :3] / np.maximum(cover, 1e-6)), 0)
    return small


def softened(pixels: Pixels, radius: float) -> Pixels:
    return pixels_of(image_of(pixels).filter(ImageFilter.GaussianBlur(radius)))


def turned(pixels: Pixels, degrees: float) -> Pixels:
    """Turned to the left, with as much room as that needs."""
    return pixels_of(image_of(pixels).rotate(degrees, Image.Resampling.BICUBIC, expand=True))


Point = tuple[float, float]


def shape(
    width: int, height: int, *, lines: list[tuple[list[Point], float]], fills: list[list[Point]]
) -> Pixels:
    """A mask of thick lines with round ends and of filled outlines, drawn twice as large."""
    image = Image.new("L", (width * 2, height * 2))
    pen = ImageDraw.Draw(image)
    for points, thick in lines:
        r = thick
        for x, y in points:
            pen.ellipse((x * 2 - r, y * 2 - r, x * 2 + r, y * 2 + r), fill=255)
        for (x, y), (x2, y2) in pairwise(points):
            pen.line((x * 2, y * 2, x2 * 2, y2 * 2), fill=255, width=round(thick * 2))
    for points in fills:
        pen.polygon([(x * 2, y * 2) for x, y in points], fill=255)
    small = image.resize((width, height), Image.Resampling.BOX)
    return np.asarray(small, dtype=np.float64) / 255


def png(pixels: Pixels) -> bytes:
    out = io.BytesIO()
    image = image_of(pixels)
    (image if float(np.min(pixels[..., 3])) < 1 else image.convert("RGB")).save(
        out, "PNG", compress_level=6
    )
    return out.getvalue()


# --- shapes --------------------------------------------------------------------------------------


def distance(
    width: int, height: int, box: tuple[float, float, float, float], radius: float,
    *, cut: bool = False,
) -> Pixels:  # fmt: skip
    """How far each pixel is outside (above 0) or inside a box. Corners are round, or cut off."""
    x0, y0, x1, y1 = box
    x = np.abs(np.arange(width) + 0.5 - (x0 + x1) / 2) - (x1 - x0) / 2
    y = np.abs(np.arange(height)[:, None] + 0.5 - (y0 + y1) / 2) - (y1 - y0) / 2
    radius = min(radius, (x1 - x0) / 2, (y1 - y0) / 2)
    if cut:
        flat = np.maximum(x, y)
        return np.asarray(np.maximum(flat, (x + y + radius) * 0.7071))
    x, y = x + radius, y + radius
    return np.asarray(
        np.hypot(np.maximum(x, 0), np.maximum(y, 0)) + np.minimum(np.maximum(x, y), 0) - radius
    )


def inside(field: Pixels, grow: float = 0.0) -> Pixels:
    """1 inside, 0 outside, soft on the edge."""
    return np.asarray(np.clip(0.5 - (field - grow), 0, 1))


def rim(field: Pixels, thick: float, at: float = 0.0) -> Pixels:
    """A line of ``thick`` pixels that ends ``at`` pixels outside of the edge."""
    return np.asarray(np.clip(inside(field, at) - inside(field, at - thick), 0, 1))


def grown(mask: Pixels, by: int) -> Pixels:
    """A mask that is ``by`` pixels larger on every side, round at the corners."""
    if by <= 0:
        return mask
    out = mask.copy()
    reach = by + 1
    padded = np.pad(mask, reach)
    high, wide = mask.shape
    for dy in range(-reach, reach + 1):
        for dx in range(-reach, reach + 1):
            cover = min(1.0, by + 0.5 - (dx * dx + dy * dy) ** 0.5)
            if cover > 0:
                part = padded[reach + dy : reach + dy + high, reach + dx : reach + dx + wide]
                np.maximum(out, part * cover, out=out)
    return out


# --- letters -------------------------------------------------------------------------------------


@lru_cache(maxsize=128)
def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    made = ImageFont.truetype(FONTS / f"{name}.ttf", size)
    if name in _AXES:
        made.set_variation_by_axes(list(_AXES[name]))
    return made


def size_of(text: str, name: str, size: int, line: float = 1.15) -> tuple[int, int]:
    """Width and height that the text takes, line by line."""
    face = font(name, size)
    lines = text.split("\n")
    wide = max(face.getlength(part) for part in lines)
    return int(np.ceil(wide)), round(size * line * len(lines))


def wrapped(text: str, name: str, size: int, width: float) -> str:
    """With line breaks, so that no line is wider than ``width`` unless one word is."""
    face, out = font(name, size), []
    for paragraph in text.split("\n"):
        line = ""
        for word in paragraph.split():
            longer = f"{line} {word}".strip()
            if line and face.getlength(longer) > width:
                out.append(line)
                line = word
            else:
                line = longer
        out.append(line)
    return "\n".join(out)


def write(back: Pixels, color: Color, *args: Any, **more: Any) -> None:
    """Letters straight on a picture; the arguments are those of ``letters`` after the size of it."""
    mask = letters(back.shape[1], back.shape[0], *args, **more)
    box = Image.fromarray(mask > 0).getbbox()
    if box:
        over(back, tinted(mask[box[1] : box[3], box[0] : box[2]], color), box[0], box[1])


def letters(
    width: int, height: int, text: str, name: str, size: int, x: float, y: float,
    *, align: str = "left", stroke: int = 0, line: float = 1.15,
) -> Pixels:  # fmt: skip
    """A mask with the text. ``x`` is the left, middle or right of it, ``y`` its top."""
    image = Image.new("L", (width, height))
    pen, face = ImageDraw.Draw(image), font(name, size)
    if name == "PressStart2P":
        pen.fontmode = "1"
    up, down = face.getmetrics()
    anchor = {"left": "ls", "center": "ms", "right": "rs"}[align]
    for index, part in enumerate(text.split("\n")):
        # The capitals stand in the middle of the line, whatever the font says about itself.
        cap = -face.getbbox("H", anchor="ls")[1]
        base = y + index * size * line + (size * line + cap) / 2
        del_ = up + down  # some fonts have very tall lines; what is cut there is cut on purpose
        if -del_ < base < height + del_:
            pen.text((x, base), part, fill=255, font=face, anchor=anchor, stroke_width=stroke)
    return np.asarray(image, dtype=np.float64) / 255
