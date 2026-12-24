"""Green hills with flowers, a giant frog and a tree as high as a mountain."""

from __future__ import annotations

import math
import random

from forge_studio.maps.forms import arc, coins, egg, limb, octagon, ring, spike
from forge_studio.maps.looks import Look, paints
from forge_studio.maps.parts import Paint, Part, Vec, ball, block, moved, tube
from forge_studio.maps.plants import Rng, birch, blades, boulder, bush, flowers, mushrooms, oak

PINK, RED = Paint("#FF8FA8"), Paint("#FF5A5A")


def log(look: Look, rng: Rng) -> list[Part]:
    """A fallen trunk with mushrooms on it."""
    wood, dark = look.wood
    made = [
        Part("tube", (3.2, 8.4, 3.2), (0, 1.3, 0), wood, (0, 0, 90)),
        Part("tube", (2.4, 8.6, 2.4), (0, 1.3, 0), look.path[0], (0, 0, 90)),
        block(1.2, 2.6, 1.2, 1.6, 2, 0.4, dark, (0, 0, -24)),
        tube(0.7, 1.3, -2.2, 2.6, -0.4, look.stone[0], ghost=True), egg(2.2, 1.2, 2.2, -2.2, 3.8, -0.4, RED, ghost=True), egg(1.5, 0.9, 1.5, -0.6, 2.7, -0.7, RED, ghost=True),
    ]
    return made


def lantern(look: Look) -> list[Part]:
    wood, dark = look.wood
    return [
        block(2.8, 0.9, 2.8, 0, 0, 0, look.stone[2]), block(1.2, 10.6, 1.2, 0, 0.6, 0, wood),
        block(1.05, 1.05, 5.2, 0, 10.4, -1.9, wood), block(0.9, 0.9, 3.4, 0, 8.3, -1.4, dark, (42, 0, 0)),
        block(0.3, 1.2, 0.3, 0, 9.4, -3.7, dark, ghost=True), block(2.6, 0.6, 2.6, 0, 8.9, -3.7, dark),
        block(1.8, 2.2, 1.8, 0, 6.8, -3.7, look.glow[0]), block(2.2, 0.5, 2.2, 0, 6.4, -3.7, dark),
        block(2, 1.2, 2, 0, 1.4, 0, look.leaf[1], (0, 30, 0), ghost=True),
    ]


def frog(look: Look) -> list[Part]:
    """The king of the pond. The belt is his tongue."""
    skin, shade, dark = look.bone
    white, gold = look.stone[0], look.trim
    made = [
        # the mouth
        block(23, 15, 3, 0, 0, 19, dark), block(24, 2, 30, 0, 13.7, 5, dark),
        # head, back and lips
        egg(60, 28, 46, 0, 14, 6, skin), egg(46, 30, 34, 0, 6, 22, shade),
        block(21, 3.4, 4, 0, 13.4, -15.4, shade),
        # the crown
        tube(12.4, 3.4, 0, 40.4, 2, gold), tube(9.6, 1, 0, 43.2, 2, RED),
    ]
    for s in (-1, 1):
        made += [
            block(2.4, 14, 28, s * 11.4, 0, 5, dark),
            block(11, 3.6, 5, s * 15, 14.8, -13.4, shade, (0, -s * 14, s * 14)),
            egg(17, 25, 38, s * 19, -4, 4, skin), egg(6, 4.4, 3, s * 20.4, 11, -13.6, PINK),
            # front legs with toes
            egg(14, 9, 17, s * 21.4, -2, -13, skin),
            *(egg(4.8, 3.6, 6, s * (16.6 + 4.4 * i), -0.8, -21.4 + 0.6 * abs(i - 1), shade) for i in range(3)),
            # eyes on top
            egg(15, 14, 13, s * 14, 31, -3, skin), ball(11.6, s * 14, 32.4, -8, white),
            egg(6.6, 8, 4, s * 13.2, 34.2, -12.6, dark), ball(2.2, s * 11.6, 39.4, -13.6, white),
            egg(2, 1.4, 1.2, s * 3.2, 30.6, -14.9, shade),
            # spots
            egg(9, 3, 9, s * 9, 38.6, 13, shade), egg(6, 5, 7, s * 24, 28, 9, shade), egg(4.6, 3.4, 4, s * 23, 21.6, -7.6, shade),
        ]
    for i in range(6):
        made += moved(spike(1.4, 4.6, 5, 0, 43.4, -5.4, gold, 90), (0, 0, 2), 60 * i)
        made += moved([ball(1.7, 0, 41.2, -6, look.glow[1])], (0, 0, 2), 60 * i + 30)
    return made


def bower(look: Look) -> list[Part]:
    """Two bent trunks that meet, with leaves and flowers over them."""
    made: list[Part] = []
    for z in (-7, 7):
        for s in (-1, 1):
            way: list[Vec] = [(s * 13.8, -0.5, z), (s * 15.2, 9, z), (s * 12.6, 17, z), (s * 6.8, 22, z), (0, 23.6, z)]
            made += limb(way, [2.3, 2, 1.8, 1.6], look.wood[0])
            made += [block(4.4, 1.3, 4.4, s * 13.8, 0, z, look.stone[1]), egg(5.4, 3.6, 5.4, s * 16, -0.4, z * 1.35, look.leaf[1])]
    rng = random.Random(look.name)
    for i, (x, y) in enumerate(((-15.6, 10), (-12.8, 17.6), (-6.8, 22.4), (0, 24), (6.8, 22.4), (12.8, 17.6), (15.6, 10))):
        made.append(egg(7.6, 5.8, 20 + i % 2, x, y - 2.2, 0, look.leaf[i % 2]))
        for k in range(3):
            deep = -9.6 if k == 0 else rng.uniform(-7, 7)
            made.append(ball(2.3 if k == 0 else 1.8, x + rng.uniform(-2, 2), y + (0.4 if k == 0 else 2.6), deep, look.bloom[(i + k) % 3], ghost=True))
    return made


def gold_pot(look: Look) -> list[Part]:
    """What waits at the end of the rainbow."""
    iron, brim, gold = Paint("#3D4257"), Paint("#2B2F42"), look.trim
    made = [tube(19, 1.6, 0, 0, 0, look.stone[2]), tube(16.4, 1.2, 0, 1.6, 0, look.cap[0])]
    bands = paints("#FF5A5A", "#FF9E2C", "#FFE24A", "#4FD06B", "#4AA8FF")
    for i, band in enumerate(bands):
        made += arc(38 - 3.1 * i, 1.6, 2 - 0.1 * i, 11, 0, 2, 6.4, [band], -90, 90)
    for s in (-1, 1):
        made += [egg(11, 6, 8, s * 15.6, 1, 6.4, look.stone[0]), egg(7, 5, 6, s * 19.6, 0.6, 5, look.stone[0]), egg(6, 4.6, 6, s * 11.6, 0.8, 5, look.stone[0])]
    made += [egg(12, 10.4, 12, 0, 2.7, -1.4, iron), tube(11, 1.9, 0, 10.6, -1.4, brim), tube(9.4, 0.6, 0, 12.1, -1.4, gold)]
    made += [ball(2.4, x, 2.2, z, brim) for x, z in ((-3.6, -4.4), (3.6, -4.4), (0, 2.6))]
    made += moved(coins(16, 9.6, gold, 5), (0, 12, -1.4)) + moved(coins(6, 5, gold, 2), (6.6, 2.7, -4.8))
    # a clover on the pot
    made += [egg(2.6, 2.6, 1.2, x, y, -7.2, look.leaf[1]) for x, y in ((-1.3, 6.8), (1.3, 6.8), (0, 8.6))]
    made.append(block(0.6, 2.4, 0.6, 0.2, 5, -7.1, look.leaf[1], (0, 0, 10)))
    return made


def great_tree(look: Look) -> list[Part]:
    """A tree on a hill, with somebody living in it."""
    bark, dark = look.wood
    water, foam = look.sea
    made = octagon(108, 17, 0, -1, 0, look.earth[0]) + octagon(110, 2, 0, 15, 0, look.cap[0])
    made += octagon(78, 14, 0, 15, 0, look.earth[1]) + octagon(80, 2, 0, 28, 0, look.cap[0])
    made += octagon(29, 56, 0, 28, 0, bark) + octagon(35, 5, 0, 29.6, 0, dark)

    def root(i: int) -> list[Part]:
        return limb([(0, 42, 2.6), (0, 34, -6 - i % 2), (0, 28.6, -17 - 2 * (i % 2))], [9, 7], bark if i % 2 else dark)

    made += ring(8, 26, root, 22.5)
    for i in range(6):  # branches
        a = math.radians(60 * i + 20)
        made += limb([(0, 70, 0), (17 * math.sin(a), 82, 17 * math.cos(a)), (33 * math.sin(a), 90, 33 * math.cos(a))], [9, 6.6], bark)
    made += [egg(72, 40, 72, 0, 84, 0, look.leaf[0]), egg(54, 34, 54, 3, 104, 2, look.leaf[1]), egg(30, 22, 30, -3, 124, 0, look.leaf[2])]
    for i in range(7):
        a, w = math.radians(360 * i / 7 + 12), 40 + 6 * (i % 2)
        made.append(egg(w, w * 0.72, w, 35 * math.sin(a), 76 + 5 * (i % 3), 35 * math.cos(a), look.leaf[i % 2]))
        a += 0.5
        made += [block(0.5, 9, 0.5, 30 * math.sin(a), 68, 30 * math.cos(a), dark, ghost=True), ball(4, 30 * math.sin(a), 64.6, 30 * math.cos(a), look.glow[0], ghost=True)]
    # the door, windows and a balcony
    made += [
        block(11, 14, 2, 0, 29.6, -15.2, look.stone[1]), Part("tube", (11, 2, 11), (0, 43.6, -15.2), look.stone[1], (90, 0, 0)),
        block(8.4, 13.6, 1.4, 0, 29.6, -16.2, dark), Part("tube", (8.4, 1.4, 8.4), (0, 43.2, -16.2), dark, (90, 0, 0)), ball(1.3, 2.8, 36, -17.2, look.trim),
        block(17, 1.4, 7, 0, 53, -17, dark), *(block(1, 4, 1, x, 54, -19.85, bark) for x in (-7.8, -3.9, 0, 3.9, 7.8)), block(17, 0.9, 1.2, 0, 57.6, -20, look.trim),
    ]
    for x, y in ((-5.4, 57), (5.4, 57), (0, 70)):
        made += [Part("tube", (6, 1.4, 6), (x, y + 3, -14.9), look.stone[1], (90, 0, 0)), Part("tube", (4.4, 1.4, 4.4), (x, y + 3, -15.4), look.glow[0], (90, 0, 0))]
    # two brooks fall from the hill
    for s in (-1, 1):
        made += moved([
            block(9, 17.6, 1.8, 0, -1, -54.6, water, ghost=True), block(9, 1.2, 17, 0, 16.6, -46.6, water, ghost=True),
            block(9, 14.6, 1.8, 0, 15, -39.6, water, ghost=True), block(2.4, 15, 1.8, 1.4, 0, -55.1, foam, ghost=True),
            block(2, 12, 1.8, -1.6, 16, -40.1, foam, ghost=True), egg(16, 5, 9, 0, -2, -56, foam, ghost=True),
        ], (0, 0, 0), 45 * s)
    return made


LOOK = Look(
    "meadow", "green hills with flowers, a frog king and a giant tree with a door", "day",
    ground=paints("#74C947", "#82D455"), cap=paints("#5BB53A", "#4A9E2F"),
    earth=paints("#A8754A", "#B98556", "#96663F"), path=paints("#EBD19A", "#DBBB7F"),
    trim=Paint("#FFD23F"), belt=paints("#E8475A", "#FF9FA9"),
    stone=paints("#F6F1E6", "#CFC4B2", "#8E8272"), wood=paints("#A66E3E", "#7F502D"),
    leaf=paints("#48AE38", "#6BCB4B", "#9ADD5C"), bloom=paints("#FF6FA5", "#FFFFFF", "#8A7BFF"),
    glow=paints("#FFDF6B glow", "#7BE9FF glow"), sea=paints("#36B3F2", "#C9F2FF"),
    bone=paints("#7FD34A", "#54AE35", "#3A1D2B"),
    trees=(oak, birch), bushes=(boulder, bush, log), herbs=(blades, flowers, mushrooms),
    lamp=lantern, portal=frog, arch=bower, prize=gold_pot, mountain=great_tree,
)
