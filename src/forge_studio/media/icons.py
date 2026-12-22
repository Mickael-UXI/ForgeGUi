"""Icons as shapes on a field of 24 by 24, for every size and colour."""

from __future__ import annotations

import itertools
import math
from collections.abc import Callable

import numpy as np
from PIL import Image, ImageDraw

from forge_studio.media.draw import Pixels

Point = tuple[float, float]


class Pen:
    """Draws on a large picture that is made small afterwards, for soft edges."""

    def __init__(self, size: int) -> None:
        self.by = max(4, round(512 / size)) * size / 24
        side = round(24 * self.by)
        self.image = Image.new("L", (side, side))
        self.draw = ImageDraw.Draw(self.image)

    def _at(self, points: list[Point]) -> list[Point]:
        return [(x * self.by, y * self.by) for x, y in points]

    def shape(self, *points: Point, on: bool = True) -> Pen:
        self.draw.polygon(self._at(list(points)), fill=255 if on else 0)
        return self

    def disc(self, x: float, y: float, r: float, on: bool = True, high: float | None = None) -> Pen:
        h = r if high is None else high
        box = [(x - r) * self.by, (y - h) * self.by, (x + r) * self.by, (y + h) * self.by]
        self.draw.ellipse(box, fill=255 if on else 0)
        return self

    def ring(
        self, x: float, y: float, r: float, wide: float, start: float = 0, end: float = 360
    ) -> Pen:
        box = [(x - r) * self.by, (y - r) * self.by, (x + r) * self.by, (y + r) * self.by]
        self.draw.arc(box, start, end, fill=255, width=round(wide * self.by))
        if end - start < 360:
            for angle in (start, end):
                a = math.radians(angle)
                self.disc(
                    x + math.cos(a) * (r - wide / 2), y + math.sin(a) * (r - wide / 2), wide / 2
                )
        return self

    def box(self, x: float, y: float, w: float, h: float, r: float = 0, on: bool = True) -> Pen:
        corners = [x * self.by, y * self.by, (x + w) * self.by, (y + h) * self.by]
        self.draw.rounded_rectangle(corners, r * self.by, fill=255 if on else 0)
        return self

    def line(self, *points: Point, wide: float = 2.6, on: bool = True) -> Pen:
        self.draw.line(
            self._at(list(points)),
            fill=255 if on else 0,
            width=round(wide * self.by),
            joint="curve",
        )
        for x, y in points:
            self.disc(x, y, wide / 2, on)
        return self

    def curve(self, *points: Point, wide: float = 2.4, on: bool = True) -> Pen:
        """A smooth line whose shape is pulled by the points (Bézier)."""
        out = []
        for step in range(33):
            left, t = list(points), step / 32
            while len(left) > 1:
                left = [
                    (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
                    for a, b in itertools.pairwise(left)
                ]
            out.append(left[0])
        return self.line(*out, wide=wide, on=on)


def _star(
    pen: Pen, x: float, y: float, r: float, points: int = 5, deep: float = 0.45, on: bool = True
) -> None:
    pen.shape(*((x + math.sin(math.pi * k / points) * r * (deep if k % 2 else 1),
                 y - math.cos(math.pi * k / points) * r * (deep if k % 2 else 1)) for k in range(points * 2)), on=on)  # fmt: skip


def _heart(p: Pen) -> None:
    p.disc(7.6, 8.6, 5.1)
    p.disc(16.4, 8.6, 5.1)
    p.shape((2.95, 10.7), (12, 21), (21.05, 10.7), (17, 7), (12, 7.5), (7, 7))


def _gear(p: Pen) -> None:
    for k in range(8):
        a = k * math.pi / 4
        c, s = math.cos(a), math.sin(a)
        p.shape(
            *(
                (12 + c * r - s * w, 12 + s * r + c * w)
                for r, w in ((6, -2.5), (10.6, -1.8), (10.6, 1.8), (6, 2.5))
            )
        )
    p.disc(12, 12, 7.6)
    p.disc(12, 12, 3.3, on=False)


def _bag(p: Pen) -> None:
    p.ring(12, 7.6, 4.6, 2, 180, 360)
    p.box(3.5, 8, 17, 13, 3)
    p.box(8.4, 12.2, 7.2, 5, 1.2, on=False)
    p.box(9.8, 13.5, 4.4, 2.4, 0.6)


def _cart(p: Pen) -> None:
    p.line((2.2, 4), (5, 4), (7.6, 14.6), (18.4, 14.6), wide=2.2)
    p.shape((5.8, 6.4), (21.6, 6.4), (19.2, 13.2), (7.4, 13.2))
    p.disc(9, 19, 2.1)
    p.disc(17, 19, 2.1)


def _sword(p: Pen) -> None:
    p.shape((21.5, 2.5), (21, 7.2), (10.6, 17), (7, 13.4), (16.8, 3))
    p.line((4.6, 12.6), (11.4, 19.4), wide=2.6)
    p.line((3.4, 20.6), (7.6, 16.4), wide=3)


def _shield(p: Pen) -> None:
    p.shape(
        (12, 1.8),
        (20.6, 4.8),
        (20.2, 12.6),
        (17.4, 18),
        (12, 22.2),
        (6.6, 18),
        (3.8, 12.6),
        (3.4, 4.8),
    )
    p.shape((12, 5.2), (12, 18.4), (8.7, 15.6), (6.8, 12), (6.6, 7.2), on=False)


def _trophy(p: Pen) -> None:
    p.ring(6.4, 7.4, 4.2, 2, 90, 270)
    p.ring(17.6, 7.4, 4.2, 2, 270, 450)
    p.shape((5.6, 2.4), (18.4, 2.4), (17.6, 9.6), (14.6, 13.6), (9.4, 13.6), (6.4, 9.6))
    p.box(10.7, 12.6, 2.6, 5.4)
    p.box(6.6, 17.6, 10.8, 3.8, 1)


def _gift(p: Pen) -> None:
    p.ring(8.8, 5.2, 3.2, 1.9)
    p.ring(15.2, 5.2, 3.2, 1.9)
    p.box(2.6, 7.4, 18.8, 4.6, 1)
    p.box(4, 12.8, 16, 8.8, 1.2)
    p.box(11, 7.4, 2, 14.2, on=False)


def _bolt(p: Pen) -> None:
    p.shape((13.8, 1.6), (4.4, 13.4), (11, 13.4), (9.4, 22.4), (19.6, 9.6), (12.8, 9.6))


def _sound(p: Pen, on: bool) -> None:
    p.shape((2, 8.6), (6, 8.6), (11.4, 3.8), (11.4, 20.2), (6, 15.4), (2, 15.4))
    if on:
        p.ring(12, 12, 5.4, 2, -45, 45)
        p.ring(12, 12, 9.8, 2, -45, 45)
    else:
        p.line((15, 9), (21, 15), wide=2.2)
        p.line((21, 9), (15, 15), wide=2.2)


def _music(p: Pen) -> None:
    p.shape((8, 4.6), (20, 2), (20, 6.6), (8, 9.2))
    p.box(7.6, 5, 2.4, 13)
    p.box(17.8, 3, 2.2, 13)
    p.disc(6.6, 18.2, 3.5, high=2.9)
    p.disc(16.8, 16.2, 3.5, high=2.9)


def _person(p: Pen, x: float = 12, by: float = 1.0) -> None:
    p.disc(x, 7.4 * by + 7 * (1 - by), 4.6 * by)
    p.disc(x, 21.6, 8.6 * by, high=8 * by)
    p.box(0, 21.6, 24, 9, on=False)


def _friends(p: Pen) -> None:
    _person(p, 7.6, 0.72)
    _person(p, 16.4, 0.72)
    p.box(0, 21.6, 24, 3, on=False)


def _map(p: Pen) -> None:
    p.shape((2, 5.2), (8.2, 2.6), (8.2, 18.8), (2, 21.4))
    p.shape((9.3, 2.6), (14.7, 5.2), (14.7, 21.4), (9.3, 18.8))
    p.shape((15.8, 5.2), (22, 2.6), (22, 18.8), (15.8, 21.4))


def _scroll(p: Pen) -> None:
    p.box(5, 2.6, 14, 18.8, 2.6)
    p.box(2.4, 2.6, 5, 5, 2.4)
    p.box(16.6, 16.4, 5, 5, 2.4)
    for y in (8, 11.6, 15.2):
        p.line((8.6, y), (15.6, y), wide=1.5, on=False)


def _egg(p: Pen) -> None:
    p.shape(
        *(
            (12 + math.sin(a) * 7.6 * (1 - 0.16 * math.cos(a)), 12.4 - math.cos(a) * 9.8)
            for a in (k * math.pi / 32 for k in range(64))
        )
    )
    p.line((5, 13), (8.2, 10.8), (11, 13.4), (14.4, 10.8), (19, 13), wide=1.6, on=False)


def _paw(p: Pen) -> None:
    p.disc(12, 16, 5.4, high=4.8)
    for x, y, r in ((4.9, 11.2, 2.3), (9, 6, 2.5), (15, 6, 2.5), (19.1, 11.2, 2.3)):
        p.disc(x, y, r, high=r * 1.25)


def _trash(p: Pen) -> None:
    p.box(3.4, 4.6, 17.2, 2.8, 1)
    p.box(8.8, 2, 6.4, 3.4, 1)
    p.shape((5, 8.6), (19, 8.6), (17.8, 22), (6.2, 22))
    for x in (9.4, 14.6):
        p.line((x, 11.6), (x, 18.8), wide=1.6, on=False)


def _pencil(p: Pen) -> None:
    p.shape((3, 21), (4.4, 15.4), (15.4, 4.4), (19.6, 8.6), (8.6, 19.6))
    p.shape((16.6, 3.2), (18.2, 1.8), (22.2, 5.8), (20.8, 7.4))


def _lock(p: Pen, shut: bool) -> None:
    p.ring(12, 8, 5.4, 2.4, 180, 360)
    p.box(6.6, 7.8, 2.4, 4)
    if shut:
        p.box(15, 7.8, 2.4, 4)
    p.box(4, 10.6, 16, 11, 2.4)
    p.disc(12, 15.4, 1.8, on=False)
    p.box(11.2, 15.6, 1.6, 3.4, 0.6, on=False)


def _gem(p: Pen) -> None:
    p.shape((6.4, 3.4), (17.6, 3.4), (22.4, 9.4), (12, 21.6), (1.6, 9.4))
    p.line((2.6, 9.4), (21.4, 9.4), wide=1.1, on=False)
    p.line((12, 20), (8, 9.4), (10, 3.6), wide=1.1, on=False)
    p.line((12, 20), (16, 9.4), (14, 3.6), wide=1.1, on=False)


def _coin(p: Pen) -> None:
    p.disc(12, 12, 10.2)
    p.ring(12, 12, 8.1, 1.2)
    p.draw.arc(
        [4.6 * p.by, 4.6 * p.by, 19.4 * p.by, 19.4 * p.by], 0, 360, fill=0, width=round(1.2 * p.by)
    )
    _star(p, 12, 12.4, 5, on=False)


def _home(p: Pen) -> None:
    p.shape((12, 2), (23, 12), (20, 12), (20, 21.4), (4, 21.4), (4, 12), (1, 12))
    p.box(9.4, 13.6, 5.2, 8, 0.8, on=False)


def _clock(p: Pen) -> None:
    p.disc(12, 12, 10.2)
    p.line((12, 6.2), (12, 12), (16, 14.4), wide=2, on=False)


def _search(p: Pen) -> None:
    p.ring(10, 10, 7.8, 2.8)
    p.line((15.4, 15.4), (20.6, 20.6), wide=3.4)


def _spark(p: Pen) -> None:
    _star(p, 10, 13, 9.4, 4, 0.28)
    _star(p, 19, 5, 4.4, 4, 0.28)


def _skull(p: Pen) -> None:
    p.disc(12, 10, 8.8)
    p.box(7.4, 14, 9.2, 7.6, 1.6)
    p.disc(8.6, 10.6, 2.3, on=False)
    p.disc(15.4, 10.6, 2.3, on=False)
    p.shape((12, 13.2), (10.9, 15.6), (13.1, 15.6), on=False)
    for x in (10.4, 13.6):
        p.line((x, 18.6), (x, 21.6), wide=0.9, on=False)


def _potion(p: Pen) -> None:
    p.box(8.6, 1.8, 6.8, 2.8, 1)
    p.box(9.8, 4.2, 4.4, 5)
    p.disc(12, 14.8, 7.4)
    p.line((7.4, 13.4), (10, 14.4), (13.6, 12.6), (16.6, 13.4), wide=1.4, on=False)
    p.disc(13.6, 17.4, 1.1, on=False)


def _leaf(p: Pen) -> None:
    p.shape(
        *(
            (x, y)
            for x, y in ((4, 20), (3.4, 12), (8, 5), (21, 3), (19.6, 14.6), (13, 20.2), (6.6, 19))
        )
    )
    p.disc(11.4, 12.6, 6.8)
    p.curve((3, 21.6), (8, 15), (15.6, 8.6), wide=1.3, on=False)


def _fire(p: Pen) -> None:
    p.shape((12.6, 1.2), (17.4, 7.4), (19.6, 13.4), (4.4, 14), (6.2, 8.6), (8.6, 10.2))
    p.disc(12, 14.6, 7.7, high=7.6)
    p.shape((12.4, 11.4), (15.4, 16), (8.8, 16.4), on=False)
    p.disc(12.1, 17.2, 3.3, on=False)


def _chat(p: Pen) -> None:
    p.box(2, 3, 20, 14, 4)
    p.shape((6, 15), (6, 22), (13, 16))
    for x in (7.4, 12, 16.6):
        p.disc(x, 10, 1.4, on=False)


def _crown(p: Pen) -> None:
    p.shape((2.4, 7), (7.4, 11.6), (12, 3.4), (16.6, 11.6), (21.6, 7), (19.4, 18), (4.6, 18))
    p.box(4.6, 19, 14.8, 2.6, 0.8)
    for x, y in ((2.4, 6.4), (12, 3.2), (21.6, 6.4)):
        p.disc(x, y, 1.7)


def _bell(p: Pen) -> None:
    p.shape((6, 9), (18, 9), (18.6, 15), (21, 18.4), (3, 18.4), (5.4, 15))
    p.disc(12, 9, 6)
    p.disc(12, 3, 1.6)
    p.shape((9.2, 19.6), (14.8, 19.6), (12, 22.4))


def _camera(p: Pen) -> None:
    p.shape((7.6, 6), (9.4, 3), (14.6, 3), (16.4, 6))
    p.box(1.8, 5.6, 20.4, 14.8, 2.8)
    p.disc(12, 12.8, 4.9, on=False)
    p.disc(12, 12.8, 3)


ICONS: dict[str, Callable[[Pen], object]] = {
    "close": lambda p: (p.line((5.5, 5.5), (18.5, 18.5), wide=3.6), p.line((18.5, 5.5), (5.5, 18.5), wide=3.6)),
    "check": lambda p: p.line((4.2, 12.8), (9.6, 18.2), (19.8, 6.4), wide=3.8),
    "plus": lambda p: (p.line((12, 4.5), (12, 19.5), wide=3.6), p.line((4.5, 12), (19.5, 12), wide=3.6)),
    "minus": lambda p: p.line((4.5, 12), (19.5, 12), wide=3.6),
    "arrow_left": lambda p: p.line((15.6, 4.6), (8.2, 12), (15.6, 19.4), wide=3.6),
    "arrow_right": lambda p: p.line((8.4, 4.6), (15.8, 12), (8.4, 19.4), wide=3.6),
    "arrow_up": lambda p: p.line((4.6, 15.6), (12, 8.2), (19.4, 15.6), wide=3.6),
    "arrow_down": lambda p: p.line((4.6, 8.4), (12, 15.8), (19.4, 8.4), wide=3.6),
    "play": lambda p: p.shape((5.4, 2.8), (21, 12), (5.4, 21.2)),
    "pause": lambda p: (p.box(4.8, 3.4, 5.2, 17.2, 1.2), p.box(14, 3.4, 5.2, 17.2, 1.2)),
    "menu": lambda p: [p.line((4, y), (20, y), wide=2.8) for y in (6, 12, 18)],
    "settings": _gear, "home": _home, "heart": _heart, "star": lambda p: _star(p, 12, 12.8, 11.2, 5, 0.46), "coin": _coin, "gem": _gem,
    "lock": lambda p: _lock(p, True), "unlock": lambda p: _lock(p, False), "bag": _bag, "cart": _cart, "sword": _sword,
    "shield": _shield, "trophy": _trophy, "gift": _gift, "clock": _clock, "bolt": _bolt, "search": _search,
    "sound_on": lambda p: _sound(p, True), "sound_off": lambda p: _sound(p, False), "music": _music, "person": _person,
    "friends": _friends, "map": _map, "quest": _scroll, "egg": _egg, "paw": _paw, "trash": _trash, "edit": _pencil,
    "info": lambda p: (p.disc(12, 12, 10.2), p.disc(12, 7, 1.6, on=False), p.line((12, 11.2), (12, 17.2), wide=2.6, on=False)),
    "warning": lambda p: (p.line((12, 4.6), (21, 19.8), (3, 19.8), (12, 4.6), wide=2.6), p.shape((12, 4), (21.4, 20.4), (2.6, 20.4)), p.line((12, 9.4), (12, 14), wide=2.2, on=False), p.disc(12, 17.4, 1.3, on=False)),
    "sparkles": _spark, "skull": _skull, "potion": _potion, "leaf": _leaf, "fire": _fire, "chat": _chat, "crown": _crown,
    "bell": _bell, "camera": _camera,
}  # fmt: skip


def icon(name: str, size: int) -> Pixels:
    """A mask of the icon, ``size`` pixels wide."""
    pen = Pen(size)
    ICONS[name](pen)
    small = pen.image.resize((size, size), Image.Resampling.LANCZOS)
    return np.asarray(small, dtype=np.float64) / 255
