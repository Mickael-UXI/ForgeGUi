"""Blossom valley: lime grass, trees in pink, purple and yellow, and a flower like a house."""

from __future__ import annotations

import math
from dataclasses import replace

from forge_studio.maps.forms import egg
from forge_studio.maps.looks import Look, paints
from forge_studio.maps.parts import Part, ball, tube
from forge_studio.maps.plants import birch, oak
from forge_studio.maps.themes import meadow


def great_flower(look: Look) -> list[Part]:
    """Two rings of petals around a golden middle, on a stone bed."""
    light, middle, _ = look.stone
    green, petal, pale = look.cap[1], look.bloom[0], look.bloom[1]
    made = [
        tube(17, 1.4, 0, 0, 0, middle),
        tube(14, 1.0, 0, 1.4, 0, light),
        tube(2.4, 10.6, 0, 2.2, 0, green),
    ]
    for count, reach, high, wide, paint in ((8, 5.6, 11.6, 7.6, petal), (6, 3.2, 13.2, 5.4, pale)):
        for i in range(count):
            a = math.radians(360 * i / count + reach * 7)
            x, z = reach * math.cos(a), reach * math.sin(a)
            turn = (0.0, -math.degrees(a), 14.0)
            made.append(egg(wide, 1.7, wide * 0.55, x, high, z, paint, turn))
    made.append(ball(5.0, 0, 16.4, 0, look.trim))
    for side in (-1, 1):
        made.append(egg(7.0, 0.9, 3.4, side * 4.4, 5.6, 0, green, (0.0, 0.0, side * 24.0)))
    return made


LOOK = replace(
    meadow.LOOK,
    name="blossom",
    about="a valley in blossom: lime grass, pink, purple and yellow trees and a great flower",
    ground=paints("#A6DE55", "#B4E867"), cap=paints("#86CC46", "#6DB636"),
    earth=paints("#B97F5E", "#C8906C", "#A56E50"), path=paints("#F4E1C0", "#E6CB9E"),
    leaf=paints("#FF8FC4", "#C792FF", "#FFD454"), bloom=paints("#FF5FA8", "#FFFFFF", "#FFE45C"),
    trees=(oak, birch), prize=great_flower,
)  # fmt: skip
