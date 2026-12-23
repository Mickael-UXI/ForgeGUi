"""Tatu-Bola: three-banded armadillo that rolls. Style: block pet. Lesson: pieces can shrink to nothing (channel s), so a walker turns into a ball."""
from blender_runtime.forgekit import *
from blender_runtime.forgekit import anims
from blender_runtime.forgekit.blockpet import CELL, INK, both, ear, eyes, paw

SHELL, DARK, BAND, SKIN, PINK = "#b98a5c", "#8a5c36", "#efcf9c", "#dcae86", "#f0a08c"


def build():
    c = Creature("TatuBola", pitch=CELL, smooth=0)
    at = lambda *p: tuple(x * CELL for x in p)
    band = lambda x, y, z: DARK if z in (-2, 2, 6) else BAND if z in (-1, 3, 7) else SHELL
    dome = Vox(CELL, seed=1).ball((0, 8, 3), (9.4, 10.4, 10.4), band, flat=5, power=2.6).box(-7, 4, -5, 14, 1, 16, DARK).box(-6, 3, -4, 12, 1, 14, SKIN)
    c.piece("Torso", at(0, 8, 3), None, dome.smooth_mesh(every=4))
    # a long pointed face under a helmet that comes down between the eyes
    head = Vox(CELL, seed=2).pillow(-5, 4, -13, 10, 8, 7, SKIN, 1).pillow(-5, 11, -13, 10, 3, 7, SHELL, 1).box(-1, 8, -14, 2, 5, 1, SHELL).box(-4, 11, -14, 8, 2, 1, BAND)
    for i, (w, h) in enumerate(((6, 5), (6, 4), (4, 4), (4, 3), (2, 3), (2, 2))):
        head.box(-w // 2, 4, -14 - i, w, h, 1, SKIN)
    head.box(-1, 5, -20, 2, 1, 1, INK, "plain")
    eyes(head, -13, 7, 6, w=2, h=3)
    both(head, ear(Vox(CELL), 2, 13, -8, (3, 3, 3, 3, 2, 2), SHELL, PINK))
    c.piece("Head", at(0, 7, -6), "Torso", head.smooth_mesh(bump=0))
    for name, z in (("RightFrontLeg", -4), ("RightBackLeg", 7)):
        c.piece(name, at(5, 4, z + 1.5), "Torso", paw(Vox(CELL, seed=3), 3, z, 4, 4, 4, SKIN, "#fff1e2").smooth_mesh(bump=0))
    c.mirror("RightFrontLeg", "RightBackLeg")
    c.piece("Tail", at(0, 6, 13), "Torso", Vox(CELL, seed=4).pillow(-2, 4, 12, 4, 4, 4, DARK, 1).smooth_mesh(bump=0))
    c.piece("Tail2", at(0, 5, 16), "Tail", Vox(CELL, seed=5).box(-1, 4, 16, 2, 2, 5, SHELL).smooth_mesh(bump=0))
    # the ball waits at size zero; Roll grows it while the rest shrinks
    ball = Vox(CELL, seed=6).ball((0, 9, 3), (9, 9, 9), band, power=2.3)
    c.piece("Ball", at(0, 9, 3), "Torso", ball.smooth_mesh())
    c.hide("Ball")
    c.unstick().finish(floor=.86, top=1.05, grain=0)
    anims.quadruped(c, .8)
    k = lambda *x: keys((0, 1), *x)
    out = {n: {"s": k((.18, 1, "linear"), (.32, 0, "inBack"), (1.9, 0, "linear"), (2.05, 1, "outBack"), (2.4, 1, "linear"))} for n in ("Head", "RightFrontLeg", "LeftFrontLeg", "RightBackLeg", "LeftBackLeg", "Tail", "Tail2")}
    c.anim("Roll", 2.4, out | {"Ball": {"s": keys((0, 0), (.2, 0, "linear"), (.36, 1, "outBack"), (1.88, 1, "linear"), (2.0, 0, "inQuad"), (2.4, 0, "linear"))},
                               "Torso": {"s": k((.3, 1, "linear"), (.36, .6, "linear"), (1.88, .6, "linear"), (1.94, 1, "linear"), (2.4, 1, "linear")), "rx": keys((0, 0), (.36, 20, "outQuad"), (1.9, -1440, "inOutQuad"), (2.4, -1440, "linear")), "y": keys((0, 0), (.2, .5, "outQuad"), (.36, 0, "inQuad"), (1.9, 0, "linear"), (2.05, .35, "outQuad"), (2.2, 0, "inQuad"), (2.4, 0, "linear"))}},
           False, {.36: "Roll", 1.9: "Stop"})
    return c
