"""A land of sweets: a cupcake that bites, candy canes and a mountain of ice cream."""

from __future__ import annotations

import math
import random

from forge_studio.maps.forms import arc, egg, limb, octagon, ring, shade, spike, star
from forge_studio.maps.looks import Look, paints
from forge_studio.maps.parts import Paint, Part, ball, block, moved, tube
from forge_studio.maps.plants import Rng, boulder

RED, CREAM, CHERRY = Paint("#FF3B5C"), Paint("#FFF7EC"), Paint("#E3203F")


def lollipop(look: Look, rng: Rng) -> list[Part]:
    """A disc on a stick, with a spiral that is only two rings."""
    high, wide, first = rng.uniform(8, 11), rng.uniform(6.4, 8), rng.randrange(3)
    tones = [look.leaf[(first + i) % 3] for i in range(3)]
    made = [tube(0.9, high, 0, -0.3, 0, CREAM)]
    for i, size in enumerate((1.0, 0.72, 0.44, 0.18)):
        paint = CREAM if i % 2 else tones[0]
        made.append(Part("tube", (wide * size, 1.6 + 0.3 * i, wide * size), (0, high + wide * 0.36, 0), paint, (90, 0, 0)))
    made += [block(2.6, 1.3, 0.8, s * 1.4, high - 1.4, -0.7, tones[1], (0, 0, s * 24)) for s in (-1, 1)]
    return made


def floss(look: Look, rng: Rng) -> list[Part]:
    """A tree of cotton candy."""
    high, tone = rng.uniform(6, 8), look.bloom[rng.randrange(2)]
    pale = shade(tone, 0.35)
    made = [block(1.7, high, 1.7, 0, -0.3, 0, look.wood[0], (0, 25, 0)), egg(9.4, 6.4, 9.4, 0, high - 1.6, 0, tone)]
    start = rng.uniform(0, 120)
    for i in range(3):
        a, w = math.radians(start + 120 * i), rng.uniform(4.8, 6)
        made.append(egg(w, w * 0.8, w, 3.4 * math.cos(a), high - 0.8 + i * 0.8, 3.4 * math.sin(a), pale if i % 2 else tone))
    made.append(egg(6, 5, 6, 0.4, high + 2.8, 0, pale))
    return made


def cupcake(look: Look, rng: Rng) -> list[Part]:
    tone = look.bloom[rng.randrange(3)]
    return [
        tube(3.6, 2.2, 0, -0.2, 0, look.earth[1]), tube(4, 0.6, 0, 1.6, 0, look.wood[1]), egg(4.6, 2.6, 4.6, 0, 1.6, 0, tone),
        egg(3.2, 2.2, 3.2, 0, 3, 0, shade(tone, 0.3)), ball(1.2, 0, 4.7, 0, CHERRY),
    ]


def gumdrops(look: Look, rng: Rng) -> list[Part]:
    made, first = [], rng.randrange(3)
    for i in range(4):
        a, w = 1.57 * i + rng.uniform(-0.3, 0.3), rng.uniform(1.9, 3)
        made.append(egg(w, w * 1.15, w, 1.7 * math.cos(a), -0.4, 1.7 * math.sin(a), (*look.leaf, *look.bloom)[(first + i) % 6]))
    return made


def bar_of_chocolate(look: Look, rng: Rng) -> list[Part]:
    """It sticks in the ground, with a bite taken off."""
    made = [block(5, 7, 1.2, 0, -1, 0, look.wood[1], (-14, 0, 6))]
    for i in range(5):
        x, y = -1.2 + 2.4 * (i % 2), 0.3 + 2 * (i // 2)
        made.append(block(2, 1.6, 1.4, x - 0.105 * y, y, -0.25 + 0.25 * y, look.wood[0], (-14, 0, 6)))
    return [*made, block(5.4, 2.4, 1.6, 0.1, -0.6, 0, look.bloom[0], (-14, 0, 6))]


def sweets(look: Look, rng: Rng) -> list[Part]:
    """Wrapped candies on the grass."""
    paint, turn = (*look.bloom, *look.leaf)[rng.randrange(6)], rng.uniform(0, 180)
    made = [ball(1.5, 0, 0, 0, paint, ghost=True)]
    return moved([*made, *(block(1, 0.9, 0.4, s * 1.1, 0.3, 0, shade(paint, 0.4), (0, 0, s * 20), ghost=True) for s in (-1, 1))], (0, 0, 0), turn)


def small_canes(look: Look, rng: Rng) -> list[Part]:
    made = []
    for i in range(3):
        made.append(tube(0.7, 0.9, 0, -0.1 + 0.8 * i, 0, RED if i % 2 else CREAM, ghost=True))
    return [*made, Part("block", (1.4, 0.7, 0.7), (0.4, 2.7, 0), RED, (0, 0, 14), ghost=True)]


def cane(look: Look) -> list[Part]:
    made = [tube(3.4, 1, 0, 0, 0, look.stone[2])]
    made += [tube(1.5, 1.4, 0, 0.8 + 1.3 * i, 0, RED if i % 2 else CREAM) for i in range(7)]
    made += moved(arc(5.4, 1.5, 1.5, 6, 0, 9.6, 0, (CREAM, RED), -90, 100), (0, 0, -1.95), 90)
    return [*made, block(0.3, 1, 0.3, 0, 7.4, -3.9, CREAM, ghost=True), ball(2.6, 0, 5, -3.9, look.glow[0])]


def biting_cupcake(look: Look) -> list[Part]:
    """It has eaten the start of the belt."""
    dark, frost, pale = look.bone[2], look.bloom[0], shade(look.bloom[0], 0.42)
    made = [block(26, 17, 3, 0, 0, 15, dark), block(25, 2.4, 28, 0, 14, 2, dark), block(22, 3.4, 5, 0, 14.4, -18, frost)]
    made += [block(2.4, 14, 26, s * 11.4, 0, 2, dark) for s in (-1, 1)]
    for i in range(20):  # the paper cup, open in front
        yaw = 18 * i + 9
        if min(yaw, 360 - yaw) > 34:
            made += moved([block(7, 18, 2.6, 0, -0.4, -21 - 0.05 * (i % 2), look.earth[1] if i % 2 else CREAM, (-5, 0, 0))], (0, 0, 0), yaw)
    made += [
        egg(56, 17, 56, 0, 14, 0, frost), egg(45, 15, 45, 1.5, 24, 0.6, pale), egg(32, 14, 32, -1, 33, 1, frost), egg(18, 12, 18, 0.6, 42, 1, pale),
        ball(10, 0.4, 51, 1, CHERRY), ball(2.4, -2.4, 57, -2.4, CREAM),
    ]
    made += limb([(0.4, 60, 1), (2, 65, 1), (6, 68, 1)], [1.2, 1], look.leaf[0])
    for s in (-1, 1):
        made += [
            ball(10.6, s * 9.4, 23, -20.4, CREAM), egg(5.6, 6.6, 3.4, s * 8.6, 25, -24.8, dark), ball(1.9, s * 7.4, 29.2, -25.9, CREAM),
            block(12.6, 3, 4, s * 9.8, 34, -20, look.wood[1], (0, 0, s * 17)), egg(6, 3.6, 3, s * 18.4, 19.4, -19.4, look.bloom[1]),
        ]
        for i in range(2):
            made += spike(2, 4.6 + 1.6 * i, 4.2, s * (2.4 + 4.6 * i), 15, -18.4, CREAM, 90, 180)
    rng = random.Random(look.name)
    for i in range(18):  # hundreds and thousands
        a, up = rng.uniform(0, 2 * math.pi), i % 3
        wide, y = (26.4, 20.8, 14.6)[up], (24.4, 33, 41.4)[up]
        made.append(block(1.1, 3, 1.1, wide * 0.86 * math.sin(a), y - 1, wide * 0.86 * math.cos(a), (*look.leaf, look.trim)[i % 4], (rng.uniform(30, 80), math.degrees(a), 0), ghost=True))
    return made


def canes(look: Look) -> list[Part]:
    """Two striped bows with a heart between them."""
    made: list[Part] = []
    for z in (-5.5, 5.5):
        made += arc(33.6, 2.7, 2.7, 14, 0, 9.4, z, (RED, CREAM), -90, 90)
        for s in (-1, 1):
            made += [tube(2.9, 2.5, s * 15.45, 0.9 + 2.2 * i, z, CREAM if i % 2 else RED) for i in range(4)]
            made += [tube(5.6, 1.4, s * 15.45, 0, z, look.stone[2]), ball(3.4, s * 15.45, 1, z * 1.6, (*look.leaf,)[int(z > 0)])]
    heart = look.bloom[0]
    made += [block(6.4, 6.4, 3, 0, 22.4, -7, heart, (0, 0, 45)), *(Part("tube", (6.4, 2.9, 6.4), (s * 2.26, 27.86, -7), heart, (90, 0, 0)) for s in (-1, 1)), egg(1.8, 2.6, 1, -3, 27.6, -8.6, CREAM, (0, 0, 30))]
    made += [block(1.6, 1.6, 12, 0, 25.4, 0, look.trim), *(ball(2.2, 15.2 * math.sin(a), 9.4 + 15.2 * math.cos(a) + 1, 0, look.glow[0]) for a in (-1.1, -0.55, 0.55, 1.1))]
    return made


def cake(look: Look) -> list[Part]:
    """Three layers, and a star that shines."""
    made = [tube(19, 1, 0, 1.2, 0, look.stone[0]), tube(9, 1.4, 0, 0, 0, look.stone[2])]
    y = 2.2
    for i, (wide, high, paint) in enumerate(((16, 5, look.bloom[0]), (11.6, 4.6, CREAM), (7.4, 4.2, look.leaf[0]))):
        icing, count = (CREAM, look.bloom[0], CREAM)[i], 10 - 2 * i
        made += [tube(wide, high, 0, y, 0, paint), tube(wide + 0.7, 1.2, 0, y + high - 0.9, 0, icing), tube(wide + 0.5, 0.8, 0, y, 0, icing)]
        made += ring(count, wide, lambda k, y=y, high=high, icing=icing: [egg(1.7, 2.4 - 0.8 * (k % 2), 1.2, 0, y + high - 2 + 0.6 * (k % 2), 0, icing)])
        if i < 2:
            made += ring(8 - 2 * i, wide - 2, lambda k, y=y, high=high: [ball(1.6, 0, y + high + 0.2, 0, CHERRY if k % 2 else look.trim)], 20)
        y += high
    return [*made, block(0.6, 2, 0.6, 0, y, 0, look.trim), *star(7.6, 1.5, 0, y + 4.4, 0, look.glow[0])]


def sundae(look: Look) -> list[Part]:
    """Scoops as large as hills, on biscuit, under chocolate."""
    choc, light = look.wood
    biscuit, dark = look.path
    pink, mint, vanilla = Paint("#FF9CC6"), Paint("#93E8CB"), Paint("#FFEDBE")
    made = octagon(112, 15, 0, -1, 0, biscuit) + octagon(114, 2.4, 0, 12.4, 0, CREAM) + octagon(90, 13, 0, 13, 0, dark) + octagon(92, 2.2, 0, 24.4, 0, CREAM)
    made += ring(16, 113, lambda i: [egg(8, 9 - 3 * (i % 2), 4, 0, 6.6 + 3 * (i % 2), 0, CREAM)], 11)
    made += ring(8, 112, lambda i: [block(16, 1.4, 1.2, 0, 3.6, -0.4, dark), block(1.4, 11, 1.2, -5, 0, -0.35, dark), block(1.4, 11, 1.2, 5, 0, -0.35, dark)])
    made += [
        egg(62, 54, 60, -23, 20, 3, pink), egg(60, 52, 58, 24, 20, 2, mint), egg(58, 54, 56, 0, 54, 4, vanilla),
        egg(50, 22, 48, 0, 90, 4, choc), egg(26, 18, 26, 0, 104, 4, CREAM), ball(15, 0, 118, 4, CHERRY), ball(3.4, -4, 127, -2, CREAM),
    ]
    made += limb([(0, 131, 4), (3, 139, 4), (10, 144, 4)], [1.8, 1.5], look.leaf[0])
    for i in range(11):  # chocolate that runs down
        a = math.radians(360 * i / 11)
        long = 15 + 7 * (i * 3 % 4)
        made.append(egg(9, long, 6, 25.6 * math.sin(a), 101 - long, 4 + 24.6 * math.cos(a), choc, (0, math.degrees(a), 0)))
    for x, lean, tone in ((-31, 24, biscuit), (-40, 32, dark)):  # wafers
        made += [block(8, 62, 8, x, 58, 16, tone, (0, 0, lean)), block(8.6, 5, 8.6, x + 6 - lean * 0.2, 74, 16, choc, (0, 0, lean))]
    made += [Part("tube", (7, 74, 7), (40, 96, 14), RED, (0, 0, -26)), *(Part("tube", (7.4, 6, 7.4), (24 + 6.8 * i, 63 + 14 * i, 14), CREAM, (0, 0, -26)) for i in range(5))]
    for s in (-1, 1):  # dimples and a river of chocolate down the biscuit
        made += moved([block(10, 16, 1.8, 0, -1, -56.8, choc, ghost=True), block(10, 1.2, 13, 0, 14.4, -51, choc, ghost=True), block(9, 14, 1.8, 0, 13, -45.8, choc, ghost=True), block(2.4, 14, 1.8, 2, 0, -57.3, light, ghost=True)], (0, 0, 0), 45 * s)
    rng = random.Random(look.name)
    for i in range(34):
        a, up, scoop = rng.uniform(-1.4, 1.4), rng.uniform(-0.1, 0.8), ((-23, 47, 3, 31, 27), (24, 46, 2, 30, 26), (0, 81, 4, 29, 27))[i % 3]
        x, y, z, wide, high = scoop
        flat = math.cos(up)
        made.append(block(1.6, 5, 1.6, x + wide * flat * math.sin(a), y + high * math.sin(up) - 2.5, z - wide * flat * math.cos(a) * 0.98, (*look.leaf, *look.bloom)[i % 6], (rng.uniform(-60, 60), 0, rng.uniform(-70, 70)), ghost=True))
    return made


LOOK = Look(
    "candy", "a land of sweets with a cupcake that bites and a mountain of ice cream", "day",
    ground=paints("#FFC4DD", "#FFD0E4"), cap=paints("#FF8FC1", "#FFF2F8"),
    earth=paints("#8D5A3C", "#9C6746", "#7B4D33"), path=paints("#F5D29B", "#E8BB79"),
    trim=Paint("#FFDD45"), belt=paints("#F0407E", "#FFB6D2"),
    stone=paints("#FFF6EE", "#FFD6E8", "#C985AE"), wood=paints("#6E412A", "#93603F"),
    leaf=paints("#5FD9BC", "#FFA24D", "#A98BFF"), bloom=paints("#FF6FAE", "#7CCBFF", "#FFE26A"),
    glow=paints("#FFEF80 glow", "#7DF1FF glow"), sea=paints("#7FD8FF", "#F2FCFF"),
    bone=paints("#E0A060", "#B97638", "#4A1B30"),
    trees=(lollipop, floss), bushes=(cupcake, gumdrops, bar_of_chocolate, boulder), herbs=(sweets, small_canes),
    lamp=cane, portal=biting_cupcake, arch=canes, prize=cake, mountain=sundae,
)
