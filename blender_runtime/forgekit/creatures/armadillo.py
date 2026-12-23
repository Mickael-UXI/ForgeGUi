"""Tatu-Bola: three-banded armadillo that rolls. Style: block pet. Lesson: pieces can shrink to nothing (channel s), so a walker turns into a ball."""
from blender_runtime.forgekit import *
from blender_runtime.forgekit import anims
from .maned_wolf import CELL, block, face

SHELL, SHELL2, BAND, SKIN, PINK = ["#c98f55", "#bd8449", "#d59b61"], ["#a36a3a", "#985f32"], "#f0c98a", ["#f3c9a4", "#ebbd95"], "#ff9db0"


def build():
    c = Creature("TatuBola", pitch=CELL, smooth=0)
    at = lambda *p: tuple(x * CELL for x in p)
    plates = lambda x, y, z: BAND if (z + 8) % 5 == 0 else SHELL2 if (z + 8) % 5 == 4 or (x + y) % 4 == 0 and dice(x, y, z) > .5 else SHELL
    body = block().ball((0, 6.5, 1), (5.6, 5.4, 6.6), plates, power=2.6, flat=3).box(-4, 2, -4, 8, 1, 10, SKIN)
    c.piece("Torso", at(0, 6, 1), None, body.mesh())
    head = block(2).box(-3, 3, -11, 6, 6, 5, SKIN).box(-2, 3, -15, 4, 3, 4, SKIN).box(-1, 5, -16, 2, 1, 1, "#3a2430").box(-3, 9, -10, 6, 1, 4, SHELL).box(-2, 8, -12, 4, 1, 1, BAND)
    face(head, -12, 5, 2)
    for s in (0, 1):
        x = 2 if s else -4
        head.box(x, 9, -8, 2, 4, 1, SKIN).box(x + (0 if s else 1), 9, -9, 1, 3, 1, PINK)
    c.piece("Head", at(0, 5, -6), "Torso", head.mesh())
    for name, z in (("RightFrontLeg", -4), ("RightBackLeg", 4)):
        c.piece(name, at(3, 3, z + 1), "Torso", block(3).box(2, 0, z, 3, 3, 3, SKIN).box(2, 0, z - 1, 1, 1, 1, "#fff4e4").box(4, 0, z - 1, 1, 1, 1, "#fff4e4").mesh())
    c.mirror("RightFrontLeg", "RightBackLeg")
    c.piece("Tail", at(0, 4, 7), "Torso", block(4).box(-1, 3, 7, 2, 2, 3, SHELL2).mesh())
    c.piece("Tail2", at(0, 4, 10), "Tail", block(5).box(-1, 3, 10, 2, 1, 3, SHELL).mesh())
    # the ball waits at size zero; Roll grows it while the rest shrinks
    ball = block(6).ball((0, 6, 1), (6, 6, 6), plates)
    c.piece("Ball", at(0, 6, 1), "Torso", ball.mesh())
    c.hide("Ball")
    c.finish(floor=.82, top=1.06, grain=.03)
    anims.quadruped(c, .8)
    k = lambda *x: keys((0, 1), *x)
    out = {n: {"s": k((.18, 1, "linear"), (.32, 0, "inBack"), (1.9, 0, "linear"), (2.05, 1, "outBack"), (2.4, 1, "linear"))} for n in ("Head", "RightFrontLeg", "LeftFrontLeg", "RightBackLeg", "LeftBackLeg", "Tail", "Tail2")}
    c.anim("Roll", 2.4, out | {"Ball": {"s": keys((0, 0), (.2, 0, "linear"), (.36, 1, "outBack"), (1.88, 1, "linear"), (2.0, 0, "inQuad"), (2.4, 0, "linear"))},
                               "Torso": {"s": k((.3, 1, "linear"), (.36, .7, "linear"), (1.88, .7, "linear"), (1.94, 1, "linear"), (2.4, 1, "linear")), "rx": keys((0, 0), (.36, 20, "outQuad"), (1.9, -1440, "inOutQuad"), (2.4, -1440, "linear")), "y": keys((0, 0), (.2, .5, "outQuad"), (.36, 0, "inQuad"), (1.9, 0, "linear"), (2.05, .35, "outQuad"), (2.2, 0, "inQuad"), (2.4, 0, "linear"))}},
           False, {.36: "Roll", 1.9: "Stop"})
    return c
