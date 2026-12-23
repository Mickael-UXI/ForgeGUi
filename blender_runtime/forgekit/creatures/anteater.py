"""Tamandua-Bandeira: anteater whose tail is a flag. Style: block pet. Lesson: a long line, nose to tail, against the round pets of the pack."""
from blender_runtime.forgekit import *
from blender_runtime.forgekit import anims
from blender_runtime.forgekit.blockpet import CELL, INK, both, ear, eyes, paw

GREY, DARK, WHITE, SAND = "#8f8a99", "#3a3342", "#fff8ea", "#c9b8a2"


def build():
    c = Creature("Tamandua", pitch=CELL, smooth=0)
    at = lambda *p: tuple(x * CELL for x in p)
    # the diagonal sash, black between two white lines, is what tells this animal from any other
    def coat(x, y, z):
        k = y - 8 + z * .9
        return DARK if -3 < k < 3 else WHITE if -5 < k < 5 else GREY
    body = Vox(CELL, seed=1).pillow(-6, 6, -6, 12, 10, 16, coat, 2).box(-1, 16, -4, 2, 2, 13, DARK)
    c.piece("Torso", at(0, 11, 1), None, body.smooth_mesh())
    head = Vox(CELL, seed=2).pillow(-5, 8, -13, 10, 9, 8, SAND, 2)
    for i, (w, h, y) in enumerate(((6, 6, 8), (6, 5, 8), (4, 4, 8), (4, 4, 7), (4, 3, 7))):
        head.box(-w // 2, y, -15 - 2 * i, w, h, 2, SAND)
    head.box(-1, 8, -24, 2, 2, 1, INK, "plain").box(-1, 6, -23, 2, 1, 1, "#ff8fa5", "plain").box(-1, 5, -24, 2, 1, 1, "#ff8fa5", "plain")
    eyes(head, -13, 12, 6, w=2, h=3)
    both(head, ear(Vox(CELL), 3, 16, -8, (3, 3, 2), SAND, "#ff9db0"))
    c.piece("Head", at(0, 12, -6), "Torso", head.smooth_mesh(bump=0))
    for name, z in (("RightFrontLeg", -5), ("RightBackLeg", 6)):
        c.piece(name, at(4, 7, z + 1.5), "Torso", paw(Vox(CELL, seed=3), 2, z, 4, 7, 4, WHITE if z < 0 else GREY, DARK, False).box(2, 0, z - 2, 1, 1, 1, WHITE).box(5, 0, z - 2, 1, 1, 1, WHITE).smooth_mesh(bump=0))
    c.mirror("RightFrontLeg", "RightBackLeg")
    def flag(v, z0, z1, top, low):
        for z in range(z0, z1):
            for y in range(low(z), top(z)):
                v.box(-2, y, z, 4, 1, 1, DARK if (z + y // 2) % 5 < 3 else GREY)
        return v
    c.piece("Tail", at(0, 12, 10), "Torso", flag(Vox(CELL, seed=4), 9, 15, lambda z: 14 + (z - 9), lambda z: 9 - (z - 9) // 2).smooth_mesh(every=5))
    c.piece("Tail2", at(0, 14, 15), "Tail", flag(Vox(CELL, seed=5), 15, 25, lambda z: 20 + (z - 15) // 2 - max(0, z - 21) * 2, lambda z: 6 + (z % 2) + max(0, z - 20) * 2).smooth_mesh(every=5))
    c.unstick().finish(floor=.86, top=1.05, grain=0)
    anims.quadruped(c, 1.1)
    j = lambda *x: keys((0, 0), *x)
    c.anim("Hug", 1.8, {"Torso": {"rx": j((.35, 48, "outBack"), (1.2, 46, "linear"), (1.8, 0, "inOutCubic")), "y": j((.35, .7, "outQuad"), (1.2, .7, "linear"), (1.8, 0, "inOutCubic"))}, "Head": {"rx": j((.35, -40, "outBack"), (1.2, -40, "linear"), (1.8, 0, "inOutCubic"))},
                        "RightFrontLeg": {"rx": j((.35, 30, "outQuad"), (1.8, 0, "inOutCubic")), "rz": j((.35, 62, "outBack"), (1.1, 66, "linear"), (1.25, 10, "inQuad"), (1.8, 0, "outQuad"))}, "LeftFrontLeg": {"rx": j((.35, 30, "outQuad"), (1.8, 0, "inOutCubic")), "rz": j((.35, -62, "outBack"), (1.1, -66, "linear"), (1.25, -10, "inQuad"), (1.8, 0, "outQuad"))},
                        "RightBackLeg": {"rx": j((.35, -48, "outBack"), (1.2, -46, "linear"), (1.8, 0, "inOutCubic"))}, "LeftBackLeg": {"rx": j((.35, -48, "outBack"), (1.2, -46, "linear"), (1.8, 0, "inOutCubic"))}, "Tail": {"rx": j((.35, 20, "outQuad"), (1.8, 0, "inOutCubic"))}}, False, {.35: "Open", 1.25: "Hit"})
    return c
