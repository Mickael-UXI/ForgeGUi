"""The parts of a game's interface in one style: buttons, windows, bars, slots and more.

Every part is drawn by ``plate`` from a look, at any size. Files of a kit are the same drawing at a
small size with its 9-slice borders, so that an engine can stretch the middle.
"""

from __future__ import annotations

import colorsys
from dataclasses import dataclass, replace
from typing import Any

import numpy as np

from forge_studio.media import draw
from forge_studio.media.draw import Color, Pixels
from forge_studio.media.icons import ICONS, icon

STATES = ("normal", "hover", "pressed", "disabled")


@dataclass(frozen=True)
class Look:
    font: draw.FontName
    text_font: draw.FontName
    panel: str
    ink: str
    primary: str
    secondary: str
    accent: str
    outline: str
    radius: float
    border: float
    lip: float = 0.0  # the thick lower edge that makes a button look like one
    gloss: float = 0.0
    cut: bool = False
    texture: str = ""  # wood, paper, scan, slime
    glow: float = 0.0
    double: bool = False  # a second line inside of the border
    pixel: int = 0  # size of a drawn pixel, 0 for smooth
    text_stroke: bool = False  # outlined letters on buttons and titles
    good: str = "#3FBF5F"
    danger: str = "#E5484D"
    page: str = "#2A2438"  # what is behind it in previews


LOOKS: dict[str, Look] = {
    "cartoon": Look("LilitaOne", "Fredoka", "#FFF6E0", "#3B2A4A", "#FFB21E", "#38B6FF", "#FF5D8F", "#2B1B3D", 16, 3.5, 5, 0.22, text_stroke=True, page="#6FC3DF"),
    "fantasy": Look("Cinzel", "Cinzel", "#F0DDB4", "#3A2414", "#9C2F2B", "#4E6B3A", "#E2B24A", "#3A2414", 7, 3, 3, 0.10, texture="paper", double=True, page="#3B4A3A"),
    "scifi": Look("RussoOne", "Inter", "#101B2E", "#DCEBFF", "#12B5E5", "#2B4468", "#FF9F2E", "#5FD8FF", 12, 1.8, 0, 0.0, cut=True, texture="scan", glow=6, page="#070C16"),
    "pixel": Look("PressStart2P", "PressStart2P", "#DAD4C0", "#2A2233", "#E0483E", "#4A78C8", "#F2B632", "#2A2233", 6, 3, 3, 0.18, pixel=3, page="#5A7A4A"),
    "minimal": Look("Inter", "Inter", "#FFFFFF", "#17181C", "#3557FF", "#E8EBF2", "#FF7A45", "#D5D9E3", 10, 1, 0, 0.0, page="#EEF1F6"),
    "wood": Look("LilitaOne", "Fredoka", "#C98B4F", "#3A1F0E", "#79B83B", "#E08A2E", "#FFD24A", "#4A2810", 13, 4, 5, 0.14, texture="wood", text_stroke=True, page="#86C05A"),
    "spooky": Look("Creepster", "Fredoka", "#2B2140", "#EDE6FF", "#6FCB2F", "#7A4BC9", "#FF8A1F", "#120B1F", 15, 3.5, 5, 0.12, texture="slime", text_stroke=True, page="#15101F"),
}  # fmt: skip


def look_of(style: str, colors: dict[str, str] | None = None) -> Look:
    return replace(LOOKS[style], **(colors or {}))  # type: ignore[arg-type]


def _noise(width: int, height: int, seed: int, wide: float, high: float) -> Pixels:
    """Soft random hills around 0, about ``wide`` by ``high`` pixels large."""
    rng = np.random.Generator(np.random.PCG64(seed))
    out = np.zeros((height, width))
    for octave in range(4):
        w, h = max(2, int(width / wide * 2**octave) + 2), max(2, int(height / high * 2**octave) + 2)
        small = rng.random((h, w))
        x, y = np.linspace(0, w - 1.001, width), np.linspace(0, h - 1.001, height)[:, None]
        x0, y0 = x.astype(int), y.astype(int)
        fx, fy = (x - x0) ** 2 * (3 - 2 * (x - x0)), (y - y0) ** 2 * (3 - 2 * (y - y0))
        top = small[y0, x0] * (1 - fx) + small[y0, x0 + 1] * fx
        low = small[y0 + 1, x0] * (1 - fx) + small[y0 + 1, x0 + 1] * fx
        out += (top * (1 - fy) + low * fy - 0.5) / 2**octave
    return out


def _textured(rgb: Pixels, look: Look, scale: float, *, strong: float = 1.0) -> Pixels:
    high, wide = rgb.shape[:2]
    if look.texture == "wood":
        grain = _noise(wide, high, 5, 160 * scale, 5 * scale)
        lines = np.sin((np.arange(high)[:, None] / scale / 3.1) + grain * 9)
        seams = np.arange(high)[:, None] / scale % 34 < 1.6
        shade = 1 + (0.07 * lines + 0.16 * grain) * strong - 0.28 * strong * seams
    elif look.texture == "paper":
        shade = (
            1
            + 0.16 * strong * _noise(wide, high, 9, 60 * scale, 60 * scale)
            + 0.06 * strong * _noise(wide, high, 3, 3 * scale, 3 * scale)
        )
    elif look.texture == "scan":
        shade = 1 + 0.05 * strong * np.sin(np.arange(high)[:, None] / scale * 2.1)
    else:
        return rgb
    return np.asarray(np.clip(rgb * np.asarray(shade)[..., None], 0, 1))


def plate(
    look: Look, width: float, height: float, color: str, *, scale: float = 2.0, state: str = "normal",
    raised: bool = True, sunken: bool = False, radius: float | None = None, border: float | None = None,
    rim_color: str | None = None, alpha: float = 1.0,
) -> Pixels:  # fmt: skip
    """One part. Sizes are units; ``scale`` is pixels per unit."""
    if look.pixel:
        small = _plate(
            replace(look, pixel=0), width / look.pixel, height / look.pixel, color, 1.0, state, raised, sunken,
            None if radius is None else radius / look.pixel, None if border is None else border / look.pixel,
            rim_color, alpha, look.pixel,
        )  # fmt: skip
        small[..., 3] = np.where(small[..., 3] > 0.5, alpha, 0)
        return draw.resized(small, round(width * scale), round(height * scale), sharp=True)
    return _plate(
        look,
        width,
        height,
        color,
        scale,
        state,
        raised,
        sunken,
        radius,
        border,
        rim_color,
        alpha,
        1,
    )


def _plate(
    look: Look, width: float, height: float, color: str, s: float, state: str, raised: bool, sunken: bool,
    radius: float | None, border: float | None, rim_color: str | None, alpha: float, by: int,
) -> Pixels:  # fmt: skip
    w, h = max(3, round(width * s)), max(3, round(height * s))
    r = (look.radius / by if radius is None else radius) * s
    line = max(1.0, (look.border / by if border is None else border) * s) if border != 0 else 0.0
    base, out_color = draw.color_of(color), draw.color_of(rim_color or look.outline)
    if state == "disabled":
        gray = draw.brightness(base) ** 0.45
        base = draw.mixed(base, (gray, gray, gray), 0.85)
    elif state == "hover":
        base = draw.lighter(base, 0.14)
    lip = look.lip / by * s if raised else 0.0
    down = 0.0
    if state == "pressed":
        down, lip = lip * 0.7, lip * 0.3
        base = draw.lighter(base, -0.10)
    field = draw.distance(w, h, (0, down, w, h), r, cut=look.cut)
    out = draw.tinted(draw.inside(field), out_color)
    face_box = (line, down + line, w - line, h - line)
    inner = max(0.5, r - line)
    whole = draw.distance(w, h, face_box, inner, cut=look.cut)
    draw.over(out, draw.tinted(draw.inside(whole), draw.lighter(base, -0.34)))
    face = draw.distance(w, h, (line, down + line, w - line, h - line - lip), inner, cut=look.cut)
    # Light falls from above: a little brighter at the top, a little darker below.
    part = np.clip((np.arange(h) - down) / max(1, h - down), 0, 1)[:, None, None]
    lift = 0.0 if not look.gloss and not look.glow else 0.10
    body = (
        np.array(draw.lighter(base, lift)) * (1 - part) + np.array(draw.lighter(base, -lift)) * part
    )
    body = np.broadcast_to(body, (h, w, 3)).copy()
    if look.gloss and raised:
        shine = np.arange(h)[:, None] + 0.5 < down + line + (h - down - 2 * line - lip) * 0.46
        body += (1 - body) * (look.gloss * shine)[..., None]
    body = _textured(body, look, s, strong=0.55 if raised else 1.0)
    picture = np.empty((h, w, 4))
    picture[..., :3], picture[..., 3] = body, draw.inside(face)
    draw.over(out, picture)
    if sunken:
        shade = np.clip(1 + face / (5 * s), 0, 1) * draw.inside(face)
        shade *= np.linspace(1, 0.35, h)[:, None]
        draw.over(out, draw.tinted(shade * 0.42, (0, 0, 0)))
    elif raised and look.gloss:
        edge = draw.rim(face, 1.6 * s) * np.linspace(1, -0.6, h)[:, None].clip(0)
        draw.over(out, draw.tinted(edge * 0.7, (1, 1, 1)))
    if look.double and not sunken and min(width, height) > 26:
        gold = draw.color_of(look.accent)
        draw.over(out, draw.tinted(draw.rim(face, 1.4 * s, -2.6 * s), gold))
        if not raised:
            for cx in (0, 1):
                for cy in (0, 1):
                    x = line + 6.5 * s + cx * (w - 2 * line - 13 * s)
                    y = line + 6.5 * s + cy * (h - 2 * line - 13 * s)
                    spot = (
                        np.abs(np.arange(w) + 0.5 - x)
                        + np.abs(np.arange(h)[:, None] + 0.5 - y)
                        - 5 * s
                    )
                    draw.over(
                        out, draw.tinted(draw.inside(spot, 1.2 * s), draw.lighter(gold, -0.45))
                    )
                    draw.over(out, draw.tinted(draw.inside(spot), gold))
    if look.glow:
        light = (
            np.exp(np.minimum(0, field + line) / (look.glow * s))
            * draw.inside(field)
            * (0.55 if raised else 0.30)
        )
        draw.add_light(out, light, out_color)
        if not raised and look.cut:  # bright corners
            across, below = np.arange(w), np.arange(h)[:, None]
            corner = (np.minimum(across, w - 1 - across) + np.minimum(below, h - 1 - below)) < (
                look.radius + 16
            ) * s
            draw.over(
                out, draw.tinted(draw.rim(field, line * 1.8) * corner, draw.lighter(out_color, 0.3))
            )
    if look.texture == "slime" and not sunken and not raised and height > 60:
        _drip(out, look, w, s)
    if alpha < 1:
        out[..., 3] *= alpha
    if state == "disabled":
        out[..., 3] *= 0.72
    return out


def _drip(out: Pixels, look: Look, w: int, s: float) -> None:
    """Something green runs down from the upper edge."""
    x = np.arange(w) / s
    long = (
        5
        + 3.4 * np.sin(x / 9)
        + 3 * np.sin(x / 4.3 + 1)
        + 5 * np.maximum(0, np.sin(x / 23 + 0.6)) ** 6
    )
    y = np.arange(out.shape[0])[:, None] / s
    mask = np.clip((long - y) * s + 0.5, 0, 1) * (out[..., 3] > 0.5)
    color = draw.color_of(look.primary)
    draw.over(
        out,
        draw.tinted(draw.blurred(mask, 1.4 * s) * 0.5 * (out[..., 3] > 0.5), (0, 0, 0)),
        0,
        round(1.4 * s),
    )
    draw.over(out, draw.tinted(mask, color))
    bright = np.clip(mask - np.clip((long - 1.8 - y) * s + 0.5, 0, 1), 0, 1)
    draw.over(out, draw.tinted(bright * 0.5, (1, 1, 1)))


# --- letters and icons on it ---------------------------------------------------------------------


def ink_on(look: Look, color: str) -> Color:
    """What can be read on this colour."""
    back = draw.color_of(color)
    white: Color = (1, 1, 1)
    if look.text_stroke:  # the outline makes white readable
        return white
    return draw.readable_on(back, draw.color_of(look.ink), white, draw.color_of(look.panel))


def write(
    out: Pixels, look: Look, text: str, x: float, y: float, size: float, color: Color, *,
    scale: float, align: str = "left", title: bool = False, strong: bool = False, middle: bool = False,
) -> None:  # fmt: skip
    """Text on a picture. ``strong`` puts the look's outline around it, ``middle`` centres it on ``y``."""
    name, px = (look.font if title else look.text_font), max(5, round(size * scale))
    if middle:
        y -= size * 1.15 * (text.count("\n") + 1) / 2
    left, top = x * scale, y * scale
    if strong and look.text_stroke:
        thick = max(1, round(size * scale * 0.085))
        dark = draw.color_of(look.outline)
        for lower in (max(1, thick // 2), 0):
            draw.write(out, dark, text, name, px, left, top + lower, align=align, stroke=thick)
    draw.write(out, color, text, name, px, left, top, align=align)


def put_icon(
    out: Pixels,
    look: Look,
    name: str,
    x: float,
    y: float,
    size: float,
    color: Color,
    *,
    scale: float,
    strong: bool = False,
) -> None:
    px = max(6, round(size * scale))
    mask = icon(name, px)
    if look.pixel:
        small = icon(name, max(8, round(size / look.pixel * 1.5)))
        mask = draw.resized(draw.tinted((small > 0.5).astype(float), color), px, px, sharp=True)[
            ..., 3
        ]
    left, top = round(x * scale), round(y * scale)
    if strong and look.text_stroke:
        thick = max(1, round(size * scale * 0.07))
        wide = np.pad(mask, thick + 1)
        dark = draw.color_of(look.outline)
        draw.over(
            out, draw.tinted(draw.grown(wide, thick), dark), left - thick - 1, top - thick - 1
        )
    draw.over(out, draw.tinted(mask, color), left, top)


# --- the kit -------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Part:
    name: str
    pixels: Pixels
    slice: tuple[int, int, int, int] | None = None  # left, top, right, bottom, in pixels
    tint: bool = False  # white, to be coloured by the engine


def _slice(
    look: Look, scale: float, *, lip: bool, extra: float = 0, most: float = 1000
) -> tuple[int, int, int, int]:
    side = max(look.radius, look.border + 2) + extra + (6 if look.double else 0)
    low = side + (look.lip if lip else 0)
    grid = max(1, look.pixel)
    side, low = (-(-v // grid) * grid for v in (side, low))
    side, low = min(side, most), min(low, most)  # something has to be left to stretch
    return (round(side * scale), round(side * scale), round(side * scale), round(low * scale))


def parts(look: Look, scale: float = 2.0) -> list[Part]:
    """All files of a kit."""
    out: list[Part] = []
    s = scale
    for role, color in (
        ("primary", look.primary),
        ("secondary", look.secondary),
        ("good", look.good),
        ("danger", look.danger),
    ):
        for state in STATES:
            out.append(
                Part(
                    f"button_{role}_{state}",
                    plate(look, 96, 54, color, scale=s, state=state),
                    _slice(look, s, lip=True),
                )
            )
    for state in STATES[:3]:
        made = plate(look, 48, 48, look.danger, scale=s, state=state)
        shift = look.lip * 0.35 if state == "pressed" else -look.lip / 2
        put_icon(
            made, look, "close", 13, 13 + shift, 22, ink_on(look, look.danger), scale=s, strong=True
        )
        out.append(Part(f"close_{state}", made))
    page = _slice(look, s, lip=False, extra=10)
    out.append(Part("window", plate(look, 144, 144, look.panel, scale=s, raised=False), page))
    out.append(
        Part("header", plate(look, 144, 54, look.primary, scale=s), _slice(look, s, lip=True))
    )
    out.append(
        Part(
            "card",
            plate(
                look,
                84,
                84,
                shade_of(look, 0.10),
                scale=s,
                raised=False,
                radius=look.radius * 0.75,
                border=max(1, look.border * 0.6),
            ),
            _slice(look, s, lip=False),
        )
    )
    out.append(
        Part(
            "tooltip",
            plate(
                look,
                84,
                60,
                look.outline if not look.glow else look.panel,
                scale=s,
                raised=False,
                radius=look.radius * 0.6,
                alpha=0.94,
            ),
            _slice(look, s, lip=False),
        )
    )
    out.append(
        Part(
            "slot",
            plate(
                look,
                72,
                72,
                shade_of(look, 0.24),
                scale=s,
                raised=False,
                sunken=True,
                radius=look.radius * 0.7,
            ),
            _slice(look, s, lip=False),
        )
    )
    out.append(
        Part(
            "slot_selected",
            plate(
                look,
                72,
                72,
                shade_of(look, 0.14),
                scale=s,
                raised=False,
                sunken=True,
                radius=look.radius * 0.7,
                rim_color=look.accent,
                border=look.border * 1.4,
            ),
            _slice(look, s, lip=False),
        )
    )
    out.append(
        Part(
            "input",
            plate(
                look,
                120,
                48,
                field_color(look),
                scale=s,
                raised=False,
                sunken=True,
                radius=look.radius * 0.6,
            ),
            _slice(look, s, lip=False),
        )
    )
    out.append(
        Part(
            "bar_back",
            plate(look, 96, 28, track_color(look), scale=s, raised=False, sunken=True, radius=14),
            _slice(replace(look, radius=14, double=False), s, lip=False, most=13),
        )
    )
    fill = plate(
        replace(look, lip=0, texture="", glow=0), 96, 28, "#FFFFFF", scale=s, radius=11, border=0
    )
    out.append(
        Part(
            "bar_fill",
            fill,
            _slice(replace(look, radius=12, double=False), s, lip=False),
            tint=True,
        )
    )
    for name, on in (("tab_on", True), ("tab_off", False)):
        color = look.panel if on else shade_of(look, 0.30)
        out.append(
            Part(
                name, plate(look, 96, 48, color, scale=s, raised=False), _slice(look, s, lip=False)
            )
        )
    for name, on in (("toggle_on", True), ("toggle_off", False)):
        out.append(Part(name, toggle(look, on, s)))
    for name, on in (("check_on", True), ("check_off", False)):
        out.append(Part(name, checkbox(look, on, s)))
    out.append(Part("knob", plate(look, 32, 32 + look.lip, look.primary, scale=s, radius=16)))
    out.append(
        Part(
            "badge",
            plate(look, 32, 32, look.danger, scale=s, raised=False, radius=16),
            _slice(replace(look, radius=15, double=False), s, lip=False),
        )
    )
    out += [
        Part(f"icon_{name}", icon_file(look, name, round(48 * s)), tint=not look.text_stroke)
        for name in ICONS
    ]
    return out


def _dark(color: str) -> bool:
    return draw.brightness(draw.color_of(color)) < 0.18


def shade_of(look: Look, part: float) -> str:
    """The panel's colour, moved away from it (above 0) or towards the page's opposite."""
    base = draw.color_of(look.panel)
    if _dark(look.panel):
        return draw.hex_of(draw.lighter(base, abs(part) * 0.45 if part > 0 else part))
    hue, light, sat = colorsys.rgb_to_hls(*base)
    if part < 0:
        return draw.hex_of(draw.lighter(base, -part))
    return draw.hex_of(
        colorsys.hls_to_rgb(hue, max(0.0, light * (1 - part * 0.8)), min(1.0, sat * 0.9))
    )


def field_color(look: Look) -> str:
    """Behind text that people type."""
    return shade_of(look, -0.5 if _dark(look.panel) else -0.7)


def hint_ink(look: Look) -> Color:
    """For a hint in an empty field: weaker than text, and still readable."""
    back = draw.color_of(field_color(look))
    strong = draw.readable_on(back, draw.color_of(look.ink), (1, 1, 1))
    for part in (0.45, 0.35, 0.25, 0.15):
        if draw.contrast(draw.mixed(strong, back, part), back) >= 4.5:
            return draw.mixed(strong, back, part)
    return strong


def track_color(look: Look) -> str:
    """Behind the fill of a bar or a switch that is off."""
    base = draw.color_of(shade_of(look, 0.55))
    gray = sum(base) / 3
    return draw.hex_of(draw.lighter(draw.mixed(base, (gray, gray, gray), 0.55), -0.12))


def toggle(look: Look, on: bool, scale: float) -> Pixels:
    out = draw.empty(round(72 * scale), round(40 * scale))
    track = plate(
        look,
        72,
        36,
        look.good if on else track_color(look),
        scale=scale,
        raised=False,
        sunken=True,
        radius=18,
    )
    draw.over(out, track, 0, round(2 * scale))
    knob = plate(
        look,
        34,
        34 + look.lip / 2,
        "#FFFFFF" if not look.glow else "#DCEBFF",
        scale=scale,
        radius=17,
    )
    draw.over(out, knob, round((36 if on else 2) * scale), round(1 * scale))
    return out


def checkbox(look: Look, on: bool, scale: float) -> Pixels:
    out = plate(
        look,
        40,
        40,
        look.good if on else shade_of(look, 0.3),
        scale=scale,
        raised=False,
        sunken=not on,
        radius=look.radius * 0.55,
    )
    if on:
        put_icon(out, look, "check", 8, 8, 24, ink_on(look, look.good), scale=scale, strong=True)
    return out


def icon_file(look: Look, name: str, px: int) -> Pixels:
    out = draw.empty(px, px)
    edge = px * 0.09 if look.text_stroke else 0
    put_icon(out, look, name, edge, edge, px - 2 * edge, (1, 1, 1), scale=1.0, strong=True)
    return out


def button(
    look: Look, width: float, height: float, text: str, *, color: str | None = None, state: str = "normal",
    symbol: str | None = None, scale: float = 2.0, size: float | None = None,
) -> Pixels:  # fmt: skip
    color = color or look.primary
    out = plate(look, width, height, color, scale=scale, state=state)
    ink = ink_on(look, color)
    size = size or min(26, height * 0.42) * (0.62 if look.font == "PressStart2P" else 1)
    wide = draw.size_of(text, look.font, max(5, round(size * scale)))[0] / scale if text else 0
    mark = size * 1.25 if symbol else 0
    gap = size * 0.4 if symbol and text else 0
    left = (width - wide - mark - gap) / 2
    middle = (height - look.lip + (look.lip * 0.7 if state == "pressed" else 0)) / 2
    if symbol:
        put_icon(out, look, symbol, left, middle - mark / 2, mark, ink, scale=scale, strong=True)
    if text:
        write(
            out,
            look,
            text,
            left + mark + gap,
            middle - size * 1.15 / 2,
            size,
            ink,
            scale=scale,
            title=True,
            strong=True,
        )
    return out


def specimen(look: Look, title: str, scale: float = 1.5) -> Pixels:
    """The kit on one picture, to see whether the parts go together."""
    s, w, h = scale, 960, 600
    page = draw.color_of(look.page)
    out = draw.filled(
        round(w * s), round(h * s), draw.lighter(page, 0.10), draw.lighter(page, -0.18)
    )

    def x(v: float) -> int:
        return round(v * s)

    draw.over(out, plate(look, 580, 440, look.panel, scale=s, raised=False), x(36), x(94))
    head = plate(look, 420, 66, look.primary, scale=s)
    write(
        head,
        look,
        title,
        210,
        (66 - look.lip) / 2,
        30 * (0.6 if look.font == "PressStart2P" else 1),
        ink_on(look, look.primary),
        scale=s,
        align="center",
        title=True,
        strong=True,
        middle=True,
    )
    draw.over(out, head, x(116), x(62))
    cross = next(p for p in parts_named(look, s, "close_normal"))
    draw.over(out, cross.pixels, x(584), x(74))
    ink = draw.color_of(look.ink)
    small = 0.62 if look.text_font == "PressStart2P" else 1.0
    for i, (name, badge) in enumerate(
        (("sword", 0), ("potion", 5), ("egg", 1), ("shield", 0), ("gem", 9), ("", 0))
    ):
        chosen = i == 2
        cell = plate(
            look,
            76,
            76,
            shade_of(look, 0.14 if chosen else 0.24),
            scale=s,
            raised=False,
            sunken=True,
            radius=look.radius * 0.7,
            rim_color=look.accent if chosen else None,
            border=look.border * (1.4 if chosen else 1),
        )
        if name:
            put_icon(
                cell,
                look,
                name,
                18,
                18,
                40,
                draw.color_of(look.accent) if chosen else ink_on(look, shade_of(look, 0.24)),
                scale=s,
                strong=True,
            )
        draw.over(out, cell, x(66 + i * 88), x(160))
        if badge:
            spot = plate(
                look,
                26,
                26,
                look.danger,
                scale=s,
                raised=False,
                radius=13,
                border=max(1, look.border * 0.6),
            )
            write(
                spot,
                look,
                str(badge),
                13,
                13,
                14 * small,
                ink_on(look, look.danger),
                scale=s,
                align="center",
                middle=True,
            )
            draw.over(out, spot, x(66 + i * 88 + 56), x(154))
    for i, (words, part, color, symbol) in enumerate(
        (("72 / 100", 0.72, look.danger, "heart"), ("Level 14", 0.4, look.good, "star"))
    ):
        y = 262 + i * 46
        put_icon(out, look, symbol, 68, y, 30, draw.color_of(color), scale=s, strong=True)
        draw.over(out, bar(look, 300, 28, part, color, s), x(108), x(y + 1))
        write(
            out,
            look,
            words,
            258,
            y + 15,
            16 * small,
            (1, 1, 1),
            scale=s,
            align="center",
            strong=True,
            middle=True,
        )
    write(out, look, "Sound", 440, 280, 18 * small, ink, scale=s, middle=True)
    draw.over(out, toggle(look, True, s), x(514), x(260))
    write(out, look, "Alerts", 440, 326, 18 * small, ink, scale=s, middle=True)
    draw.over(out, toggle(look, False, s), x(514), x(306))
    field = plate(
        look,
        340,
        48,
        field_color(look),
        scale=s,
        raised=False,
        sunken=True,
        radius=look.radius * 0.6,
    )
    write(field, look, "Name of the pet", 18, 24, 17 * small, hint_ink(look), scale=s, middle=True)
    draw.over(out, field, x(68), x(368))
    draw.over(
        out, button(look, 150, 56, "Save", scale=s, symbol="check", color=look.good), x(428), x(364)
    )
    draw.over(out, button(look, 200, 60, "Hatch", scale=s, symbol="egg"), x(68), x(442))
    draw.over(out, button(look, 150, 60, "Trade", scale=s, color=look.secondary), x(284), x(442))
    draw.over(out, button(look, 130, 60, "Sold", scale=s, state="disabled"), x(450), x(442))
    for i, state in enumerate(STATES):
        draw.over(out, button(look, 150, 56, "Play", state=state, scale=s), x(656), x(94 + i * 72))
        write(
            out,
            look,
            state,
            822,
            120 + i * 72,
            15 * small,
            draw.readable_on(page, (1, 1, 1), draw.color_of(look.ink)),
            scale=s,
            middle=True,
        )
    names = (
        "home",
        "bag",
        "cart",
        "map",
        "trophy",
        "settings",
        "chat",
        "gift",
        "crown",
        "paw",
        "sound_on",
        "bell",
    )
    for i, name in enumerate(names):
        cell = plate(
            look, 50, 50 + look.lip, look.secondary if i % 6 < 3 else look.primary, scale=s
        )
        put_icon(
            cell,
            look,
            name,
            12,
            12,
            26,
            ink_on(look, look.secondary if i % 6 < 3 else look.primary),
            scale=s,
            strong=True,
        )
        draw.over(out, cell, x(656 + i % 4 * 66), x(396 + i // 4 * 62))
    return out


def parts_named(look: Look, scale: float, name: str) -> list[Part]:
    made = plate(look, 48, 48, look.danger, scale=scale)
    put_icon(
        made,
        look,
        "close",
        13,
        13 - look.lip / 2,
        22,
        ink_on(look, look.danger),
        scale=scale,
        strong=True,
    )
    return [Part(name, made)]


def bar(look: Look, width: float, height: float, part: float, color: str, scale: float) -> Pixels:
    radius = height / 2
    out = plate(
        look,
        width,
        height,
        track_color(look),
        scale=scale,
        raised=False,
        sunken=True,
        radius=radius,
    )
    edge = look.border
    inner, high = width - 2 * edge, height - 2 * edge
    long = max(high, inner * min(1.0, part)) if part > 0 else 0
    if long:
        fill = plate(
            replace(look, lip=0, texture="", glow=look.glow / 2),
            long,
            high,
            color,
            scale=scale,
            radius=radius,
            border=0,
        )
        draw.over(out, fill, round(edge * scale), round(edge * scale))
    return out


def readability(look: Look) -> dict[str, float]:
    """Contrast of the letters with what is behind them; 4.5 is the least for normal text."""
    pairs = {
        "text on window": (draw.color_of(look.ink), look.panel),
        **{f"text on {n} button": (ink_on(look, c), c) for n, c in (("primary", look.primary), ("secondary", look.secondary), ("good", look.good), ("danger", look.danger))},
    }  # fmt: skip
    out = {
        name: round(draw.contrast(ink, draw.color_of(back)), 1)
        for name, (ink, back) in pairs.items()
    }
    if look.text_stroke:  # the letters stand on their outline there
        edge = round(draw.contrast((1, 1, 1), draw.color_of(look.outline)), 1)
        out = {k: max(v, edge) if k.endswith("button") else v for k, v in out.items()}
    return out


def in_words(look: Look, scale: float, made: list[Part]) -> dict[str, Any]:
    """What an engine needs to know about the files."""
    return {
        "scale": scale,
        "colors": {k: getattr(look, k) for k in ("panel", "ink", "primary", "secondary", "accent", "outline", "good", "danger")},
        "fonts": {"title": look.font, "text": look.text_font},
        "parts": {
            p.name: {
                "file": f"{p.name}.png", "size": [p.pixels.shape[1], p.pixels.shape[0]],
                **({"slice": dict(zip(("left", "top", "right", "bottom"), p.slice, strict=True))} if p.slice else {}),
                **({"tint": True} if p.tint else {}),
            }
            for p in made
        },
    }  # fmt: skip
