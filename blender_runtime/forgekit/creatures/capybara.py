"""Molde: a capybara pet in ~40 lines. Copy this file to start a new creature.
Space: x = right, y = up, -z = front, 1 unit = 1 stud. Feet at y = 0. Build the right side; mirror() makes the left."""
from blender_runtime.forgekit import *
from blender_runtime.forgekit import anims

FUR, FUR2, BELLY, INK = "#b0713a", "#8c5427", "#dca56a", "#1c1220"
ORANGE, LEAF_ = "#ff8a1f", "#4fb53a"


def build():
    c = Creature("Capivara", pitch=.3)

    # 1. BODY: tubes and blobs painted first, then melted into one low-poly skin
    trunk = tube([(0, 1.9, 1.7), (0, 2.1, .4), (0, 2.2, -1.0)], [(1.05, 1.0), (1.35, 1.25), (1.0, 1.0)], 14, 9, lambda t, a: BELLY if .36 < a < .64 else FUR)
    c.piece("Torso", (0, 2.0, .3), None, fuse([trunk], .1, 420, 4),
            shingles(trunk, (.05, .8), (-.2, .2), 4, 5, .8, .6, .3, -1, 0, [FUR, FUR2], seed=2, shape=LEAF_LOW))

    # 2. HEAD: bigger than life for a pet. One idea makes it memorable: an orange balanced on top
    skull = fuse([blob((0, 3.5, -1.8), (1.15, 1.0, 1.1), 3, FUR), box((0, 3.3, -2.75), (1.45, 1.25, 1.3), bevel=.3, color=FUR, kind="stud"), box((0, 3.0, -3.2), (1.3, .7, .7), bevel=.25, color=FUR2, kind="stud")], .1, 560, 4)
    hs, face = Skin(skull), []
    for s in (1, -1):
        p, n, _ = hs.outer((s * .85, 3.75, -2.2), (s, .1, -.75))
        face += [plate(ngon(10, .27), p, n, thick=.1, inset=.85, color=INK, kind="plain"), plate(ngon(8, .1), p + n * .07 + UP * .1, n, thick=.08, inset=.85, color="#ffffff", kind="glow"),
                 blob((s * .8, 4.35, -1.35), (.24, .3, .16), 2, FUR2), blob((s * .3, 3.42, -3.56), (.12, .09, .06), 2, INK, "plain")]
    fruit = [blob((0, 4.95, -1.75), (.58, .54, .58), 3, ORANGE), leaf((0, 5.45, -1.75), (.7, .4, 0), UP, .7, .4, color=LEAF_, kind="plain")]
    c.piece("Head", (0, 2.7, -1.1), "Torso", skull, *face, *fruit)

    # 3. LIMBS: the pivot is the joint
    for name, z in (("RightFrontLeg", -.75), ("RightBackLeg", 1.15)):
        c.piece(name, (.75, 1.7, z), "Torso", tube([(.75, 1.75, z), (.8, .9, z), (.8, .4, z)], [.5, .42, .38], 10, 6, FUR), box((.8, .2, z - .15), (.8, .4, .95), bevel=.14, color=FUR2, kind="stud"))
    c.mirror("RightFrontLeg", "RightBackLeg")

    # 4. FINISH and MOTION
    c.finish(floor=.84, top=1.06)
    anims.quadruped(c)
    return c
