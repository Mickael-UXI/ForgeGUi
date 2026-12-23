"""Arara: macaw chick. Style: block pet. Lesson: strong flat colors in big zones, wings in two pieces so they fold."""
from blender_runtime.forgekit import *
from blender_runtime.forgekit import anims
from blender_runtime.forgekit.blockpet import CELL, INK, both, eyes

RED, RED2, BLUE, GOLD, WHITE, BEAK = "#f23a34", "#c92431", "#2f7bf0", "#ffcb24", "#fff6ea", "#332b3d"


def build():
    c = Creature("Arara", pitch=CELL, smooth=0)
    at = lambda *p: tuple(x * CELL for x in p)
    body = Vox(CELL, seed=1).pillow(-6, 3, -4, 12, 12, 10, RED, 2).box(-3, 4, -4, 6, 8, 1, "#ff6a55").box(-4, 3, 0, 8, 1, 5, RED2)
    c.piece("Torso", at(0, 8, 1), None, body.smooth_mesh(keep=lambda x, y, z, n: n[2] >= 0))
    head = Vox(CELL, seed=2).pillow(-7, 14, -7, 14, 12, 12, RED, 2)
    for left in (0, 1):              # bare white cheeks with fine red lines, the mark of a macaw
        x = -7 if left else 2
        head.box(x, 15, -7, 5, 9, 1, WHITE).box(x, 16, -7, 5, 1, 1, "#ff9a90", "plain").box(-7 if left else 6, 15, -7, 1, 8, 5, WHITE)
    eyes(head, -7, 19, 5, iris="#ffb21a", blush=None)
    # hooked beak: wide on top, one step down at the tip
    head.pillow(-2, 16, -10, 4, 6, 3, BEAK, 1).box(-1, 14, -11, 2, 5, 1, BEAK).box(-2, 21, -9, 4, 1, 2, WHITE).box(-1, 14, -9, 2, 2, 2, "#4a4056")
    for i, col in enumerate((RED, GOLD, BLUE)):
        head.box(-1, 26, -3 + 3 * i, 2, 3 - i, 2, col)
    c.piece("Head", at(0, 14, 0), "Torso", head.smooth_mesh(keep=lambda x, y, z, n: n[2] >= 0))
    wing = Vox(CELL, seed=3).box(6, 8, -2, 2, 6, 8, RED).box(6, 6, -2, 2, 2, 8, GOLD)
    c.piece("RightWing", at(6, 13, 2), "Torso", wing.smooth_mesh())
    tip = Vox(CELL, seed=4)
    for i, h in enumerate((3, 4, 5, 4, 3, 2)):
        tip.box(6, 6 - h, -1 + i, 2, h, 1, BLUE if i % 2 else "#4a93ff")
    c.piece("RightTip", at(7, 6, 2), "RightWing", tip.smooth_mesh(bump=0))
    c.piece("RightLeg", at(3, 3, 0), "Torso", Vox(CELL, seed=5).box(2, 1, 0, 2, 3, 2, BEAK).box(1, 0, -3, 1, 1, 4, BEAK).box(3, 0, -3, 1, 1, 4, BEAK).box(2, 0, 0, 2, 1, 3, BEAK).smooth_mesh(bump=0))
    c.mirror("RightWing", "RightTip", "RightLeg")
    c.piece("Tail", at(0, 5, 5), "Torso", Vox(CELL, seed=6).box(-3, 3, 5, 6, 2, 6, RED).box(-3, 3, 10, 6, 2, 1, GOLD).smooth_mesh())
    c.piece("Tail2", at(0, 4, 11), "Tail", Vox(CELL, seed=7).box(-3, 3, 11, 2, 1, 6, BLUE).box(-1, 3, 11, 2, 1, 9, "#4a93ff").box(1, 3, 11, 2, 1, 6, BLUE).smooth_mesh(bump=0))
    c.unstick().finish(floor=.86, top=1.05, grain=0)
    fold = lambda amp, cyc, rest: {"RightWing": {"rz": wave(amp, cyc, 0, rest)}, "LeftWing": {"rz": wave(-amp, cyc, 0, -rest)}, "RightTip": {"rz": wave(amp * .8, cyc, -.18, rest * .3)}, "LeftTip": {"rz": wave(-amp * .8, cyc, -.18, -rest * .3)}}
    tail = {"Tail": {"rx": wave(5, 1, 0, -14)}, "Tail2": {"rx": wave(8, 1, -.15)}}
    c.anim("Idle", 2.2, anims.merge({"Torso": {"y": wave(.03, 2)}, "Head": {"rz": wave(9, 1), "ry": wave(12, 1, .3)}}, fold(3, 2, 3), tail))
    c.anim("Walk", .6, anims.merge({"Torso": {"y": wave(.12, 2), "rz": wave(9, 1)}, "Head": {"rz": wave(-7, 1), "rx": wave(6, 2)}, "RightLeg": {"rx": wave(38, 1)}, "LeftLeg": {"rx": wave(38, 1, .5)}}, fold(6, 2, 8), tail), marks={.15: "Step", .45: "Step"})
    c.anim("Fly", .5, anims.merge({"Torso": {"y": wave(.3, 1, .5, 2.4), "rx": wave(3, 1, 0, -28)}, "Head": {"rx": wave(3, 1, .2, 24)}, "RightLeg": {"rx": wave(6, 1, 0, -50)}, "LeftLeg": {"rx": wave(6, 1, .2, -50)}}, fold(52, 1, 74), {"Tail": {"rx": wave(8, 1, 0, 8)}}), marks={.12: "Flap"})
    j = lambda *x: keys((0, 0), *x)
    beat = lambda s: {"rz": j((.2, 30 * s, "outQuad"), (.4, 120 * s, "outBack"), (.55, 70 * s, "inOutSine"), (.7, 120 * s, "inOutSine"), (.85, 70 * s, "inOutSine"), (1.0, 110 * s, "inOutSine"), (1.4, 0, "inOutCubic"))}
    c.anim("Happy", 1.4, {"Torso": {"y": j((.18, -.15, "outQuad"), (.42, 1.1, "outQuad"), (.66, 0, "inQuad"), (.86, .5, "outQuad"), (1.05, 0, "inQuad"), (1.4, 0, "linear")), "ry": j((.18, 0, "linear"), (.66, 360, "linear"), (1.4, 360, "linear"))}, "Head": {"rx": j((.42, 16, "outQuad"), (.66, -12, "inQuad"), (1.1, 0, "outBack"), (1.4, 0, "linear"))}, "RightWing": beat(1), "LeftWing": beat(-1)}, False, {.42: "Sparkle", .66: "Step"})
    return c
