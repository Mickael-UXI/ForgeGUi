"""Jade valley: teal grass, a turquoise river, dark rocks and a lotus in a basin."""

from __future__ import annotations

from dataclasses import replace

from forge_studio.maps.forms import egg, leaf
from forge_studio.maps.looks import Look, paints
from forge_studio.maps.parts import Paint, Part, ball, tube
from forge_studio.maps.plants import birch, palm
from forge_studio.maps.themes import jungle

KOI = Paint("#FF8B3D")


def lotus(look: Look) -> list[Part]:
    """Three rings of petals that rise out of the water, with two koi beside them."""
    water = look.sea[0]
    petal, pale = look.bloom[0], look.bloom[1]
    made = [tube(20, 1.8, 0, 0, 0, look.stone[2]), tube(17.6, 0.9, 0, 1.2, 0, water)]
    rings = ((10, 6.4, 22.0, petal), (7, 5.0, 46.0, pale), (5, 3.6, 70.0, petal))
    for ring, (count, long, lift, paint) in enumerate(rings):
        for i in range(count):
            around = 360 * i / count + 17 * ring
            made.append(leaf(long, long * 0.46, (0, 2.3 + 0.2 * ring, 0), around, lift, paint))
    made.append(ball(3.2, 0, 4.4, 0, look.trim))
    made.append(egg(4.2, 1.3, 1.8, -6.4, 1.6, 2.4, KOI, (0.0, 30.0, 0.0)))
    made.append(egg(4.2, 1.3, 1.8, 6.4, 1.6, -2.4, look.stone[0], (0.0, -150.0, 0.0)))
    return made


LOOK = replace(
    jungle.LOOK,
    name="jade",
    about="a valley of jade: teal grass, a turquoise river, dark rocks and a lotus",
    ground=paints("#35B3A3", "#41C1B0"), cap=paints("#56CBB2", "#38AF98"),
    earth=paints("#7A5E3A", "#8A6B44", "#685033"), path=paints("#DCEBD9", "#C3D8C2"),
    leaf=paints("#2C8F69", "#41AF7D", "#82D6A6"), bloom=paints("#FF7FA8", "#FFFFFF", "#FFD86B"),
    sea=paints("#2F93E3", "#CBEFFF"), trees=(palm, birch), prize=lotus,
)  # fmt: skip
