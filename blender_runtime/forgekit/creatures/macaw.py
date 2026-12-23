"""Arara: macaw chick. Style: block pet. Lesson: strong flat colors in big zones, wings in two pieces so they fold."""
from blender_runtime.forgekit import *
from blender_runtime.forgekit import anims
from .maned_wolf import CELL, block, face

RED, BLUE, GOLD, WHITE, BEAK = ["#ef3b34", "#e3302b", "#f64c42"], ["#2f7bf0", "#256de0", "#4590fa"], ["#ffcf2b", "#ffc21a"], ["#fff6ea", "#f3e8d8"], ["#2e2836", "#262030"]


def build():
    c = Creature("Arara", pitch=CELL, smooth=0)
    at = lambda *p: tuple(x * CELL for x in p)
    c.piece("Torso", at(0, 6, 1), None, block().ball((0, 7, 1), (4, 5.2, 3.8), RED, power=3.4, flat=2).box(-2, 3, 4, 4, 2, 1, BLUE).mesh())
    head = block(2).ball((0, 15.5, 0), (4.4, 4.2, 4.2), RED, power=5)
    for s in (0, 1):                 # bare white cheeks with fine red lines, the mark of a macaw
        x = 1 if s else -4
        head.box(x, 13, -4, 3, 4, 1, WHITE).box(x, 14, -4, 3, 1, 1, "#ff8d86")
    face(head, -5, 15, 4, "#ffc21a")
    head.box(-1, 13, -7, 2, 3, 3, BEAK).box(-1, 12, -7, 2, 1, 2, BEAK).box(-1, 15, -6, 2, 1, 2, WHITE).box(-1, 20, -1, 2, 1, 3, RED).box(-1, 21, 1, 2, 1, 2, GOLD)
    c.piece("Head", at(0, 12, .5), "Torso", head.mesh())
    c.piece("RightWing", at(4, 10, 1), "Torso", block(3).box(4, 6, -1, 1, 5, 5, RED).box(4, 4, -1, 1, 2, 5, GOLD).mesh())
    c.piece("RightTip", at(4.5, 4, 1.5), "RightWing", block(4).box(4, 0, 0, 1, 4, 2, BLUE).box(4, 1, 2, 1, 3, 1, BLUE).box(4, 2, 3, 1, 2, 1, BLUE).mesh())
    c.piece("RightLeg", at(2, 2, .5), "Torso", block(5).box(1, 0, 0, 2, 2, 1, BEAK).box(1, 0, -2, 1, 1, 2, BEAK).box(2, 0, -2, 1, 1, 2, "#4a4356").mesh())
    c.mirror("RightWing", "RightTip", "RightLeg")
    c.piece("Tail", at(0, 4, 4), "Torso", block(6).box(-1, 2, 5, 2, 1, 4, RED).box(-2, 3, 4, 4, 1, 4, BLUE).mesh())
    c.piece("Tail2", at(0, 2.5, 8), "Tail", block(7).box(-1, 2, 9, 2, 1, 4, BLUE).box(-1, 1, 11, 2, 1, 4, GOLD).mesh())
    c.finish(floor=.84, top=1.06, grain=.03)
    fold = lambda amp, cyc, rest: {"RightWing": {"rz": wave(amp, cyc, 0, rest)}, "LeftWing": {"rz": wave(-amp, cyc, 0, -rest)}, "RightTip": {"rz": wave(amp * .8, cyc, -.18, rest * .3)}, "LeftTip": {"rz": wave(-amp * .8, cyc, -.18, -rest * .3)}}
    tail = {"Tail": {"rx": wave(5, 1, 0, -14)}, "Tail2": {"rx": wave(8, 1, -.15)}}
    c.anim("Idle", 2.2, anims.merge({"Torso": {"y": wave(.03, 2)}, "Head": {"rz": wave(9, 1), "ry": wave(12, 1, .3)}}, fold(3, 2, 3), tail))
    c.anim("Walk", .6, anims.merge({"Torso": {"y": wave(.12, 2), "rz": wave(9, 1)}, "Head": {"rz": wave(-7, 1), "rx": wave(6, 2)}, "RightLeg": {"rx": wave(38, 1)}, "LeftLeg": {"rx": wave(38, 1, .5)}}, fold(6, 2, 8), tail), marks={.15: "Step", .45: "Step"})
    c.anim("Fly", .5, anims.merge({"Torso": {"y": wave(.3, 1, .5, 2.4), "rx": wave(3, 1, 0, -28)}, "Head": {"rx": wave(3, 1, .2, 24)}, "RightLeg": {"rx": wave(6, 1, 0, -50)}, "LeftLeg": {"rx": wave(6, 1, .2, -50)}}, fold(52, 1, 74), {"Tail": {"rx": wave(8, 1, 0, 8)}}), marks={.12: "Flap"})
    j = lambda *x: keys((0, 0), *x)
    wing = lambda s: {"rz": j((.2, 30 * s, "outQuad"), (.4, 120 * s, "outBack"), (.55, 70 * s, "inOutSine"), (.7, 120 * s, "inOutSine"), (.85, 70 * s, "inOutSine"), (1.0, 110 * s, "inOutSine"), (1.4, 0, "inOutCubic"))}
    c.anim("Happy", 1.4, {"Torso": {"y": j((.18, -.15, "outQuad"), (.42, 1.1, "outQuad"), (.66, 0, "inQuad"), (.86, .5, "outQuad"), (1.05, 0, "inQuad"), (1.4, 0, "linear")), "ry": j((.18, 0, "linear"), (.66, 360, "linear"), (1.4, 360, "linear"))}, "Head": {"rx": j((.42, 16, "outQuad"), (.66, -12, "inQuad"), (1.1, 0, "outBack"), (1.4, 0, "linear"))}, "RightWing": wing(1), "LeftWing": wing(-1)}, False, {.42: "Sparkle", .66: "Step"})
    return c
