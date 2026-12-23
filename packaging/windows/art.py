"""Draw the pictures of the installer: ``python packaging/windows/art.py FOLDER``.

Setup cannot draw round corners by itself, so each shape is a BMP on the page's white, in the sizes
of the usual screen scales. Setup takes the one that fits.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

WEB = Path(__file__).resolve().parents[2] / "src/forge_studio/studio/web"
SCALES = (100, 125, 150, 175, 200, 250)
FINE = 4  # everything is drawn this much larger, then made smaller
WHITE, CARD, EDGE, INK, DOT = "#ffffff", "#f5f5f8", "#dcdce3", "#17171a", "#e4e4ea"
TEMPER = ((0xE2, 0xB3, 0x51), (0xB4, 0x86, 0xCF), (0x6F, 0xA3, 0xE6))
EMBERS = {
    "claude": ("#b9812f", "#f0c66a", "#fff1c9"),
    "forge": ("#8a5fa6", "#c9a4de", "#f6ecff"),
    "chatgpt": ("#3f6aa8", "#8db8ee", "#e6f1ff"),
}
Box = tuple[float, float, float, float]


class Picture:
    """A drawing in the installer's units, whatever the scale."""

    def __init__(self, wide: float, high: float, scale: int, ground: str = WHITE) -> None:
        self.size = (round(wide * scale / 100), round(high * scale / 100))
        self.unit = scale / 100 * FINE
        self.image = Image.new("RGB", (self.size[0] * FINE, self.size[1] * FINE), ground)
        self.draw = ImageDraw.Draw(self.image)

    def round(self, box: Box, radius: float, fill: str, edge: str | None = None,
              line: float = 1) -> None:  # fmt: skip
        u = self.unit
        x, y, wide, high = box
        self.draw.rounded_rectangle(
            (x * u, y * u, (x + wide) * u - 1, (y + high) * u - 1), radius * u, fill, edge,
            round(line * u),
        )  # fmt: skip

    def save(self, target: Path) -> None:
        self.image.resize(self.size, Image.Resampling.LANCZOS).save(target)


def anvil(picture: Picture, x: float, y: float, wide: float) -> None:
    """The mark of the app, 64 x 44 units in its own drawing."""
    u = picture.unit
    k = wide / 64

    def at(px: float, py: float) -> tuple[float, float]:
        return ((x + px * k) * u, (y + py * k) * u)

    def bend(*c: tuple[float, float]) -> list[tuple[float, float]]:
        steps = [i / 24 for i in range(1, 25)]
        return [
            at(*(sum(w * p[axis] for w, p in zip(
                ((1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t**3), c, strict=True))
                for axis in (0, 1)))
            for t in steps
        ]  # fmt: skip

    left, top = at(19, 0)
    right, bottom = at(54, 4.5)
    for column in range(round(left), round(right)):
        part = (column - left) / (right - left) * 2
        a, b = TEMPER[int(part)], TEMPER[min(int(part) + 1, 2)]
        colour = tuple(round(p + (q - p) * (part % 1)) for p, q in zip(a, b, strict=True))
        picture.draw.line((column, top, column, bottom), colour)
    picture.draw.polygon(
        [at(4, 8), at(54, 8), at(54, 17), *bend((54, 17), (46, 17), (41, 20), (41, 25)),
         *bend((41, 25), (41, 29), (44, 31), (49, 32)), at(49, 38), at(16, 38), at(16, 32),
         *bend((16, 32), (21, 31), (24, 29), (24, 25)),
         *bend((24, 25), (24, 22), (22, 20), (19, 19)),
         *bend((19, 19), (11, 18), (5, 14), (4, 8))],
        INK,
    )  # fmt: skip


def rows_of(name: str) -> list[str]:
    """The ember's rows, from the app's own drawing of it."""
    source = (WEB / "js/sprites.js").read_text(encoding="utf-8")
    found = re.search(rf"^const {name} = \[(.*?)^\];", source, re.DOTALL | re.MULTILINE)
    if found is None:
        raise SystemExit(f"sprites.js has no {name}")
    return re.findall(r'"([.a-z]{16})"', found[1])


def ember(picture: Picture, x: float, y: float, dot: float, name: str, beat: int = 0,
          walks: bool = False) -> None:  # fmt: skip
    body, light, hot = EMBERS[name]
    colours = {"b": body, "l": light, "w": hot, "e": "#141014", "c": body, "a": "#4a3a33",
               "p": "#6b5548", "h": light, "f": "#2b2326"}  # fmt: skip
    head = rows_of("HEAD")[beat * 3 : beat * 3 + 3]
    source = (WEB / "js/sprites.js").read_text(encoding="utf-8")
    feet = re.findall(r'"([.f]{16})"', source.split("const FEET", 1)[1].split(";", 1)[0])
    u = picture.unit
    for j, row in enumerate([*head, *rows_of("FACE"), *rows_of("BODY"), feet[beat + walks]]):
        for i, mark in enumerate(row):
            if mark in colours:
                box = [(x + i * dot) * u, (y + j * dot) * u]
                picture.draw.rectangle((*box, box[0] + dot * u, box[1] + dot * u), colours[mark])


def name_of_app(picture: Picture, middle: float, y: float, size: float) -> None:
    font = ImageFont.truetype(str(WEB / "fonts/archivo-latin-wdth-normal.woff2"),
                              round(size * picture.unit))  # fmt: skip
    names = [axis["name"] for axis in font.get_variation_axes()]
    wanted = {b"Weight": 700, b"Width": 112}
    font.set_variation_by_axes([wanted.get(n, 400) for n in names])
    picture.draw.text((middle * picture.unit, y * picture.unit), "Forge Studio", INK, font, "ma")


def card(scale: int) -> Picture:
    p = Picture(264, 512, scale)
    p.round((0, 0, 264, 512), 20, CARD, EDGE)
    for x in range(20, 250, 14):
        for y in range(20, 500, 14):
            p.round((x, y, 1.4, 1.4), 0.7, DOT)
    p.round((78, 118, 108, 108), 26, WHITE, EDGE)
    anvil(p, 98, 146, 68)
    p.draw.rectangle([v * p.unit for v in (40, 246, 224, 326)], CARD)  # the words stay clear
    name_of_app(p, 132, 250, 25)
    p.round((40, 446, 184, 2), 1, EDGE)
    for i, name in enumerate(EMBERS):
        ember(p, 50 + i * 60, 446 - 17 * 2.5, 2.5, name, i % 2)
    return p


def plain(wide: float, high: float, radius: float, fill: str, edge: str | None,
          line: float = 1) -> dict[str, float | str | None]:  # fmt: skip
    return {"wide": wide, "high": high, "radius": radius, "fill": fill, "edge": edge, "line": line}


SHAPES = {
    "list": plain(520, 144, 14, CARD, EDGE),
    "folder": plain(520, 64, 14, CARD, EDGE),
    "main": plain(158, 46, 23, INK, None),
    "main-on": plain(158, 46, 23, INK, "#b486cf", 2.5),
    "main-off": plain(158, 46, 23, "#b9b9c2", None),
    "quiet": plain(118, 46, 23, WHITE, EDGE),
    "quiet-on": plain(118, 46, 23, CARD, "#b486cf", 2.5),
}


def shape(scale: int, ground: str, **s: float) -> Picture:
    p = Picture(s["wide"], s["high"], scale, ground)
    p.round((0, 0, s["wide"], s["high"]), s["radius"], str(s["fill"]), s["edge"], s["line"])  # type: ignore[arg-type]
    return p


def main() -> None:
    target = Path(sys.argv[1])
    target.mkdir(parents=True, exist_ok=True)
    for scale in SCALES:
        card(scale).save(target / f"card-{scale}.bmp")
        for name, one in SHAPES.items():
            shape(scale, WHITE, **one).save(target / f"{name}-{scale}.bmp")  # type: ignore[arg-type]
        for state, edge, line in (("change", EDGE, 1), ("change-on", "#b486cf", 2)):
            one = plain(96, 34, 10, WHITE, edge, line)
            shape(scale, CARD, **one).save(target / f"{state}-{scale}.bmp")  # type: ignore[arg-type]
        for beat in (0, 1):
            p = Picture(48, 51, scale)
            ember(p, 0, 0, 3, "forge", beat, walks=True)
            p.save(target / f"walk{beat}-{scale}.bmp")


if __name__ == "__main__":
    main()
