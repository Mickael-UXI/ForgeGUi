"""What grows and lies around, by theme. Every maker gives one of a few models: feet at y 0."""

from __future__ import annotations

import math
import random
from typing import TYPE_CHECKING

from forge_studio.maps.forms import limb, shade
from forge_studio.maps.parts import Paint, Part, Vec, ball, block, moved, wedge

if TYPE_CHECKING:
    from forge_studio.maps.looks import Look

Rng = random.Random


def _clump(look: Look, at: Vec, wide: float, rng: Rng, tones: tuple[int, int] = (1, 0)) -> list[Part]:  # fmt: skip
    """Leaves at the end of a branch: a wide dark block and a smaller light one on top."""
    x, y, z = at
    low, high = (look.leaf[t] for t in tones)
    yaw = rng.uniform(0, 90)
    return [
        block(wide, wide * 0.62, wide, x, y, z, low, (rng.uniform(-6, 6), yaw, rng.uniform(-6, 6))),
        block(wide * 0.68, wide * 0.5, wide * 0.68, x + rng.uniform(-0.5, 0.5), y + wide * 0.45,
              z + rng.uniform(-0.5, 0.5), high, (0.0, yaw + rng.uniform(20, 60), 0.0)),
    ]  # fmt: skip


def ember_tree(look: Look, rng: Rng) -> list[Part]:
    """A burnt trunk whose leaves still glow."""
    bark, lean = look.bone[2], rng.uniform(-1, 1)
    knee: Vec = (lean, rng.uniform(4.4, 5.6), rng.uniform(-0.6, 0.6))
    fork: Vec = (-lean * 0.6, rng.uniform(8.6, 10), rng.uniform(-0.8, 0.8))
    made = limb([(0, 0, 0), knee, fork], [2.3, 1.8], bark)
    made.append(block(4.2, 0.9, 1.5, 0, 0, 0, bark, (0, rng.uniform(0, 180), 0)))
    start = rng.uniform(0, 360)
    for i in range(2):
        a = math.radians(start + 180 * i + rng.uniform(-25, 25))
        tip: Vec = (fork[0] + 4.3 * math.cos(a), fork[1] + rng.uniform(1.6, 4), fork[2] + 4.3 * math.sin(a))  # fmt: skip
        made += limb([fork, tip], [1.1], bark)
        made += _clump(look, tip, rng.uniform(4.6, 5.8), rng, (1, 0))
    top: Vec = (fork[0], fork[1] + rng.uniform(3.6, 5), fork[2])
    made += _clump(look, top, 5.8, rng, (0, 2))
    return made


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
        top: Vec = (0.0, 0.6 + (rise + high * 0.1) * math.cos(a), (rise + high * 0.1) * math.sin(a))
        stone = [
            Part("block", (wide, rise, wide), middle, Paint(body.color), (lean, 0.0, 0.0)),
            Part("block", (wide * 0.66, high * 0.34, wide * 0.66), top, tip, (lean, 0.0, 0.0)),
        ]
        made += moved(stone, (out * math.sin(math.radians(yaw)), 0.0, out * math.cos(math.radians(yaw))), yaw)  # fmt: skip
    return made


def boulder(look: Look, rng: Rng) -> list[Part]:
    made = []
    for i in range(rng.randint(2, 3)):
        w = rng.uniform(3.2, 5) * (0.62 if i else 1)
        turn = (rng.uniform(-14, 14), rng.uniform(0, 90), rng.uniform(-14, 14))
        made.append(block(w, w * 0.72, w * 0.85, i * rng.uniform(1.8, 2.6), -0.5, rng.uniform(-1, 1) * i, look.earth[i % 3], turn))  # fmt: skip
    return made


def ember_bush(look: Look, rng: Rng) -> list[Part]:
    made = []
    for i in range(3):
        a, w = 2.1 * i + rng.uniform(-0.4, 0.4), rng.uniform(2.2, 3)
        turn = (rng.uniform(-8, 8), rng.uniform(0, 90), rng.uniform(-8, 8))
        made.append(block(w, w * 0.8, w, 1.2 * math.cos(a), -0.2, 1.2 * math.sin(a), look.leaf[1], turn))  # fmt: skip
    made.append(block(2.3, 2.1, 2.3, 0, 1.2, 0, look.leaf[0], (0, rng.uniform(0, 90), 0)))
    made.append(block(1, 0.9, 1, 0.5, 3.1, 0.2, look.leaf[2], (0, rng.uniform(0, 90), 0)))
    return made


def nest(look: Look, rng: Rng) -> list[Part]:
    """Branches around two or three eggs."""
    made, start = [], rng.uniform(0, 60)
    for i in range(4):
        a = math.radians(start + 90 * i)
        made.append(Part("block", (5.4, 1.4, 1.5), (2.5 * math.sin(a), 0.7 + 0.3 * (i % 2), 2.5 * math.cos(a)),
                         look.wood[i % 2], (0.0, math.degrees(a) + rng.uniform(-14, 14), rng.uniform(-7, 7))))  # fmt: skip
    tones = [look.bone[0], look.bloom[2], look.glow[1]]
    rng.shuffle(tones)
    for i in range(rng.randint(2, 3)):
        a, w = 2.1 * i + start, rng.uniform(2, 2.5)
        x, z = 1.15 * math.cos(a), 1.15 * math.sin(a)
        made.append(ball(w, x, 0.4, z, tones[i], high=w * 1.4))
    return made


def embers(look: Look, rng: Rng) -> list[Part]:
    """Grass that burns: thin points in warm colours."""
    made = []
    for i in range(3):
        high = rng.uniform(1.4, 2.8)
        turn = (rng.uniform(-12, 12), rng.uniform(0, 360), rng.uniform(-12, 12))
        made.append(wedge(0.4, high, 0.9, rng.uniform(-0.8, 0.8), -0.1, rng.uniform(-0.8, 0.8), look.leaf[(i + 1) % 3], turn, ghost=True))  # fmt: skip
    return made


def bones(look: Look, rng: Rng) -> list[Part]:
    long = rng.uniform(2.6, 4)
    made = [Part("block", (long, 0.6, 0.6), (0.0, 0.35, 0.0), look.bone[0], ghost=True)]
    return made + [Part("ball", (0.9, 0.9, 1.3), (x * long / 2, 0.42, 0), look.bone[0], ghost=True) for x in (-1, 1)]  # fmt: skip


def pebbles(look: Look, rng: Rng) -> list[Part]:
    made = []
    for i in range(2):
        w = rng.uniform(0.9, 1.8)
        made.append(block(w, w * 0.6, w * 0.8, 1.7 * i - 0.8, -0.15, rng.uniform(-1, 1),
                          look.earth[i % 3], (rng.uniform(-9, 9), rng.uniform(0, 90), 0), ghost=True))  # fmt: skip
    return made
