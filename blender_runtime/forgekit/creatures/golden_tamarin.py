"""Mico-Leao: golden lion tamarin sitting with a banana. Style: block pet. Lesson: a sitting pose and one held object change the whole silhouette of a pack."""
from blender_runtime.forgekit import *
from blender_runtime.forgekit import anims
from blender_runtime.forgekit.blockpet import CELL, INK, eyes

GOLD, GOLD2, DEEP, FACE, BANANA = "#ffa51f", "#ff8a12", "#d9650c", "#6b4038", "#ffe14a"


def build():
    c = Creature("MicoLeao", pitch=CELL, smooth=0)
    at = lambda *p: tuple(x * CELL for x in p)
    front = lambda x, y, z, n: n[2] >= 0
    body = Vox(CELL, seed=1).pillow(-6, 1, -4, 12, 12, 10, GOLD, 2).box(-3, 2, -4, 6, 8, 1, "#ffd079")
    c.piece("Torso", at(0, 2, 1), None, body.smooth_mesh(keep=front))
    # the mane is a sunflower around a small dark face: steps of three tones
    head = Vox(CELL, seed=2)
    for r, z, h, col in ((9.2, -3, 4, DEEP), (8.2, -5, 6, GOLD2), (7.0, -7, 8, GOLD)):
        for x in range(-10, 10):
            for y in range(-10, 10):
                ragged = r + .9 * (int((math.atan2(y + .5, x + .5) + math.pi) * 3.2) % 2)
                if math.hypot(x + .5, (y + .5) * 1.04) <= ragged:
                    head.box(x, 20 + y, z, 1, 1, h, col)
    head.pillow(-5, 14, -8, 10, 10, 2, FACE, 1).box(-3, 14, -9, 6, 4, 1, "#8a574b").box(-1, 17, -10, 2, 1, 1, INK, "plain").box(-2, 15, -9, 4, 1, 1, "#4a2a26", "plain").box(-1, 24, -8, 2, 3, 1, GOLD2)
    eyes(head, -8, 19, 2, iris="#ffb84a", blush=None)
    c.piece("Head", at(0, 13, 0), "Torso", head.smooth_mesh(keep=front))
    arm = Vox(CELL, seed=3).box(5, 5, -5, 3, 6, 4, GOLD2).box(3, 4, -8, 4, 3, 4, FACE)
    c.piece("RightArm", at(6, 10, -2), "Torso", arm.smooth_mesh())
    leg = Vox(CELL, seed=4).pillow(3, 0, -7, 5, 5, 9, GOLD2, 1).box(3, 0, -9, 4, 2, 3, FACE).put(4, 0, -9, INK, "plain").put(5, 0, -9, INK, "plain")
    c.piece("RightFrontLeg", at(5, 3, 1), "Torso", leg.smooth_mesh())
    c.mirror("RightArm", "RightFrontLeg")
    fruit = Vox(CELL, seed=5)
    for i, (y, z) in enumerate(((3, -11), (4, -11), (5, -11), (6, -11), (7, -10), (8, -10), (9, -9), (10, -8))):
        fruit.box(-1, y, z, 2, 1, 2, DEEP if i in (0,) else BANANA)
    fruit.box(-1, 11, -7, 2, 2, 1, "#7a5a1a")
    c.piece("Fruit", at(0, 6, -9), "RightArm", fruit.smooth_mesh(bump=0))
    P = [(0, 2, 6), (0, 3, 10), (3, 7, 13), (4, 13, 13), (1, 17, 12)]
    tail = [Vox(CELL, seed=6 + i).line(P[i * 2:i * 2 + 3], (4 if i else 3, 3, 3), GOLD2 if i == 0 else lambda x, y, z: DEEP if y > 14 else GOLD) for i in range(2)]
    c.piece("Tail", at(*P[0]), "Torso", tail[0].smooth_mesh())
    c.piece("Tail2", at(*P[2]), "Tail", tail[1].smooth_mesh())
    c.unstick().finish(floor=.86, top=1.05, grain=0)
    j = lambda *x: keys((0, 0), *x)
    sway = {"Tail": {"rz": wave(7, 1)}, "Tail2": {"rz": wave(14, 1, -.15)}}
    c.anim("Idle", 2.6, anims.merge({"Torso": {"rz": wave(2, 1)}, "Head": {"rz": wave(7, 1, .2), "rx": wave(3, 2)}, "RightArm": {"rx": wave(3, 2)}, "LeftArm": {"rx": wave(3, 2)}}, sway))
    c.anim("Walk", .7, anims.merge({"Torso": {"y": wave(.35, 1, .25, .35), "rx": wave(8, 1)}, "Head": {"rx": wave(8, 1, .4)}, "RightFrontLeg": {"rx": wave(26, 1, .1)}, "LeftFrontLeg": {"rx": wave(26, 1, .1)}, "RightArm": {"rx": wave(8, 1)}, "LeftArm": {"rx": wave(8, 1)}}, sway), marks={.02: "Step"})
    c.anim("Happy", 1.5, {"Head": {"rx": j((.25, 14, "outQuad"), (.4, -10, "inQuad"), (.55, 8, "outQuad"), (.7, -10, "inQuad"), (.95, 0, "outBack"), (1.5, 0, "linear"))}, "RightArm": {"rx": j((.25, -26, "outQuad"), (.4, 6, "inQuad"), (.55, -26, "outQuad"), (.7, 6, "inQuad"), (1.0, 0, "outBack"), (1.5, 0, "linear"))}, "LeftArm": {"rx": j((.25, -26, "outQuad"), (.4, 6, "inQuad"), (.55, -26, "outQuad"), (.7, 6, "inQuad"), (1.0, 0, "outBack"), (1.5, 0, "linear"))},
                          "Torso": {"y": j((.8, 0, "linear"), (1.0, .8, "outQuad"), (1.2, 0, "inQuad"), (1.5, 0, "linear"))}, "Tail2": {"rz": wave(30, 3)}}, False, {.25: "Sparkle", 1.2: "Step"})
    return c
