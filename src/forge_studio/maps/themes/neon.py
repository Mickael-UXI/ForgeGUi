"""A city of light at night: a robot that eats, rings of light, a core and towers with signs."""

from __future__ import annotations

import math
import random

from forge_studio.maps.forms import arc, limb, octagon, spike
from forge_studio.maps.looks import Look, paints
from forge_studio.maps.parts import Paint, Part, ball, block, moved, tube, wedge
from forge_studio.maps.plants import Rng, blades

GLASS, LIME, SUN = Paint("#8FE9FF", "glass"), Paint("#A8FF3E", "glow"), Paint("#FFD23F", "glow")


def light_tree(look: Look, rng: Rng) -> list[Part]:
    """A tree of frames that float above each other."""
    high, first = rng.uniform(5, 7), rng.randrange(3)
    made = [block(3, 0.8, 3, 0, -0.1, 0, look.stone[2], (0, 45, 0)), tube(0.9, high + 7.6, 0, 0, 0, look.stone[0])]
    for i, wide in enumerate((7.4, 5.4, 3.4)):
        y, paint = high + 2.5 * i, look.leaf[(first + i) % 3]
        made += [block(wide, 1.5, wide, 0, y, 0, look.wood[1], (0, 22 * i, 0)), block(wide + 0.5, 0.5, wide + 0.5, 0, y + 0.5, 0, paint, (0, 22 * i, 0))]
    return made


def mast(look: Look, rng: Rng) -> list[Part]:
    """A dish that listens to the stars."""
    high = rng.uniform(9, 12)
    made = [block(3.6, 1.4, 3.6, 0, -0.2, 0, look.stone[2]), tube(1.3, high, 0, 1, 0, look.stone[0]), *(tube(1.8, 0.5, 0, 1 + high * f, 0, look.leaf[k]) for k, f in enumerate((0.34, 0.6)))]
    return [*made, Part("tube", (6.4, 0.9, 6.4), (0, high + 1.6, -0.6), look.stone[0], (62, 0, 0)), Part("tube", (4.4, 0.5, 4.4), (0, high + 1.9, -1.1), look.leaf[1], (62, 0, 0)), *limb([(0, high + 1.6, -0.6), (0, high + 3.2, -3.6)], [0.5], look.stone[0]), ball(1.1, 0, high + 2.9, -4, look.leaf[2])]


def server(look: Look, rng: Rng) -> list[Part]:
    made, w = [], rng.uniform(3, 3.8)
    for i in range(2):
        x, high = 1.05 * w * i, rng.uniform(3.4, 5.6)
        made += [block(w, high, w * 0.9, x, -0.1, 0.4 * i, look.stone[2]), block(w * 1.02, 0.3, w * 0.92, x, high - 0.6, 0.4 * i, look.leaf[(i + 1) % 3])]
        made += [block(w * 0.7, 0.35, 0.3, x, 0.7 + 1.1 * k, 0.4 * i - w * 0.45, look.leaf[(i + k) % 3]) for k in range(min(2, int(high / 1.3) - 1))]
    return made


def cubes(look: Look, rng: Rng) -> list[Part]:
    """They float, nobody knows how."""
    made = [block(3.6, 0.7, 3.6, 0, -0.2, 0, look.stone[2], (0, 45, 0)), block(2.6, 0.3, 2.6, 0, 0.4, 0, look.leaf[1], (0, 45, 0))]
    for i in range(3):
        w = (2, 1.4, 1)[i]
        made.append(block(w, w, w, rng.uniform(-0.5, 0.5), 1.5 + 2.1 * i, rng.uniform(-0.5, 0.5), look.leaf[i], (rng.uniform(0, 45), rng.uniform(0, 90), rng.uniform(0, 45)), ghost=True))
    return made


def barrier(look: Look, rng: Rng) -> list[Part]:
    made = [block(6.6, 1.7, 1, 0, 1.5, 0, look.stone[0]), *(block(0.9, 3.4, 1.7, x, -0.1, 0, look.stone[2]) for x in (-2.7, 2.7))]
    return made + [block(1.1, 1.74, 1.06, -1.5 + 1.5 * i, 1.48, 0, look.leaf[2]) for i in range(3)]


def pixels(look: Look, rng: Rng) -> list[Part]:
    return [block(w, w, w, rng.uniform(-1, 1), -0.1, 1.1 * i - 1, look.leaf[rng.randrange(3)], (0, rng.uniform(0, 90), 0), ghost=True) for i, w in enumerate((0.9, 0.6, 0.75))]


def post(look: Look) -> list[Part]:
    dark, steel = look.stone[2], look.stone[0]
    return [
        block(3, 1, 3, 0, 0, 0, dark), block(3.2, 0.3, 3.2, 0, 0.5, 0, look.glow[0]), block(1.3, 11, 1.3, 0, 1, 0, steel), block(0.6, 8, 0.5, 0, 2.4, -0.7, look.glow[0]),
        block(1.3, 1.1, 5.4, 0, 11.4, -1.9, steel), block(0.8, 0.4, 4, 0, 11.05, -2.3, look.glow[1]), block(2.2, 0.8, 1.6, 0, 11.5, -4.4, dark),
    ]


def robot(look: Look) -> list[Part]:
    """The head of a machine as large as a house. The belt comes out of its jaw."""
    steel, shade, dark = look.bone
    cyan, pink = look.glow
    made = [
        block(23, 15, 3, 0, 0, 17, dark), block(24, 2, 28, 0, 13.8, 4, dark),
        block(38, 6, 26, 0, 14.8, -2, steel), block(42, 20, 26, 0, 20, 5, steel), block(36, 4, 22, 0, 39.6, 5, shade), block(22, 2.4, 16, 0, 43, 5, steel),
        # the visor with its eyes
        block(37, 11, 3, 0, 24, -8.4, dark), block(38.4, 1.1, 3.4, 0, 35, -8.4, cyan), block(38.4, 1.1, 3.4, 0, 22.8, -8.4, cyan),
        block(9, 1.6, 2, 0, 18.4, -14.8, dark), block(7, 0.7, 2.2, 0, 18.9, -14.9, pink), block(3, 7.6, 2.4, 0, 38.4, -7.4, shade),
        tube(1.4, 11, 0, 45, 6, steel), ball(4.6, 0, 55, 6, pink),
    ]
    for s in (-1, 1):
        made += [
            block(2.4, 14, 27, s * 11.4, 0, 4, dark), block(8, 15, 25, s * 15.4, 0, 1, shade), block(9.4, 5, 29, s * 15.4, 0, -0.6, steel), block(0.8, 1, 25, s * 20.2, 3, -0.6, cyan),
            # eyes, with a light in the light
            block(9, 7.4, 1.4, s * 9.4, 25.8, -10.2, cyan), block(3.6, 3.6, 1.4, s * 8.6, 27.8, -10.7, Paint("#FFFFFF", "glow")), block(11, 2.2, 1.8, s * 9.4, 33, -10.6, steel, (0, 0, s * 12)),
            # ears
            Part("tube", (15, 4, 15), (s * 22.6, 30, 5), shade, (0, 0, 90)), Part("tube", (11, 4.6, 11), (s * 22.9, 30, 5), pink, (0, 0, 90)), Part("tube", (7, 5.4, 7), (s * 23.1, 30, 5), dark, (0, 0, 90)),
            tube(1.2, 13, s * 21.6, 37, 5, steel), ball(2.8, s * 21.6, 49.6, 5, cyan),
            *(block(1, 1, 0.8, s * 16.6, 16.4 + 1.8 * i, -14.9, (cyan, pink, SUN)[i]) for i in range(2)), block(4.4, 0.8, 0.9, s * 12.4, 17, -14.9, dark),
        ]
        for i in range(3):  # teeth of light
            made += [block(2.6, 3, 2, s * (1.7 + 3.4 * i), 12.4, -13.4, steel), block(2, 1, 2.2, s * (1.7 + 3.4 * i), 12, -13.55, cyan)]
        for i in range(3):
            made += limb([(s * (17 + 1.6 * i), 22 - 2 * i, 17), (s * (22 + 2 * i), 14, 21), (s * (21 + 2 * i), 0, 20)], [1.8, 1.8], (shade, dark, shade)[i])
    return made


def light_gate(look: Look) -> list[Part]:
    """Rings with eight sides that one runs through."""
    made: list[Part] = []
    for i, (z, wide) in enumerate(((-9, 34.0), (0, 37.0), (9, 34.0))):
        paint = look.glow[i % 2]
        made += arc(wide, 2.8, 3, 6, 0, 11.4, z, (look.stone[2],), -135, 135)
        made += arc(wide - 1.6, 1, 3.5, 6, 0, 11.4, z, (paint,), -135, 135)
        made += [block(6, 1.8, 5, s * wide * 0.44, 0, z, look.stone[1]) for s in (-1, 1)]
    made += [block(1.1, 1.1, 18, x, y, 0, look.stone[0]) for x, y in ((-14.6, 19), (14.6, 19), (0, 27.6))]
    return [*made, *spike(1.4, 4, 7, 0, 30.4, -9, look.glow[1], 90, 180)]


def core(look: Look) -> list[Part]:
    """Energy in a tube."""
    dark, steel = look.stone[2], look.stone[0]
    cyan, pink = look.glow
    made = [
        *octagon(19, 1.6, 0, 0, 0, dark), *octagon(16.6, 1.4, 0, 1.6, 0, look.stone[1]), tube(14, 0.5, 0, 2.9, 0, cyan), tube(12, 2.6, 0, 3, 0, dark), tube(12.8, 0.8, 0, 4.6, 0, steel),
        tube(11, 13, 0, 5.6, 0, GLASS, ghost=True), tube(12.8, 0.8, 0, 18.4, 0, steel), tube(11.4, 2, 0, 19, 0, dark), tube(8, 1, 0, 20.8, 0, pink), tube(2, 3.4, 0, 21.4, 0, steel),
        block(4.8, 4.8, 4.8, 0, 9.4, 0, cyan, (35, 45, 0)), block(3, 3, 3, 0, 10.3, 0, Paint("#FFFFFF", "glow"), (10, 20, 40)),
    ]
    made += [Part("tube", (0.7, 10, 0.7), (6.2 * math.sin(a), 12, 6.2 * math.cos(a)), steel) for a in (0.8, 2.36, 3.93, 5.5)]
    for i, (wide, y) in enumerate(((17, 9), (18.6, 12.4), (17, 15.8))):
        for k in range(12):
            a = math.radians(30 * k)
            made.append(block(wide * 0.17, 0.5, 0.5, wide / 2 * math.sin(a), y + 1.3 * math.sin(a + 2 * i), wide / 2 * math.cos(a), (pink, cyan, pink)[i], (0, 30 * k, 0), ghost=True))
    return made


def skyline(look: Look) -> list[Part]:
    """Towers with lit floors."""
    rng, cyan, pink = random.Random(look.name), *look.glow
    dark, steel = Paint("#23234A"), Paint("#34346A")
    made = octagon(114, 15, 0, -1, 0, look.earth[1]) + octagon(115.6, 0.9, 0, 11, 0, cyan) + octagon(112, 1, 0, 13.7, 0, look.path[0])
    towers = ((0, -8, 26, 92), (-27, -14, 20, 66), (27, -12, 21, 74), (-45, -4, 14, 44), (45, -6, 15, 50), (-17, 14, 22, 104), (18, 14, 20, 84), (-38, 18, 17, 78), (39, 18, 18, 92))
    for i, (x, z, wide, high) in enumerate(towers):
        paint, light = (dark, steel)[i % 2], (cyan, pink, SUN, look.leaf[0])[i % 4]
        front = z - wide * 0.45
        made += [block(wide, high, wide * 0.9, x, 14, z, paint), block(wide * 0.76, 7, wide * 0.68, x, 14 + high, z, (steel, dark)[i % 2]), block(wide + 0.7, 1, wide * 0.9 + 0.7, x, 13.3 + high, z, light)]
        for side in (-1, 1):
            made.append(block(0.9, high - 1, 0.9, x + side * wide / 2, 14, front, light))
        rows = int(high / 9)
        for r in range(rows):
            for c in range(3):
                if rng.random() < 0.72:
                    made.append(block(wide * 0.21, 4.4, 0.7, x + (c - 1) * wide * 0.29, 19 + 9 * r, front, (light, SUN, Paint("#C8D4FF", "glow"))[rng.randrange(3)], ghost=True))
        if i % 2:
            made += [tube(1, 15, x, 21 + high, z, steel), ball(2.4, x, 35 + high, z, pink)]
    # a sign as high as a house, and one with a ring
    made += [block(15, 27, 1.4, 0, 60, -22.4, dark), *(block(16, 1.1, 1.8, 0, y, -22.5, pink) for y in (59.6, 86.4)), *(block(1.1, 27, 1.8, s * 7.6, 60, -22.45, pink) for s in (-1, 1))]
    made += [wedge(1.2, 13, 8.4, -2, 71.4, -23.4, SUN, (0, 90, 0)), wedge(1.2, 13, 8.4, 2, 62.4, -23.4, SUN, (180, 90, 0))]  # lightning
    made += arc(34, 1.4, 1.4, 16, -17, 128, 14, (cyan,)) + arc(26, 1, 1, 16, -17, 128, 14, (pink,))
    for s in (-1, 1):
        made += moved([block(9, 14.6, 1, 0, -0.6, -57.4, dark), block(7, 1, 1.4, 0, 4, -57.6, pink), block(7, 1, 1.4, 0, 8, -57.6, cyan)], (0, 0, 0), 45 * s)
    return made


LOOK = Look(
    "neon", "a city of light at night with a hungry robot, rings of light and towers with signs", "neon",
    ground=paints("#2A2A55", "#33336A"), cap=paints("#3A3A78", "#16E0FF glow"),
    earth=paints("#1E1E40", "#26264E", "#181834"), path=paints("#4B4B86", "#5A5A9C"),
    trim=Paint("#16E0FF", "glow"), belt=paints("#7A2BFF", "#FF5CF4 glow"),
    stone=paints("#C9CEF5", "#6E72B8", "#2B2B58"), wood=paints("#5B5FA8", "#3C3F7C"),
    leaf=paints("#1CFFB8 glow", "#23B6FF glow", "#FF4FD0 glow"), bloom=paints("#FF4FD0 glow", "#23B6FF glow", "#FFD23F glow"),
    glow=paints("#16E0FF glow", "#FF3FC8 glow"), sea=paints("#15153A", "#7A2BFF glow"),
    bone=paints("#D7DCFF", "#8A8FCC", "#0E0E22"),
    trees=(light_tree, mast), bushes=(server, cubes, barrier), herbs=(blades, pixels),
    lamp=post, portal=robot, arch=light_gate, prize=core, mountain=skyline,
)
