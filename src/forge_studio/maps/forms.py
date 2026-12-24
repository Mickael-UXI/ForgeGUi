"""Shapes that take more than one part: spikes, limbs, rings, stairs, letters and heaps."""

from __future__ import annotations

import itertools
import math
import random
from collections.abc import Sequence
from typing import Any

from forge_studio.maps.parts import Paint, Part, Vec, ball, bar, block, moved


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


def shade(paint: Paint, by: float) -> Paint:
    """Darker for less than 0, lighter for more."""
    target = 255 if by > 0 else 0
    parts = (int(paint.color[i : i + 2], 16) for i in (1, 3, 5))
    return Paint("#" + "".join(f"{round(v + (target - v) * abs(by)):02X}" for v in parts), paint.finish)  # fmt: skip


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
