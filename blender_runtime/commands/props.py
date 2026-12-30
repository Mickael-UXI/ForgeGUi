"""Ready-made props: stylised, low in triangles, one mesh each, standing on the ground."""

from __future__ import annotations

import math
import random
from typing import Any, Callable

import bpy
from mathutils import Matrix, Vector

from blender_runtime.commands._common import (
    get_or_create_collection,
    object_summary,
    update_depsgraph,
)
from blender_runtime.commands._meshutil import check_tri_limit, scene_tris
from blender_runtime.commands._shapes import Builder, shade, vary
from blender_runtime.registry import CommandContext, CommandError, S, command

Color = tuple[float, ...]
WOOD: Color = (0.42, 0.27, 0.16, 1)
STONE: Color = (0.52, 0.53, 0.55, 1)
IRON: Color = (0.36, 0.38, 0.42, 1)
GOLD: Color = (0.92, 0.68, 0.24, 1)
METAL = {"roughness": 0.35, "metallic": 1.0}


def _around(count: int, radius: float, z: float, shift: float = 0.0) -> list[tuple[float, Vector]]:
    return [
        (a, Vector((math.cos(a) * radius, math.sin(a) * radius, z)))
        for a in (2 * math.pi * i / count + shift for i in range(count))
    ]


# Every one is drawn at its usual size; the main colour can be changed.


def tree(b: Builder, rng: random.Random, color: Color) -> None:
    lean = Vector((rng.uniform(-0.15, 0.15), rng.uniform(-0.15, 0.15), 0))
    b.tube([(Vector((0, 0, 0)), 0.26, 0.26, None), (Vector((0, 0, 0.35)), 0.17, 0.17, None),
            (lean * 0.6 + Vector((0, 0, 1.3)), 0.13, 0.13, None), (lean + Vector((0, 0, 2.2)), 0.08, 0.08, None)],
           WOOD, sides=7, smooth=False)  # fmt: skip
    b.ball(lean + Vector((0, 0, 2.7)), (1.05, 1.05, 0.90), vary(color, rng), detail=2, rough=0.35,
           seed=rng.randrange(99), smooth=False)  # fmt: skip
    for angle, at in _around(4, 0.62, 2.30, rng.uniform(0, 6)):
        size = rng.uniform(0.48, 0.66)
        b.ball(lean + at + Vector((0, 0, math.sin(angle * 3) * 0.25)), (size, size, size * 0.85),
               vary(color, rng, 0.16), detail=2, rough=0.4, seed=rng.randrange(99), smooth=False)  # fmt: skip


def pine(b: Builder, rng: random.Random, color: Color) -> None:
    b.cone((0, 0, 0), 0.18, 0.10, 0.9, WOOD, sides=7)
    levels = rng.randint(4, 5)
    for level in range(levels):
        part = level / levels
        wide = 1.05 * (1 - part * 0.78)
        b.cone((0, 0, 0.60 + level * 0.62), wide, wide * 0.18, 0.95 - part * 0.2,
               vary(shade(color, part * 0.12), rng, 0.05), sides=9)  # fmt: skip


def palm(b: Builder, rng: random.Random, color: Color) -> None:
    bend = Vector((rng.uniform(0.5, 0.9), rng.uniform(-0.3, 0.3), 0))
    b.tube([(bend * (p * p) + Vector((0, 0, 3.4 * p)), 0.17 - 0.08 * p, 0.17 - 0.08 * p, None)
            for p in (0, 0.2, 0.4, 0.6, 0.8, 1)], shade(WOOD, 0.22), sides=7, smooth=False)  # fmt: skip
    top = bend + Vector((0, 0, 3.4))
    for _angle, out in _around(8, 1.0, 0, rng.uniform(0, 1)):
        b.tube([(top, 0.05, 0.03, None), (top + out * 0.55 + Vector((0, 0, 0.28)), 0.20, 0.025, None),
                (top + out * 1.15 + Vector((0, 0, 0.05)), 0.17, 0.02, None),
                (top + out * 1.60 + Vector((0, 0, -0.55)), 0.02, 0.01, None)],
               vary(color, rng, 0.12), sides=4, up=(0, 0, 1), smooth=False)  # fmt: skip
    for _, at in _around(3, 0.16, -0.10):
        b.ball(top + at, (0.12, 0.12, 0.13), (0.35, 0.22, 0.12, 1), detail=1)


def bush(b: Builder, rng: random.Random, color: Color) -> None:
    for _, at in [(0, Vector((0, 0, 0.34))), *_around(5, 0.36, 0.24, rng.uniform(0, 6))]:
        size = rng.uniform(0.28, 0.42)
        b.ball(at, (size, size, size * 0.85), vary(color, rng, 0.14), detail=2, rough=0.35,
               seed=rng.randrange(99), smooth=False)  # fmt: skip


def rock(b: Builder, rng: random.Random, color: Color) -> None:
    b.ball((0, 0, 0.32), (0.62, 0.50, 0.44), color, detail=2, rough=0.9, seed=rng.randrange(999), smooth=False,
           roughness=0.95)  # fmt: skip
    b.ball((0.52, -0.22, 0.13), (0.24, 0.22, 0.18), shade(color, -0.12), detail=1, rough=0.8,
           seed=rng.randrange(999), smooth=False, roughness=0.95)  # fmt: skip


def mushroom(b: Builder, rng: random.Random, color: Color) -> None:
    b.tube([(Vector((0, 0, 0)), 0.11, 0.11, None), (Vector((0, 0, 0.18)), 0.075, 0.075, None),
            (Vector((0, 0, 0.42)), 0.08, 0.08, None)], (0.93, 0.88, 0.78, 1), sides=10)  # fmt: skip
    b.tube([(Vector((0, 0, 0.37)), 0.10, 0.10, None), (Vector((0, 0, 0.38)), 0.32, 0.32, None),
            (Vector((0, 0, 0.47)), 0.31, 0.31, None), (Vector((0, 0, 0.58)), 0.20, 0.20, None),
            (Vector((0, 0, 0.63)), 0.05, 0.05, None)], color, sides=14)  # fmt: skip
    for _angle, at in _around(5, 0.245, 0.525, rng.uniform(0, 6)):
        b.ball(at, (0.045, 0.045, 0.035), (0.96, 0.94, 0.9, 1), detail=1)


def crystal(b: Builder, rng: random.Random, color: Color) -> None:
    for index, (_, at) in enumerate([(0, Vector()), *_around(5, 0.26, 0, rng.uniform(0, 6))]):
        tall = 1.15 if index == 0 else rng.uniform(0.42, 0.78)
        wide = tall * 0.17
        lean = at * 0.9
        b.tube([(at * 0.8, wide * 0.7, wide * 0.7, None), (at + lean * 0.4 + Vector((0, 0, tall * 0.72)), wide, wide, None),
                (at + lean * 0.6 + Vector((0, 0, tall)), 0.004, 0.004, None)],
               vary(color, rng, 0.18), sides=6, smooth=False, roughness=0.12)  # fmt: skip
    b.ball(
        (0, 0, 0.02),
        (0.46, 0.44, 0.11),
        STONE,
        detail=1,
        rough=0.7,
        seed=rng.randrange(99),
        smooth=False,
    )


def crate(b: Builder, rng: random.Random, color: Color) -> None:
    b.box((0, 0, 0.5), (0.90, 0.90, 0.90), shade(color, -0.22))
    edge = shade(color, 0.08)
    for x in (-0.45, 0.45):
        for y in (-0.45, 0.45):
            b.box((x, y, 0.5), (0.12, 0.12, 1.0), edge)
    for z in (0.06, 0.94):
        for sign in (-1, 1):
            b.box((0, sign * 0.45, z), (0.80, 0.115, 0.115), edge)
            b.box((sign * 0.45, 0, z), (0.115, 0.80, 0.115), edge)
    for turn in range(4):
        spin = Matrix.Rotation(turn * math.pi / 2, 3, "Z")
        b.box(spin @ Vector((0, -0.455, 0.5)), (1.05, 0.05, 0.115), color,
              turn=spin @ Matrix.Rotation(math.radians(45), 3, "Y"))  # fmt: skip


def barrel(b: Builder, rng: random.Random, color: Color) -> None:
    profile = [(0, 0.33), (0.12, 0.38), (0.5, 0.44), (0.88, 0.38), (1.0, 0.33)]
    b.tube([(Vector((0, 0, z)), r, r, None) for z, r in profile], color, sides=14, smooth=False)
    b.tube([(Vector((0, 0, 1.0)), 0.30, 0.30, None), (Vector((0, 0, 1.012)), 0.30, 0.30, None)],
           shade(color, -0.25), sides=14, smooth=False)  # fmt: skip
    for z, r in ((0.18, 0.40), (0.80, 0.405)):
        b.tube([(Vector((0, 0, z)), r, r, None), (Vector((0, 0, z + 0.07)), r + 0.01, r + 0.01, None)],
               IRON, sides=14, smooth=False, **METAL)  # fmt: skip


def chest(b: Builder, rng: random.Random, color: Color) -> None:
    b.box((0, 0, 0.24), (1.0, 0.62, 0.48), color)
    lid = [(Vector((x, 0, 0.50)), 0.31, 0.27, None) for x in (-0.5, 0.5)]
    made = b.tube(lid, shade(color, 0.10), sides=14, up=(0, 0, 1), smooth=False)
    for vert in made:
        vert.co.z = max(vert.co.z, 0.49)
    for x in (-0.40, 0.40):
        b.box((x, 0, 0.245), (0.09, 0.66, 0.50), GOLD, **METAL)
        band = b.tube([(Vector((x - 0.045, 0, 0.50)), 0.33, 0.29, None), (Vector((x + 0.045, 0, 0.50)), 0.33, 0.29, None)],
                      GOLD, sides=14, up=(0, 0, 1), smooth=False, **METAL)  # fmt: skip
        for vert in band:
            vert.co.z = max(vert.co.z, 0.49)
    b.box((0, -0.33, 0.47), (0.17, 0.06, 0.21), GOLD, **METAL)
    b.box((0, -0.365, 0.45), (0.035, 0.02, 0.08), (0.05, 0.04, 0.03, 1))


def fence(b: Builder, rng: random.Random, color: Color) -> None:
    for x in (-0.9, 0, 0.9):
        b.box((x, 0, 0.52), (0.14, 0.14, 1.04), vary(color, rng), taper=0.75)
    for z in (0.38, 0.76):
        b.box((0, -0.075, z), (2.0, 0.05, 0.13), vary(shade(color, 0.12), rng),
              turn=Matrix.Rotation(rng.uniform(-0.03, 0.03), 3, "Y"))  # fmt: skip


def lamp(b: Builder, rng: random.Random, color: Color) -> None:
    b.cone((0, 0, 0), 0.20, 0.13, 0.14, color, sides=8, **METAL)
    b.cone((0, 0, 0.14), 0.06, 0.045, 2.35, color, sides=8, **METAL)
    b.cone((0, 0, 2.46), 0.05, 0.17, 0.10, color, sides=8, **METAL)
    b.cone((0, 0, 2.56), 0.13, 0.17, 0.34, (1.0, 0.86, 0.52, 1), sides=8, roughness=0.2)
    b.cone((0, 0, 2.90), 0.24, 0.03, 0.22, color, sides=8, **METAL)
    b.ball((0, 0, 3.15), (0.045,) * 3, color, detail=1, **METAL)


def house(b: Builder, rng: random.Random, color: Color) -> None:
    wall, beam, roof = (0.90, 0.84, 0.72, 1), shade(WOOD, -0.18), color
    b.box((0, 0, 0.16), (4.2, 3.4, 0.32), STONE)
    b.box((0, 0, 1.50), (3.9, 3.1, 2.40), wall)
    for x in (-1.95, 1.95):
        for y in (-1.55, 1.55):
            b.box((x, y, 1.5), (0.20, 0.20, 2.44), beam)
    for z in (0.40, 2.66):
        for sign in (-1, 1):
            b.box((0, sign * 1.57, z), (3.9, 0.14, 0.17), beam)
            b.box((sign * 1.97, 0, z), (0.14, 3.1, 0.17), beam)
    # a gable: a box whose upper side is a line
    gable = b.box((0, 0, 3.42), (3.86, 3.1, 1.44), wall)
    for vert in gable:
        if vert.co.z > 3.42:
            vert.co.y = 0
    pitch = math.atan2(1.55, 1.44)
    for sign in (-1, 1):
        turn = Matrix.Rotation(-sign * (math.pi / 2 - pitch), 3, "X")
        middle = Vector((0, sign * 0.94, 3.44))
        b.box(middle, (4.6, 2.62, 0.17), roof, turn=turn)
        for row in range(4):
            at = middle + turn @ Vector((0, sign * (0.98 - row * 0.62), 0.10))
            b.box(at, (4.62, 0.09, 0.06), shade(roof, -0.16), turn=turn)
    b.box((0, 0, 4.24), (4.66, 0.24, 0.17), shade(roof, -0.25))
    b.box((-1.05, 0.75, 4.15), (0.52, 0.52, 1.35), shade(STONE, -0.12))
    b.box((-1.05, 0.75, 4.86), (0.64, 0.64, 0.13), STONE)
    b.box((0, -1.58, 1.18), (0.98, 0.10, 1.76), beam)
    b.box((0, -1.63, 1.15), (0.78, 0.08, 1.62), shade(WOOD, 0.10))
    b.ball((0.27, -1.70, 1.14), (0.045,) * 3, GOLD, detail=1, **METAL)
    b.box((0, -1.95, 0.10), (1.3, 0.62, 0.20), shade(STONE, 0.10))
    glass = (1.0, 0.84, 0.50, 1)
    for x in (-1.28, 1.28):
        b.box((x, -1.57, 1.72), (0.80, 0.09, 0.80), beam)
        b.box((x, -1.60, 1.72), (0.62, 0.08, 0.62), glass, roughness=0.2)
        b.box((x, -1.63, 1.72), (0.62, 0.06, 0.05), beam)
        b.box((x, -1.63, 1.72), (0.05, 0.06, 0.62), beam)
    for sign in (-1, 1):
        b.box((sign * 1.96, 0, 1.72), (0.09, 0.90, 0.80), beam)
        b.box((sign * 1.99, 0, 1.72), (0.08, 0.72, 0.62), glass, roughness=0.2)


def tower(b: Builder, rng: random.Random, color: Color) -> None:
    b.cone((0, 0, 0), 1.75, 1.45, 0.7, shade(STONE, -0.16), sides=12)
    b.cone((0, 0, 0.7), 1.40, 1.22, 4.9, STONE, sides=12)
    for z in (2.1, 3.9):
        b.cone((0, 0, z), 1.42 - z * 0.035, 1.42 - z * 0.035, 0.16, shade(STONE, -0.10), sides=12)
    b.cone((0, 0, 5.5), 1.24, 1.62, 0.42, shade(STONE, -0.08), sides=12)
    b.cone((0, 0, 5.92), 1.62, 1.62, 0.34, STONE, sides=12)
    for angle, at in _around(8, 1.47, 6.46):
        b.box(at, (0.34, 0.52, 0.42), STONE, turn=Matrix.Rotation(angle, 3, "Z"))
    b.cone((0, 0, 6.26), 1.15, 0.03, 2.0, color, sides=12)
    b.cone((0, 0, 8.1), 0.03, 0.03, 0.95, IRON, sides=6, **METAL)
    b.box((0.36, 0, 8.78), (0.66, 0.03, 0.38), color)
    b.box((0, -1.52, 0.95), (0.98, 0.42, 1.90), shade(WOOD, -0.10))
    b.box((0, -1.60, 0.90), (0.76, 0.36, 1.68), WOOD)
    for angle, at in _around(3, 1.27, 3.2, -math.pi / 2):
        b.box(at, (0.14, 0.26, 0.74), (0.07, 0.07, 0.10, 1), turn=Matrix.Rotation(angle, 3, "Z"))


def bridge(b: Builder, rng: random.Random, color: Color) -> None:
    count, span, rise = 17, 6.0, 0.85

    def at(part: float) -> tuple[Vector, Matrix]:
        x = (part - 0.5) * span
        slope = -rise * 8 * (part - 0.5) / span
        height = 0.22 + rise * (1 - (2 * part - 1) ** 2)
        return Vector((x, 0, height)), Matrix.Rotation(-math.atan(slope), 3, "Y")

    for index in range(count):
        place, turn = at((index + 0.5) / count)
        b.box(place, (span / count * 0.92, 1.7, 0.10), vary(color, rng, 0.12), turn=turn)
    for sign in (-1, 1):
        previous = None
        for index in range(7):
            place, turn = at(index / 6)
            post = place + Vector((0, sign * 0.80, 0.42))
            b.box(post, (0.13, 0.13, 0.95), shade(color, -0.22))
            if previous is not None:
                middle, line = (post + previous) / 2, post - previous
                tilt = Matrix.Rotation(-math.atan2(line.z, line.x), 3, "Y")
                b.box(
                    middle + Vector((0, 0, 0.36)),
                    (line.length, 0.09, 0.09),
                    shade(color, 0.10),
                    turn=tilt,
                )
                b.box(
                    middle - Vector((0, 0, 0.58)),
                    (line.length, 0.16, 0.18),
                    shade(color, -0.30),
                    turn=tilt,
                )
            previous = post


def sword(b: Builder, rng: random.Random, color: Color) -> None:
    steel = {"roughness": 0.22, "metallic": 1.0}
    b.tube([(Vector((0, 0, 0.24)), 0.052, 0.014, None), (Vector((0, 0, 0.96)), 0.042, 0.011, None),
            (Vector((0, 0, 1.12)), 0.002, 0.002, None)], (0.80, 0.83, 0.88, 1), sides=4, smooth=False, **steel)  # fmt: skip
    b.tube([(Vector((x, 0, 0.225 - abs(x) * 0.12)), r, r, None) for x, r in
            ((-0.17, 0.018), (-0.14, 0.028), (0, 0.032), (0.14, 0.028), (0.17, 0.018))], GOLD, sides=8, **METAL)  # fmt: skip
    b.cone((0, 0, 0.055), 0.021, 0.024, 0.155, color, sides=10)
    b.ball((0, 0, 0.035), (0.036, 0.036, 0.035), GOLD, detail=2, **METAL)


def shield(b: Builder, rng: random.Random, color: Color) -> None:
    for depth, size, paint, look in (
        (0.0, 0.50, GOLD, METAL),
        (-0.03, 0.44, color, {"roughness": 0.5}),
    ):
        b.tube([(Vector((0, depth + y, 0.52)), size * w, size * w * 1.04, None) for y, w in
                ((0.02, 0.97), (-0.02, 1.0), (-0.06, 0.86), (-0.085, 0.45))], paint, sides=20, up=(0, 0, 1), **look)  # fmt: skip
    b.ball((0, -0.115, 0.52), (0.13, 0.07, 0.13), GOLD, detail=2, **METAL)
    for _, at in _around(8, 0.46, 0):
        b.ball((at.x, -0.045, 0.52 + at.y * 1.04), (0.024,) * 3, IRON, detail=1, **METAL)


def potion(b: Builder, rng: random.Random, color: Color) -> None:
    glass = {"roughness": 0.08}
    b.tube([(Vector((0, 0, z)), r, r, None) for z, r in
            ((0, 0.10), (0.02, 0.135), (0.10, 0.165), (0.18, 0.145), (0.245, 0.065))], color, sides=18, **glass)  # fmt: skip
    b.tube([(Vector((0, 0, z)), r, r, None) for z, r in ((0.244, 0.064), (0.30, 0.05), (0.335, 0.05), (0.336, 0.066), (0.36, 0.066))],
           (0.80, 0.90, 0.94, 1), sides=18, **glass)  # fmt: skip
    b.cone((0, 0, 0.35), 0.043, 0.05, 0.075, shade(WOOD, 0.25), sides=12)
    b.ball((-0.07, -0.115, 0.145), (0.022, 0.014, 0.036), (1, 1, 1, 1), detail=1, roughness=0.1)


def coin(b: Builder, rng: random.Random, color: Color) -> None:
    middle = Vector((0, 0, 0.25))
    rings = ((-0.03, 0.225), (-0.022, 0.25), (0.022, 0.25), (0.03, 0.225))
    b.tube(
        [(middle + Vector((0, y, 0)), r, r, None) for y, r in rings],
        color,
        sides=24,
        up=(0, 0, 1),
        **METAL,
    )
    for y in (-0.034, 0.034):
        b.box(middle + Vector((0, y, 0)), (0.15, 0.014, 0.15), shade(color, 0.25),
              turn=Matrix.Rotation(math.radians(45), 3, "Y"), **METAL)  # fmt: skip


def campfire(b: Builder, rng: random.Random, color: Color) -> None:
    for _angle, at in _around(9, 0.52, 0.09):
        b.ball(
            at,
            (0.15, 0.13, 0.12),
            vary(STONE, rng, 0.15),
            detail=1,
            rough=0.6,
            seed=rng.randrange(99),
            smooth=False,
        )
    for _angle, at in _around(5, 0.30, 0.05):
        b.tube([(at, 0.055, 0.055, None), (-at * 0.25 + Vector((0, 0, 0.40)), 0.045, 0.045, None)], vary(WOOD, rng), sides=6,
               smooth=False)  # fmt: skip
    for size, paint in ((1.0, color), (0.62, shade(color, 0.45))):
        b.tube([(Vector((0, 0, 0.10)), 0.10 * size, 0.10 * size, None), (Vector((0, 0, 0.28)), 0.20 * size, 0.20 * size, None),
                (Vector((0.03, 0, 0.52 * size + 0.08)), 0.11 * size, 0.11 * size, None),
                (Vector((-0.02, 0, 0.86 * size + 0.08)), 0.008, 0.008, None)],
               paint, sides=7, smooth=False, roughness=0.9)  # fmt: skip


def table(b: Builder, rng: random.Random, color: Color) -> None:
    for index in range(4):
        b.box((0, (index - 1.5) * 0.225, 0.745), (1.6, 0.215, 0.06), vary(color, rng, 0.07))
    for x in (-0.68, 0.68):
        for y in (-0.34, 0.34):
            b.box((x, y, 0.36), (0.10, 0.10, 0.72), shade(color, -0.18))
        b.box((x, 0, 0.665), (0.08, 0.68, 0.09), shade(color, -0.18))


def chair(b: Builder, rng: random.Random, color: Color) -> None:
    for x in (-0.19, 0.19):
        b.box((x, -0.19, 0.22), (0.05, 0.05, 0.44), color)
        b.box((x, 0.20, 0.48), (0.05, 0.05, 0.96), color)
    b.box((0, 0, 0.455), (0.46, 0.46, 0.045), shade(color, 0.10))
    for z in (0.66, 0.79, 0.92):
        b.box((0, 0.20, z), (0.36, 0.03, 0.07), shade(color, 0.08))


Maker = Callable[[Builder, random.Random, Color], None]
KINDS: dict[str, tuple[Maker, Color]] = {
    "tree": (tree, (0.30, 0.55, 0.22, 1)), "pine": (pine, (0.15, 0.40, 0.26, 1)),
    "palm": (palm, (0.32, 0.60, 0.24, 1)), "bush": (bush, (0.28, 0.50, 0.20, 1)),
    "rock": (rock, STONE), "mushroom": (mushroom, (0.80, 0.18, 0.14, 1)),
    "crystal": (crystal, (0.42, 0.62, 0.95, 1)), "crate": (crate, (0.60, 0.42, 0.25, 1)),
    "barrel": (barrel, (0.52, 0.33, 0.18, 1)), "chest": (chest, (0.45, 0.25, 0.13, 1)),
    "fence": (fence, (0.50, 0.36, 0.23, 1)), "lamp": (lamp, (0.12, 0.13, 0.15, 1)),
    "house": (house, (0.66, 0.25, 0.18, 1)), "tower": (tower, (0.24, 0.32, 0.56, 1)),
    "bridge": (bridge, (0.50, 0.34, 0.20, 1)), "sword": (sword, (0.36, 0.16, 0.10, 1)),
    "shield": (shield, (0.62, 0.15, 0.14, 1)), "potion": (potion, (0.86, 0.16, 0.34, 1)),
    "coin": (coin, (0.96, 0.74, 0.22, 1)), "campfire": (campfire, (0.98, 0.42, 0.10, 1)),
    "table": (table, (0.52, 0.34, 0.20, 1)), "chair": (chair, (0.50, 0.32, 0.18, 1)),
}  # fmt: skip


FACETED = ("rock", "crystal")  # these are angular in life


def make(
    kind: str, name: str, seed: int, collection: bpy.types.Collection, color: Color | None = None,
    soft: bool = True,
) -> bpy.types.Object:  # fmt: skip
    maker, usual = KINDS[kind]
    builder = Builder()
    builder.soft = soft and kind not in FACETED
    maker(builder, random.Random(seed), tuple(color) if color else usual)
    return builder.finish(name, collection)


@command(
    "props.create",
    {
        "kind": S.str(required=True, choices=tuple(KINDS)),
        "name": S.str(default=None, max_len=60),
        "seed": S.int(default=1, minimum=0, maximum=2**31 - 1),
        "height": S.num(default=None, minimum=0.01, maximum=500),
        "color": S.vec(4, default=None),
        "location": S.vec(3, default=[0.0, 0.0, 0.0]),
        "rotation_deg": S.num(default=0.0, minimum=-360, maximum=360),
        "max_tris": S.int(default=None, minimum=1),
        "look": S.str(default="smooth", choices=("smooth", "faceted")),
    },
    mutating=True,
)  # fmt: skip
def create(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    before = scene_tris()
    name = params["name"] or params["kind"].capitalize()
    obj = make(
        params["kind"], name, params["seed"], get_or_create_collection(None), params["color"],
        soft=params["look"] == "smooth",
    )  # fmt: skip
    try:
        check_tri_limit(scene_tris(), before, params["max_tris"], "This prop")
    except CommandError:
        bpy.data.meshes.remove(obj.data)
        raise
    if params["height"]:
        factor = params["height"] / max(obj.dimensions.z, 1e-6)
        obj.data.transform(Matrix.Scale(factor, 4))
    obj.location = params["location"]
    obj.rotation_euler.z = math.radians(params["rotation_deg"])
    return {"object": object_summary(obj, update_depsgraph(), detail=True)}
