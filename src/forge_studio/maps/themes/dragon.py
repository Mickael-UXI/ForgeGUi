"""Dark volcano land with lava, bones, eggs and embers."""

from __future__ import annotations

import math
import random

from forge_studio.maps.forms import coins, limb, octagon, ring, spike
from forge_studio.maps.looks import Look, paints
from forge_studio.maps.parts import Paint, Part, Vec, ball, block, moved, tube
from forge_studio.maps.plants import Rng, blades, boulder, crystals, pebbles


def _clump(look: Look, at: Vec, wide: float, rng: Rng, tones: tuple[int, int] = (1, 0)) -> list[Part]:  # fmt: skip
    """Leaves at the end of a branch: a wide dark block and a smaller light one on top."""
    x, y, z = at
    low, high = (look.leaf[t] for t in tones)
    yaw = rng.uniform(0, 90)
    return [
        block(wide, wide * 0.62, wide, x, y, z, low, (rng.uniform(-6, 6), yaw, rng.uniform(-6, 6))),
        block(wide * 0.68, wide * 0.5, wide * 0.68, x + rng.uniform(-0.5, 0.5), y + wide * 0.45,
              z + rng.uniform(-0.5, 0.5), high, (0.0, yaw + rng.uniform(20, 60), 0.0)),
    ]  # fmt: skip


def ember_tree(look: Look, rng: Rng) -> list[Part]:
    """A burnt trunk whose leaves still glow."""
    bark, lean = look.bone[2], rng.uniform(-1, 1)
    knee: Vec = (lean, rng.uniform(4.4, 5.6), rng.uniform(-0.6, 0.6))
    fork: Vec = (-lean * 0.6, rng.uniform(8.6, 10), rng.uniform(-0.8, 0.8))
    made = limb([(0, 0, 0), knee, fork], [2.3, 1.8], bark)
    made.append(block(4.2, 0.9, 1.5, 0, 0, 0, bark, (0, rng.uniform(0, 180), 0)))
    start = rng.uniform(0, 360)
    for i in range(2):
        a = math.radians(start + 180 * i + rng.uniform(-25, 25))
        tip: Vec = (fork[0] + 4.3 * math.cos(a), fork[1] + rng.uniform(1.6, 4), fork[2] + 4.3 * math.sin(a))  # fmt: skip
        made += limb([fork, tip], [1.1], bark)
        made += _clump(look, tip, rng.uniform(4.6, 5.8), rng, (1, 0))
    top: Vec = (fork[0], fork[1] + rng.uniform(3.6, 5), fork[2])
    made += _clump(look, top, 5.8, rng, (0, 2))
    return made


def ember_bush(look: Look, rng: Rng) -> list[Part]:
    made = []
    for i in range(3):
        a, w = 2.1 * i + rng.uniform(-0.4, 0.4), rng.uniform(2.2, 3)
        turn = (rng.uniform(-8, 8), rng.uniform(0, 90), rng.uniform(-8, 8))
        made.append(block(w, w * 0.8, w, 1.2 * math.cos(a), -0.2, 1.2 * math.sin(a), look.leaf[1], turn))  # fmt: skip
    made.append(block(2.3, 2.1, 2.3, 0, 1.2, 0, look.leaf[0], (0, rng.uniform(0, 90), 0)))
    made.append(block(1, 0.9, 1, 0.5, 3.1, 0.2, look.leaf[2], (0, rng.uniform(0, 90), 0)))
    return made


def nest(look: Look, rng: Rng) -> list[Part]:
    """Branches around two or three eggs."""
    made, start = [], rng.uniform(0, 60)
    for i in range(4):
        a = math.radians(start + 90 * i)
        made.append(Part("block", (5.4, 1.4, 1.5), (2.5 * math.sin(a), 0.7 + 0.3 * (i % 2), 2.5 * math.cos(a)),
                         look.wood[i % 2], (0.0, math.degrees(a) + rng.uniform(-14, 14), rng.uniform(-7, 7))))  # fmt: skip
    tones = [look.bone[0], look.bloom[2], look.glow[1]]
    rng.shuffle(tones)
    for i in range(rng.randint(2, 3)):
        a, w = 2.1 * i + start, rng.uniform(2, 2.5)
        x, z = 1.15 * math.cos(a), 1.15 * math.sin(a)
        made.append(ball(w, x, 0.4, z, tones[i], high=w * 1.4))
    return made


def bones(look: Look, rng: Rng) -> list[Part]:
    long = rng.uniform(2.6, 4)
    made = [Part("block", (long, 0.6, 0.6), (0.0, 0.35, 0.0), look.bone[0], ghost=True)]
    return made + [Part("ball", (0.9, 0.9, 1.3), (x * long / 2, 0.42, 0), look.bone[0], ghost=True) for x in (-1, 1)]  # fmt: skip


def torch(look: Look) -> list[Part]:
    stone, dark = look.stone[1], look.stone[2]
    return [
        block(3, 1, 3, 0, 0, 0, dark),
        block(1.5, 7.4, 1.5, 0, 0.8, 0, stone),
        block(2.2, 0.8, 2.2, 0, 6.2, 0, look.trim),
        block(3.2, 1.2, 3.2, 0, 8, 0, dark),
        block(2.3, 1.9, 2.3, 0, 8.9, 0, look.sea[0], (0, 20, 0), ghost=True),
        block(1.5, 2.1, 1.5, 0.1, 10.2, 0, look.glow[0], (0, 50, 6), ghost=True),
        block(0.8, 1.5, 0.8, -0.1, 11.8, 0.1, look.sea[1], (0, 15, -8), ghost=True),
    ]


def skull(look: Look) -> list[Part]:
    """An old dragon. The belt runs out of its mouth."""
    bone, shade, dark = look.bone
    eye = look.glow[0]
    made = [
        # behind the mouth
        block(22, 15, 3, 0, 0, 17, dark), block(2.4, 13, 22, -11, 0, 7, dark), block(2.4, 13, 22, 11, 0, 7, dark),
        # snout, its ridge and the skull behind
        block(27, 8, 25, 0, 14.6, -2, bone), block(22.6, 6.6, 7.4, 0, 15.2, -16.6, bone),
        block(10, 2.6, 27, 0, 21.8, -4, shade), block(33, 14, 19, 0, 20.4, 11, bone),
        block(25, 5.6, 15, 0, 34, 12, bone), block(13, 2.2, 17, 0, 39.2, 12.4, shade),
    ]  # fmt: skip
    for s in (-1, 1):
        made += [
            block(3.6, 2.8, 1.4, s * 5.6, 18, -20.2, dark),
            # jaw
            block(5.4, 5, 27, s * 12.4, 0, 3.4, bone), block(5.2, 4.2, 7, s * 11.7, 0, -12.4, shade, (0, s * 14, 0)),
            block(6.4, 15, 9, s * 15.2, 4, 12, bone), block(4.6, 7, 6, s * 17.4, 16.4, 9.4, shade, (0, 0, s * 10)),
            # eyes: a hole, a light and a slit
            block(9.4, 8, 1.8, s * 9.6, 23.4, 1.4, dark), block(5.6, 5, 1.2, s * 9.3, 24.8, 0.5, eye, (0, 0, s * 6)),
            block(1.3, 5.4, 1, s * 8.7, 24.6, -0.1, dark, (0, 0, s * 6)),
            block(12.4, 3.4, 6.4, s * 10.4, 31.2, 1, shade, (0, 0, s * 15)),
            # a crack and the plates of the cheeks
            block(0.7, 7, 0.5, s * 3.2, 25.6, 1.3, shade, (0, 0, s * 24)),
        ]  # fmt: skip
        ends: list[Vec] = [(s * 12.5, 35, 13), (s * 20.5, 41, 19), (s * 25.5, 49, 18.4), (s * 25.8, 57, 12), (s * 23.4, 62, 6)]  # fmt: skip
        made += limb(ends[:3], [6.8, 5.4], shade) + limb(ends[2:], [3.8, 2.2], look.trim)
        made.append(block(7.8, 2, 7.8, s * 13.6, 34.6, 13.8, look.trim, (0, 0, -s * 38)))
        for i, high in enumerate((4.6, 3.4, 3.8, 3, 3.4)):  # teeth of the jaw
            made += spike(1.7, high, 3.4, s * 10.9, 4.6, -12 + 5 * i, look.stone[0], 0)
        for i, high in enumerate((6.6, 4.2, 5, 3.6, 4)):  # and of the snout
            made += spike(1.9, high, 3.8, s * 12, 14.9, -11.6 + 5 * i, look.stone[0], 0, 180)
        for i, high in enumerate((4.4, 3.4)):
            made += spike(1.9, high, 3.2, s * (3 + 5 * i), 15.5, -19.2, look.stone[0], 90, 180)
        made += spike(2.6, 8, 4.4, s * 10, 15.8, -18.6, look.stone[0], 90, 180)
    for i, high in enumerate((5.4, 6.4, 5)):  # a comb down the neck
        made += spike(2, high, 6.4, 0, 40.6 - 1.4 * i, 8 + 6 * i, look.cap[0], 0, 12)
    return made


def ribs(look: Look) -> list[Part]:
    """Three pairs of ribs with the backbone above."""
    bone, shade, _ = look.bone
    made: list[Part] = []
    for i, size in enumerate((0.94, 1.0, 0.9)):
        z = 11.0 * (i - 1)
        for s in (-1, 1):
            path: list[Vec] = [(s * 13.4, -0.5, z), (s * 16.8 * size, 8, z), (s * 16 * size, 17 * size, z), (s * 10.4, 23.6 * size, z), (s * 2.6, 26.4 * size, z)]  # fmt: skip
            made += limb(path, [2.4, 2.8, 2.8, 2.6], bone, over=0.32)
            made.append(block(4, 1.4, 4, s * 13.4, 0, z, shade))
        made.append(block(6.6, 4.4, 6, 0, 24.2 * size, z, shade))
        made += spike(1.8, 5.6, 5.4, 0, 24.2 * size + 4, z, bone, 0, 14)
    made += [block(4, 2.8, 5.6, 0, 24.4, z, bone) for z in (-5.5, 5.5)]
    return made


def dragon_egg(look: Look) -> list[Part]:
    """The rarest egg, held by four claws, on a heap of gold."""
    shell, light, spot = Paint("#23B5AC"), Paint("#4FDCCB"), look.trim
    made = [tube(19, 1.6, 0, 0, 0, look.stone[2]), tube(16, 1.2, 0, 1.6, 0, look.stone[1]), tube(13.4, 0.8, 0, 2.8, 0, look.belt[0])]  # fmt: skip
    made += [ball(12, 0, 3, 0, shell, high=13), ball(11.2, 0, 3.4, 0, shell, high=17)]
    spots = ((8, 9.4, 3), (62, 6.6, 2.6), (118, 11.4, 2.4), (175, 7.4, 3), (228, 12.4, 2.2), (292, 6.4, 2.8), (322, 14.4, 2), (30, 15.6, 1.7), (160, 15, 2))  # fmt: skip
    for i, (yaw, high, size) in enumerate(spots):
        up = (high - 11) / 8.7  # how far out the shell is at this height
        out = 5.7 * math.sqrt(max(0.05, 1 - up * up))
        made += moved([ball(size * 1.45, 0, high - size * 0.72, -out + size * 0.55, light if i % 3 == 2 else spot)], (0, 0, 0), yaw)  # fmt: skip

    def claw(_: int) -> list[Part]:
        path: list[Vec] = [(0, 2.4, 0.6), (0, 6, -2.4), (0, 10.4, -1.9), (0, 13, 1)]
        return limb(path, [2.4, 1.9, 1.2], look.bone[0])

    made += ring(4, 13, claw, 45)
    for i in range(5):
        a = math.radians(20 + 72 * i)
        made += moved(coins(5, 4.4, look.trim, i), (8.2 * math.sin(a), 0.4, 8.2 * math.cos(a)))
    return made


def volcano(look: Look) -> list[Part]:
    """Rings of rock with lava down the front, and smoke above."""
    rng, lava, light = random.Random(look.name), look.sea[0], look.sea[1]
    made: list[Part] = []
    tiers = [(112, 20), (92, 17), (74, 16), (57, 14), (43, 12)]
    y = 0.0
    for i, (wide, high) in enumerate(tiers):
        made += octagon(wide, high + 1, 0, y - 1, 0, look.earth[i % 3])
        made += octagon(wide + 1.6, 1.7, 0, y + high - 0.7, 0, look.cap[i % 2])
        front, after = wide / 2, (tiers[i + 1][0] if i + 1 < len(tiers) else 25) / 2
        for yaw, w in ((0.0, 13.0 - 1.2 * i), (-45.0, 7.0 - i), (45.0, 6.0)):
            if yaw > 0 and i > 2:
                continue
            made += moved([
                block(w, high + 2.7, 1.7, 0, y - 1.3, -front - 0.7, lava, ghost=True),
                block(w, 1.2, front - after + 1.6, 0, y + high + 0.35, -(front + after) / 2 - 0.8, lava, ghost=True),
                block(w * 0.4, high + 1.2, 1.7, 0.5, y - 0.6, -front - 1.1, light, ghost=True),
                block(w + 5, 2.2, 5, -0.6, y - 0.5, -front - 1.4, look.earth[2], (0, 6, 0)),
            ], (0, 0, 0), yaw)  # fmt: skip
        for k in range(4):
            yaw, w = 76 + 62 * k + rng.uniform(-9, 9), rng.uniform(6, 10)
            made += moved([block(w, w * 0.8, w * 0.8, 0, y + rng.uniform(1, high - 8), -front, look.earth[(i + 1) % 3], (0, rng.uniform(-20, 20), rng.uniform(-12, 12)))], (0, 0, 0), yaw)  # fmt: skip
        y += high

    def tooth(i: int) -> list[Part]:
        high = (10, 5.4, 8)[i % 3]
        return [block(11, high, 8, 0, y - 1, 3, look.earth[i % 3], (0, rng.uniform(-9, 9), 0))]

    made += ring(8, 42, tooth, 22.5)
    made += [tube(30, 2.6, 0, y + 0.8, 0, lava, ghost=True), tube(18, 0.8, 0, y + 3, 0, light, ghost=True)]  # fmt: skip
    for i in range(5):
        size = 14.0 + 5 * i
        made.append(ball(size, 4 * i * (0.6 + 0.2 * (i % 3)), y + 10 + 9.6 * i, rng.uniform(-4, 4), look.stone[2], ghost=True))  # fmt: skip
    return made


LOOK = Look(
    "dragon", "dark volcano land with lava, bones, eggs and embers", "sunset",
    ground=paints("#5B4C68", "#655574"), cap=paints("#C2553B", "#9E3F33"),
    earth=paints("#443850", "#4F425C", "#3A3045"), path=paints("#D2B08C", "#C19C79"),
    trim=Paint("#FFC83D"), belt=paints("#D1263A", "#FF6B5E"),
    stone=paints("#EADFF0", "#B9A8C6", "#75648A"), wood=paints("#8F5636", "#70402A"),
    leaf=paints("#FF8F2E", "#E9542C", "#FFC544"), bloom=paints("#FFB12B glow", "#B26BFF glow", "#FF5C7A"),
    glow=paints("#FFB12B glow", "#A566FF glow"), sea=paints("#FF5414 glow", "#FFB53A glow"),
    bone=paints("#F5E9D2", "#DCC9A8", "#241A2B"),
    trees=(ember_tree, crystals), bushes=(boulder, ember_bush, nest), herbs=(blades, bones, pebbles),
    lamp=torch, portal=skull, arch=ribs, prize=dragon_egg, mountain=volcano,
    adrift="plates",
)
