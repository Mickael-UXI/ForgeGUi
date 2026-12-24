"""Shapes that take more than one part: spikes, limbs, rings, stairs, letters and heaps."""

from __future__ import annotations

import itertools
import math
import random
from collections.abc import Sequence
from typing import Any

from forge_studio.maps.parts import Paint, Part, Vec, ball, bar, block, moved, tube


def spike(w: float, h: float, d: float, x: float, y: float, z: float, paint: Paint,
          yaw: float = 0.0, lean: float = 0.0, **more: Any) -> list[Part]:  # fmt: skip
    """A flat point out of two wedges: a tooth, a blade, a scale. ``lean`` 180 hangs down."""
    a = math.radians(lean)
    made = []
    for side in (-1, 1):  # the first wedge rises to the back, the second one to the front
        up, along = h / 2, side * d / 4
        at = (0.0, up * math.cos(a) - along * math.sin(a), up * math.sin(a) + along * math.cos(a))
        turn = (lean, 0.0, 0.0) if side < 0 else (-lean, 180.0, 0.0)
        made.append(Part("wedge", (w, h, d / 2), at, paint, turn, **more))
    return moved(made, (x, y, z), yaw)


def limb(points: Sequence[Vec], widths: Sequence[float], paint: Paint, *, flat: float = 1.0,
         over: float = 0.25, **more: Any) -> list[Part]:  # fmt: skip
    """Bars from point to point, such as a horn, a bone or a branch."""
    return [
        bar(a, b, w, w * flat, paint, over * w, **more)
        for (a, b), w in zip(itertools.pairwise(points), widths, strict=True)
    ]


def leaf(long: float, wide: float, at: Vec, around: float, lift: float, paint: Paint,
         thick: float = 0.35, **more: Any) -> Part:  # fmt: skip
    """A flat leaf that begins wide at ``at`` and ends in a point. It goes out ``around``, from +x
    to +z, and rises by ``lift`` degrees."""
    a, b = math.radians(around), math.radians(lift)
    out = long / 2 * math.cos(b)
    middle = (at[0] + out * math.cos(a), at[1] + long / 2 * math.sin(b), at[2] + out * math.sin(a))
    return Part("wedge", (thick, long, wide), middle, paint, (0.0, -around, lift - 90.0), **more)


def star(wide: float, deep: float, x: float, y: float, z: float, paint: Paint, **more: Any) -> list[Part]:  # fmt: skip
    """Five points that look to the front. ``y`` is its middle."""
    out = wide / 2
    return [p for i in range(5) for p in spike(deep, out, 0.65 * out, x, y, z, paint, 90, 72 * i, **more)]  # fmt: skip


def _channels(paint: Paint) -> list[int]:
    return [int(paint.color[i : i + 2], 16) for i in (1, 3, 5)]


def between(one: Paint, other: Paint, part: float) -> Paint:
    """The finish of the first, and a colour that lies this far on the way to the second."""
    pairs = zip(_channels(one), _channels(other), strict=True)
    return Paint("#" + "".join(f"{round(a + (b - a) * part):02X}" for a, b in pairs), one.finish)


def shade(paint: Paint, by: float) -> Paint:
    """Darker for less than 0, lighter for more."""
    return between(paint, Paint("#FFFFFF" if by > 0 else "#000000"), abs(by))


def octagon(wide: float, h: float, x: float, y: float, z: float, paint: Paint, yaw: float = 0.0, **more: Any) -> list[Part]:  # fmt: skip
    """Eight equal sides, one of them in front: four long blocks across each other. Their tops
    differ a little, because two faces in one plane flicker."""
    side = wide * math.tan(math.pi / 8)
    return [
        block(wide - 0.02 * i, h + 0.04 * i, side, x, y, z, paint, (0.0, yaw + 45.0 * i, 0.0), **more)
        for i in range(4)
    ]  # fmt: skip


def ring(count: int, wide: float, make: Any, start: float = 0.0) -> list[Part]:
    """``make(index)`` stands at the front of a circle; the copies go around and look outwards."""
    made: list[Part] = []
    for i in range(count):
        yaw = start + 360 * i / count
        out = moved(make(i), (0.0, 0.0, -wide / 2))
        made += moved(out, (0.0, 0.0, 0.0), yaw)
    return made


def cone(wide: float, h: float, x: float, y: float, z: float, paint: Paint, steps: int = 4, **more: Any) -> list[Part]:  # fmt: skip
    """A pointed roof out of rings, each smaller than the one below it."""
    return [
        tube(wide * (1 - 0.86 * i / (steps - 1)), h / steps + 0.1, x, y + h * i / steps, z, paint, **more)
        for i in range(steps)
    ]  # fmt: skip


def egg(w: float, h: float, d: float, x: float, y: float, z: float, paint: Paint,
        turn: Vec = (0.0, 0.0, 0.0), **more: Any) -> Part:  # fmt: skip
    """A ball with three sizes. ``y`` is its lowest point, before it is turned."""
    return Part("ball", (w, h, d), (x, y + h / 2, z), paint, turn, **more)


def arc(wide: float, thick: float, deep: float, count: int, x: float, y: float, z: float,
        paints: Sequence[Paint], start: float = 0.0, end: float = 360.0, **more: Any) -> list[Part]:  # fmt: skip
    """Blocks along a circle that stands and looks to the front. 0 degrees is up, 90 is at +x."""
    step, out = (end - start) / count, wide / 2 - thick / 2
    long, made = wide * math.tan(math.radians(abs(step) / 2)) + 0.06, []
    for i in range(count):
        a = math.radians(start + step * (i + 0.5))
        at = (x + out * math.sin(a), y + out * math.cos(a), z)
        made.append(Part("block", (long, thick, deep + 0.04 * (i % 2)), at, paints[i % len(paints)], (0.0, 0.0, -math.degrees(a)), **more))  # fmt: skip
    return made


def stairs(w: float, h: float, d: float, steps: int, x: float, y: float, z: float,
           paints: Sequence[Paint], **more: Any) -> list[Part]:  # fmt: skip
    """They rise to the back. ``z`` is the edge of the lowest step."""
    rise, run = h / steps, d / steps
    made = []
    for i in range(steps):
        under = 0.0 if i == steps - 1 else 0.6  # each step goes on below the next one
        made.append(block(w - 0.06 * i, rise * (i + 1), run + under, x, y, z + run * (i + 0.5) + under / 2, paints[i % len(paints)], **more))  # fmt: skip
    return made


def cloud(paint: Paint, wide: float, seed: int = 0) -> list[Part]:
    """Flat below and heaped above, so that it does not look like a row of balls."""
    rng = random.Random(seed)
    made = [ball(wide * 0.62, 0.0, 0.0, 0.0, paint, high=wide * 0.4, ghost=True)]
    for side in (-1, 1):
        big, small = rng.uniform(0.4, 0.5), rng.uniform(0.26, 0.34)
        made.append(ball(wide * big, side * wide * 0.3, 0.02 * wide, wide * rng.uniform(-0.07, 0.07), paint, high=wide * big * 0.6, ghost=True))  # fmt: skip
        made.append(ball(wide * small, side * wide * 0.52, 0.03 * wide, wide * rng.uniform(-0.05, 0.05), paint, high=wide * small * 0.55, ghost=True))  # fmt: skip
    made.append(ball(wide * 0.4, wide * rng.uniform(-0.16, 0.16), wide * 0.16, 0.0, paint, ghost=True))  # fmt: skip
    return made


def coins(count: int, wide: float, paint: Paint, seed: int = 0) -> list[Part]:
    """A heap of thick coins, higher in the middle."""
    rng, made = random.Random(seed), []
    for i in range(count):
        out, a = wide / 2 * math.sqrt(rng.random()), rng.uniform(0, 2 * math.pi)
        high = 0.9 * (1 - out / (wide / 2)) * wide / 4
        turn = (rng.uniform(-25, 25), float(rng.randrange(360)), rng.uniform(-25, 25))
        size = rng.uniform(1.5, 2.3)
        made.append(Part("tube", (size, 0.45, size), (out * math.cos(a), 0.3 + high + 0.01 * i, out * math.sin(a)), paint, turn, ghost=True))  # fmt: skip
    return made
