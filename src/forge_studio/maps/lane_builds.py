"""The pieces of a lane: trees of stacked blocks, houses, striped posts, bunting, and what one
remembers each land by. A plant has its feet at y 0; a house looks to -z."""

from __future__ import annotations

import math
import random

from forge_studio.maps.forms import shade
from forge_studio.maps.looks import Look
from forge_studio.maps.parts import Paint, Part, Vec, bar, block, moved

Rng = random.Random

RED, WHITE, PINK, GOLD = Paint("#E23B3B"), Paint("#F7F3EA"), Paint("#F58BD0"), Paint("#FFC83D")
ROOFS = (Paint("#D9443F"), Paint("#3D6BD6"))
FLAGS = (Paint("#FF5A5A"), Paint("#FFD23F"), Paint("#3FD06B"), Paint("#4AA8FF"), Paint("#C77BE8"))
SOIL, CARROT = Paint("#8A5530"), Paint("#FF8A2A")


# --- what grows -----------------------------------------------------------------------------------


def block_tree(look: Look, rng: Rng) -> list[Part]:
    """A round crown of square layers on a short trunk, with a few fruits."""
    high = rng.uniform(5.0, 7.0)
    made = [block(1.7, high, 1.7, 0, -0.3, 0, look.wood[0])]
    made += [
        block(7.6, 3.0, 7.6, 0, high - 1.4, 0, look.leaf[0]),
        block(5.8, 2.4, 5.8, 0, high + 1.4, 0, look.leaf[1]),
        block(3.4, 1.8, 3.4, 0, high + 3.6, 0, look.leaf[2]),
        block(3.0, 2.0, 3.0, 3.55, high - 0.7, rng.uniform(-1, 1), look.leaf[1]),
        block(2.6, 1.8, 2.6, -3.45, high - 0.2, rng.uniform(-1, 1), look.leaf[0]),
    ]
    for _ in range(2):
        x, z = rng.choice((-3.95, 3.95)), rng.uniform(-2.5, 2.5)
        made.append(
            block(0.7, 0.7, 0.7, x, high + rng.uniform(-0.6, 0.6), z, look.bloom[0], ghost=True)
        )
    return made


def birch_tree(look: Look, rng: Rng) -> list[Part]:
    """A slim white trunk with dark marks under a small high crown."""
    high = rng.uniform(7.5, 9.5)
    made = [block(1.3, high, 1.3, 0, -0.3, 0, WHITE)]
    made += [block(1.4, 0.45, 0.6, 0.02, high * part, -0.45, look.wood[1]) for part in (0.3, 0.58)]
    made += [
        block(5.2, 3.2, 5.2, 0, high - 1.6, 0, look.leaf[1]),
        block(3.6, 2.4, 3.6, 0, high + 1.4, 0, look.leaf[2]),
    ]
    return made


def pine_tree(look: Look, rng: Rng) -> list[Part]:
    """Square tiers that get smaller to the top."""
    high = rng.uniform(2.4, 3.6)
    made = [block(1.4, high, 1.4, 0, -0.3, 0, look.wood[1])]
    for i, wide in enumerate((6.8, 5.4, 4.0, 2.4)):
        made.append(block(wide, 1.9, wide, 0, high - 0.4 + 1.65 * i, 0, look.leaf[i % 2]))
    return made


def blossom_tree(look: Look, rng: Rng) -> list[Part]:
    """A wide soft crown with flowers hanging out of it."""
    high = rng.uniform(4.6, 6.2)
    made = [block(1.8, high, 1.8, 0, -0.3, 0, look.wood[0])]
    made += [
        block(8.4, 2.6, 8.4, 0, high - 1.0, 0, look.leaf[0]),
        block(6.4, 2.2, 6.4, 0.3, high + 1.4, -0.2, look.leaf[0]),
        block(3.8, 1.6, 3.8, -0.2, high + 3.4, 0.2, shade(look.leaf[0], 0.22)),
    ]
    for side in (-1, 1):
        x, z = side * 3.4, rng.uniform(-2.6, 2.6)
        made.append(block(1.2, 1.9, 1.2, x, high - 2.6, z, shade(look.leaf[0], -0.12), ghost=True))
    return made


def cactus_tree(look: Look, rng: Rng) -> list[Part]:
    """A tall green column with two arms and pink flowers on top."""
    high, green = rng.uniform(7.5, 10.5), shade(look.leaf[0], 0.05)
    made = [block(2.0, high, 2.0, 0, -0.3, 0, green)]
    for side, part in ((-1, 0.38), (1, 0.55)):
        y = high * part
        made.append(block(1.8, 1.3, 1.3, side * 1.9, y, 0, green))
        made.append(block(1.3, high * 0.3, 1.3, side * 2.8, y + 0.4, 0, green))
        made.append(
            block(1.0, 0.8, 1.0, side * 2.8, y + 0.35 + high * 0.3, 0, look.bloom[0], ghost=True)
        )
    made.append(block(1.3, 0.9, 1.3, 0, high - 0.35, 0, look.bloom[0]))
    return made


def glow_mushroom(look: Look, rng: Rng) -> list[Part]:
    """A pale stem under a flat cap that shines at night."""
    high = rng.uniform(4.0, 7.0)
    cap = Paint(rng.choice((look.glow[0], look.glow[1])).color, "glow")
    return [
        block(1.6, high, 1.6, 0, -0.3, 0, look.stone[1]),
        block(6.6, 1.1, 6.6, 0, high - 0.5, 0, shade(look.leaf[1], -0.45)),
        block(5.6, 0.7, 5.6, 0, high + 0.5, 0, cap),
        block(3.0, 1.0, 3.0, 0, high + 1.1, 0, cap),
    ]


def flower_tuft(look: Look, rng: Rng) -> list[Part]:
    """A few square flowers low in the grass. One walks through them."""
    made = []
    for i in range(3):
        x, z = 1.1 * math.cos(2.1 * i), 1.1 * math.sin(2.1 * i)
        high = rng.uniform(0.9, 1.6)
        made.append(block(0.3, high, 0.3, x, -0.1, z, shade(look.leaf[0], 0.1), ghost=True))
        made.append(
            block(0.9, 0.6, 0.9, x, high - 0.2, z, look.bloom[rng.randrange(3)], ghost=True)
        )
    return made


def block_bush(look: Look, rng: Rng) -> list[Part]:
    made = [
        block(3.6, 2.2, 3.4, 0, -0.3, 0, look.leaf[1]),
        block(2.4, 1.3, 2.4, 0.5, 1.7, -0.3, look.leaf[2]),
    ]
    made.append(block(0.8, 0.8, 0.8, -1.55, 1.7, 0.9, look.bloom[rng.randrange(3)], ghost=True))
    return made


# --- houses and things on the steps ---------------------------------------------------------------


def block_house(look: Look, roof: Paint) -> list[Part]:
    """A small house with a stepped roof."""
    wall, wood = look.stone[0], look.wood[1]
    made = [
        block(11, 0.8, 9, 0, 0, 0, look.stone[2]),
        block(10, 6, 8, 0, 0.6, 0, wall),
        block(2.4, 3.6, 0.6, 0, 0.6, -4.1, wood),
        block(2.0, 1.9, 0.6, -3.1, 2.8, -4.1, look.sea[0]),
        block(2.0, 1.9, 0.6, 3.1, 2.8, -4.1, look.sea[0]),
    ]
    made += [block(0.6, 6.0, 0.6, x, 0.6, z, wood) for x in (-5.05, 5.05) for z in (-4.05, 4.05)]
    for i, wide in enumerate((12.4, 9.0, 5.6)):
        made.append(
            block(
                wide,
                1.7,
                9.8 - 0.1 * i,
                0,
                6.4 + 1.6 * i,
                0,
                roof if i % 2 == 0 else shade(roof, 0.14),
            )
        )
    made.append(block(1.4, 2.8, 1.4, 3.0, 8.2, 2.0, look.stone[1]))
    return made


def block_well(look: Look) -> list[Part]:
    stone, wood = look.stone[1], look.wood[0]
    made = [block(6, 2.2, 6, 0, -0.2, 0, stone), block(3.8, 0.4, 3.8, 0, 2.0, 0, look.sea[0])]
    made += [block(0.6, 4.6, 0.6, x, 1.8, 0, wood) for x in (-2.55, 2.55)]
    made += [block(7.4, 1.0, 6.4, 0, 6.2, 0, ROOFS[0]), block(4.4, 0.9, 6.3, 0, 7.1, 0, ROOFS[0])]
    return made


def hay(look: Look) -> list[Part]:
    straw = Paint("#E9C74B")
    return [
        block(3.6, 2.6, 2.8, -1.9, -0.2, 0, straw),
        block(3.4, 2.4, 2.8, 1.8, -0.2, 0.3, shade(straw, -0.08)),
        block(3.0, 2.2, 2.6, 0, 2.3, 0.1, shade(straw, 0.1)),
    ]


def farm(look: Look) -> list[Part]:
    """A fenced field with rows of crops."""
    wood = look.wood[0]
    made = [block(16, 0.6, 12, 0, -0.3, 0, SOIL)]
    for row in range(4):
        z = -4.2 + 2.8 * row
        for i in range(6):
            x = -6.0 + 2.4 * i
            made.append(block(1.1, 0.9, 1.1, x, 0.3, z, look.leaf[1], ghost=True))
            made.append(block(0.5, 0.5, 0.5, x, 1.1, z, CARROT, ghost=True))
    for x in (-8.4, 0.0, 8.4):
        made += [block(0.6, 2.2, 0.6, x, 0, z, wood) for z in (-6.4, 6.4)]
    made += [block(16.8, 0.4, 0.3, 0, 1.4, z, wood, ghost=True) for z in (-6.4, 6.4)]
    return made


def fence(look: Look, z0: float, z1: float, x: float, y: float, rng: Rng) -> list[Part]:
    """Along z at ``x``, with a gap now and then."""
    wood, made = look.wood[0], []
    count = max(1, int((z1 - z0) // 9))
    step = (z1 - z0) / count
    for i in range(count):
        z = z0 + step * i
        made.append(block(0.8, 3.0, 0.8, x, y, z + 0.4, wood))
        if rng.random() < 0.8:
            made.append(
                block(
                    0.35, 0.45, step - 0.8, x, y + 1.1, z + 0.4 + step / 2, look.wood[1], ghost=True
                )
            )
            made.append(
                block(
                    0.35, 0.45, step - 0.8, x, y + 2.2, z + 0.4 + step / 2, look.wood[1], ghost=True
                )
            )
    return made


def striped_post() -> list[Part]:
    """The red and white post with a pink top that marks the way."""
    made = [block(3.2, 1.0, 3.2, 0, 0, 0, Paint("#9AA0AE"))]
    made += [
        block(2.0, 1.8, 2.0, 0, 1.0 + 1.8 * i, 0, RED if i % 2 == 0 else WHITE) for i in range(6)
    ]
    made += [
        block(3.4, 0.9, 3.4, 0, 11.8, 0, GOLD),
        block(3.0, 2.6, 3.0, 0, 12.7, 0, PINK),
        block(1.8, 0.8, 1.8, 0, 15.3, 0, shade(PINK, 0.2)),
    ]
    return made


def bunting(words: str, board: Paint, half: float) -> list[Part]:
    """Flags on a rope across the lane, high enough to run and see under, and the land's name."""
    pole = Paint("#8A5A34")
    rope = shade(pole, -0.3)
    made = [block(1.4, 28, 1.4, side * (half - 0.9), 0, 0, pole) for side in (-1, 1)]
    made.append(block(2 * half - 3.0, 0.3, 0.3, 0, 27, 0, rope, ghost=True))
    flags = int((2 * half - 4) // 3)
    for i in range(flags):
        x = -1.5 * (flags - 1) + 3 * i
        drop = 3.0 if i % 2 == 0 else 2.4
        made.append(block(2.7, drop, 0.3, x, 27 - drop, 0, FLAGS[i % len(FLAGS)], ghost=True))
    made += [block(0.25, 3.4, 0.25, side * 7.5, 23.6, 0, rope, ghost=True) for side in (-1, 1)]
    made.append(block(18, 3.2, 0.6, 0, 20.4, 0, board, name="Board"))
    for way, yaw in ((-1, 0), (1, 180)):  # the name reads from both ways
        made.append(block(17, 2.8, 0.2, 0, 20.6, way * 0.45, board, (0, yaw, 0), name="Sign", text=words, ink=WHITE))  # fmt: skip
    return made


def trophy() -> list[Part]:
    """A large golden cup on steps, to be seen from far away."""
    dark = shade(GOLD, -0.25)
    made = [
        block(16, 2.0, 12, 0, 0, 0, Paint("#C9CDD8")),
        block(11, 1.8, 9, 0, 2.0, 0, Paint("#EDEFF5")),
        block(6, 1.6, 6, 0, 3.8, 0, dark),
        block(2.4, 3.6, 2.4, 0, 5.4, 0, GOLD),
        block(8, 5.0, 8, 0, 9.0, 0, GOLD),
        block(9.4, 1.2, 9.4, 0, 14.0, 0, dark),
    ]
    for side in (-1, 1):
        made.append(block(1.8, 1.0, 1.6, side * 4.9, 9.6, 0, dark))
        made.append(block(1.0, 4.2, 1.6, side * 6.3, 9.6, 0, dark))
        made.append(block(1.8, 1.0, 1.6, side * 4.9, 12.8, 0, dark))
    made.append(block(3.0, 3.0, 1.2, 0, 15.6, 0, Paint("#FFF1A8", "glow"), (0, 0, 45)))
    return made


# --- what one remembers a land by -----------------------------------------------------------------


def windmill(look: Look, rng: Rng) -> list[Part]:
    """White tower, red roof; the blades look to -z."""
    wall, wood = look.stone[0], look.wood[1]
    made = [
        block(10, 8, 10, 0, -0.2, 0, wall),
        block(8.2, 7, 8.2, 0, 7.8, 0, wall),
        block(6.6, 6, 6.6, 0, 14.8, 0, wall),
        block(3.0, 4.0, 0.6, 0, -0.2, -5.1, wood),
        block(8.6, 2.4, 8.6, 0, 20.8, 0, ROOFS[0]),
        block(5.4, 2.4, 5.4, 0, 23.2, 0, shade(ROOFS[0], 0.14)),
        block(2.4, 2.0, 2.4, 0, 25.6, 0, ROOFS[0]),
        block(2.2, 2.2, 1.6, 0, 15.9, -4.1, wood),
    ]
    hub = (0.0, 17.0, -5.3)
    for i in range(4):
        a = math.radians(45 + 90 * i)
        tip: Vec = (hub[0] + 11 * math.cos(a), hub[1] + 11 * math.sin(a), hub[2])
        made.append(bar(hub, tip, 0.6, 0.5, wood, ghost=True, name="Blade"))
        middle: Vec = (
            hub[0] + 6.6 * math.cos(a),
            hub[1] + 6.6 * math.sin(a),
            hub[2] - 0.45 - 0.02 * i,
        )
        made.append(
            Part(
                "block",
                (2.4, 8.4, 0.3),
                middle,
                WHITE,
                (0.0, 0.0, math.degrees(a) - 90),
                "Sail",
                ghost=True,
            )
        )
    return made


def giant_blossom(look: Look, rng: Rng) -> list[Part]:
    """A blossom tree far larger than any other."""
    bark = look.wood[0]
    made = [block(4.6, 15, 4.6, 0, -0.3, 0, bark), block(2.4, 6, 2.4, 3.2, 8, 0, bark, (0, 0, -38))]
    crown = ((17.0, 5.0, 12.4), (13.0, 4.4, 17.0), (8.0, 3.6, 21.0))
    made += [
        block(w, h, w, 0.3 * i, y, 0, look.leaf[0] if i % 2 == 0 else shade(look.leaf[0], 0.18))
        for i, (w, h, y) in enumerate(crown)
    ]
    for i in range(7):
        a = 2 * math.pi * i / 7
        x, z = 8.0 * math.cos(a), 8.0 * math.sin(a)
        made.append(
            block(
                2.0,
                rng.uniform(2.0, 4.0),
                2.0,
                x,
                9.2 - rng.uniform(0, 1.5),
                z,
                shade(look.leaf[0], -0.12),
                ghost=True,
            )
        )
    return made


def watchtower(look: Look, rng: Rng) -> list[Part]:
    wood, dark = look.wood
    made = [block(1.4, 16, 1.4, x, -0.3, z, wood) for x in (-3.6, 3.6) for z in (-3.6, 3.6)]
    made += [bar((-3.6, 2, z), (3.6, 13, z), 0.6, 0.6, dark, ghost=True) for z in (-4.0, 4.0)]
    made += [
        block(11, 1.0, 11, 0, 15.6, 0, dark),
        block(8, 5.2, 8, 0, 16.6, 0, look.stone[0]),
        block(10.4, 2.0, 10.4, 0, 21.8, 0, ROOFS[0]),
        block(6.6, 2.0, 6.6, 0, 23.8, 0, shade(ROOFS[0], 0.14)),
        block(3.0, 1.8, 3.0, 0, 25.8, 0, ROOFS[0]),
    ]
    return made


def pagoda(look: Look, rng: Rng) -> list[Part]:
    roof = shade(look.cap[0], -0.15)
    made = [block(12, 1.6, 12, 0, -0.3, 0, look.stone[2])]
    y = 1.3
    for i, (wide, high) in enumerate(((8.0, 5.0), (6.4, 4.4), (4.8, 3.8))):
        made.append(block(wide, high, wide, 0, y, 0, look.stone[0]))
        made.append(block(1.8, 2.6, 0.4, 0, y + 0.4, -wide / 2 - 0.1, look.wood[1]))
        y += high
        made.append(block(wide + 5.0, 1.1, wide + 5.0, 0, y - 0.1, 0, roof))
        made.append(block(wide + 2.4, 0.8, wide + 2.4, 0, y + 0.9, 0, shade(roof, 0.12 + 0.05 * i)))
        y += 1.6
    made.append(block(1.2, 3.6, 1.2, 0, y, 0, GOLD))
    return made


def rock_arch(look: Look, rng: Rng) -> list[Part]:
    made = []
    for side in (-1, 1):
        x = side * 7.5
        made.append(block(5.0, 12, 5.6, x, -0.3, 0, look.earth[0]))
        made.append(block(4.2, 6, 4.8, x + side * 0.2, 11.6, 0, look.earth[1]))
    made += [
        block(20, 3.6, 5.2, 0, 17.4, 0, look.earth[2]),
        block(21.4, 1.4, 6.0, 0, 21.0, 0, look.cap[0]),
        block(10, 3.0, 4.6, 1.0, 22.4, 0, look.earth[0]),
        block(10.8, 1.2, 5.4, 1.0, 25.4, 0, look.cap[1]),
    ]
    return made


def great_mushroom(look: Look, rng: Rng) -> list[Part]:
    cap = Paint(look.glow[1].color, "glow")
    other = Paint(look.glow[0].color, "glow")
    return [
        block(4.4, 14, 4.4, 0, -0.3, 0, look.stone[0]),
        block(18, 2.2, 18, 0, 12.6, 0, shade(look.leaf[1], -0.45)),
        block(16, 1.6, 16, 0, 14.8, 0, cap),
        block(11, 2.2, 11, 0, 16.4, 0, other),
        block(6, 2.0, 6, 0, 18.6, 0, cap),
        *(
            block(1.4, 1.4, 1.4, x, 11.2, z, other, ghost=True)
            for x in (-6.0, 6.0)
            for z in (-6.0, 6.0)
        ),
    ]


def balloon() -> list[Part]:
    made = []
    for i, (wide, high, y) in enumerate(
        ((5.0, 2.4, 0.0), (10.0, 3.0, 2.4), (13.0, 5.0, 5.4), (11.0, 3.0, 10.4), (7.0, 2.2, 13.4))
    ):
        made.append(block(wide, high, wide, 0, y, 0, FLAGS[i % len(FLAGS)], ghost=True))
    made.append(block(3.6, 2.6, 3.6, 0, -7.0, 0, Paint("#8A5A34"), ghost=True))
    made += [
        block(0.25, 4.6, 0.25, x, -4.5, z, Paint("#5A4632"), ghost=True)
        for x in (-1.5, 1.5)
        for z in (-1.5, 1.5)
    ]
    return made


def cloud_blocks(paint: Paint, rng: Rng) -> list[Part]:
    wide = rng.uniform(12, 20)
    return [
        block(wide, 3.6, wide * 0.55, 0, 0, 0, paint, ghost=True),
        block(wide * 0.55, 3.2, wide * 0.42, -wide * 0.16, 3.2, 0.3, paint, ghost=True),
        block(wide * 0.34, 2.6, wide * 0.36, wide * 0.24, 3.0, -0.4, paint, ghost=True),
    ]


def peak(tones: tuple[Paint, Paint, Paint], foot: float, rng: Rng, size: float = 1.0) -> list[Part]:  # fmt: skip
    """A mountain of square columns on ``foot``, the highest in the middle, with light caps.

    Every column is a little narrower, further over and higher by a little than the one before:
    two faces in one plane flicker.
    """
    rock, other, cap = tones
    wide, tall = rng.uniform(18, 23), rng.uniform(72, 102) * size
    made = []
    two = rng.sample(((-1, -1), (-1, 1), (1, -1), (1, 1)), 2)  # not all four corners
    for k, (i, j) in enumerate(((0, 0), (-1, 0), (1, 0), (0, -1), (0, 1), *two)):
        ring = abs(i) + abs(j)  # the middle, its four sides, two corners
        high = math.floor(tall * (1.0, 0.62, 0.38)[ring] + rng.uniform(-8, 8)) + 0.04 * k
        x, z, w = i * wide * 0.74 + 0.23 * k, j * wide * 0.74 + 0.19 * k, wide - 0.41 * k
        low = foot - 0.13 * k
        made.append(block(w, high - low, w, x, low, z, rock if k % 2 else other))
        if ring < 2:
            top = w * rng.uniform(0.55, 0.8)
            made.append(block(top, rng.randint(3, 9) + 0.02, top, x, high - 0.2, z, cap))
    return moved(made, (0.0, 0.0, 0.0), rng.choice((0.0, 90.0, 180.0, 270.0)))
