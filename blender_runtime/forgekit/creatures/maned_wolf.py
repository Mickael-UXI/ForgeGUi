"""Lobo-Guara: maned wolf pup on stilts. Style: block pet, one stud per voxel. Lesson: the joke is one exaggerated part, here the legs and the ears."""
from blender_runtime.forgekit import *
from blender_runtime.forgekit import anims

FUR, BLACK, WHITE, PINK, INK = ["#e8742c", "#dd6822", "#f0813a"], ["#2b2430", "#241e29"], ["#fff4e4", "#f6e8d4"], "#ff9db0", "#17121c"
CELL = .28


def block(seed=1):
    return Vox(CELL, seed=seed)


def face(v, z, y, gap=2, eye_="#6b3410", cheek=PINK):
    """The pet face used by the whole pack: tall dark eyes, white light in the upper corner, cheeks one step below and outside."""
    for s in (0, 1):
        x0 = gap // 2 if s else -gap // 2 - 2
        v.box(x0, y, z, 2, 3, 1, INK).put(x0 + (1 if s else 0), y, z, eye_)
        v.put(x0 + (0 if s else 1), y + 2, z, "#ffffff")
        v.put(x0 + (2 if s else -1), y - 1, z, cheek)
    return v


def build():
    c = Creature("LoboGuara", pitch=CELL, smooth=0)
    at = lambda *p: tuple(x * CELL for x in p)
    body = block().ball((0, 13, .5), (3.6, 3.6, 6), FUR, power=4).box(-2, 10, -5, 4, 3, 1, WHITE)
    body.box(-1, 16, -5, 2, 2, 7, BLACK).box(-2, 16, -4, 4, 1, 4, BLACK)
    c.piece("Torso", at(0, 13, 1), None, body.mesh())
    head = block(2).ball((0, 19, -7), (4.6, 3.9, 4.2), FUR, power=5).box(-2, 16, -14, 4, 3, 4, FUR).box(-2, 15, -13, 4, 1, 3, WHITE).box(-1, 18, -15, 2, 1, 1, INK).box(-3, 15, -10, 6, 1, 4, WHITE)
    face(head, -12, 18, 2)
    for s in (0, 1):                 # ears as tall as the head
        x = 2 if s else -5
        head.box(x, 22, -7, 3, 5, 2, FUR).box(x + (0 if s else 1), 27, -7, 2, 1, 2, BLACK).box(x + 1 - (0 if s else 0), 22, -8, 1, 4, 1, WHITE)
    c.piece("Head", at(0, 16.5, -4), "Torso", head.mesh())
    for name, z in (("RightFrontLeg", -4), ("RightBackLeg", 4)):
        c.piece(name, at(2, 11, z + 1), "Torso", block(3).box(1, 1, z, 2, 10, 2, BLACK).box(1, 0, z - 1, 2, 1, 3, BLACK).put(1, 0, z - 1, "#4a4152").mesh())
    c.mirror("RightFrontLeg", "RightBackLeg")
    c.piece("Tail", at(0, 14, 6), "Torso", block(4).box(-1, 12, 6, 2, 2, 3, FUR).mesh())
    c.piece("Tail2", at(0, 13, 9), "Tail", block(5).ball((0, 12.5, 11), (2.1, 2.1, 3.2), FUR, power=3).recolor(lambda x, y, z, col: WHITE[0] if z >= 12 else col).mesh())
    c.finish(floor=.82, top=1.06, grain=.03)
    anims.quadruped(c)
    return c
