"""Heads of the ready-made people: eyes, mouths, beards, hair, ears and hats."""

from __future__ import annotations

import math
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any, Callable, Iterator

from mathutils import Matrix, Vector

from blender_runtime.commands import _skeletons
from blender_runtime.commands._shapes import Builder, Weights, shade

WHITE, INK = (0.95, 0.95, 0.95, 1), (0.03, 0.025, 0.035, 1)
GOLD, WOOD, LEATHER = (0.90, 0.60, 0.13, 1), (0.30, 0.16, 0.07, 1), (0.26, 0.12, 0.05, 1)
ON_HEAD: Weights = {"Head": 1.0}


@dataclass
class Body:
    """The measures that everything worn has to know. ``h`` is the height of an ordinary body."""

    b: Builder
    p: dict[str, Any]
    bones: _skeletons.Bones
    h: float
    head: float
    middle: Vector
    size: Vector
    r: float
    arm: float
    leg: float
    hip: float
    shoulder: float
    sides: int

    @property
    def colors(self) -> dict[str, Any]:
        return self.p["colors"]

    @property
    def blocky(self) -> bool:
        return self.p["style"] != "rounded"

    @property
    def under_hat(self) -> bool:
        return self.p["headwear"] in FLATTENS

    def at(self, x: float, z: float, out: float = 0.0) -> Vector:
        """A point on the face. ``x`` and ``z`` go from -1 to 1, ``out`` is in head heights."""
        y = 0.95 if self.blocky else math.sqrt(max(0.0, 1 - x * x - z * z))
        return self.middle + Vector(
            (x * self.size.x, -y * self.size.y - out * self.head, z * self.size.z)
        )

    def on(self, x: float, y: float, z: float) -> Vector:
        """A point by the head's own half sizes."""
        return self.middle + Vector((x * self.size.x, y * self.size.y, z * self.size.z))


@contextmanager
def placed(b: Builder, matrix: Matrix, weights: Weights | None = None) -> Iterator[None]:
    """What is built inside is made around the origin and then put in its place."""
    before = len(b.bm.verts)
    yield
    for vert in list(b.bm.verts)[before:]:
        vert.co = matrix @ vert.co
        b.weigh(vert, weights)


def line(
    b: Builder, points: list[Any], sizes: list[float], color: Any, weights: Weights | None = None,
    *, flat: float = 1.0, sides: int = 6, up: Any = (0, 1, 0), **look: Any,
) -> None:  # fmt: skip
    """A rope through ``points`` with a thickness at each. ``flat`` below 1 makes it a ribbon."""
    rings = [(Vector(p), s, s * flat, weights) for p, s in zip(points, sizes, strict=True)]
    b.tube(rings, color, sides=sides, up=up, **look)


def spike(b: Builder, base: Any, tip: Any, wide: float, color: Any, weights: Weights | None, *,
          bend: Any = (0, 0, 0), flat: float = 1.0, **look: Any) -> None:  # fmt: skip
    """A lock, a horn or a tooth: thick at the base, a point at the tip."""
    base, tip = Vector(base), Vector(tip)
    along = (tip - base).normalized()
    up = (1, 0, 0) if abs(along.y) > 0.9 else (0, 1, 0)
    points = [base, base.lerp(tip, 0.55) + Vector(bend), tip]
    line(b, points, [wide, wide * 0.72, wide * 0.06], color, weights, flat=flat, up=up, **look)


# --- eyes, mouth, nose ----------------------------------------------------------------------------


def _eyes(o: Body) -> None:
    kind, u, b = o.p["eyes"], o.head, o.b
    if kind == "none":
        return
    iris, flat = o.colors["eyes"], 0.35 if o.blocky else 0.55

    def disc(at: Vector, wide: float, high: float, out: float, color: Any, detail: int = 2) -> None:
        b.ball(at - Vector((0, out * u, 0)), (wide * u, 0.022 * u * flat, high * u), color,
               detail=detail, weights=ON_HEAD, roughness=0.25)  # fmt: skip

    if kind == "visor":
        points = [o.at(x, 0.05, -0.01) for x in (-0.92, -0.6, 0, 0.6, 0.92)]
        line(b, points, [0.11 * u] * 5, INK, ON_HEAD, sides=8, up=(0, 0, 1), roughness=0.15)
        points = [o.at(x, 0.05, 0.075) for x in (-0.62, -0.35, 0, 0.35, 0.62)]
        line(b, points, [0.035 * u] * 5, iris, ON_HEAD, up=(0, 0, 1), roughness=0.2)
        return
    apart = 0.40 if kind in ("dots", "happy") else 0.44
    for sign in (1, -1):
        eye = o.at(sign * apart, 0.02)
        if kind == "dots":
            b.ball(
                eye, (0.052 * u, 0.052 * u * flat, 0.080 * u), INK, weights=ON_HEAD, roughness=0.25
            )
            b.ball(eye + Vector((0.018, -0.052 * flat, 0.030)) * u, (0.016 * u,) * 3, WHITE, detail=1,
                   weights=ON_HEAD, roughness=0.3)  # fmt: skip
        elif kind == "happy":
            points = [o.at(sign * apart + x, 0.02 + z, 0.004) for x, z in ((-0.17, -0.06), (-0.09, 0.07), (0, 0.11), (0.09, 0.07), (0.17, -0.06))]  # fmt: skip
            line(b, points, [0.010 * u, 0.018 * u, 0.020 * u, 0.018 * u, 0.010 * u], INK, ON_HEAD)
        elif kind == "glow":
            inner, outer = o.at(sign * 0.20, -0.02, 0.004), o.at(sign * 0.62, 0.14, 0.004)
            line(b, [inner, inner.lerp(outer, 0.5), outer], [0.02 * u, 0.042 * u, 0.01 * u], iris,
                 ON_HEAD, flat=0.5, roughness=0.1)  # fmt: skip
        else:
            wide, high = {"round": (0.090, 0.098), "anime": (0.092, 0.135), "sleepy": (0.092, 0.095)}[kind]  # fmt: skip
            if kind == "anime":
                disc(eye + Vector((0, 0, 0.008 * u)), wide + 0.012, high + 0.010, 0.000, INK)
            disc(eye, wide, high, 0.008, WHITE, 3)
            low = eye + Vector((-sign * 0.012 * u, 0, (-0.014 if kind == "anime" else 0) * u))
            disc(low, wide * 0.68, high * 0.74, 0.017, iris, 3)
            disc(low, wide * 0.36, high * 0.42, 0.024, INK)
            disc(low + Vector((0.026, 0, 0.036)) * u, 0.018, 0.022, 0.030, WHITE, 1)
            if kind == "sleepy":
                lid = b.ball(eye - Vector((0, 0.012 * u, 0)), (wide * 1.12 * u, 0.045 * u, high * 1.12 * u), shade(o.colors["skin"], -0.12), detail=3, weights=ON_HEAD)  # fmt: skip
                for vert in lid:
                    vert.co.z = max(vert.co.z, eye.z + 0.008 * u)
    brows = o.p["brows"]
    if brows != "none":
        color = o.colors["hair"] if o.p["hair"] != "none" else shade(o.colors["skin"], -0.55)
        inner, outer = {"flat": (0.36, 0.38), "angry": (0.22, 0.42), "worried": (0.46, 0.32), "thick": (0.34, 0.38)}[brows]  # fmt: skip
        thick = 0.030 if brows == "thick" else 0.018
        for sign in (1, -1):
            points = [o.at(sign * x, z, 0.010) for x, z in ((0.18, inner), (0.42, (inner + outer) / 2 + 0.03), (0.66, outer))]  # fmt: skip
            line(b, points, [thick * u, thick * 1.1 * u, thick * 0.4 * u], color, ON_HEAD)


def _mouth(o: Body) -> None:
    kind, u, b = o.p["mouth"], o.head, o.b
    red, z = (0.42, 0.07, 0.07, 1), -0.42
    if o.p["nose"] == "snout":
        return  # the muzzle has one
    if kind in ("smile", "frown", "line", "fangs"):
        curve = {"smile": 0.10, "frown": -0.09, "line": 0.0, "fangs": 0.04}[kind]
        points = [o.at(x, z + curve * (x / 0.26) ** 2, 0.002) for x in (-0.26, -0.14, 0, 0.14, 0.26)]  # fmt: skip
        line(b, points, [0.006 * u, 0.012 * u, 0.013 * u, 0.012 * u, 0.006 * u], red, ON_HEAD)
        if kind == "fangs":
            for sign in (1, -1):
                top = o.at(sign * 0.15, z + 0.02, 0.006)
                spike(b, top, top - Vector((0, 0, 0.075 * u)), 0.020 * u, WHITE, ON_HEAD)
    elif kind in ("grin", "open"):
        mouth = b.ball(o.at(0, z + 0.05, -0.012), (0.125 * u, 0.035 * u, 0.115 * u), (0.16, 0.02, 0.03, 1),
                       detail=3, weights=ON_HEAD)  # fmt: skip
        top = o.middle.z + (z + 0.06) * o.size.z
        for vert in mouth:
            vert.co.z = min(vert.co.z, top)
        b.box(o.at(0, z + 0.03, 0.014), (0.17 * u, 0.018 * u, 0.026 * u), WHITE, weights=ON_HEAD, roughness=0.3)  # fmt: skip
        if kind == "open":
            b.ball(o.at(0, z - 0.13, 0.010), (0.062 * u, 0.02 * u, 0.030 * u), (0.75, 0.20, 0.22, 1), weights=ON_HEAD)  # fmt: skip


def _nose(o: Body) -> None:
    kind, u, b, skin = o.p["nose"], o.head, o.b, o.colors["skin"]
    if kind == "small":
        b.ball(o.at(0, -0.16, 0.004), (0.026 * u, 0.026 * u, 0.024 * u), shade(skin, -0.08), weights=ON_HEAD)  # fmt: skip
    elif kind == "big":
        b.ball(o.at(0, -0.15, 0.020), (0.055 * u, 0.060 * u, 0.065 * u), shade(skin, -0.08), weights=ON_HEAD)  # fmt: skip
    elif kind == "snout":
        pale = o.colors["accent"]
        muzzle = o.at(0, -0.30, 0.02)
        b.ball(muzzle, (0.150 * u, 0.150 * u, 0.110 * u), pale, detail=3, weights=ON_HEAD)
        tip = muzzle + Vector((0, -0.145, 0.045)) * u
        b.ball(tip, (0.045 * u, 0.030 * u, 0.032 * u), INK, weights=ON_HEAD, roughness=0.25)
        for sign in (1, -1):
            points = [muzzle + Vector(v) * u for v in ((0, -0.152, 0.0), (sign * 0.030, -0.146, -0.034), (sign * 0.075, -0.125, -0.030))]  # fmt: skip
            line(b, points, [0.007 * u] * 3, INK, ON_HEAD)


def rosy(skin: Any) -> tuple[float, float, float, float]:
    """The skin's own colour with more blood in it: it suits every skin."""
    r, g, b = (
        part + (goal - part) * 0.45 for part, goal in zip(skin, (0.95, 0.16, 0.18), strict=False)
    )
    return (r, g, b, 1.0)


def _marks(o: Body) -> None:
    u, b, marks = o.head, o.b, o.p["marks"]
    for sign in (1, -1):
        if "blush" in marks:
            b.ball(o.at(sign * 0.60, -0.22, -0.006), (0.060 * u, 0.012 * u, 0.034 * u), rosy(o.colors["skin"]), weights=ON_HEAD)  # fmt: skip
        if "freckles" in marks:
            for x, z in ((0.42, -0.16), (0.54, -0.21), (0.48, -0.27)):
                b.ball(o.at(sign * x, z, 0.0), (0.011 * u,) * 3, shade(o.colors["skin"], -0.4), detail=1, weights=ON_HEAD)  # fmt: skip
        if "war_paint" in marks:
            for z in (-0.17, -0.30):
                line(b, [o.at(sign * 0.36, z, 0), o.at(sign * 0.70, z + 0.05, 0)], [0.018 * u] * 2, o.colors["accent"], ON_HEAD, flat=0.5)  # fmt: skip
    if "scar" in marks:
        points = [o.at(0.40, 0.44, 0.012), o.at(0.46, 0.05, 0.034), o.at(0.44, -0.30, 0.006)]
        line(b, points, [0.006 * u, 0.012 * u, 0.006 * u], shade(o.colors["skin"], -0.35), ON_HEAD)
    if "stitches" in marks:
        line(b, [o.at(-0.60, 0.50, 0), o.at(-0.20, 0.56, 0)], [0.008 * u] * 2, INK, ON_HEAD)
        for x in (-0.52, -0.40, -0.28):
            line(b, [o.at(x, 0.47, 0.004), o.at(x, 0.59, 0.004)], [0.006 * u] * 2, INK, ON_HEAD)


def _beard(o: Body) -> None:
    kind, u, b, color = o.p["beard"], o.head, o.b, o.colors["hair"]
    if kind in ("moustache", "full", "long"):
        for sign in (1, -1):
            points = [o.at(0, -0.27, 0.022), o.at(sign * 0.16, -0.30, 0.026), o.at(sign * 0.36, -0.36, 0.010)]  # fmt: skip
            line(b, points, [0.026 * u, 0.034 * u, 0.005 * u], color, ON_HEAD)
    if kind == "goatee":
        spike(b, o.at(0, -0.60, -0.02), o.at(0, -0.78, 0.0) - Vector((0, 0.03, 0.10)) * u, 0.055 * u, color, ON_HEAD)  # fmt: skip
    if kind in ("full", "long"):
        # The lower part of a shell around the head, open where the mouth is.
        shell = b.ball(
            o.middle, o.size * (0.99 if o.blocky else 1.055), color, detail=3, weights=ON_HEAD
        )
        for vert in shell:
            x = (vert.co.x - o.middle.x) / o.size.x
            back = vert.co.y > o.middle.y
            top = -0.50 + 0.42 * min(1.0, abs(x) / 0.62) ** 2
            vert.co.z = min(vert.co.z, o.middle.z + (-0.55 if back else top) * o.size.z)
        low = 0.95 if kind == "long" else 0.26
        chin = o.on(0, -0.66, -0.72)
        line(b, [chin, chin + Vector((0, -0.10, -low * 0.5)) * u, chin + Vector((0, -0.03, -low)) * u],
             [0.24 * u, (0.19 if kind == "long" else 0.13) * u, 0.02 * u], color, ON_HEAD, flat=0.55, sides=10)  # fmt: skip


# --- hair -----------------------------------------------------------------------------------------


def _cap(o: Body, front: float, back: float, grow: float = 1.09) -> None:
    """Hair close to the head. It ends at ``front`` above the face and at ``back`` in the neck."""
    color = o.colors["hair"]
    if o.blocky:
        if not o.under_hat:
            o.b.box(o.on(0, 0.03, 0.80), (o.size.x * 2.05, o.size.y * 2.05, o.size.z * 0.60), color, weights=ON_HEAD)  # fmt: skip
        low = (0.5 + back) / 2
        o.b.box(o.on(0, 0.82, low), (o.size.x * 2.05, o.size.y * 0.5, o.size.z * (0.5 - back)), color, weights=ON_HEAD)  # fmt: skip
        return
    cap = o.b.ball(o.on(0, 0.05, 0.08), o.size * grow, color, detail=3, weights=ON_HEAD)
    for vert in cap:
        part = (vert.co.y - o.middle.y + 0.35 * o.size.y) / (0.75 * o.size.y)
        part = max(0.0, min(1.0, part))
        edge = front + (back - front) * part * part * (3 - 2 * part)
        vert.co.z = max(vert.co.z, o.middle.z + edge * o.size.z)


def _fringe(o: Body, low: float = 0.34, count: int = 5, side: float = 0.0) -> None:
    """Locks that fall into the forehead; ``side`` combs them over."""
    if o.blocky and o.under_hat:
        return
    for index in range(count):
        x = (index / (count - 1) - 0.5) * 1.30
        base, tip = o.at(x * 0.80, 0.78 - abs(x) * 0.25, 0.0), o.at(x * 0.98 + side, low + abs(x) * -0.12, 0.020)  # fmt: skip
        spike(o.b, base, tip, 0.105 * o.head, o.colors["hair"], ON_HEAD,
              bend=(0, -0.045 * o.head, 0.01 * o.head), flat=0.62)  # fmt: skip


def _short(o: Body) -> None:
    _cap(o, 0.46, -0.30)
    _fringe(o)


def _spiky(o: Body) -> None:
    _cap(o, 0.46, -0.30)
    _fringe(o, 0.30, 5, 0.06)
    for ring, (up, count, long) in enumerate(((1.25, 5, 0.42), (0.75, 8, 0.40), (0.25, 7, 0.34))):
        for index in range(count):
            turn = 2 * math.pi * (index + 0.5 * ring) / count
            if up < 0.5 and math.sin(turn) < 0.1:
                continue  # not over the face
            way = Vector((math.cos(turn), math.sin(turn), 0)) * math.cos(up) + Vector((0, 0, math.sin(up)))  # fmt: skip
            root = o.on(way.x * 0.92, way.y * 0.92, way.z * 0.92)
            spike(o.b, root, root + (way + Vector((0, 0.35, 0.25))) * long * o.head, 0.13 * o.head,
                  o.colors["hair"], ON_HEAD, flat=0.7)  # fmt: skip


def _bob(o: Body) -> None:
    _cap(o, 0.44, -0.55, 1.12)
    _fringe(o, 0.24, 6)
    for sign in (1, -1):
        points = [o.on(sign * 0.92, -0.10, 0.45), o.on(sign * 1.10, -0.08, -0.15), o.on(sign * 0.96, -0.22, -0.82)]  # fmt: skip
        line(o.b, points, [0.16 * o.head, 0.17 * o.head, 0.06 * o.head], o.colors["hair"], ON_HEAD, flat=1.0, sides=8)  # fmt: skip


def _long(o: Body) -> None:
    _cap(o, 0.44, -0.40, 1.11)
    _fringe(o, 0.26, 5, 0.08)
    u = o.head
    points = [o.on(0, 0.62, 0.20), o.on(0, 0.95, -0.70), o.on(0, 0.92, -1.75), o.on(0, 0.70, -2.35)]
    line(o.b, points, [0.38 * u, 0.40 * u, 0.32 * u, 0.06 * u], o.colors["hair"], ON_HEAD, flat=0.36, sides=12)  # fmt: skip
    for sign in (1, -1):
        points = [o.on(sign * 0.94, -0.12, 0.40), o.on(sign * 1.08, -0.18, -0.50), o.on(sign * 0.90, -0.30, -1.45)]  # fmt: skip
        line(o.b, points, [0.10 * u, 0.11 * u, 0.012 * u], o.colors["hair"], ON_HEAD)


def _tail_of_hair(o: Body, root: Vector, way: Vector, long: float, wide: float) -> None:
    u = o.head
    tie = root + way * 0.05 * u
    o.b.ball(tie, (wide * 0.62 * u,) * 3, o.colors["accent"], weights=ON_HEAD)
    out = root + way * 0.26 * u
    points = [root, out, out + Vector((way.x * 0.10, way.y * 0.12, -long * 0.45)) * u,
              out + Vector((way.x * 0.02, way.y * 0.02, -long)) * u]  # fmt: skip
    line(o.b, points, [wide * 0.5 * u, wide * u, wide * 0.95 * u, 0.012 * u], o.colors["hair"], ON_HEAD, sides=8)  # fmt: skip


def _ponytail(o: Body) -> None:
    _cap(o, 0.46, -0.45)
    _fringe(o, 0.32, 5, 0.12)
    _tail_of_hair(o, o.on(0, 0.95, 0.42), Vector((0, 0.94, 0.34)), 0.95, 0.15)


def _twin_tails(o: Body) -> None:
    _cap(o, 0.44, -0.45)
    _fringe(o, 0.24, 6)
    for sign in (1, -1):
        _tail_of_hair(o, o.on(sign * 0.88, 0.25, 0.48), Vector((sign * 0.95, 0.12, 0.28)), 1.0, 0.14)  # fmt: skip


def _bun(o: Body) -> None:
    _cap(o, 0.46, -0.45)
    _fringe(o, 0.34, 5, 0.14)
    o.b.ball(o.on(0, 0.62, 1.05), (0.20 * o.head,) * 3, o.colors["hair"], detail=3, weights=ON_HEAD)
    o.b.ball(o.on(0, 0.50, 0.90), (0.15 * o.head, 0.15 * o.head, 0.07 * o.head), o.colors["accent"], weights=ON_HEAD)  # fmt: skip


def _mohawk(o: Body) -> None:
    for index in range(7):
        turn = math.radians(-38 + index * 26)
        way = Vector((0, math.sin(turn), math.cos(turn)))
        root = o.on(0, way.y * 0.92, way.z * 0.92)
        spike(o.b, root, root + (way + Vector((0, 0.25, 0))) * 0.40 * o.head, 0.15 * o.head, o.colors["hair"], ON_HEAD, flat=0.45 if abs(way.y) < 0.9 else 1.0)  # fmt: skip


def _afro(o: Body) -> None:
    ball = o.b.ball(o.on(0, 0.22, 0.40), o.size * 1.42, o.colors["hair"], detail=4, rough=0.10, weights=ON_HEAD)  # fmt: skip
    for vert in ball:  # open in front of the face
        if vert.co.y < o.middle.y - 0.25 * o.size.y and vert.co.z < o.middle.z + 0.50 * o.size.z:
            vert.co.y = o.middle.y - 0.25 * o.size.y


def _curly(o: Body) -> None:
    _cap(o, 0.46, -0.35)
    count = 0
    for z in (0.95, 0.68, 0.36, 0.0, -0.32):
        around = max(3, round(11 * math.sqrt(max(0.05, 1 - z * z))))
        for index in range(around):
            turn = 2 * math.pi * (index + (count % 2) / 2) / around
            x, y = math.cos(turn), math.sin(turn)
            count += 1
            if (y < -0.35 and z < 0.5) or (y < 0.0 and z < -0.1):
                continue
            wide = math.sqrt(max(0.05, 1 - z * z))
            size = (0.130 + 0.022 * ((count * 7) % 5) / 4) * o.head
            o.b.ball(o.on(x * wide * 1.04, y * wide * 1.04, z * 1.06), (size,) * 3, o.colors["hair"], weights=ON_HEAD)  # fmt: skip


def _braids(o: Body) -> None:
    _cap(o, 0.46, -0.45)
    _fringe(o, 0.34, 5, 0.0)
    u = o.head
    for sign in (1, -1):
        for index in range(6):
            place = o.on(sign * 0.98, 0.05, -0.30) + Vector((sign * 0.02, -0.012 * index, -0.125 * index)) * u  # fmt: skip
            wide = (0.088 - 0.006 * index) * u
            o.b.ball(place, (wide, wide * 0.9, wide * 0.95), o.colors["hair"], weights=ON_HEAD)
        end = o.on(sign * 0.98, 0.05, -0.30) + Vector((sign * 0.02, -0.075, -0.70)) * u
        o.b.ball(end, (0.045 * u,) * 3, o.colors["accent"], weights=ON_HEAD)
        spike(o.b, end, end - Vector((0, 0, 0.13 * u)), 0.045 * u, o.colors["hair"], ON_HEAD)


HAIR: dict[str, Callable[[Body], None]] = {
    "short": _short, "spiky": _spiky, "bob": _bob, "long": _long, "ponytail": _ponytail,
    "twin_tails": _twin_tails, "bun": _bun, "mohawk": _mohawk, "afro": _afro, "curly": _curly,
    "braids": _braids,
}  # fmt: skip


# --- ears and horns -------------------------------------------------------------------------------


def _ears(o: Body) -> None:
    kind, u, b, skin = o.p["ears"], o.head, o.b, o.colors["skin"]
    pink = shade((0.85, 0.42, 0.40, 1), 0.1)
    for sign in (1, -1):
        if kind == "human":
            b.ball(o.on(sign * 1.0, 0, -0.02), (0.05 * u, 0.08 * u, 0.10 * u), skin, weights=ON_HEAD)  # fmt: skip
        elif kind == "elf":
            root = o.on(sign * 0.94, 0.02, -0.02)
            spike(b, root, root + Vector((sign * 0.34, 0.12, 0.16)) * u, 0.085 * u, skin, ON_HEAD, flat=0.5)  # fmt: skip
        elif kind in ("pointy", "long", "floppy"):
            root = o.on(sign * 0.55, 0.08, 0.78)
            tip = {"pointy": (sign * 0.13, 0.02, 0.36), "long": (sign * 0.09, 0.05, 0.86), "floppy": (sign * 0.36, 0.0, -0.32)}[kind]  # fmt: skip
            wide = {"pointy": 0.15, "long": 0.105, "floppy": 0.13}[kind]
            fur = o.colors["hair"]
            end = root + Vector(tip) * u
            bend = {"pointy": (0, 0, 0), "long": (sign * 0.04 * u, 0, 0), "floppy": (sign * 0.10 * u, 0, 0.10 * u)}[kind]  # fmt: skip
            blunt = 0.35 if kind != "pointy" else 0.06
            points = [root, root.lerp(end, 0.55) + Vector(bend), end]
            line(b, points, [wide * u, wide * 0.92 * u, wide * blunt * u], fur, ON_HEAD, flat=0.42, sides=8)  # fmt: skip
            if kind != "floppy":
                shift = Vector((0, -wide * 0.30 * u, 0))
                inner = [p.lerp(points[1], 0.22) + shift for p in points]
                line(b, inner, [wide * 0.58 * u, wide * 0.55 * u, wide * 0.05 * u], pink, ON_HEAD, flat=0.3, sides=8)  # fmt: skip
        elif kind == "round":
            place = o.on(sign * 0.68, 0.08, 0.86)
            b.ball(place, (0.15 * u, 0.06 * u, 0.15 * u), o.colors["hair"], detail=3, weights=ON_HEAD)  # fmt: skip
            b.ball(place - Vector((0, 0.035 * u, 0.01 * u)), (0.09 * u, 0.04 * u, 0.09 * u), pink, weights=ON_HEAD)  # fmt: skip


def horns(b: Builder, kind: str, middle: Vector, size: Vector, u: float, color: Any) -> None:
    """For people and animals: ``size`` is half the head, ``u`` its height."""

    def at(x: float, y: float, z: float) -> Vector:
        return middle + Vector((x * size.x, y * size.y, z * size.z))

    if kind == "unicorn":
        root = at(0, -0.62, 0.72)
        spike(b, root, root + Vector((0, -0.24, 0.52)) * u, 0.062 * u, color, ON_HEAD, roughness=0.35)  # fmt: skip
        return
    for sign in (1, -1):
        root = at(sign * 0.48, -0.30, 0.80)
        if kind == "small":
            spike(b, root, root + Vector((sign * 0.05, -0.04, 0.22)) * u, 0.060 * u, color, ON_HEAD, roughness=0.4)  # fmt: skip
        elif kind == "curved":
            points = [root + Vector(v) * u for v in ((0, 0, 0), (sign * 0.13, -0.02, 0.17), (sign * 0.17, -0.10, 0.34), (sign * 0.08, -0.20, 0.48))]  # fmt: skip
            line(b, points, [0.070 * u, 0.058 * u, 0.036 * u, 0.006 * u], color, ON_HEAD, sides=8, roughness=0.4)  # fmt: skip
        elif kind == "ram":
            points, wide = [], []
            for step in range(9):
                turn = math.radians(70 - step * 42)
                far = (0.19 - step * 0.012) * u
                points.append(at(sign * 0.80, 0.05, 0.52) + Vector((sign * 0.026 * step * u, -math.cos(turn) * far, math.sin(turn) * far)))  # fmt: skip
                wide.append((0.085 - step * 0.0095) * u)
            line(b, points, wide, color, ON_HEAD, sides=8, up=(1, 0, 0), roughness=0.5)
        elif kind == "antlers":
            points = [root + Vector(v) * u for v in ((0, 0, 0), (sign * 0.16, 0.05, 0.22), (sign * 0.32, 0.02, 0.44), (sign * 0.30, -0.04, 0.72))]  # fmt: skip
            line(b, points, [0.040 * u, 0.034 * u, 0.028 * u, 0.006 * u], color, ON_HEAD, roughness=0.6)  # fmt: skip
            for start, way in ((points[1], (sign * 0.02, -0.20, 0.14)), (points[2], (sign * 0.20, -0.08, 0.18)), (points[2], (-sign * 0.02, -0.16, 0.14))):  # fmt: skip
                spike(b, start, start + Vector(way) * u, 0.026 * u, color, ON_HEAD, roughness=0.6)


# --- hats -----------------------------------------------------------------------------------------


def _squared(o: Body, verts: Any, deep: bool = False) -> None:
    """Round things take the shape of a square head: circles become squares, and with ``deep`` a
    ball becomes a rounded block."""
    if not o.blocky:
        return
    for vert in verts:
        x, y, z = ((vert.co[i] - o.middle[i]) / o.size[i] for i in range(3))
        grow = math.hypot(x, y) / max(abs(x), abs(y), 1e-6)
        x, y, wide = x * grow, y * grow, max(abs(x * grow), abs(y * grow))
        if deep:
            more = min(1.35, math.hypot(wide, z) / max(wide, abs(z), 1e-6))
            x, y, z = x * more, y * more, z * more
        vert.co = o.on(x, y, z)


def _band(o: Body, z: float, grow: float, high: float, color: Any, **look: Any) -> None:
    """A ring around the head at height ``z``."""
    wide = grow * (0.92 if o.blocky else math.sqrt(max(0.05, 1 - z * z)))
    points = [o.on(0, 0, z) - Vector((0, 0, high / 2)), o.on(0, 0, z) + Vector((0, 0, high / 2))]
    ring = o.b.tube([(p, o.size.x * wide, o.size.y * wide, ON_HEAD) for p in points], color,
                    sides=20, smooth=not o.blocky, **look)  # fmt: skip
    _squared(o, ring)


def _dome(o: Body, low: float, grow: float, color: Any, back: float | None = None, **look: Any) -> None:  # fmt: skip
    """The upper part of a shell: caps, helmets."""
    shell = o.b.ball(o.on(0, 0.02, 0.04), o.size * grow, color, detail=3, weights=ON_HEAD, **look)
    _squared(o, shell, True)
    for vert in shell:
        edge = low if back is None or vert.co.y < o.middle.y - 0.1 * o.size.y else back
        vert.co.z = max(vert.co.z, o.middle.z + edge * o.size.z)


def _disc(o: Body, z: float, wide: float, thick: float, color: Any, curl: float = 0.0) -> None:
    ring = o.b.tube(
        [(o.on(0, 0, z) + Vector((0, 0, s * thick * o.head)), o.size.x * w, o.size.y * w, ON_HEAD)
         for s, w in ((-0.5, wide * 0.98), (0, wide), (0.5, wide * 0.98))], color, sides=22,
    )  # fmt: skip
    _squared(o, ring)
    for vert in ring:
        vert.co.z += curl * o.head * abs((vert.co.x - o.middle.x) / (o.size.x * wide)) ** 2


def _stack(o: Body, rings: list[tuple[float, float, float]], color: Any, sides: int = 20, **look: Any) -> None:  # fmt: skip
    """(height in head halves, width, shift back)"""
    if o.blocky:  # a square head needs room up to its top
        rings = [(z, max(w, 1.06) if z <= 1.1 else w, y) for z, w, y in rings]
    _squared(o, o.b.tube([(o.on(0, y, z), o.size.x * w, o.size.y * w, ON_HEAD) for z, w, y in rings], color, sides=sides, **look))  # fmt: skip


def _hat(o: Body) -> None:
    kind, u, b = o.p["headwear"], o.head, o.b
    main, metal = o.colors["accent"], o.colors["metal"]
    dark = shade(main, -0.35)
    if kind == "cap":
        _dome(o, 0.40, 1.16, main)
        b.tube([(o.on(0, -0.95, 0.46), 0.33 * u, 0.012 * u, ON_HEAD), (o.on(0, -1.75, 0.38), 0.27 * u, 0.012 * u, ON_HEAD)], dark, sides=12, up=(0, 0, 1))  # fmt: skip
        b.ball(o.on(0, 0.02, 1.20), (0.03 * u,) * 3, dark, detail=1, weights=ON_HEAD)
    elif kind == "beanie":
        _dome(o, 0.45, 1.17, main)
        _band(o, 0.46, 1.36, 0.13 * u, dark)
        b.ball(o.on(0, 0.02, 1.28), (0.10 * u,) * 3, WHITE, rough=0.15, weights=ON_HEAD)
    elif kind == "wizard":
        _disc(o, 0.52, 1.95, 0.04, main, 0.06)
        _stack(o, [(0.52, 1.06, 0), (1.00, 0.86, 0.02), (1.75, 0.50, 0.12), (2.35, 0.24, 0.42), (2.62, 0.03, 0.85)], main)  # fmt: skip
        _stack(o, [(0.58, 1.09, 0), (0.80, 1.01, 0.0)], o.colors["metal"])
    elif kind == "witch":
        _disc(o, 0.52, 2.05, 0.03, INK, -0.05)
        _stack(o, [(0.52, 1.05, 0), (1.05, 0.80, 0), (1.90, 0.36, 0.05), (2.50, 0.03, 0.40)], INK)
        _stack(o, [(0.58, 1.08, 0), (0.80, 0.99, 0)], main)
    elif kind == "crown":
        _band(o, 0.62, 1.34, 0.13 * u, GOLD, roughness=0.25, metallic=1.0)
        for index in range(8):
            turn = 2 * math.pi * (index + 0.5) / 8
            root = o.on(math.cos(turn) * 1.0, math.sin(turn) * 1.0, 0.70)
            if o.blocky:
                root = o.on(
                    *(max(-1.12, min(1.12, 1.6 * f(turn))) for f in (math.cos, math.sin)), 0.70
                )
            spike(b, root, root + Vector((math.cos(turn) * 0.03, math.sin(turn) * 0.03, 0.17)) * u, 0.072 * u, GOLD, ON_HEAD, flat=0.45, roughness=0.25, metallic=1.0)  # fmt: skip
        b.ball(o.on(0, -1.08, 0.64), (0.040 * u, 0.025 * u, 0.045 * u), (0.75, 0.04, 0.10, 1), weights=ON_HEAD, roughness=0.15)  # fmt: skip
    elif kind == "straw":
        straw = (0.80, 0.58, 0.24, 1)
        _disc(o, 0.50, 1.90, 0.04, straw, 0.03)
        _stack(o, [(0.50, 1.06, 0), (0.95, 0.98, 0), (1.18, 0.72, 0)], straw)
        _stack(o, [(0.56, 1.09, 0), (0.72, 1.06, 0)], main)
    elif kind == "cowboy":
        _disc(o, 0.50, 1.95, 0.04, LEATHER, 0.28)
        _stack(o, [(0.50, 1.04, 0), (1.05, 0.90, 0), (1.32, 0.66, 0)], LEATHER)
        _stack(o, [(0.56, 1.07, 0), (0.70, 1.04, 0)], main)
    elif kind == "top_hat":
        _disc(o, 0.52, 1.55, 0.035, INK, 0.05)
        _stack(o, [(0.52, 0.98, 0), (1.10, 0.90, 0), (1.95, 1.02, 0)], INK, roughness=0.4)
        _stack(o, [(0.57, 1.00, 0), (0.80, 0.97, 0)], main)
    elif kind == "chef":
        _stack(o, [(0.42, 1.12, 0), (0.95, 1.06, 0)], WHITE)
        for index in range(6):
            turn = 2 * math.pi * index / 6
            b.ball(o.on(math.cos(turn) * 0.68, math.sin(turn) * 0.68, 1.22), (0.25 * u,) * 3, WHITE, weights=ON_HEAD)  # fmt: skip
        b.ball(o.on(0, 0, 1.42), (0.28 * u,) * 3, WHITE, weights=ON_HEAD)
    elif kind == "pirate":
        _dome(o, 0.45, 1.14, INK)
        for sign in (1, -1):  # the brim is folded up in front and behind
            points = [o.on(x, sign * (1.28 - 0.62 * abs(x) ** 2), 0.62 + 0.42 * (1 - abs(x) ** 1.5)) for x in (-1.45, -0.8, 0, 0.8, 1.45)]  # fmt: skip
            line(b, points, [0.03 * u, 0.15 * u, 0.24 * u, 0.15 * u, 0.03 * u], INK, ON_HEAD, flat=0.12, sides=8, up=(0, 1, 0))  # fmt: skip
        front = o.on(0, -1.40, 1.02)
        b.ball(front, (0.075 * u, 0.03 * u, 0.070 * u), WHITE, weights=ON_HEAD)
        for sign in (1, -1):
            b.ball(front + Vector((sign * 0.028, -0.026, 0.004)) * u, (0.018 * u,) * 3, INK, detail=1, weights=ON_HEAD)  # fmt: skip
        line(b, [o.on(-0.36, -1.40, 0.80), o.on(0.36, -1.40, 0.90)], [0.016 * u] * 2, WHITE, ON_HEAD)  # fmt: skip
    elif kind == "knight":
        look = {"roughness": 0.3, "metallic": 0.9}
        _dome(o, 0.30, 1.18, metal, -0.70, **look)
        for sign in (1, -1):
            points = [o.on(sign * 1.02, -0.52, 0.35), o.on(sign * 0.98, -0.74, -0.25), o.on(sign * 0.66, -0.92, -0.80)]  # fmt: skip
            line(b, points, [0.14 * u, 0.15 * u, 0.09 * u], metal, ON_HEAD, flat=0.35, sides=8, **look)  # fmt: skip
        _band(o, 0.32, 1.27, 0.07 * u, shade(metal, -0.35), **look)
        line(b, [o.at(0, 0.45, 0.075), o.at(0, -0.12, 0.080)], [0.030 * u, 0.022 * u], shade(metal, -0.2), ON_HEAD, **look)  # fmt: skip
        points = [o.on(0, y, z) for y, z in ((-0.55, 1.10), (0.05, 1.48), (0.70, 1.35), (1.25, 0.75), (1.40, 0.0))]  # fmt: skip
        line(b, points, [0.03 * u, 0.13 * u, 0.15 * u, 0.12 * u, 0.02 * u], main, ON_HEAD, flat=0.45, sides=8, up=(1, 0, 0))  # fmt: skip
    elif kind == "viking":
        look = {"roughness": 0.35, "metallic": 0.85}
        _dome(o, 0.42, 1.17, metal, **look)
        _band(o, 0.42, 1.33, 0.09 * u, GOLD, roughness=0.35, metallic=0.9)
        for sign in (1, -1):
            points = [o.on(sign * 1.02, 0, 0.62), o.on(sign * 1.50, -0.05, 0.80), o.on(sign * 1.78, -0.12, 1.25), o.on(sign * 1.66, -0.20, 1.75)]  # fmt: skip
            line(b, points, [0.095 * u, 0.080 * u, 0.052 * u, 0.006 * u], (0.86, 0.80, 0.66, 1), ON_HEAD, sides=8)  # fmt: skip
    elif kind == "hood":
        shell = b.ball(o.on(0, 0.12, 0.05), o.size * 1.24, main, detail=4, weights=ON_HEAD)
        _squared(o, shell, True)
        edge = o.middle.y - 0.42 * o.size.y
        for vert in shell:
            vert.co.y = max(vert.co.y, edge)
        spike(b, o.on(0, 0.85, 0.95), o.on(0, 1.65, 0.75), 0.20 * u, main, ON_HEAD)
        points = [o.on(math.cos(a) * 1.06, -0.45, math.sin(a) * 1.10 + 0.05) for a in [math.radians(d) for d in range(-90, 271, 30)]]  # fmt: skip
        line(b, points, [0.040 * u] * len(points), dark, ON_HEAD, up=(0, 1, 0))
    elif kind == "helmet":  # a round one with a window, for space
        _squared(o, b.ball(o.on(0, 0.12, 0.02), o.size * 1.36, WHITE, detail=4, weights=ON_HEAD, roughness=0.3), True)  # fmt: skip
        b.ball(o.on(0, -0.40, 0.02), Vector((o.size.x * 1.10, o.size.y * 1.12, o.size.z * 0.94)), main, detail=4, weights=ON_HEAD, roughness=0.08, metallic=0.5)  # fmt: skip
        for sign in (1, -1):
            b.ball(o.on(sign * 1.36, 0.10, 0.0), (0.07 * u, 0.12 * u, 0.12 * u), metal, weights=ON_HEAD, roughness=0.4)  # fmt: skip
    elif kind == "hard_hat":
        yellow = (0.95, 0.62, 0.05, 1)
        _dome(o, 0.42, 1.17, yellow, roughness=0.35)
        _disc(o, 0.44, 1.32, 0.03, yellow)
        line(b, [o.on(0, y, z) for y, z in ((-1.0, 0.72), (0, 1.24), (1.0, 0.72))], [0.045 * u] * 3, shade(yellow, -0.1), ON_HEAD, up=(1, 0, 0), roughness=0.35)  # fmt: skip
        b.ball(o.on(0, -1.18, 0.70), (0.065 * u, 0.05 * u, 0.065 * u), WHITE, weights=ON_HEAD, roughness=0.1)  # fmt: skip
    elif kind == "headband":
        _band(o, 0.40, 1.24, 0.10 * u, main)
        for sign in (1, -1):
            line(b, [o.on(sign * 0.10, 1.10, 0.40), o.on(sign * 0.30, 1.50, 0.10), o.on(sign * 0.42, 1.60, -0.45)], [0.03 * u, 0.055 * u, 0.045 * u], main, ON_HEAD, flat=0.25)  # fmt: skip
    elif kind == "headphones":
        points = [o.on(math.cos(a) * 1.18, 0.0, math.sin(a) * 1.24) for a in [math.radians(d) for d in range(0, 181, 22)]]  # fmt: skip
        line(b, points, [0.035 * u] * len(points), INK, ON_HEAD)
        for sign in (1, -1):
            b.ball(o.on(sign * 1.12, 0, -0.02), (0.075 * u, 0.13 * u, 0.15 * u), main, weights=ON_HEAD, roughness=0.4)  # fmt: skip
    elif kind == "halo":
        points = [o.on(math.cos(a) * 0.82, math.sin(a) * 0.82, 1.62) for a in [2 * math.pi * i / 18 for i in range(18)]]  # fmt: skip
        points.append(points[0])
        line(b, points, [0.035 * u] * 19, (1.0, 0.80, 0.30, 1), ON_HEAD, up=(0, 0, 1), roughness=0.2)  # fmt: skip


COVERS_HAIR = {"helmet", "hood", "knight"}  # only what hangs below them can be seen
FLATTENS = {"cap", "beanie", "wizard", "witch", "straw", "cowboy", "top_hat", "chef", "pirate", "viking", "hard_hat"}  # fmt: skip


def dress_head(o: Body) -> None:
    hat, hair = o.p["headwear"], o.p["hair"]
    if hat != "helmet":
        _eyes(o)
        _nose(o)
        _mouth(o)
        _marks(o)
        _beard(o)
        if not (hat in COVERS_HAIR and o.p["ears"] == "human"):
            _ears(o)
    if hair != "none" and hat not in COVERS_HAIR:
        # Hair that stands up would come through a hat.
        HAIR["short" if hat in FLATTENS and hair in ("spiky", "mohawk", "afro", "bun", "curly") else hair](o)  # fmt: skip
    if o.p["horns"] != "none" and hat not in ("helmet", "viking"):
        horns(o.b, o.p["horns"], o.middle, o.size, o.head, o.colors["horns"])
    if hat != "none":
        _hat(o)
