"""Jungle with ruins: a stone jaguar, totems and a temple with waterfalls."""

from __future__ import annotations

import math
import random

from forge_studio.maps.forms import egg, leaf, limb, spike, stairs
from forge_studio.maps.looks import Look, paints
from forge_studio.maps.parts import Paint, Part, ball, block, tube
from forge_studio.maps.plants import Rng, blades, boulder, flowers, mushrooms, palm


def kapok(look: Look, rng: Rng) -> list[Part]:
    """High and straight, with flat crowns and vines that hang down."""
    top, start, long = rng.uniform(13, 17), rng.uniform(0, 120), rng.uniform(4, 7)
    made = [block(2.2, top, 2.2, 0, -0.3, 0, look.wood[0], (0, start, 0))]
    made += spike(1.1, 5.4, 6.4, 0, -0.3, 0, look.wood[1], start + 45)  # its feet
    made += [egg(11, 4.6, 11, 0, top - 1.4, 0, look.leaf[0]), egg(8, 3.8, 8, 0.6, top + 1.6, 0.4, look.leaf[1])]
    a = math.radians(start + 60)
    made.append(egg(7, 3.2, 7, 3.4 * math.cos(a), top * 0.64, 3.4 * math.sin(a), look.leaf[1]))
    return [*made, block(0.5, long, 0.5, 4.2 * math.sin(a), top - long + 0.4, 4.2 * math.cos(a), look.cap[1], ghost=True)]


def fern(look: Look, rng: Rng) -> list[Part]:
    """Pointed leaves out of one root."""
    start = rng.uniform(0, 51)
    return [leaf(rng.uniform(3.8, 5), 1.9, (0, 0.1, 0), start + 51.4 * i, 26 + 30 * (i % 2), look.leaf[1 + i % 2], ghost=True) for i in range(7)]


def ruin(look: Look, rng: Rng) -> list[Part]:
    """What is left of a pillar."""
    light, shade, _ = look.bone
    high = rng.uniform(2.6, 5)
    turn = (rng.uniform(-6, 6), rng.uniform(0, 90), 88)
    return [
        block(4.4, 1.2, 4.4, 0, -0.2, 0, shade, (0, 12, 0)), tube(3, high, 0, 0.8, 0, light),
        block(3.4, 0.7, 3.4, 0, high + 0.6, 0, look.cap[0], (5, 30, 4)), Part("tube", (2.8, 3, 2.8), (3.6, 1.2, 1.4), light, turn),
    ]


def totem(look: Look) -> list[Part]:
    wood, dark = look.wood
    made = [
        block(3.4, 1, 3.4, 0, 0, 0, look.stone[2]), block(2.6, 3.6, 2.6, 0, 0.8, 0, wood), block(3, 0.7, 3, 0, 4.2, 0, look.trim),
        block(2.9, 3.2, 2.9, 0, 4.8, 0, dark), block(1.6, 0.6, 0.5, 0, 5.4, -1.5, look.stone[0]), block(0.7, 1.4, 0.8, 0, 6, -1.6, wood),
        block(3.3, 0.6, 3.3, 0, 7.8, 0, look.leaf[1]), block(3.7, 1.1, 3.7, 0, 8.3, 0, look.stone[2]),
        block(2.5, 1.7, 2.5, 0, 9.2, 0, look.glow[0], (0, 25, 0), ghost=True), block(1.5, 2, 1.5, 0, 10.4, 0, look.trim, (0, 55, 6), ghost=True),
    ]
    return made + [block(0.8, 0.7, 0.4, x, 6.9, -1.5, look.glow[1]) for x in (-0.8, 0.8)]


def jaguar(look: Look) -> list[Part]:
    """A stone head with a crown of feathers. The belt runs out between its fangs."""
    stone, shade, dark = look.bone
    gold, moss, white = look.trim, look.cap[0], look.stone[0]
    made = [
        block(22, 15, 3, 0, 0, 18, dark), block(23, 2, 30, 0, 13.8, 4, dark),
        block(31, 8, 21, 0, 15, -3.4, stone), block(17, 4.6, 4, 0, 20, -14.4, shade), block(8.4, 4, 3.4, 0, 21.6, -16, dark),
        block(42, 17, 20, 0, 22.4, 10, stone), block(36, 4, 17, 0, 39, 11, shade), block(24, 3, 3, 0, 36.2, -0.6, gold),
        block(7, 7, 2.2, 0, 35, -1.8, look.glow[1], (0, 0, 45)), block(20, 1.8, 22, -3, 42.8, 11, moss), block(9, 5, 2, -15, 38, 0.9, moss), block(5, 9, 2, 19, 31, 0.6, moss),
    ]
    for s in (-1, 1):
        made += [
            block(2.4, 14, 27, s * 11.2, 0, 4.4, dark), block(7.4, 15.4, 24, s * 15.4, 0, 2.4, stone), block(9, 5, 31, s * 15.6, 0, 0.6, shade),
            # ears
            block(10, 10, 6, s * 17, 39.6, 11, stone, (0, 0, -s * 14)), block(5.6, 6, 1.2, s * 17.4, 41.4, 7.6, dark, (0, 0, -s * 14)),
            # eyes under heavy brows
            block(11, 6.4, 1.8, s * 11, 26.6, -0.6, dark, (0, 0, s * 12)), block(6.4, 4.4, 1.6, s * 10.8, 27.6, -1.3, look.glow[1], (0, 0, s * 12)),
            block(1.5, 4.4, 1.2, s * 10, 27.4, -2.2, dark), block(14.6, 3.4, 6, s * 11.6, 32.8, -1.4, shade, (0, 0, s * 14)),
            # carved lines, whiskers and an earring
            block(1.4, 11, 0.8, s * 19, 23.4, -0.3, shade), block(4.6, 1.4, 0.8, s * 19, 30, -0.4, shade),
            *(block(1.3, 1.3, 0.8, s * (10.4 + 2.2 * i), 17.6 + 1.2 * (i % 2), -14.1, dark) for i in range(3)),
            Part("tube", (8.6, 2, 8.6), (s * 22, 27, 9), gold, (0, 0, 90)), Part("tube", (4.6, 2.4, 4.6), (s * 22.2, 27, 9), look.belt[0], (0, 0, 90)),
        ]
        made += spike(3.2, 10, 4.8, s * 8.2, 15.4, -12, white, 90, 180)
        made += spike(3, 6, 4.6, s * 12.4, 14.6, -11.6, white, 90)
        for i in range(3):
            made += spike(1.8, 3.4, 3.6, s * 11, 15.2, -7 + 5 * i, white, 0, 180)
        made += spike(1.8, 3.6, 3, s * 2.4, 15.2, -12.6, white, 90, 180)
    for i in range(-4, 5):  # the feathers stand like a fan
        a = math.radians(19 * i)
        high = 17 - 0.8 * abs(i)
        at = (15 * math.sin(a), 35 + 15 * math.cos(a) + 0.02 * i, 15.6 + 0.3 * abs(i))
        paint = (look.belt[0], gold, look.leaf[1])[i % 3]
        made.append(Part("block", (6, high, 1.5), at, paint, (0, 0, -19.0 * i)))
        made.append(Part("block", (2.8, 5, 1.8), (at[0] + 6.4 * math.sin(a), at[1] + 6.4 * math.cos(a), at[2] - 0.2), white, (0, 0, -19.0 * i)))
    return made


def stone_gate(look: Look) -> list[Part]:
    light, shade, _ = look.bone
    moss, gold = look.cap[0], look.trim
    made = [
        block(41, 5, 7, 0, 20, 0, light), block(45, 2, 8.4, 0, 24.8, 0, shade), block(30, 3, 6.4, 0, 26.6, 0, light), block(22, 1.6, 7.4, -7, 27, 0.2, moss),
        Part("tube", (11, 1.6, 11), (0, 24, -4.2), gold, (90, 0, 0)), Part("tube", (7.4, 1.6, 7.4), (0, 24, -4.8), look.belt[0], (90, 0, 0)), block(3.4, 3.4, 1.2, 0, 22.3, -5.4, gold, (0, 0, 45)),
    ]
    for s in (-1, 1):
        made += [
            block(8.6, 2.6, 9.4, s * 16, 0, 0, shade), block(6.6, 18.4, 6.6, s * 16, 1.8, 0, light), block(7.4, 1.4, 7.4, s * 16, 8, 0, shade), block(7.8, 1.8, 7.8, s * 16, 18.5, 0, shade),
            block(3, 4, 0.8, s * 16, 11.6, -3.3, gold), block(1.2, 1.2, 1, s * 16, 13, -3.6, look.glow[1], (0, 0, 45)),
            block(8, 1.6, 6, s * 17, 2.4, 1.2, moss), egg(7, 3.4, 6, s * 19, 25.4, 0.6, look.leaf[0]),
        ]
        for i in range(3):  # vines
            x, long = s * (5.4 + 3.1 * i), (4.4, 7, 3.2)[i]
            made += [block(0.6, long, 0.6, x, 20.4 - long, -3.35, moss, ghost=True), egg(1.8, 1.5, 1.4, x, 19.8 - long, -3.4, look.leaf[2], ghost=True)]
    return made


def idol(look: Look) -> list[Part]:
    """A golden monkey that holds an emerald."""
    gold, pale, gem = look.trim, Paint("#FFE9A0"), look.glow[1]
    light, shade, _ = look.bone
    made = [
        block(19, 1.6, 19, 0, 0, 0, shade), block(16, 1.6, 16, 0, 1.6, 0, light), block(13, 1.4, 13, 0, 3.2, 0, look.belt[0]),
        egg(8.6, 9.4, 7.6, 0, 4.4, 0.4, gold), egg(5.6, 6.4, 2.4, 0, 5.4, -3, pale),
        egg(9.2, 7.8, 8, 0, 12.6, -0.2, gold), egg(7, 5.4, 2.8, 0, 12.9, -3.4, pale), egg(5, 3, 3, 0, 12.7, -4.3, pale), block(2.6, 0.5, 0.6, 0, 13.6, -5.7, look.wood[1]),
        egg(3.8, 4.4, 2.6, 0, 7, -5.6, gem), tube(7, 1.2, 0, 19, 0, look.belt[0]),
    ]
    for s in (-1, 1):
        made += [
            egg(3.4, 3.8, 1.8, s * 5, 14.8, 0, gold), egg(2, 2.4, 1.2, s * 5, 15.5, -0.6, pale), ball(1.5, s * 1.7, 16.2, -4, look.wood[1]), ball(0.5, s * 1.4, 17, -4.7, pale),
            egg(4, 4, 6.6, s * 4, 4.4, -2.6, gold), egg(3, 1.8, 3.8, s * 4, 4.4, -5.6, pale),
        ]
        made += limb([(s * 3.8, 12, 0), (s * 5.2, 8.6, -2.4), (s * 1.8, 8.6, -5)], [2.2, 1.9], gold)
        made += [block(2.6, 2.6, 2.6, s * 7.6, 1.6, -7.6, shade), block(1.7, 1.9, 1.7, s * 7.6, 4.2, -7.6, look.glow[0], (0, 30, 0), ghost=True)]
    for i in range(-2, 3):
        a = math.radians(24 * i)
        made.append(Part("block", (2.4, 6.4 - 0.6 * abs(i), 1), (4.6 * math.sin(a), 18 + 4.6 * math.cos(a), 1 + 0.03 * i), (look.leaf[1], look.belt[0])[i % 2], (0, 0, -24.0 * i)))
    return made


def temple(look: Look) -> list[Part]:
    """Steps to the sky, with water at both sides."""
    light, shade, dark = look.bone
    water, foam = look.sea
    rng = random.Random(look.name)
    made: list[Part] = []
    tiers = [(112, 16), (93, 15), (75, 14), (58, 13), (42, 12)]
    y = -1.0
    for i, (wide, high) in enumerate(tiers):
        deep, after = wide * 0.82, (tiers[i + 1][0] if i + 1 < len(tiers) else 34) * 0.82
        made += [block(wide, high + 0.5, deep, 0, y, 0, (light, shade)[i % 2]), block(wide + 2.4, 2, deep + 2.4, 0, y + high - 1, 0, look.cap[0])]
        made += [block(wide - 5, 1.6, deep + 0.9, 0, y + high * 0.42, 0, (shade, light)[i % 2])]
        for s in (-1, 1):
            x, back = s * (wide * 0.5 - 11 - 2.6 * i * 0.6), (deep - after) / 2
            made += [
                block(9 - i, high + 1.6, 1.8, x, y, -deep / 2 - 1.2, water, ghost=True), block(9 - i, 0.9, back + 2.4, x, y + high + 0.7, -deep / 2 + back / 2 - 0.6, water, ghost=True),
                block(2.4, high, 1.8, x + 1.2, y + 0.3, -deep / 2 - 1.6, foam, ghost=True),
            ]
            for _ in range(2):  # plants and vines on the steps
                w = rng.uniform(5, 8)
                px = s * rng.uniform(13, max(14, wide * 0.5 - 18))
                made.append(egg(w, w * 0.62, w * 0.8, px, y + high + 0.4, -after / 2 - back * 0.5, look.leaf[rng.randrange(3)]))
                long = rng.uniform(4, high - 3)
                made.append(block(rng.uniform(2.4, 4), long, 1.2, px + rng.uniform(-3, 3), y + high - long, -deep / 2 - 0.85, look.cap[1]))
        y += high
    front = 112 * 0.82 / 2
    made += stairs(17.4, y + 1, front - 12, 20, 0, -1, -front - 5, (light, shade))
    for s in (-1, 1):  # snakes along the steps
        made += limb([(s * 10.4, 2, -front - 5), (s * 10.4, y + 1, -18)], [3.4], shade)
        made += [block(6, 6, 9, s * 10.4, -1, -front - 9, light), block(4.4, 1.2, 4, s * 10.4, 0.6, -front - 13, look.belt[0]), *(ball(1.6, s * 10.4 + e, 4.4, -front - 12.4, look.glow[1]) for e in (-2, 2))]
    made += [
        block(30, 16, 24, 0, y, 2, light), block(35, 3, 28, 0, y + 16, 2, shade), block(24, 8, 18, 0, y + 19, 2, light), block(28, 2.4, 22, 0, y + 27, 2, look.cap[0]),
        block(9, 12, 2, 0, y, -10.6, dark), block(5, 9.6, 1.4, 0, y, -11.6, look.glow[0], ghost=True), *(block(2.6, 14, 2.6, s * 7, y, -11.4, shade) for s in (-1, 1)), block(18, 2.6, 3.4, 0, y + 13, -11.4, shade),
        Part("tube", (13, 2, 13), (0, y + 25, -8), look.trim, (90, 0, 0)), Part("tube", (8, 2, 8), (0, y + 25, -8.7), look.belt[0], (90, 0, 0)),
    ]
    for i in range(8):
        a = math.radians(45 * i + 22.5)
        made.append(Part("block", (2.6, 5, 1.6), (8.6 * math.sin(a), y + 25 + 8.6 * math.cos(a), -7.8), look.trim, (0, 0, -45.0 * i - 22.5)))
    return made


LOOK = Look(
    "jungle", "jungle with ruins, a stone jaguar and a temple with waterfalls", "day",
    ground=paints("#569F3E", "#62AD48"), cap=paints("#3F8F33", "#2F7429"),
    earth=paints("#7C5D40", "#8B6A49", "#6B4F36"), path=paints("#CDBF98", "#B8A77E"),
    trim=Paint("#FFC52E"), belt=paints("#D9502E", "#FFB066"),
    stone=paints("#EEE9D2", "#B5B596", "#6B7359"), wood=paints("#99683A", "#6F4627"),
    leaf=paints("#2C8A38", "#46AC3C", "#8ACB3E"), bloom=paints("#FF4F8B", "#FF9A2E", "#C06BFF"),
    glow=paints("#FFAE34 glow", "#48F0B4 glow"), sea=paints("#1FA9B8", "#B6F3EC"),
    bone=paints("#BFC2A6", "#949B7D", "#2A3226"),
    trees=(kapok, palm), bushes=(boulder, fern, ruin), herbs=(blades, flowers, mushrooms),
    lamp=totem, portal=jaguar, arch=stone_gate, prize=idol, mountain=temple,
)
