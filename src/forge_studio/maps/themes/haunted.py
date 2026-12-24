"""Night with a full moon: a pumpkin that laughs, graves, a cauldron and a crooked house."""

from __future__ import annotations

import math
import random

from forge_studio.maps.forms import arc, cone, egg, limb, octagon, ring, shade, spike
from forge_studio.maps.looks import Look, paints
from forge_studio.maps.parts import Paint, Part, Vec, ball, block, moved, tube
from forge_studio.maps.plants import Rng, blades, boulder, mushrooms

IRON, ORANGE, STEM, WAX = Paint("#2A2838"), Paint("#FF8A24"), Paint("#5E7A33"), Paint("#F3EBD6")


def dead_tree(look: Look, rng: Rng) -> list[Part]:
    """No leaves, but branches like fingers."""
    bark, lean = look.wood[1], rng.uniform(-1.4, 1.4)
    knee: Vec = (lean, rng.uniform(4, 5.4), 0)
    fork: Vec = (-lean * 0.5, rng.uniform(8, 9.6), rng.uniform(-0.6, 0.6))
    made = [*limb([(0, -0.4, 0), knee, fork], [2.5, 1.9], bark), block(4.4, 1, 1.5, 0, -0.2, 0, bark, (0, rng.uniform(0, 180), 0))]
    start = rng.uniform(0, 360)
    for i in range(3):
        a = math.radians(start + 120 * i)
        elbow: Vec = (fork[0] + 3 * math.cos(a), fork[1] + rng.uniform(1, 2.6), fork[2] + 3 * math.sin(a))
        tip: Vec = (elbow[0] + 1.6 * math.cos(a + 0.7), elbow[1] + rng.uniform(2.4, 3.8), elbow[2] + 1.6 * math.sin(a + 0.7))
        made += limb([fork, elbow, tip][: 3 if i < 2 else 2], [1.2, 0.8][: 2 if i < 2 else 1], bark)
    return made


def gloom_tree(look: Look, rng: Rng) -> list[Part]:
    """A willow of the wrong colour."""
    high = rng.uniform(7.5, 9.5)
    made = [*limb([(0.8, -0.4, 0), (0, high, 0)], [2.1], look.wood[0]), egg(9.4, 6.6, 9.4, 0, high - 1.2, 0, look.leaf[0]), egg(6.4, 4.8, 6.4, 0.4, high + 2.6, 0, look.leaf[1])]
    start = rng.uniform(0, 60)
    for i in range(4):
        a, long = math.radians(start + 90 * i), rng.uniform(4, 6.4)
        made.append(block(2, long, 0.9, 4 * math.sin(a), high + 1.4 - long, 4 * math.cos(a), look.leaf[i % 2], (0, math.degrees(a), 0), ghost=True))
    return made


def pumpkins(look: Look, rng: Rng) -> list[Part]:
    made, turn = [], rng.uniform(-40, 40)
    for x, z, w, ribs in ((0, 0, 3.8, 3), (3, 0.8, 2.4, 2)):
        made += [egg(w, w * 0.76, w * (1.24 - 0.2 * ribs), x, -0.2, z, ORANGE, (0, turn + 180 / ribs * i, 0)) for i in range(ribs)]
        made.append(block(w * 0.2, w * 0.36, w * 0.2, x, w * 0.5, z, STEM, (0, turn, 14)))
    return made


def grave(look: Look, rng: Rng) -> list[Part]:
    _, middle, dark = look.stone
    tilt = rng.uniform(-9, 9)
    made = [block(3.4, 3.4, 1, 0, -0.3, 0, middle, (0, 0, tilt)), Part("tube", (3.4, 1, 3.4), (-0.05 * tilt, 3.1, 0), middle, (90, 0, tilt)), block(4.4, 0.9, 2, 0, -0.2, 0, dark)]
    if rng.random() < 0.5:
        made += [block(0.5, 1.8, 0.4, -0.03 * tilt, 1.4, -0.5, dark, (0, 0, tilt)), block(1.4, 0.5, 0.4, -0.04 * tilt, 2.4, -0.5, dark, (0, 0, tilt))]
    return [*made, egg(3.6, 0.9, 5, 0, -0.5, -3, look.earth[1]), ball(0.9, 0.8, 0.2, -1.5, look.bloom[2], ghost=True)]


def candles(look: Look, rng: Rng) -> list[Part]:
    made = []
    for x, z in ((0, 0), (0.9, 0.5)):
        high = rng.uniform(0.8, 1.9)
        made += [tube(0.75, high, x, -0.1, z, WAX, ghost=True), egg(0.4, 0.8, 0.4, x, high, z, look.glow[0], ghost=True)]
    return made


def gas_lamp(look: Look) -> list[Part]:
    return [
        block(3, 1, 3, 0, 0, 0, look.stone[2]), block(1, 6, 1, 0.2, 0.8, 0, IRON, (0, 0, -3)), block(1, 5, 1, 0, 6, 0, IRON, (0, 0, 7)), block(0.8, 0.8, 3.6, -0.2, 10.4, -1.2, IRON),
        block(2.6, 0.5, 2.6, -0.2, 9.4, -2.8, IRON), block(1.8, 2.4, 1.8, -0.2, 7.2, -2.8, look.glow[0]), block(2.2, 0.5, 2.2, -0.2, 6.8, -2.8, IRON), *cone(2.8, 1.6, -0.2, 9.8, -2.8, IRON, 3),
    ]


def pumpkin(look: Look) -> list[Part]:
    """It laughs, and the belt runs out of its grin."""
    skin, dusk, dark = look.bone
    light = look.glow[0]
    made = [block(23, 15, 3, 0, 0, 17, dark), block(24, 2, 28, 0, 13.7, 3.4, dark), *(block(2.4, 14, 27, s * 11.4, 0, 4, dark) for s in (-1, 1))]
    made += [egg(17, 30 - 0.9 * abs(i), 45 - 2.4 * abs(i), 7.2 * i, 13.6, 4, (skin, dusk)[i % 2]) for i in range(-3, 4)]
    made += [egg(17, 31, 34, s * 19, -4, 4, dusk) for s in (-1, 1)] + [egg(13, 26, 24, s * 25.4, -2, 6, skin) for s in (-1, 1)]
    for s in (-1, 1):
        made += spike(4, 9.6, 12, s * 10, 25, -15.4, light, 90) + spike(3, 5, 5.4, s * 9.6, 25.6, -17.6, dark, 90)
        made += spike(5, 9, 6, s * 12.6, 13, -14.6, light, 90, 180)
        for i in range(2):  # teeth: blocks that are cut out of the upper lip
            made.append(block(3.4, 3.4 + 0.8 * i, 3, s * (3 + 5.4 * i), 14.4 - 0.8 * i, -16.4, skin))
        made.append(block(9, 2.6, 4, s * 11.4, 36.4, -12.6, dusk, (0, 0, s * 18)))
        made += limb([(s * 20, 1, -8), (s * 25, 0.6, -17), (s * 20, 0.8, -23)], [2.2, 1.7], STEM)
        made.append(egg(8, 1.6, 7, s * 25, 1.4, -20, look.leaf[1], (0, 30 * s, 0)))
    made += spike(3, 4.6, 5, 0, 21, -18.4, light, 90)
    made += [block(23, 1.8, 3, 0, 16.2, -16.9, light)]
    made += limb([(0, 41, 5), (1.6, 47, 4), (6, 51, 1)], [6, 4.4], STEM)
    made += [egg(13, 2.6, 10, -8, 41, 3, look.leaf[1], (0, 20, 14))]
    return made


def bat(paint: Paint, eye: Paint, at: Vec, size: float) -> list[Part]:
    made = [egg(2, 2.4, 1.8, 0, 0, 0, paint, ghost=True)]
    for s in (-1, 1):
        made += [block(3, 1.6, 0.3, s * 2.2, 0.9, 0, paint, (0, 0, s * 24), ghost=True), block(2.4, 1.3, 0.3, s * 4.4, 1, 0.02, paint, (0, 0, -s * 20), ghost=True), block(0.6, 1, 0.5, s * 0.5, 2, 0, paint, (0, 0, -s * 14), ghost=True), ball(0.4, s * 0.45, 1.4, -0.9, eye, ghost=True)]
    return moved(made, at, 0, size)


def cemetery_gate(look: Look) -> list[Part]:
    light, middle, dark = look.stone
    made = arc(31, 1.6, 1.6, 9, 0, 15.6, 0, (IRON,), -90, 90) + arc(25.6, 1, 1, 8, 0, 15.6, 0, (IRON,), -90, 90)
    for i in range(-3, 4):
        a = math.radians(24 * i)
        made += limb([(12.4 * math.sin(a), 15.6 + 12.4 * math.cos(a), 0.1), (15 * math.sin(a), 15.6 + 15 * math.cos(a), 0.1)], [0.7], IRON)
        made += moved(spike(1, 3, 2, 0, 0, 0, IRON, 90), (15.2 * math.sin(a), 15 + 15.4 * math.cos(a), 0.2))
    made += [block(17, 4.6, 0.8, 0, 22.4, -0.8, look.wood[0], (0, 0, 2)), block(4, 3.4, 0.6, 0, 23, -1.4, look.glow[0]), *(block(0.9, 1.1, 0.4, s * 0.9, 24.4, -1.8, IRON) for s in (-1, 1)), block(2.4, 0.7, 0.4, 0, 23.4, -1.8, IRON)]
    for s in (-1, 1):
        made += [
            block(8, 2, 8, s * 16, 0, 0, dark), block(5.8, 14.4, 5.8, s * 16, 1.4, 0, middle), *(block(6.1, 1.6, 2.6, s * 16 + e, 3 + 4 * i, -1.8 + 0.03 * i, light) for i, e in enumerate((-0.2, 0.2, -0.2))),
            block(7.4, 1.6, 7.4, s * 16, 15.4, 0, dark), *cone(6.4, 5, s * 16, 17, 0, IRON, 4), block(2, 2.6, 2, s * 16, 8, -3.6, look.glow[0]), block(2.6, 0.6, 2.6, s * 16, 10.6, -3.6, IRON),
        ]
        made += bat(IRON, look.glow[1], (s * 11, 30 + 2 * s, 1), 1.1)
    return made


def cauldron(look: Look) -> list[Part]:
    """Something green is cooking."""
    brew, fire = look.glow[1], look.glow[0]
    made = [tube(19, 1.4, 0, 0, 0, look.stone[2]), tube(16, 1, 0, 1.4, 0, look.stone[1]), egg(14, 12.4, 14, 0, 4, 0, IRON), tube(13.4, 2, 0, 13.2, 0, shade(IRON, 0.18)), tube(11.6, 0.6, 0, 14.8, 0, brew)]
    made += ring(5, 10.4, lambda i: [block(2, 5, 2, 0, 2, 0, IRON, (-10, 0, 0))], 36)
    made += ring(6, 6.4, lambda i: [block(1.8, 2.6 + (i % 2), 1.8, 0, 2.2, 0, fire if i % 2 else look.trim, (0, 20 * i, 8), ghost=True)])
    for x, z, w, y in ((-2.6, -1, 3.2, 14), (2, 1.4, 2.4, 14.4), (1.6, -2.8, 1.8, 14.8), (-1, 2.6, 2, 17.4), (0.6, -0.6, 1.5, 19.4), (-1.6, -2, 1.1, 21.4)):
        made.append(ball(w, x, y, z, brew, ghost=True))
    made += limb([(3, 13.6, 2), (6.6, 23, 4)], [1.1], look.wood[0])
    for s in (-1, 1):
        made += [Part("tube", (3.6, 1, 3.6), (s * 7.2, 11, 0), look.trim, (0, 0, 90)), tube(1.3, 2.6 + s, s * 8, 1.2, -4.4, WAX), egg(0.8, 1.4, 0.8, s * 8, 3.6 + s, -4.4, fire, ghost=True)]
    made += [egg(3.2, 2.8, 3.2, -5, 2.2, -6.6, WAX), block(2, 1.2, 1.8, -5, 1.6, -7.2, WAX), *(ball(0.8, -5 + 0.8 * s, 3.2, -8, IRON) for s in (-1, 1))]
    return [*made, block(4.4, 1, 3.4, 5.4, 2.3, -6.6, look.belt[0], (0, 24, 0)), block(4, 0.7, 3.2, 5.4, 3.1, -6.6, WAX, (0, 24, 0))]


def mansion(look: Look) -> list[Part]:
    """A crooked house on a hill, before the moon."""
    wall, dusk, roof = Paint("#6B5A8C"), Paint("#54456F"), Paint("#2F2744")
    trim, lit = Paint("#9C8ABF"), look.glow[0]
    made = octagon(112, 17, 0, -1, 0, look.earth[0]) + octagon(114, 2.2, 0, 15, 0, look.cap[0]) + octagon(82, 13, 0, 16, 0, look.earth[1]) + octagon(84, 2.2, 0, 28, 0, look.cap[0])
    made += [ball(58, 40, 88, 46, Paint("#FFF3C4", "glow"), ghost=True)]

    def window(x: float, y: float, z: float, w: float = 5.0, h: float = 7.4, tilt: float = 0.0) -> list[Part]:
        return [block(w + 1.6, h + 1.6, 0.9, x, y - 0.8, z, trim, (0, 0, tilt)), block(w, h, 0.9, x, y, z - 0.4, lit, (0, 0, tilt)), block(0.7, h - 0.3, 0.7, x, y + 0.15, z - 0.8, roof, (0, 0, tilt)), block(w - 0.3, 0.7, 0.7, x, y + h * 0.5, z - 0.84, roof, (0, 0, tilt))]

    # the house, its gable and its towers
    made += [block(46, 28, 28, 0, 30, 6, wall), block(48, 1.6, 30, 0, 43, 6, trim), block(50, 2.2, 32, 0, 57.4, 6, trim), *spike(48, 20, 34, 0, 59, 6, roof)]
    made += [block(18, 34, 10, 0, 30, -10, dusk), *spike(12, 17, 21, 0, 64, -9.4, roof, 90), block(21, 1.8, 12, 0, 62.6, -10, trim)]
    made += [block(15, 47, 15, 27, 30, 2, dusk, (0, 0, -3)), block(18, 2.2, 18, 28.3, 76, 2, trim, (0, 0, -3)), *cone(19, 27, 28.6, 78, 2, roof, 6), block(0.8, 8, 0.8, 28.6, 104, 2, IRON)]
    made += [block(12, 40, 12, -28, 30, 0, dusk, (0, 0, 4)), block(15, 2, 15, -29.4, 69, 0, trim, (0, 0, 4)), *cone(16, 21, -29.8, 71, 0, roof, 5), block(5, 17, 5, -13, 66, 12, look.stone[2], (0, 0, 5)), block(6.4, 1.8, 6.4, -13.8, 82, 12, dusk, (0, 0, 5))]
    made += window(-15, 34, -8.4) + window(15, 34, -8.4) + window(-15, 47, -8.4) + window(15, 47, -8.4) + window(0, 50, -15.4, 7, 8) + window(26.6, 56, -6, 4.6, 8, -3) + window(25.6, 38, -6, 4.6, 8, -3) + window(-28.4, 52, -6.4, 4, 7, 4)
    made += [Part("tube", (6.6, 1.2, 6.6), (0, 70, -20.2), lit, (90, 0, 0)), block(9.6, 14, 1.2, 0, 30, -15.6, trim), block(7.4, 13, 1.2, 0, 30, -16.2, look.wood[1]), ball(1, 2.2, 36, -17, look.trim)]
    made += [block(22, 1.6, 10, 0, 44.6, -19, roof, (-9, 0, 0)), *(block(1.6, 15, 1.6, s * 9.4, 30, -22, trim) for s in (-1, 1)), *(block(13 - 0.1 * i, 1.4, 3, 0, 30.4 - 1.4 * i, -18 - 2.6 * i, look.stone[1 + i % 2]) for i in range(4))]
    for i in range(12):  # a fence that nobody repairs
        a = math.radians(-66 + 12 * i)
        if abs(i - 5.5) > 1:
            made += moved([block(0.9, 8, 0.9, x, 16, -52, IRON, (0, 0, 3 * (i % 3 - 1))) for x in (-3.4, 0, 3.4)] + [block(9.6, 0.8, 0.6, 0, 21, -52, IRON)], (0, 0, 0), -math.degrees(a))
    for i, at in enumerate(((-30, 94, -14), (4, 100, -20), (-10, 108, -10), (52, 82, -14))):
        made += bat(IRON, look.glow[1], at, 2.2 + 0.4 * (i % 2))
    rng = random.Random(look.name)
    for s in (-1, 1):
        for _ in range(4):
            a, w = s * rng.uniform(0.35, 1.3), rng.uniform(5, 9)
            made += [egg(w, w * 0.74, w * 0.6, 49 * math.sin(a), 16.6, -49 * math.cos(a), ORANGE, (0, 60 * k, 0)) for k in range(3)]
    return made


LOOK = Look(
    "haunted", "night with a full moon, a laughing pumpkin, graves and a crooked house", "night",
    ground=paints("#4A5A48", "#546652"), cap=paints("#6A4A92", "#533776"),
    earth=paints("#3A3350", "#463E60", "#302A44"), path=paints("#8B8499", "#777087"),
    trim=Paint("#FFAF2E"), belt=paints("#3AA66A", "#9BF0B4"),
    stone=paints("#C9C3D9", "#8F88A6", "#565070"), wood=paints("#6E4B38", "#4C352B"),
    leaf=paints("#6B3FA0", "#8B55C9", "#B07CF0"), bloom=paints("#FF8A24", "#9CFF6B glow", "#C98BFF"),
    glow=paints("#FFB03A glow", "#86FF5C glow"), sea=paints("#2C6E62", "#7FE8B2"),
    bone=paints("#FF8A24", "#E06D12", "#1D1020"),
    trees=(dead_tree, gloom_tree), bushes=(boulder, pumpkins, grave), herbs=(blades, mushrooms, candles),
    lamp=gas_lamp, portal=pumpkin, arch=cemetery_gate, prize=cauldron, mountain=mansion,
)
