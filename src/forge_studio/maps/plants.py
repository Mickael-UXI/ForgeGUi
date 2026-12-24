"""What grows and lies around in more than one theme. Every maker gives one of a few models, with
its feet at y 0, in the colours of the look. A map has hundreds of them, so each has few parts.
"""

from __future__ import annotations

import math
import random
from typing import TYPE_CHECKING

from forge_studio.maps.forms import egg, leaf, limb, shade
from forge_studio.maps.parts import Paint, Part, Vec, ball, block, moved, tube, wedge

if TYPE_CHECKING:
    from forge_studio.maps.looks import Look

Rng = random.Random


def oak(look: Look, rng: Rng) -> list[Part]:
    """A round tree with fruit."""
    top, lean, start = rng.uniform(7.5, 9.5), rng.uniform(-1.4, 1.4), rng.uniform(0, 360)
    made = limb([(0, -0.4, 0), (lean, top, 0)], [2.1], look.wood[0])
    made.append(egg(9.6, 7.8, 9.2, lean, top - 1.6, 0, look.leaf[0]))
    for i in range(3):
        a, w = math.radians(start + 120 * i), rng.uniform(5.2, 6.6)
        made.append(egg(w, w * 0.84, w, lean + 3.6 * math.cos(a), top - 1.2 + 1.3 * (i % 2), 3.6 * math.sin(a), look.leaf[i % 2]))
    made.append(egg(6.6, 5, 6.4, lean, top + 3, 0, look.leaf[1]))
    for i in range(3):
        a = math.radians(start + 60 + 120 * i)
        made.append(ball(1.2, lean + 5 * math.cos(a), top + rng.uniform(-0.4, 1.4), 5 * math.sin(a), look.bloom[0]))
    return made


def birch(look: Look, rng: Rng) -> list[Part]:
    """Slim and white, with a high crown."""
    top = rng.uniform(9, 12)
    made = [block(1.4, top, 1.4, 0, -0.3, 0, look.stone[0], (0, 20, 0))]
    made += [block(1.6, 0.5, 0.9, 0.1, y * top, -0.3, look.stone[2], (0, 20, 0)) for y in (0.24, 0.5)]
    for i, (w, h) in enumerate(((6.4, 6), (5.2, 5.4), (3.4, 4))):
        made.append(egg(w, h, w, rng.uniform(-0.5, 0.5), top - 4 + 3.3 * i, rng.uniform(-0.5, 0.5), look.leaf[(i + 1) % 3]))
    return made


def palm(look: Look, rng: Rng) -> list[Part]:
    """A bent trunk with pointed leaves: some still rise, most hang down."""
    lean, high, start = rng.uniform(1.6, 3.2), rng.uniform(10, 13), rng.uniform(0, 60)
    made = limb([(0, -0.4, 0), (lean * 0.32, high * 0.52, 0), (lean, high, 0)], [1.8, 1.45], look.wood[0])
    top: Vec = (lean, high + 0.2, 0)
    made += [leaf(8.2, 3.4, top, start + 72 * i, -21 - 7 * (i % 2), look.leaf[i % 2], 0.4) for i in range(5)]
    made += [leaf(6, 2.8, top, start + 36 + 120 * i, 24, look.leaf[1], 0.4) for i in range(3)]
    return [*made, egg(2.6, 1.5, 1.6, lean, high - 1.5, 0, look.wood[1], (0, start, 0))]


def crystals(look: Look, rng: Rng) -> list[Part]:
    """Tall cut stones that lean away from each other."""
    made = [block(6.5, 1.6, 6, 0, -0.3, 0, look.earth[0], (0, rng.uniform(0, 90), 0))]
    start, body, tip = rng.uniform(0, 360), shade(look.glow[1], -0.12), look.glow[1]
    for i in range(4):
        high = (13, 9, 7.5, 6)[i] * rng.uniform(0.85, 1.15)
        wide = 2.7 if i == 0 else rng.uniform(1.6, 2.2)
        lean = 4 if i == 0 else rng.uniform(16, 30)
        yaw, out = start + 120 * i, 0.0 if i == 0 else 1.6
        rise, a = high * 0.72, math.radians(lean)
        middle: Vec = (0.0, 0.6 + rise / 2 * math.cos(a), rise / 2 * math.sin(a))
        stone = [Part("block", (wide, rise, wide), middle, Paint(body.color), (lean, 0.0, 0.0))]
        if i < 2:
            top: Vec = (0.0, 0.6 + (rise + high * 0.1) * math.cos(a), (rise + high * 0.1) * math.sin(a))
            stone.append(Part("block", (wide * 0.66, high * 0.34, wide * 0.66), top, tip, (lean, 0.0, 0.0)))
        made += moved(stone, (out * math.sin(math.radians(yaw)), 0.0, out * math.cos(math.radians(yaw))), yaw)
    return made


def boulder(look: Look, rng: Rng) -> list[Part]:
    made = []
    for i in range(rng.randint(2, 3)):
        w = rng.uniform(3.2, 5) * (0.62 if i else 1)
        turn = (rng.uniform(-14, 14), rng.uniform(0, 90), rng.uniform(-14, 14))
        made.append(block(w, w * 0.72, w * 0.85, i * rng.uniform(1.8, 2.6), -0.5, rng.uniform(-1, 1) * i, look.stone[2 - i % 2], turn))
    return made


def bush(look: Look, rng: Rng) -> list[Part]:
    """Round, with a few flowers on it."""
    made = [egg(3.6, 3, 3.6, 0, 0.6, 0, look.leaf[1])]
    for i in range(2):
        a, w = math.pi * i + rng.uniform(-0.3, 0.3), rng.uniform(3.2, 4.2)
        made.append(egg(w, w * 0.8, w * 0.9, 1.6 * math.cos(a), -0.5, 1.6 * math.sin(a), look.leaf[0]))
    flower = look.bloom[rng.randrange(3)]
    for i in range(3):
        a = 2.1 * i + rng.uniform(-0.3, 0.3)
        made.append(ball(0.85, 1.6 * math.cos(a), rng.uniform(2, 2.8), 1.6 * math.sin(a), flower, ghost=True))
    return made


def blades(look: Look, rng: Rng) -> list[Part]:
    """Grass: thin points in the colours of the leaves."""
    made = []
    for i in range(3):
        high = rng.uniform(1.4, 2.8)
        turn = (rng.uniform(-12, 12), rng.uniform(0, 360), rng.uniform(-12, 12))
        made.append(wedge(0.4, high, 0.9, rng.uniform(-0.8, 0.8), -0.1, rng.uniform(-0.8, 0.8), look.leaf[(i + 1) % 3], turn, ghost=True))
    return made


def flowers(look: Look, rng: Rng) -> list[Part]:
    """A high one and one that has just come out of the grass."""
    first, high, tilt = rng.randrange(3), rng.uniform(1.4, 2.1), (rng.uniform(-18, 18), 0.0, 0.0)
    return [
        block(0.3, high, 0.3, -0.7, -0.1, 0, look.leaf[0], ghost=True),
        egg(1.7, 0.6, 1.7, -0.7, high - 0.2, 0, look.bloom[first], tilt, ghost=True), ball(0.65, -0.7, high, 0, look.trim, ghost=True),
        egg(1.4, 0.7, 1.4, 0.8, 0.1, 0.6, look.bloom[(first + 1) % 3], ghost=True), ball(0.55, 0.8, 0.42, 0.6, look.trim, ghost=True),
    ]


def mushrooms(look: Look, rng: Rng) -> list[Part]:
    made, cap = [], look.bloom[rng.randrange(2)]
    for x, size in ((0.0, 1.0), (1.5, 0.62)):
        high = rng.uniform(1.5, 2.2) * size
        made += [tube(0.8 * size, high + 0.3, x, -0.1, 0.4 * x, look.stone[0], ghost=True), egg(2.6 * size, 1.5 * size, 2.6 * size, x, high - 0.35 * size, 0.4 * x, cap, ghost=True)]
    return made


def pebbles(look: Look, rng: Rng) -> list[Part]:
    made = []
    for i in range(2):
        w, turn = rng.uniform(0.9, 1.8), (rng.uniform(-9, 9), rng.uniform(0, 90), 0.0)
        made.append(block(w, w * 0.6, w * 0.8, 1.7 * i - 0.8, -0.15, rng.uniform(-1, 1), look.earth[i % 3], turn, ghost=True))
    return made
