"""Canyon: orange ground, red rock with grass on top, dark trees and a cart full of gold."""

from __future__ import annotations

from dataclasses import replace

from forge_studio.maps.forms import coins
from forge_studio.maps.looks import Look, paints
from forge_studio.maps.parts import Paint, Part, block, moved, tube
from forge_studio.maps.plants import boulder, pebbles
from forge_studio.maps.themes import desert

IRON, DARK = Paint("#4A4F63"), Paint("#2F3342")


def gold_cart(look: Look) -> list[Part]:
    """A mine cart heaped with gold on a short stretch of rail."""
    wood = look.wood[1]
    made = [tube(20, 1.0, 0, 0, 0, look.stone[2])]
    made += [block(13, 0.5, 1.8, 0, 1.0, z, wood) for z in (-6.0, -2.0, 2.0, 6.0)]
    made += [block(0.7, 0.6, 16.4, x, 1.5, 0, IRON) for x in (-4.2, 4.2)]
    made += [
        block(10, 1.0, 9.0, 0, 3.6, 0, DARK),
        block(11.4, 5.0, 10.0, 0, 4.6, 0, IRON),
        block(12.4, 0.9, 11.0, 0, 9.6, 0, DARK),
        block(0.6, 6.0, 0.8, 7.0, 4.0, -2.0, wood, (0, 0, -24)),
        block(3.4, 0.8, 0.8, 8.2, 9.3, -2.0, DARK, (0, 0, -24)),
    ]
    for x in (-4.2, 4.2):
        for z in (-3.0, 3.0):
            made.append(Part("tube", (3.4, 1.2, 3.4), (x, 3.8, z), DARK, (0, 0, 90)))
    made += moved(coins(18, 9.0, look.trim, 3), (0, 10.4, 0))
    made += moved(coins(6, 5.0, look.trim, 4), (-6.6, 1.0, -6.4))
    return made


LOOK = replace(
    desert.LOOK,
    name="canyon",
    about="a canyon of red rock with grass on top, orange ground, dark trees and a cart of gold",
    ground=paints("#E98C3F", "#F29B4E"), cap=paints("#8DBF45", "#6EA332"),
    earth=paints("#BE432C", "#CE5233", "#A93824"), path=paints("#F2CE9A", "#E0B678"),
    leaf=paints("#1F6A39", "#2B8046", "#4D9C54"), bloom=paints("#FFD23F", "#FF6F4E", "#FFFFFF"),
    bushes=(boulder, desert.barrel_cactus), herbs=(pebbles,), prize=gold_cart,
)  # fmt: skip
