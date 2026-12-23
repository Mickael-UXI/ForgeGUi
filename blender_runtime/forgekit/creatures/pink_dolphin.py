"""Boto: pink river dolphin with the straw hat of the legend. Style: block pet. Lesson: a body that lies and floats beside pets that stand."""
from blender_runtime.forgekit import *
from blender_runtime.forgekit import anims
from blender_runtime.forgekit.blockpet import CELL, INK, eyes

PINK, PINK2, PALE, STRAW, BAND = "#ff8fc0", "#f0699f", "#ffe3ef", "#fff3d6", "#e8432f"


def build():
    c = Creature("BotoRosa", pitch=CELL, smooth=0)
    at = lambda *p: tuple(x * CELL for x in p)
    belly = lambda x, y, z: PALE if y < 8 else PINK
    body = Vox(CELL, seed=1).ball((0, 11, 1), (7, 6.6, 11), belly, power=3.2)
    for i, (h, d) in enumerate(((1, 7), (2, 5), (3, 3))):
        body.box(-1, 17 + i, 2 + i, 2, 1, d, PINK2)
    front = lambda x, y, z, n: n[2] >= 0
    c.piece("Torso", at(0, 11, 1), None, body.smooth_mesh(keep=front))
    head = Vox(CELL, seed=2).pillow(-7, 5, -15, 14, 12, 8, belly, 2)
    head.pillow(-3, 6, -22, 6, 4, 8, lambda x, y, z: PALE if y < 8 else PINK, 1)
    for x in (-3, 2):                 # the smile runs along the beak
        head.box(x, 8, -20, 1, 1, 6, "#c94f86", "plain")
    eyes(head, -15, 11, 6, iris="#4a6ad8")
    head.pillow(-7, 17, -15, 14, 1, 11, STRAW, 0).pillow(-4, 18, -13, 8, 4, 7, STRAW, 1).box(-4, 18, -13, 8, 1, 1, BAND).box(-4, 18, -7, 8, 1, 1, BAND).box(-4, 18, -13, 1, 1, 7, BAND).box(3, 18, -13, 1, 1, 7, BAND)
    c.piece("Head", at(0, 11, -8), "Torso", head.smooth_mesh(keep=front))
    fin = Vox(CELL, seed=3)
    for i in range(6):
        fin.box(6 + i, 7 - i // 2, -4 + i // 2, 1, 2, 5 - i // 2, PINK2)
    c.piece("RightWing", at(6, 8, -2), "Torso", fin.smooth_mesh(bump=0))
    c.mirror("RightWing")
    c.piece("Tail", at(0, 11, 11), "Torso", Vox(CELL, seed=4).pillow(-4, 8, 10, 8, 7, 6, PINK, 2).smooth_mesh())
    fluke = Vox(CELL, seed=5).pillow(-2, 9, 15, 4, 4, 4, PINK, 1)
    for i in range(7):
        for x in (i, -1 - i):
            fluke.box(x, 10, 18 + i // 2, 1, 2, max(2, 5 - i // 2), PINK2)
    c.piece("Tail2", at(0, 11, 15), "Tail", fluke.smooth_mesh(bump=0))
    c.unstick().finish(floor=.9, top=1.05, grain=0)
    j = lambda *x: keys((0, 0), *x)
    swim = lambda amp, cyc: {"Torso": {"y": wave(.12 * amp / 8, cyc, 0, .25), "rx": wave(amp * .4, cyc, .25)}, "Tail": {"rx": wave(amp, cyc, -.1)}, "Tail2": {"rx": wave(amp * 1.7, cyc, -.25)}, "Head": {"rx": wave(-amp * .4, cyc, .2)}}
    fins = lambda amp, cyc: {"RightWing": {"rz": wave(amp, cyc, 0, -6)}, "LeftWing": {"rz": wave(-amp, cyc, 0, 6)}}
    c.anim("Idle", 2.6, anims.merge(swim(7, 1), fins(9, 1)))
    c.anim("Walk", 1., anims.merge(swim(15, 1), fins(20, 1)))
    c.anim("Happy", 1.6, {"Torso": {"y": j((.2, -.3, "outQuad"), (.7, 3.2, "outQuad"), (1.2, 0, "inQuad"), (1.6, 0, "linear")), "rx": j((.2, 14, "outQuad"), (.45, 30, "outQuad"), (1.2, -360, "inOutSine"), (1.6, -360, "linear"))}, "Tail": {"rx": wave(16, 3)}, "Tail2": {"rx": wave(24, 3, -.2)}}, False, {.7: "Sparkle", 1.2: "Step"})
    return c
