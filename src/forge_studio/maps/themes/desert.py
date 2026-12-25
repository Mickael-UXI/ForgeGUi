"""Desert with a lost kingdom: a worm of the sand, winged suns and a pyramid with a golden tip."""

from __future__ import annotations

import math
import random

from forge_studio.maps.forms import arc, egg, limb, spike, stairs
from forge_studio.maps.looks import Look, paints
from forge_studio.maps.parts import Paint, Part, ball, block, moved, tube
from forge_studio.maps.plants import Rng, blades, boulder, flowers, palm, pebbles

LAPIS, RUBY = Paint("#2456C9"), Paint("#E0344B")


def saguaro(look: Look, rng: Rng) -> list[Part]:
    """A cactus with arms and flowers."""
    high, skin = rng.uniform(8, 12), look.leaf[0]
    made = [tube(2.6, high, 0, -0.4, 0, skin), egg(2.6, 2.4, 2.6, 0, high - 1.6, 0, skin), ball(1.5, 0, high + 0.3, 0, look.bloom[0])]
    for s in (-1, 1):
        y, up = high * rng.uniform(0.32, 0.6), rng.uniform(2.6, 4)
        made += [Part("tube", (1.7, 3, 1.7), (s * 2.4, y, 0), skin, (0, 0, 90)), tube(1.7, up, s * 3.6, y - 0.6, 0, skin), ball(1.7, s * 3.6, y + up - 1.4, 0, skin)]
    return made


def barrel_cactus(look: Look, rng: Rng) -> list[Part]:
    made = []
    for x, z, w in ((0, 0, 3.4), (2.5, 0.8, 2.3)):
        yaw = rng.uniform(0, 60)
        made += [egg(w, w * 0.9, w, x, -0.4, z, look.leaf[0]), egg(w * 1.05, w * 0.84, w * 0.3, x, -0.34, z, look.leaf[1], (0, yaw, 0)), ball(w * 0.36, x, w * 0.4, z, look.bloom[rng.randrange(3)])]
    return made


def jars(look: Look, rng: Rng) -> list[Part]:
    clay, dark = Paint("#C9683C"), Paint("#A24E2B")
    made = [tube(2.7, 0.5, 0, 1.1, 0, LAPIS)]
    for x, z, w in ((0, 0, 2.6), (2.4, 0.6, 1.9)):
        made += [egg(w, w * 1.15, w, x, -0.1, z, clay), tube(w * 0.62, w * 0.42, x, w * 0.95, z, dark)]
    return [*made, tube(2.1, 0.4, 0, 3.3, 0, clay)]


def column(look: Look, rng: Rng) -> list[Part]:
    light, middle, _ = look.stone
    high = rng.uniform(5, 9)
    return [
        block(4.2, 1.2, 4.2, 0, -0.2, 0, middle), tube(2.8, high, 0, 0.8, 0, light), tube(3.2, 0.7, 0, high * 0.7, 0, LAPIS), tube(3.6, 0.9, 0, high + 0.5, 0, look.trim),
        block(3.6, 0.9, 3.6, 0, high + 1.3, 0, middle, (3, 14, -4)), Part("tube", (2.7, 3.6, 2.7), (3.8, 1.1, 1.6), light, (rng.uniform(-6, 6), rng.uniform(0, 90), 88)),
    ]


def brazier(look: Look) -> list[Part]:
    light, middle, dark = look.stone
    return [
        block(3.4, 1, 3.4, 0, 0, 0, dark), block(2.3, 7, 2.3, 0, 0.8, 0, light), block(2.5, 0.8, 2.5, 0, 3.4, 0, LAPIS), block(2.6, 0.7, 2.6, 0, 7.2, 0, look.trim),
        tube(4, 1.3, 0, 7.8, 0, middle), tube(3.2, 0.3, 0, 8.9, 0, dark), block(2.1, 1.7, 2.1, 0, 9, 0, look.glow[0], (0, 25, 0), ghost=True), block(1.3, 1.9, 1.3, 0, 10.2, 0, look.trim, (0, 60, 8), ghost=True),
    ]


def worm(look: Look) -> list[Part]:
    """It came out of the sand with its mouth open."""
    skin, shade, dark = look.bone
    white = look.stone[0]
    made = [Part("tube", (33, 2, 33), (0, 9, 21), dark, (90, 0, 0)), *(block(2.4, 13, 27, s * 12.4, -0.2, 6, dark) for s in (-1, 1)), block(24, 2.4, 27, 0, 15.6, 6, dark)]
    for i, (wide, thick, z, deep) in enumerate(((42, 7.2, -14, 7), (47, 9, -7.4, 8), (51, 11, 0.6, 9), (49, 10, 9, 9), (44, 9, 17, 8))):
        made += arc(wide, thick, deep, 14, 0, 9, z, (skin, skin, shade) if i % 2 else (shade, skin), -128, 128)
    lip = Paint("#D65A6E")
    made += arc(30, 2.6, 5.4, 14, 0, 9, -17.6, (lip,), -124, 124)
    for i in range(9):  # teeth that point to the middle, short ones at the sides
        a = math.radians(-92 + 23 * i)
        long = 7.4 if abs(i - 4) < 3 else 4.6
        points = [(r * math.sin(a), 9 + r * math.cos(a), -17.4 + 0.5 * k) for k, r in enumerate((13.4, 13.4 - long * 0.6, 13.4 - long))]
        made += limb(points, [2.9, 1.7], white, over=0.1)
    for s in (-1, 1):
        made += [egg(30, 12, 26, s * 25, -5, -4, look.cap[0]), egg(18, 8, 15, s * 17, -3.6, -18.6, look.cap[1]), egg(20, 9, 20, s * 20, -3, 20, look.cap[0])]
        made += [ball(3.4, s * (8 + 6 * i), 32.4 - 3.4 * i, -10 + 2 * i, look.glow[1]) for i in range(3)]
    for i in range(5):  # plates on the back
        made += spike(3.4, 8 - abs(i - 2), 9, 0, 32.6 + 0.9 * (2 - abs(i - 2)), -8 + 7 * i, look.trim, 0, 10)
    return made


def winged_sun(look: Look) -> list[Part]:
    """Two pylons and a sun with wings above the way."""
    light, middle, _ = look.stone
    gold = look.trim
    made = [block(42, 4.6, 6.6, 0, 20, 0, light), block(46, 1.8, 8.4, 0, 24.4, 0, middle), block(38, 1.2, 7, 0, 21.6, 0, LAPIS), Part("tube", (8.6, 1.8, 8.6), (0, 25, -4.8), look.glow[0], (90, 0, 0))]
    for s in (-1, 1):
        for i, (wide, y) in enumerate(((10.4, 0), (9.2, 7), (8, 14))):
            made.append(block(wide, 7.2 if i < 2 else 6.4, wide, s * 16.4, y - 0.2, 0, light if i % 2 == 0 else middle))
        made += [block(4.6, 9, 0.8, s * 16.4, 6, -5, LAPIS), block(2.4, 6, 0.8, s * 16.4, 7.4, -5.5, gold), ball(1.8, s * 16.4, 13, -5, RUBY), block(11.4, 1.6, 11.4, s * 16.4, -0.4, 0, look.stone[2])]
        for i, (long, paint) in enumerate(((13, gold), (10.6, LAPIS), (8, RUBY))):
            made.append(block(long, 1.9, 1.2, s * (3.8 + long / 2), 25.4 - 1.9 * i, -5.1 + 0.06 * i, paint, (0, 0, s * (9 - 4 * i))))
    return made


def scarab(look: Look) -> list[Part]:
    """A golden beetle that lifts the sun."""
    gold, pale, light = look.trim, Paint("#FFF0A8"), look.stone[0]
    teal = Paint("#18B8A6")
    made = [
        block(19, 1.6, 17, 0, 0, 0, look.stone[2]), block(16, 1.6, 14, 0, 1.6, 0, light), block(12, 1.6, 10, 0, 3.2, 0, LAPIS), block(12.6, 0.6, 10.6, 0, 4.4, 0, gold),
        egg(9.4, 11, 6, 0, 5, 0, teal), egg(4.8, 9.6, 3, -2.3, 5.2, -2, gold), egg(4.8, 9.6, 3, 2.3, 5.2, -2, gold), block(0.6, 8.8, 0.8, 0, 5.8, -3.4, teal),
        egg(7.4, 4, 5, 0, 14.4, -0.4, gold), egg(4.6, 2.8, 3.6, 0, 17.2, -0.6, teal), ball(8.4, 0, 21.4, 0, look.glow[0]), *(ball(1, s * 1.5, 18.4, -2.2, RUBY) for s in (-1, 1)),
    ]
    for s in (-1, 1):
        made += limb([(s * 3, 16.6, 0), (s * 6.4, 20.6, 0), (s * 4.2, 24.6, 0)], [1.4, 1.2], gold)
        made += limb([(s * 4, 8, 0), (s * 7.4, 7, -1), (s * 7, 4.4, -1.6)], [1.3, 1.1], gold)
        for i in range(4):  # wings
            a = math.radians(74 - 21 * i)
            long = 12.4 - 1.5 * i
            at = (s * (3.8 + long / 2 * math.sin(a)), 12 + long / 2 * math.cos(a), 1.3 + 0.24 * i)
            made.append(Part("block", (2.6, long, 0.9), at, (gold, teal, gold, LAPIS)[i], (0, 0, -s * math.degrees(a))))
            made.append(Part("block", (2.7, 1.9, 1), (s * (3.8 + (long - 1.2) * math.sin(a)), 12 + (long - 1.2) * math.cos(a), 1.26 + 0.24 * i), pale, (0, 0, -s * math.degrees(a))))
    return made


def pyramid(look: Look) -> list[Part]:
    light, middle, dark = look.stone
    gold, rng = look.trim, random.Random(look.name)
    made: list[Part] = []
    count, high, back = 10, 9.4, 8.0  # so far behind its stairs and statues that they fit
    for i in range(count):
        wide = 118 - 11.2 * i
        paint = gold if i > 7 else (look.path[0], light, look.path[1])[i % 3]
        made.append(block(wide, high + 0.6, wide, 0, -1 + high * i, back, paint))
        if i < 8:
            for k in range(4 - i // 3):  # stones that stand out, and gaps
                w = rng.uniform(5, 11)
                x = rng.uniform(9, wide / 2 - w / 2 - 1) * rng.choice((-1, 1))
                made.append(block(w, high * 0.46, 1.6, x, -0.6 + high * (i + 0.5 * (k % 2)), back - wide / 2 - 0.05 * k, (middle, light)[k % 2]))
    top = -1 + high * count
    made += [block(4, 6, 4, 0, top, back, gold), ball(11, 0, top + 9, back, look.glow[0], ghost=True)]
    # the way in
    made += stairs(20.3, 19.6, 18, 9, 0, -1, -55, (light, middle))
    made += moved([
        block(27, 25, 9, 0, 17.6, -49.6, light), block(31, 4, 11, 0, 42, -49.6, middle), block(23, 2.4, 9.8, 0, 38, -49.7, LAPIS), block(12, 17, 1.4, 0, 18, -54.4, look.bone[2]), block(7.6, 13.6, 1.2, 0, 18.2, -55, look.glow[0], ghost=True),
        Part("tube", (8, 1.6, 8), (0, 47.8, -53), gold, (90, 0, 0)), *(block(3, 19, 3, s * 8.6, 18, -55, gold) for s in (-1, 1)),
    ], (0, 0, back))
    for s in (-1, 1):
        x, z = s * 45, -58
        made += [  # an obelisk
            block(13, 4, 13, x, -1, z, dark), block(8, 30, 8, x, 2.6, z, light), block(6.8, 20, 6.8, x, 32, z, light), block(5, 4, 5, x, 51.8, z, gold), block(2.6, 4, 2.6, x, 55.6, z, gold),
            *(block(4.4, 3, 0.9, x, 8 + 7 * i, z - 4.2 + 0.6 * (i > 3), (LAPIS, RUBY, gold)[i % 3]) for i in range(6)),
        ]
        made += moved(jackal(look), (s * 25, 0, -58), 90 * s)
    return made


def jackal(look: Look) -> list[Part]:
    """It lies on its socle and looks to the way in."""
    gold = look.trim
    return [
        block(8, 5, 19, 0, -1, 0, look.stone[2]), egg(6.4, 6.6, 13, 0, 3.4, 3.4, LAPIS), egg(5.6, 9, 5.8, 0, 3.6, -2, LAPIS), tube(4.8, 1.6, 0, 11, -2.6, gold),
        block(4, 3.6, 4.4, 0, 12.4, -3.4, LAPIS), block(2.3, 1.9, 4.6, 0, 12.6, -7.4, LAPIS), block(1.3, 0.9, 0.9, 0, 14, -9.6, gold),
        *(block(1.8, 1.7, 8.4, e, 4, -5, LAPIS) for e in (-1.7, 1.7)), *(q for e in (-1.2, 1.2) for q in spike(1.1, 6.4, 2.2, e, 15.6, -2.8, LAPIS, 90)),
    ]


LOOK = Look(
    "desert", "desert with a lost kingdom, a worm of the sand and a pyramid with a golden tip", "day",
    ground=paints("#EFCB84", "#F5D798"), cap=paints("#F7DDA0", "#E0B469"),
    earth=paints("#C97C45", "#D68F57", "#B86C39"), path=paints("#DDB57E", "#CBA169"),
    trim=Paint("#FFC42E"), belt=paints("#8042D8", "#CDA6FF"),
    stone=paints("#FBEBC8", "#E2C08A", "#A47A4B"), wood=paints("#A06C3C", "#7B4E2A"),
    leaf=paints("#3C9E5C", "#5BC272", "#A3D65E"), bloom=paints("#FF5F8F", "#FF9B34", "#FFFFFF"),
    glow=paints("#FFC04A glow", "#45EBD9 glow"), sea=paints("#24B3BE", "#CFF8F1"),
    bone=paints("#E3A877", "#C68455", "#3B1524"),
    trees=(saguaro, palm), bushes=(boulder, barrel_cactus, jars, column), herbs=(blades, flowers, pebbles),
    lamp=brazier, portal=worm, arch=winged_sun, prize=scarab, mountain=pyramid,
)
