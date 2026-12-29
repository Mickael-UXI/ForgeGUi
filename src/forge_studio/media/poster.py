"""Pictures that have to be understood at a glance: covers, thumbnails and icons.

A poster is a background, subjects cut out of renders, large words and a few marks. Places are
parts of the picture from 0 to 1, sizes parts of its height, so that one layout suits every format.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from typing import Any, Literal

import numpy as np

from forge_studio.media import draw, icons
from forge_studio.media.draw import Color, Pixels, color_of, lighter

FORMATS: dict[str, tuple[int, int]] = {
    "roblox": (1920, 1080), "roblox_icon": (512, 512), "youtube": (1280, 720),
    "square": (1080, 1080), "vertical": (1080, 1920), "banner": (1500, 500),
}  # fmt: skip
# How wide the picture is where most people first see it, in a list next to others.
SHOWN = {"roblox_icon": 150, "square": 220, "vertical": 160, "banner": 600}
SHOWN_WIDE = 320

Box = tuple[float, float, float, float]


@dataclass
class Back:
    kind: str = "rays"
    top: Color = (0.25, 0.7, 1.0)
    low: Color = (0.1, 0.25, 0.85)
    picture: Pixels | None = None
    blur: float = 0.0  # part of the height
    dark: float = 0.0
    x: float = 0.5  # the middle of rays and light
    y: float = 0.55


@dataclass
class Subject:
    pixels: Pixels
    name: str = ""
    x: float = 0.5
    y: float = 0.55
    height: float = 0.8
    flip: bool = False
    tilt: float = 0.0
    outline: Color | None = (1.0, 1.0, 1.0)
    thick: float = 0.008
    glow: Color | None = None
    shadow: bool = True
    front: bool = False  # in front of the words
    opacity: float = 1.0


@dataclass
class Words:
    text: str
    x: float = 0.5
    y: float = 0.85
    size: float = 0.17
    color: Color = (1.0, 1.0, 1.0)
    low: Color | None = None
    outline: Color | None = (0.06, 0.06, 0.12)
    font: str = "LilitaOne"
    tilt: float = 0.0
    box: Color | None = None
    width: float = 0.92
    free: bool = False  # it may stand anywhere, also outside; if not, it is moved in from the edge


@dataclass
class Mark:
    kind: str
    x: float
    y: float
    size: float = 0.2
    color: Color = (1.0, 0.85, 0.1)
    to_x: float = 0.0
    to_y: float = 0.0


@dataclass
class Poster:
    width: int
    height: int
    format: str
    back: Back
    subjects: list[Subject] = field(default_factory=list)
    words: list[Words] = field(default_factory=list)
    marks: list[Mark] = field(default_factory=list)
    effects: list[str] = field(default_factory=list)
    vignette: float = 0.25
    seed: int = 1


@dataclass
class Placed:
    """Where something ended up, in pixels, and what a reader needs to know of it."""

    kind: Literal["subject", "words", "mark"]
    name: str
    box: Box
    info: dict[str, Any] = field(default_factory=dict)


def _at(all_: list[Any], one: object) -> int:
    """By identity: comparing two of them would compare their pictures."""
    return next(i for i, other in enumerate(all_) if other is one)


# --- backgrounds ----------------------------------------------------------------------------------


def _grid(width: int, height: int) -> tuple[Pixels, Pixels]:
    x, y = np.meshgrid((np.arange(width) + 0.5) / height, (np.arange(height) + 0.5) / height)
    return x, y


def _solid(rgb: Pixels) -> Pixels:
    return np.concatenate([np.clip(rgb, 0, 1), np.ones((*rgb.shape[:2], 1))], axis=2)


def _blend(a: Color, b: Color, part: Pixels) -> Pixels:
    return np.asarray(np.array(a) + (np.array(b) - np.array(a)) * np.clip(part, 0, 1)[..., None])


def background(back: Back, width: int, height: int, seed: int) -> Pixels:
    x, y = _grid(width, height)
    wide = width / height
    dx, dy = x - back.x * wide, y - back.y
    far = np.hypot(dx, dy)
    if back.picture is not None:
        out = cover(back.picture, width, height)
        if back.blur > 0:
            out = draw.softened(out, back.blur * height)
        out[..., 3] = 1
    elif back.kind == "rays":
        count = 14
        turn = (np.arctan2(dy, dx) / math.tau + 1) * count
        edge = np.clip((np.abs(turn % 1 - 0.5) - 0.25) * far * 260 / count + 0.5, 0, 1)
        base = _blend(back.top, back.low, far / max(wide, 1) * 1.25)
        light = np.clip(1 - far * 1.1, 0, 1)[..., None] ** 2 * 0.45
        shine = edge[..., None] * 0.2 * np.clip(far * 4, 0, 1)[..., None]
        out = _solid(base + (1 - base) * np.maximum(shine, light) + shine * 0.1)
    elif back.kind == "split":
        side = np.clip((x - wide / 2 + (y - 0.5) * 0.28) * height * 0.5 + 0.5, 0, 1)
        shade = 1 - np.abs(y - 0.45) * 0.5
        out = _solid(_blend(back.top, back.low, side) * shade[..., None])
        line = np.clip(height * 0.009 - np.abs(x - wide / 2 + (y - 0.5) * 0.28) * height, 0, 1)
        draw.over(out, draw.tinted(line, (1, 1, 1)))
    elif back.kind == "bokeh":
        out = _solid(_blend(back.top, back.low, y))
        rng = np.random.default_rng(seed)
        for _ in range(26):
            r = rng.uniform(0.03, 0.16)
            cx, cy = rng.uniform(0, wide), rng.uniform(0, 1)
            spot = np.clip((r - np.hypot(x - cx, y - cy)) * 60, 0, 1) * rng.uniform(0.05, 0.22)
            draw.add_light(out, spot, lighter(back.top, 0.5))
    elif back.kind == "halftone":
        out = _solid(_blend(back.top, back.low, y))
        step = 0.035
        px, py = x + (np.floor(y / step) % 2) * step / 2, y
        spot = np.hypot(px % step - step / 2, py % step - step / 2)
        size = np.clip(y - 0.25, 0, 1) * step * 0.62
        draw.over(out, draw.tinted(np.clip((size - spot) * height * 0.7, 0, 1) * 0.35, (0, 0, 0)))
    elif back.kind == "speed":
        out = _solid(_blend(back.top, back.low, far / wide * 1.4))
        rng = np.random.default_rng(seed)
        turn = np.arctan2(dy, dx)
        lines = np.zeros_like(x)
        for _ in range(70):
            at, thin = rng.uniform(-math.pi, math.pi), rng.uniform(0.004, 0.02)
            start = rng.uniform(0.35, 0.75)
            off = np.abs((turn - at + math.pi) % math.tau - math.pi)
            lines = np.maximum(lines, np.clip((thin - off) * 160 * far, 0, 1) * (far > start))
        draw.over(out, draw.tinted(lines * 0.55, (1, 1, 1)))
    else:  # "gradient", with a soft light behind the subject
        out = _solid(_blend(back.top, back.low, y))
        draw.add_light(out, np.clip(1 - far * 1.3, 0, 1) ** 2, lighter(back.top, 0.4), 0.55)
    if back.dark:
        out[..., :3] *= 1 - back.dark
    return out


def cover(pixels: Pixels, width: int, height: int) -> Pixels:
    """As large as needed to fill everything, cut evenly at the sides."""
    high, wide = pixels.shape[:2]
    scale = max(width / wide, height / high)
    big = draw.resized(pixels, math.ceil(wide * scale), math.ceil(high * scale))
    left, top = (big.shape[1] - width) // 2, (big.shape[0] - height) // 2
    return big[top : top + height, left : left + width].copy()


# --- things on it ----------------------------------------------------------------------------------


def trimmed(pixels: Pixels) -> Pixels:
    """Without the empty rows and columns around it."""
    seen = pixels[..., 3] > 0.03
    rows, columns = np.flatnonzero(seen.any(axis=1)), np.flatnonzero(seen.any(axis=0))
    if not rows.size:
        return pixels
    return pixels[rows[0] : rows[-1] + 1, columns[0] : columns[-1] + 1]


def _padded(pixels: Pixels, by: int) -> Pixels:
    return np.pad(pixels, ((by, by), (by, by), (0, 0)))


def _turned(pixels: Pixels, degrees: float) -> Pixels:
    if not degrees:
        return pixels
    flat = pixels.copy()
    flat[..., :3] *= flat[..., 3:]
    made = draw.turned(flat, degrees)
    made[..., :3] = np.minimum(1, made[..., :3] / np.maximum(made[..., 3:], 1e-6))
    return made


def swollen(mask: Pixels, by: float) -> Pixels:
    """Larger by many pixels. Much faster than ``draw.grown``, with rounder corners."""
    if by < 3:
        return draw.grown(mask, round(by))
    soft = by * 0.6
    value = draw.blurred(mask, soft)
    # In a blurred edge 0.0478 is where 1.667 deviations are passed; there it falls 0.0995 / soft.
    return np.asarray(np.maximum(mask, np.clip((value - 0.0478) * soft / 0.0995 + 0.5, 0, 1)))


def _drop(mask: Pixels, by: float, dark: float) -> Pixels:
    down = round(by * 1.1)
    moved = np.zeros_like(mask)
    moved[down:, :] = mask[: mask.shape[0] - down, :] if down else mask
    return draw.tinted(draw.blurred(moved, by) * dark, (0, 0, 0))


def subject(one: Subject, height: int) -> tuple[Pixels, int]:
    """Ready to be laid on, and how much was added around it."""
    pixels = trimmed(one.pixels)
    if one.flip:
        pixels = pixels[:, ::-1]
    high = max(2, round(one.height * height))
    pixels = draw.resized(pixels, round(pixels.shape[1] * high / pixels.shape[0]), high)
    thick = one.thick * height if one.outline else 0.0
    around = math.ceil(max(thick * 2.2, height * 0.075 if one.glow else height * 0.03)) + 2
    pixels = _turned(_padded(pixels, around), one.tilt)
    mask = pixels[..., 3]
    body = swollen(mask, thick) if one.outline else mask
    out = draw.empty(pixels.shape[1], pixels.shape[0])
    if one.glow:
        light = draw.blurred(swollen(body, height * 0.012), height * 0.024)
        draw.over(out, draw.tinted(light, one.glow))
    if one.shadow:
        draw.over(out, _drop(body, height * 0.01, 0.45))
    if one.outline:
        draw.over(out, draw.tinted(body, one.outline))
    draw.over(out, pixels)
    out[..., 3] *= one.opacity
    return out, around


def fitted(one: Words, width: int, height: int) -> tuple[str, int]:
    """The text with its line breaks and the size of its letters, small enough for its width."""
    px = max(8, round(one.size * height))
    room = one.width * width
    while px > 8:
        lines = draw.wrapped(one.text, one.font, px, room) if "\n" not in one.text else one.text
        wide, high = draw.size_of(lines, one.font, px, 1.02)
        if wide <= room and high <= height * 0.7:
            return lines, px
        px = round(px * 0.94) if px > 20 else px - 1
    return one.text, px


def words(one: Words, width: int, height: int) -> tuple[Pixels, int, int]:
    """The picture of the words, the size of the letters and what was added around them."""
    lines, px = fitted(one, width, height)
    wide, high = draw.size_of(lines, one.font, px, 1.02)
    thick = round(px * 0.09) if one.outline else 0
    around = thick * 2 + round(px * (0.3 if one.box else 0.14)) + 2
    w, h = wide + around * 2, high + around * 2
    out = draw.empty(w, h)
    place = (lines, one.font, px, w / 2, around)
    fill = draw.letters(w, h, *place, align="center", line=1.02)
    if one.box:
        side = around * 0.35
        field_ = draw.distance(w, h, (side, side, w - side, h - side), px * 0.22)
        draw.over(out, _drop(draw.inside(field_), px * 0.05, 0.4))
        draw.over(out, draw.tinted(draw.inside(field_), one.box))
        shine = draw.inside(field_, -px * 0.05) * np.linspace(0.22, 0, h)[:, None]
        draw.over(out, draw.tinted(shine, (1, 1, 1)))
    if one.outline:
        ring = draw.letters(w, h, *place, align="center", line=1.02, stroke=thick)
        if not one.box:
            draw.over(out, _drop(ring, px * 0.06, 0.5))
        deep = np.zeros_like(ring)  # thicker below, as if the letters stood out
        down = max(1, round(thick * 0.8))
        for step in range(down + 1):
            deep[step:, :] = np.maximum(deep[step:, :], ring[: h - step, :])
        draw.over(out, draw.tinted(deep, one.outline))
    color = draw.tinted(fill, one.color)
    if one.low:
        # The colour runs from top to bottom of each line, not of the whole text.
        line = px * 1.02
        part = ((np.arange(h) - around) % line) / line
        run = np.clip((part - 0.3) / 0.45, 0, 1)[:, None, None]
        color[..., :3] = np.array(one.color) * (1 - run) + np.array(one.low) * run
    draw.over(out, color)
    return _turned(out, one.tilt), px, around


def _arrow(mark: Mark, width: int, height: int) -> Pixels:
    """A fat bent arrow with an outline."""
    a = np.array([mark.x * width, mark.y * height])
    b = np.array([mark.to_x * width, mark.to_y * height])
    way = b - a
    length = max(float(np.hypot(*way)), 1.0)
    side = np.array([-way[1], way[0]]) / length
    bend = (a + b) / 2 + side * length * 0.18
    thick = max(4.0, mark.size * height * 0.16)
    head = thick * 2.6
    t = np.linspace(0, 1, 60)[:, None]
    line = (1 - t) ** 2 * a + 2 * (1 - t) * t * bend + t**2 * b
    tip = b - bend
    tip = tip / max(float(np.hypot(*tip)), 1.0)
    across = np.array([-tip[1], tip[0]])
    neck = b - tip * head
    stem = [p for p in line if float(np.dot(p - neck, tip)) < 0] or [a]

    def points(*found: Any) -> list[tuple[float, float]]:
        return [(float(x), float(y)) for x, y in found]

    shape = draw.shape(
        width, height,
        lines=[(points(*stem, neck), thick)],
        fills=[points(b, neck + across * head * 0.72, neck - across * head * 0.72)],
    )  # fmt: skip
    return shape


def _mark(mark: Mark, width: int, height: int) -> tuple[Pixels, int, int, Box]:
    """The picture of a mark, where its corner goes, and its box."""
    if mark.kind == "arrow":
        mask = _arrow(mark, width, height)
        out = draw.empty(width, height)
        ring = swollen(mask, max(3, height * 0.008))
        draw.over(out, _drop(ring, height * 0.008, 0.45))
        draw.over(out, draw.tinted(ring, (1, 1, 1)))
        draw.over(out, draw.tinted(mask, mark.color))
        seen = np.argwhere(ring > 0.5)
        (top, left), (low, right) = (seen.min(axis=0), seen.max(axis=0)) if len(seen) else ((0, 0), (0, 0))  # fmt: skip
        return out, 0, 0, (float(left), float(top), float(right), float(low))
    side = max(8, round(mark.size * height))
    around = round(side * 0.14) + 3
    full = side + around * 2
    out = draw.empty(full, full)
    if mark.kind == "circle":
        ring = draw.rim(draw.distance(full, full, (around, around, full - around, full - around), side), side * 0.075)  # fmt: skip
        draw.over(out, _drop(ring, side * 0.03, 0.5))
        draw.over(out, draw.tinted(ring, mark.color))
    elif mark.kind == "burst":
        x, y = np.meshgrid(np.arange(full) + 0.5 - full / 2, np.arange(full) + 0.5 - full / 2)
        wave = 0.5 + 0.5 * np.cos(np.arctan2(y, x) * 14)
        edge = side / 2 * (0.84 + 0.16 * wave)
        mask = np.clip(edge - np.hypot(x, y) + 0.5, 0, 1)
        draw.over(out, _drop(mask, side * 0.03, 0.45))
        draw.over(out, draw.tinted(mask, mark.color))
        inner = (
            np.clip(edge * 0.9 - np.hypot(x, y) + 0.5, 0, 1) * np.linspace(0.3, 0, full)[:, None]
        )
        draw.over(out, draw.tinted(inner, (1, 1, 1)))
    else:
        mask = np.pad(icons.icon(mark.kind, side), around)
        ring = swollen(mask, side * 0.05)
        draw.over(out, _drop(ring, side * 0.03, 0.45))
        draw.over(out, draw.tinted(ring, (0.06, 0.06, 0.12)))
        draw.over(out, draw.tinted(mask, mark.color))
    left, top = round(mark.x * width - full / 2), round(mark.y * height - full / 2)
    return out, left, top, (
        float(left + around), float(top + around), float(left + around + side), float(top + around + side)
    )  # fmt: skip


def effect(name: str, out: Pixels, seed: int, colors: tuple[Color, Color]) -> None:
    """Small things all over the picture, drawn in place."""
    height, width = out.shape[:2]
    rng = np.random.default_rng(seed + sum(map(ord, name)))
    unit = height / 100
    if name == "sparkles":
        for _ in range(16):
            r = rng.uniform(1.2, 4.2) * unit
            side = math.ceil(r) * 2 + 1
            x, y = np.meshgrid(np.arange(side) - side // 2, np.arange(side) - side // 2)
            shine = np.clip(1 - (np.abs(x) ** 0.55 + np.abs(y) ** 0.55) / r**0.55, 0, 1) ** 0.6
            spot = draw.tinted(shine, (1, 1, 0.92))
            draw.over(out, spot, int(rng.uniform(0, width)), int(rng.uniform(0, height)))
    elif name in ("embers", "snow"):
        color = (1.0, 0.55, 0.15) if name == "embers" else (1.0, 1.0, 1.0)
        for _ in range(70):
            r = rng.uniform(0.25, 1.1) * unit
            side = math.ceil(r * 3) * 2 + 1
            x, y = np.meshgrid(np.arange(side) - side // 2, np.arange(side) - side // 2)
            away = np.hypot(x, y) / r
            spot = draw.tinted(np.maximum(np.clip(1.5 - away, 0, 1), np.clip(1 - away / 3, 0, 1) * 0.3) * rng.uniform(0.4, 1), color)  # fmt: skip
            draw.over(out, spot, int(rng.uniform(0, width)), int(rng.uniform(0, height)))
    elif name == "confetti":
        paint = [colors[0], colors[1], (1.0, 0.85, 0.15), (1.0, 1.0, 1.0), (1.0, 0.35, 0.5)]
        for i in range(60):
            w, h = rng.uniform(0.8, 1.5) * unit, rng.uniform(1.8, 3.2) * unit
            side = math.ceil(max(w, h)) * 2 + 3
            field_ = draw.distance(side, side, (side / 2 - w, side / 2 - h / 2, side / 2 + w, side / 2 + h / 2), 1)  # fmt: skip
            piece = _turned(draw.tinted(draw.inside(field_), paint[i % 5]), rng.uniform(0, 180))
            draw.over(out, piece, int(rng.uniform(0, width)), int(rng.uniform(0, height * 0.9)))


# --- all of it --------------------------------------------------------------------------------------


def painted(poster: Poster) -> tuple[Pixels, list[Placed], Pixels]:
    """The picture, where everything is, and the picture before words were put on it."""
    width, height = poster.width, poster.height
    out = background(poster.back, width, height, poster.seed)
    placed: list[Placed] = []
    if poster.vignette:
        x, y = _grid(width, height)
        far = np.hypot((x - width / height / 2) / (width / height), y - 0.5)
        out[..., :3] *= (1 - np.clip(far - 0.35, 0, 1) * 1.6 * poster.vignette)[..., None]
    for name in poster.effects:
        effect(name, out, poster.seed, (poster.back.top, poster.back.low))

    def put(one: Subject) -> None:
        made, around = subject(one, height)
        left = round(one.x * width - made.shape[1] / 2)
        top = round(one.y * height - made.shape[0] / 2)
        draw.over(out, made, left, top)
        high, wide = made.shape[:2]
        source = trimmed(one.pixels).shape[0]
        placed.append(
            Placed(
                "subject", one.name,
                (left + around, top + around, left + wide - around, top + high - around),
                {
                    "scale": round(one.height * height / source, 2), "in_front": one.front,
                    "at": _at(poster.subjects, one),
                },
            )
        )  # fmt: skip

    for one in poster.subjects:
        if not one.front:
            put(one)
    before = out.copy()
    for text in poster.words:
        made, px, around = words(text, width, height)
        high, wide = made.shape[:2]
        left, top = round(text.x * width - wide / 2), round(text.y * height - high / 2)
        if not text.free:
            rim = round(min(width, height) * 0.03 - around + (px * 0.09 if text.outline else 0))
            left = max(rim, min(left, width - wide - rim)) if wide + rim * 2 < width else left
            top = max(rim, min(top, height - high - rim)) if high + rim * 2 < height else top
        draw.over(out, made, left, top)
        edge = around - (round(px * 0.09) if text.outline else 0)
        placed.append(
            Placed("words", text.text, (left + edge, top + edge, left + wide - edge, top + high - edge), {"letters_px": px, "at": _at(poster.words, text)})
        )  # fmt: skip
    for one in poster.subjects:
        if one.front:
            put(one)
    for mark in poster.marks:
        made, left, top, box = _mark(mark, width, height)
        draw.over(out, made, left, top)
        placed.append(Placed("mark", mark.kind, box, {"at": _at(poster.marks, mark)}))
    out[..., 3] = 1
    return np.clip(out, 0, 1), placed, before


# --- what goes wrong -----------------------------------------------------------------------------------


@dataclass
class Finding:
    level: Literal["wrong", "look"]
    part: str
    rule: str
    says: str


def _shared(a: Box, b: Box) -> float:
    """How much of ``a`` is under ``b``."""
    wide = min(a[2], b[2]) - max(a[0], b[0])
    high = min(a[3], b[3]) - max(a[1], b[1])
    return max(0.0, wide) * max(0.0, high) / max((a[2] - a[0]) * (a[3] - a[1]), 1.0)


def shown_width(poster: Poster) -> int:
    return SHOWN.get(poster.format, SHOWN_WIDE)


def checked(poster: Poster, placed: list[Placed], before: Pixels) -> list[Finding]:
    """Measured on the picture at the size at which people see it in a list."""
    out: list[Finding] = []
    width, height = poster.width, poster.height
    small = shown_width(poster) / width
    subjects = [p for p in placed if p.kind == "subject"]
    texts = [p for p in placed if p.kind == "words"]
    count = sum(len(t.name.split()) for t in texts)
    if poster.format == "roblox_icon" and texts:
        out.append(Finding("look", texts[0].name, "words on an icon", "an icon is about 150 pixels wide in a list; one face says more than words there"))  # fmt: skip
    if count > 6:
        out.append(Finding("look", "words", "too many words", f"{count} words; people read 3 to 5 at a glance, the title next to the picture says the rest"))  # fmt: skip
    if not subjects and poster.back.picture is None:
        out.append(Finding("wrong", "subjects", "nothing to look at", "only words on a background; add a character, a pet or the thing that the game is about"))  # fmt: skip
    for text, place in zip(poster.words, texts, strict=True):
        name, box = place.name, place.box
        seen = place.info["letters_px"] * 0.7 * small  # height of the capitals
        if seen < 8:
            level: Literal["wrong", "look"] = "wrong" if seen < 5.5 else "look"
            out.append(Finding(level, name, "too small", f"its capitals are {seen:.0f} pixels high in a list where the picture is {shown_width(poster)} wide; 8 are needed"))  # fmt: skip
        if box[0] < 0 or box[1] < 0 or box[2] > width or box[3] > height:
            out.append(Finding("wrong", name, "cut off", "a part of it is outside of the picture"))
        elif min(box[0], width - box[2]) < width * 0.015 or min(box[1], height - box[3]) < height * 0.015:  # fmt: skip
            out.append(Finding("look", name, "at the edge", "it nearly touches the edge; move it in a little"))  # fmt: skip
        out += _readable(text, box, before)
        for one in subjects:
            left, top, right, low = one.box
            face = (left + (right - left) * 0.25, top, right - (right - left) * 0.25, top + (low - top) * 0.38)  # fmt: skip
            hidden = _shared(face, box)
            if hidden > 0.25 and not one.info["in_front"]:
                out.append(Finding("look", name, "over a face", f"it covers {hidden:.0%} of where the face of '{one.name}' is; faces are what people look at first"))  # fmt: skip
        if poster.format == "youtube":
            corner = (width * 0.86, height * 0.86, float(width), float(height))
            if _shared(corner, box) > 0.1:
                out.append(Finding("look", name, "under the duration", "YouTube shows the length of the video in the bottom right corner"))  # fmt: skip
    for i, a in enumerate(texts):
        for b in texts[i + 1 :]:
            if min(_shared(a.box, b.box), _shared(b.box, a.box)) > 0.08:
                out.append(Finding("wrong", a.name, "words on words", f"it lies on '{b.name}'"))
    for one in subjects:
        left, top, right, low = one.box
        part = (min(right, width) - max(left, 0)) * (min(low, height) - max(top, 0)) / (width * height)  # fmt: skip
        if part < 0.06 and len(subjects) < 3:
            out.append(Finding("look", one.name, "small subject", f"it fills {max(part, 0):.0%} of the picture; get closer, the face should be seen at once"))  # fmt: skip
        if one.info["scale"] > 1.6:
            out.append(Finding("look", one.name, "soft picture", f"it is shown {one.info['scale']:g} times larger than it is; render it with more pixels"))  # fmt: skip
    return out


def _readable(text: Words, box: Box, before: Pixels) -> list[Finding]:
    if text.box:
        behind = [text.box]
    elif text.outline and draw.contrast(text.color, text.outline) >= 3:
        return []
    else:
        part = before[max(0, int(box[1])) : int(box[3]), max(0, int(box[0])) : int(box[2]), :3]
        if not part.size:
            return []
        flat = part.reshape(-1, 3)
        by = np.argsort(flat.sum(axis=1))
        r, g, b = (flat[by[len(by) // 10]], flat[by[len(by) // 2]], flat[by[len(by) * 9 // 10]])
        behind = [(float(c[0]), float(c[1]), float(c[2])) for c in (r, g, b)]
    least = min(draw.contrast(text.color, c) for c in behind)
    if text.low:
        least = min(least, *(draw.contrast(text.low, c) for c in behind))
    if least >= 3:
        return []
    says = f"its contrast is {least:.1f} to 1 against what is behind it and large letters need 3; give it an outline or a box"  # fmt: skip
    return [Finding("wrong", text.text, "hard to read", says)]


def in_a_list(poster: Poster, picture: Pixels) -> Pixels:
    """How it looks small, on a light and on a dark page. Made to be looked at."""
    wide = shown_width(poster)
    sizes = [wide, max(48, wide // 2)]
    high = [max(1, round(w * poster.height / poster.width)) for w in sizes]
    pad = 24
    row = pad * 2 + high[0]
    out = draw.empty(pad * 3 + sum(sizes), row * 2)
    out[:row] = (0.97, 0.97, 0.98, 1)
    out[row:] = (0.07, 0.07, 0.09, 1)
    for line in range(2):
        left = pad
        for w, h in zip(sizes, high, strict=True):
            draw.over(out, draw.resized(picture, w, h), left, row * line + pad)
            left += w + pad
    return out


# --- ready layouts ----------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Layout:
    """What a template decides. Each subject takes the next place, each text the one of its role."""

    back: Back
    subjects: tuple[dict[str, Any], ...]
    words: dict[str, dict[str, Any]]
    marks: tuple[Mark, ...] = ()
    effects: tuple[str, ...] = ()
    vignette: float = 0.25


INK: Color = (0.06, 0.06, 0.12)
YELLOW: Color = (1.0, 0.86, 0.12)
ORANGE: Color = (1.0, 0.5, 0.05)
WHITE: Color = (1.0, 1.0, 1.0)


def layout(name: str, wide: float) -> Layout:
    """``wide`` is width through height: 1.78 for a video, 1 for an icon, 0.56 for a phone."""
    tall, flat = wide < 0.8, wide > 1.3
    back = Back(top=color_of("#5AD1FF"), low=color_of("#1743D6"))
    big = 0.3 if wide > 2.2 else 0.21 if flat else 0.11 if tall else 0.17
    low = 0.86 if flat else 0.84
    title = {"y": low, "size": big, "color": YELLOW, "low": ORANGE}
    second = {"x": 0.16 if wide > 1.3 else 0.5, "y": 0.13 if not tall else 0.09, "size": big * 0.5, "width": 0.3 if flat else 0.8, "box": color_of("#E8283C"), "outline": None, "tilt": 4.0}  # fmt: skip
    middle = {"x": 0.5, "y": 0.47 if tall else 0.46, "height": 0.6 if tall else 0.92}
    beside: tuple[dict[str, Any], ...] = (
        {"x": 0.2, "y": 0.52, "height": 0.68, "tilt": 4.0},
        {"x": 0.8, "y": 0.52, "height": 0.68, "tilt": -4.0, "flip": True},
    )
    if name == "hero":
        return Layout(
            back, (middle, *beside), {"title": title, "label": second}, effects=("sparkles",)
        )
    pair: tuple[dict[str, Any], ...]
    if name == "versus":
        two = replace(back, kind="split", top=color_of("#1D6BFF"), low=color_of("#F0303C"))
        pair = (
            {"x": 0.26 if not tall else 0.3, "y": 0.5 if not tall else 0.33, "height": 0.78 if not tall else 0.42},
            {"x": 0.74 if not tall else 0.7, "y": 0.5 if not tall else 0.66, "height": 0.78 if not tall else 0.42, "flip": True},
        )  # fmt: skip
        vs = {"y": 0.5, "size": big * 1.35, "tilt": 6.0, "color": YELLOW, "low": ORANGE}
        return Layout(
            two,
            pair,
            {
                "vs": vs,
                "title": {**title, "size": big * 0.62, "color": WHITE, "low": None},
                "label": {**second, "x": 0.5},
            },
        )
    if name == "update":
        new = replace(back, top=color_of("#C56BFF"), low=color_of("#4A17C9"))
        left = {"x": 0.7, "y": 0.52, "height": 0.92} if flat else middle
        head = {**title, "x": 0.31, "y": 0.4, "size": big, "width": 0.54, "tilt": 4.0} if flat else title  # fmt: skip
        tag = {**second, "x": 0.31, "y": 0.78, "size": big * 0.42, "width": 0.5} if flat else second
        return Layout(new, (left, *beside), {"title": head, "label": tag}, effects=("confetti",))
    if name == "before_after":
        two = replace(back, kind="split", top=color_of("#5B6476"), low=color_of("#22B455"))
        pair = (
            {"x": 0.25, "y": 0.55, "height": 0.5 if not tall else 0.3, "outline": color_of("#C9CFDA")},
            {"x": 0.75, "y": 0.5, "height": 0.78 if not tall else 0.45, "glow": color_of("#FFF27A")},
        )  # fmt: skip
        arrow = Mark("arrow", 0.37, 0.52, 0.3, YELLOW, 0.6, 0.42)
        return Layout(two, pair, {"title": {**title, "size": big * 0.8}, "label": {**second, "x": 0.25}}, (arrow,), ("sparkles",))  # fmt: skip
    if name == "reward":
        gold = replace(back, top=color_of("#FFE45C"), low=color_of("#F2700A"))
        one = {**middle, "glow": color_of("#FFFBD0")}
        white = {**title, "color": WHITE, "low": color_of("#FFE9A8")}
        return Layout(
            gold,
            (one, *beside),
            {"title": white, "label": second},
            effects=("sparkles", "confetti"),
        )
    if name == "scene":
        soft = replace(back, kind="gradient")
        side = {"x": 0.74 if flat else 0.5, "y": 0.6, "height": 0.8 if not tall else 0.5}
        head = {**title, "x": 0.32, "y": 0.24, "width": 0.58, "size": big * 0.9, "color": WHITE, "low": None} if flat else {**title, "y": 0.16}  # fmt: skip
        return Layout(soft, (side, *beside), {"title": head, "label": {**second, "x": 0.32 if flat else 0.5, "y": 0.86, "size": big * 0.4}}, vignette=0.5)  # fmt: skip
    if name == "horror":
        night = replace(back, kind="gradient", top=color_of("#3A0A12"), low=color_of("#050308"))
        one = {**middle, "outline": None, "glow": color_of("#FF1B1B"), "height": 0.9 if not tall else 0.62}  # fmt: skip
        red = {**title, "font": "Creepster", "color": color_of("#FF3B30"), "low": color_of("#B40D16"), "size": big * 1.1}  # fmt: skip
        plain = {**second, "x": 0.2 if flat else 0.5, "width": 0.34 if flat else 0.8, "size": big * 0.42, "box": None, "outline": INK, "color": WHITE, "tilt": 0.0}  # fmt: skip
        return Layout(
            night, (one, *beside), {"title": red, "label": plain}, effects=("embers",), vignette=0.9
        )
    # "icon": one face, as large as possible
    near = {"x": 0.5, "y": 0.7, "height": 1.25, "thick": 0.014}
    return Layout(back, (near,), {"title": {**title, "size": 0.2}, "label": second}, vignette=0.15)


TEMPLATES = ("hero", "versus", "update", "before_after", "reward", "scene", "horror", "icon")
EFFECTS = ("sparkles", "embers", "snow", "confetti")
BACKS = ("rays", "gradient", "split", "bokeh", "halftone", "speed")
MARKS = ("arrow", "circle", "burst")
