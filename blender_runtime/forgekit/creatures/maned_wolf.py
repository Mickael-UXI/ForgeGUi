"""Lobo-Guara: maned wolf pup on stilts. Style: block pet. Lesson: the joke is one exaggerated part, here the legs and the ears."""
from blender_runtime.forgekit import *
from blender_runtime.forgekit import anims
from blender_runtime.forgekit.blockpet import CELL, both, ear, eyes, paw, snout

FUR, FUR2, BLACK, CREAM, PINK = "#f07a2c", "#d9621d", "#2d2632", "#fff1dc", "#ff9db0"


def build():
    c = Creature("LoboGuara", pitch=CELL, smooth=0)
    at = lambda *p: tuple(x * CELL for x in p)
    no_stud_in_front = lambda x, y, z, n: n[2] >= 0
    body = Vox(CELL, seed=1).pillow(-5, 13, -6, 10, 9, 15, FUR, 2).box(-3, 14, -6, 6, 6, 1, CREAM).box(-2, 21, -5, 4, 2, 9, BLACK).box(-1, 23, -4, 2, 1, 6, BLACK)
    c.piece("Torso", at(0, 17, 1), None, body.smooth_mesh())
    head = Vox(CELL, seed=2).pillow(-7, 20, -14, 14, 11, 10, FUR, 2).box(-6, 20, -14, 12, 3, 1, CREAM).box(-5, 19, -13, 10, 1, 6, CREAM)
    snout(head, -14, 20, 6, 4, 4, CREAM)
    eyes(head, -14, 24, 4, iris="#7a3d10", lid=FUR2)
    both(head, ear(Vox(CELL), 2, 31, -9, (6, 6, 6, 5, 5, 4, 4, 3, 2), FUR, CREAM, BLACK))
    c.piece("Head", at(0, 21, -5), "Torso", head.smooth_mesh(keep=no_stud_in_front))
    for name, z in (("RightFrontLeg", -5), ("RightBackLeg", 5)):
        c.piece(name, at(3.5, 15, z + 1.5), "Torso", paw(Vox(CELL, seed=3), 2, z, 3, 14, 3, BLACK, "#3d3444").smooth_mesh(bump=0))
    c.mirror("RightFrontLeg", "RightBackLeg")
    c.piece("Tail", at(0, 19, 8), "Torso", Vox(CELL, seed=4).pillow(-2, 16, 8, 4, 4, 5, FUR2, 1).smooth_mesh())
    c.piece("Tail2", at(0, 18, 13), "Tail", Vox(CELL, seed=5).pillow(-3, 14, 12, 6, 6, 8, lambda x, y, z: CREAM if z > 16 else FUR, 2).smooth_mesh())
    c.unstick().finish(floor=.86, top=1.05, grain=0)
    anims.quadruped(c)
    return c
