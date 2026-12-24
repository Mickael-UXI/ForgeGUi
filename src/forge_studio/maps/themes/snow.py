"""Snow and ice: a yeti that yawns, lamps with snow on them and a castle of ice."""

from __future__ import annotations

import math
import random

from forge_studio.maps.forms import arc, cone, egg, limb, octagon, ring, shade, spike
from forge_studio.maps.looks import Look, paints
from forge_studio.maps.parts import Paint, Part, ball, block, moved, tube
from forge_studio.maps.plants import Rng, blades, crystals

SNOW, ICE, CLEAR = Paint("#FFFFFF"), Paint("#A9E2FF"), Paint("#BFEAFF", "glass")
COAL, CARROT, RED = Paint("#2B3245"), Paint("#FF8B3D"), Paint("#F0445A")


def fir(look: Look, rng: Rng) -> list[Part]:
    """Three skirts of needles with snow on each."""
    made, turn, size = [tube(1.6, 3.4, 0, -0.4, 0, look.wood[0])], rng.uniform(0, 45), rng.uniform(0.9, 1.15)
    y = 2.4
    for i, wide in enumerate((8.4, 6.4, 4.2)):
        w = wide * size
        made += [
            block(w * 0.82, 2.6, w * 0.82, 0, y, 0, look.leaf[i % 2], (0, turn + 30 * i, 0)),
            block(w * 0.66, 0.9, w * 0.66, 0, y + 2.3, 0, SNOW, (0, turn + 30 * i + 20, 0)),
        ]
        y += 2.9
    return [*made, block(1.7, 2.4, 1.7, 0, y - 0.2, 0, SNOW, (0, turn, 0))]


def snowman(look: Look, rng: Rng) -> list[Part]:
    scarf = look.bloom[rng.randrange(3)]
    made = [
        ball(4, 0, -0.6, 0, SNOW), ball(3, 0, 2.5, 0, SNOW), ball(2.3, 0, 4.7, 0, SNOW), tube(2.7, 0.6, 0, 4.6, 0, scarf),
        Part("block", (0.4, 0.4, 1.3), (0, 5.8, -1.5), CARROT, ghost=True), tube(2.6, 0.3, 0, 6.6, 0, COAL), tube(1.8, 1.5, 0, 6.8, 0, COAL),
        *(ball(0.45, s * 0.5, 6, -1.15, COAL, ghost=True) for s in (-1, 1)),
    ]
    for s in (-1, 1):
        made += limb([(s * 1.3, 4.2, 0), (s * 3, 5.2, 0)], [0.35], look.wood[1], ghost=True)
    return made


def snowy_rock(look: Look, rng: Rng) -> list[Part]:
    made = []
    for i in range(2):
        w, x = rng.uniform(3.4, 4.8) * (0.66 if i else 1), 2.5 * i
        yaw = rng.uniform(0, 90)
        made.append(block(w, w * 0.62, w * 0.86, x, -0.4, 0.6 * i, look.earth[i], (rng.uniform(-7, 7), yaw, rng.uniform(-7, 7))))
        if i == 0:
            made.append(block(w * 0.92, 0.9, w * 0.8, x, w * 0.56 - 0.5, 0, SNOW, (0, yaw + 6, 0)))
    return made


def gifts(look: Look, rng: Rng) -> list[Part]:
    made, first = [], rng.randrange(3)
    second = rng.choice(((0.2, 0.1, 1.9, 2.44), (2.7, 0.6, 1.9, 0.0)))  # on the large one, or beside it
    for i, (x, z, w, y) in enumerate(((0.0, 0.0, 3.0, 0.0), second)):
        paint, bow, yaw = look.bloom[(first + i) % 3], (SNOW, look.trim)[i], rng.uniform(-20, 20)
        made += [block(w, w * 0.82, w, x, y, z, paint, (0, yaw, 0)), block(w * 0.24, w * 0.84, w * 1.03, x, y + 0.01, z, bow, (0, yaw, 0)), block(w * 1.03, w * 0.85, w * 0.24, x, y, z, bow, (0, yaw, 0))]
        made.append(egg(w * 0.5, w * 0.3, w * 0.3, x, y + w * 0.8, z, bow, (0, yaw, 0), ghost=True))
    return made


def drift(look: Look, rng: Rng) -> list[Part]:
    return [egg(rng.uniform(2.4, 3.8), rng.uniform(0.9, 1.5), rng.uniform(1.8, 2.6), 1.6 * i - 0.8, -0.4, rng.uniform(-0.5, 0.5), SNOW if i else ICE, ghost=True) for i in range(2)]


def berries(look: Look, rng: Rng) -> list[Part]:
    made = [egg(2.2, 1.5, 2, 0, -0.2, 0, look.leaf[1], ghost=True)]
    return made + [ball(0.6, 0.8 * math.cos(3 * i), 1 + 0.2 * i, 0.8 * math.sin(3 * i), RED, ghost=True) for i in range(2)]


def street_lamp(look: Look) -> list[Part]:
    iron = Paint("#34405C")
    return [
        tube(3.4, 1.1, 0, 0, 0, look.stone[2]), tube(2.2, 1, 0, 1, 0, iron), tube(0.9, 8.4, 0, 1.6, 0, iron), block(3.4, 0.5, 0.5, 0, 8.6, 0, iron),
        block(2.4, 0.5, 2.4, 0, 9.8, 0, iron), block(1.8, 2.6, 1.8, 0, 10.2, 0, look.glow[0]), *(block(0.4, 2.8, 0.4, x, 10.1, z, iron) for x in (-1, 1) for z in (-1, 1)),
        block(2.9, 0.6, 2.9, 0, 12.7, 0, iron), egg(3.3, 1.6, 3.3, 0, 12.7, 0, SNOW),
    ]


def yeti(look: Look) -> list[Part]:
    """It yawns, and the belt comes out."""
    fur, shaded, dark = look.bone
    face, horn = Paint("#86B4EA"), look.wood[0]
    made = [
        block(23, 15, 3, 0, 0, 19, dark), block(24, 2, 30, 0, 13.7, 5, dark),
        egg(62, 38, 46, 0, 14, 8, fur), egg(43, 21, 14, 0, 15.6, -10.6, face), block(22, 3, 5, 0, 13.6, -14.6, shade(face, -0.18)),
        egg(8, 5.4, 5, 0, 22, -17.6, COAL), egg(2.4, 1.4, 1, -1.6, 25.4, -19.6, face),
    ]
    for s in (-1, 1):
        made += [
            block(2.4, 14, 28, s * 11.4, 0, 5, dark), egg(18, 29, 36, s * 20, -4, 5, fur), egg(9, 13, 9, s * 16, 1, -12.6, shaded),
            ball(8.4, s * 8.4, 25, -18, SNOW), egg(4.4, 5.2, 2.8, s * 7.8, 26.6, -21.4, COAL), ball(1.5, s * 6.9, 30, -22.3, SNOW),
            block(14, 4.2, 7, s * 9.6, 33, -15, fur, (0, 0, s * 15)),
            # hands with claws
            egg(15, 9, 15, s * 23, -2, -14, face), *(egg(3.6, 4.4, 5.4, s * (18.4 + 4.6 * i), -1, -21, COAL) for i in range(3)),
        ]
        made += limb([(s * 23, 38, 8), (s * 32, 42, 7), (s * 36, 51, 3), (s * 34, 58, -1)], [7.4, 5.6, 3.6], horn)
        made += [block(8.8, 2.2, 8.8, s * 26, 37.6, 8, look.trim, (0, 0, s * 66))]
        made += spike(3, 9, 4.6, s * 8.4, 14.6, -15, SNOW, 90, 180) + spike(2.4, 5, 3.6, s * 3.4, 14.6, -15.4, SNOW, 90, 180)
        for i in range(5):  # tufts of fur around the face
            a = math.radians(24 + 27 * i)
            x, y = s * 22 * math.sin(a), 27 + 15 * math.cos(a)
            made += limb([(x, y, -8), (x * 1.24, y + 3.4 * math.cos(a) - 1.6, -13)], [6.4 - 0.5 * i], (fur, shaded)[i % 2], flat=0.6, over=0.1)
    for i in range(-1, 2):
        made += spike(5, 9 - 2 * abs(i), 7, 6.4 * i, 49.6 - 1.4 * abs(i), 4, (shaded, fur)[i % 2], 90, -8)
    return made


def ice_arch(look: Look) -> list[Part]:
    made: list[Part] = []
    for z, wide in ((-5, 36.0), (5, 37.4)):
        made += arc(wide, 4.2, 5, 11, 0, 8, z, (CLEAR, ICE), -90, 90)
        for s in (-1, 1):
            x = s * (wide / 2 - 2.1)
            made += [block(5, 8.6, 6, x, 0, z, ICE), block(7, 2, 8, x, -0.2, z, SNOW)]
            made += spike(2.6, 8, 4, x + s * 3, 0.6, z, look.glow[1], 90, 0)
    for i in range(-3, 4):
        x = 4.2 * i
        long = (3.4, 6, 4.4)[i % 3]
        made += spike(1.4, long, 2.2, x, 8.6 + math.sqrt(max(0, 14 * 14 - x * x)), -5, look.glow[1], 90, 180)
        made.append(egg(6, 2.6, 13, x * 1.16, 8 + math.sqrt(max(0, 17.6 * 17.6 - x * x * 1.35)) - 1, 0, SNOW))
    return made


def snow_globe(look: Look) -> list[Part]:
    """A village under glass."""
    made = [
        tube(19, 1.6, 0, 0, 0, look.stone[2]), tube(15, 3, 0, 1.6, 0, look.wood[0]), tube(15.8, 0.8, 0, 2.6, 0, look.trim), tube(13, 0.8, 0, 4.6, 0, look.trim),
        tube(11.6, 0.8, 0, 5.2, 0, SNOW), ball(16.4, 0, 4, 0, CLEAR, ghost=True),
        block(4.2, 3.4, 3.4, -1.6, 5.9, 0.6, RED), *spike(4.8, 2.6, 4.4, -1.6, 9.2, 0.6, SNOW), block(1, 1.8, 0.4, -1.6, 5.8, -1.2, look.wood[1]), block(0.8, 0.8, 0.4, -0.4, 7.6, -1.2, look.glow[0]),
        tube(0.6, 1, 2.8, 5.9, -1, look.wood[0]), *cone(3.2, 4.4, 2.8, 6.8, -1, look.leaf[0], 3), *cone(2.4, 3.4, 1.4, 6, 3, look.leaf[1], 3), ball(1.3, 0.8, 5.8, -3, SNOW), ball(0.9, 0.8, 6.9, -3, SNOW),
    ]
    made += [ball(0.45, 5 * math.sin(2.4 * i) * (0.5 + 0.05 * i), 8 + i * 0.85, 5 * math.cos(2.4 * i) * (0.5 + 0.05 * i), SNOW, ghost=True) for i in range(11)]
    return made + ring(6, 15.4, lambda i: [ball(1.5, 0, 2.4, 0, look.glow[i % 2])], 30)


def ice_castle(look: Look) -> list[Part]:
    wall, pale, roof = Paint("#9CCBF2"), Paint("#D5EEFF"), Paint("#3C6FD6")
    glow, rng = look.glow[0], random.Random(look.name)
    made = octagon(112, 17, 0, -1, 0, look.earth[0]) + octagon(114, 3, 0, 14.4, 0, SNOW) + octagon(84, 13, 0, 16, 0, look.earth[1]) + octagon(86, 3, 0, 27, 0, SNOW)

    def tower(wide: float, high: float, x: float, y: float, z: float, point: float) -> list[Part]:
        done = [*octagon(wide, high, x, y, z, wall), *octagon(wide + 2.4, 2.6, x, y + high - 1, z, pale), *cone(wide + 1.4, point, x, y + high + 1.4, z, roof, 5)]
        done += [block(0.6, 7, 0.6, x, y + high + point, z, look.trim), block(4, 2.4, 0.4, x + 2.2, y + high + point + 4.2, z, RED)]
        return [*done, *(block(2.6, 5, 1, x, y + high * f, z - wide / 2, glow) for f in (0.42, 0.7))]

    made += [block(56, 22, 34, 0, 29, 4, wall), block(58, 2, 36, 0, 50, 4, pale), *(block(5, 3.6, 2.4, -26 + 8.67 * i, 52, -12.6, pale) for i in range(7))]
    made += tower(24, 52, 0, 30, 10, 26)
    for s in (-1, 1):
        made += tower(14, 32, s * 28, 29, -10, 17) + tower(12, 46, s * 21, 29, 20, 18)
        made += [block(4, 7, 1.2, s * 15, 36, -13.4, glow), block(5.2, 1.2, 1.8, s * 15, 34.6, -13.6, pale)]
        made += moved([  # frozen falls
            block(13, 18, 2.4, 0, -1, -56.6, ICE), block(13, 1.4, 15, 0, 16.6, -49.4, ICE), block(12, 14, 2.4, 0, 15, -42.8, ICE),
            *(block(2, 13 - 3 * (i % 2), 2, -4.6 + 3 * i, 1 + 3 * (i % 2), -57.6, pale) for i in range(4)),
        ], (0, 0, 0), 45 * s)
    made += [block(15, 17, 3, 0, 29, -13.6, pale), Part("tube", (15, 3, 15), (0, 46, -13.6), pale, (90, 0, 0)), block(10, 15, 1.4, 0, 29, -15.4, COAL), Part("tube", (10, 1.4, 10), (0, 44, -15.4), COAL, (90, 0, 0))]
    made += [block(0.8, 17, 0.8, -3.6 + 2.4 * i, 29, -16.2, look.trim) for i in range(4)]
    for i in range(9):  # spikes of ice around it
        a = math.radians(40 * i + rng.uniform(-8, 8))
        made += moved(spike(5, rng.uniform(12, 22), 8, 0, 14, 0, look.glow[1] if i % 3 == 0 else ICE, 0, rng.uniform(-10, 10)), (48 * math.sin(a), 0, 48 * math.cos(a)), rng.uniform(0, 180))
    return made


LOOK = Look(
    "snow", "snow and ice with a yeti that yawns and a castle of ice", "day",
    ground=paints("#DCEAF9", "#E8F2FD"), cap=paints("#FFFFFF", "#D3E8FA"),
    earth=paints("#7F95BA", "#8DA3C6", "#6F86AC"), path=paints("#B9C7DD", "#A6B6D0"),
    trim=Paint("#FFCE45"), belt=paints("#3F7DF0", "#A9CCFF"),
    stone=paints("#F2F7FF", "#B4C5DF", "#6A7FA6"), wood=paints("#8E6343", "#694730"),
    leaf=paints("#2C7F67", "#3E9C7E", "#7FD0B4"), bloom=paints("#F0445A", "#FFC93C", "#55C7F5"),
    glow=paints("#FFE28A glow", "#7CE8FF glow"), sea=paints("#3C98E0", "#E2F6FF"),
    bone=paints("#F4F9FF", "#C4D8F0", "#1F2C4A"),
    trees=(fir, crystals), bushes=(snowy_rock, snowman, gifts), herbs=(drift, berries, blades),
    lamp=street_lamp, portal=yeti, arch=ice_arch, prize=snow_globe, mountain=ice_castle,
    adrift="plates",
)
