"""Boi Bumba: the ox of the June festival, black velvet, star on the forehead, ribbons and an embroidered skirt that glows. Style: smooth low poly with neon trim.
Lesson: a creature made to be summoned. SummonConfig plays its Charge, Toss and Snort inside an effect."""
from blender_runtime.forgekit import *
from blender_runtime.forgekit import anims

COAT, COAT2, COAT3 = "#1b1830", "#262144", "#0f0d1c"
GOLD, GOLD2, HOT, HOT2 = "#ffb21f", "#ffe07a", "#ff3b6b", "#ff9ab0"
RIBBON = ["#ff3b6b", "#ffd21f", "#2fd6a8", "#3f8cff", "#ff8a2f"]
BONE, INK = "#fff0cf", "#0a0812"


def star(p, n, r, color=GOLD, up=UP, kind="glow", points=5):
    o = [(math.sin(math.pi * i / points) * (r if i % 2 == 0 else r * .45), math.cos(math.pi * i / points) * (r if i % 2 == 0 else r * .45)) for i in range(2 * points)][::-1]
    return plate(o, p, n, up, .12, .82, color, kind)


def build():
    c = Creature("BoiBumba", pitch=.4, smooth=24)
    trunk = tube([(0, 4.3, 3.6), (0, 4.4, 2.2), (0, 4.5, .4), (0, 4.9, -1.4), (0, 5.0, -2.9)], [(1.2, 1.25), (1.65, 1.6), (1.75, 1.7), (2.05, 2.05), (1.5, 1.6)], 14, 11, COAT, "plain")
    body = fuse([trunk, blob((0, 6.2, -1.5), (1.15, 1.0, 1.7), 3, COAT, "plain"), blob((0, 4.6, 3.0), (1.55, 1.45, 1.2), 3, COAT, "plain"), *[blob((s * 1.35, 4.3, -1.9), (.95, 1.35, 1.0), 2, COAT, "plain") for s in (1, -1)]], .13, 760, 4)
    body.paint(lambda p, col: COAT3 if p[1] < 3.6 else COAT2 if p[1] > 5.9 else COAT)
    skin = Skin(body)
    trim = []
    # embroidery: one big flower-star per flank and loose dots, neon so it reads at night
    for s in (1, -1):
        for z, y, r in ((-1.5, 5.4, .62), (.7, 5.1, .5), (2.7, 5.1, .56)):
            q, n, _ = skin.outer((0, y, z), (s, .12, 0))
            trim += [star(q, n, r), star(q + n * .05, n, r * .5, HOT, kind="glow")]
            for a in range(6):
                t = a * math.tau / 6 + .5
                e, m, _ = skin.near(q + UP * math.cos(t) * r * 1.55 + np.array([0, 0, 1]) * math.sin(t) * r * 1.55)
                trim.append(plate(ngon(6, .085), e, m, thick=.08, inset=.8, color=GOLD2, kind="glow"))
    # mane of ribbons along the hump
    mane = []
    for i in range(13):
        z = -2.7 + i * .42
        for s in (1, -1):
            q, n, _ = skin.outer((0, 5.2, z), (s * .32, 1, 0))
            mane.append(leaf(q - n * .1, n * .35 + np.array([s * .9, .15, .35]), n, 1.5 + .3 * math.sin(i * 2.1), .4, .07, .1, -1.1, RIBBON[(i + (s > 0) * 2) % 5], kind="plain", shape=LEAF_LOW))
    c.piece("Torso", (0, 4.3, .4), None, body, *trim, *mane)

    # skirt: cloth panels around the body, gold hem that glows; each side sways on its own
    def hem(P, N, name, pivot, w):
        parts = []
        for p, n in zip(P, N):
            side = unit(np.cross(UP, n))
            parts += [plate([(-w / 2, 0), (-w / 2 * 1.1, -1.75), (0, -1.98), (w / 2 * 1.1, -1.75), (w / 2, 0)], p, n + UP * .12, thick=.14, inset=.97, color="#c01f4d", kind="plain"),
                      plate([(-w / 2 * 1.06, -1.42), (-w / 2 * 1.1, -1.75), (0, -1.98), (w / 2 * 1.1, -1.75), (w / 2 * 1.06, -1.42), (0, -1.66)], p + n * .07, n + UP * .12, thick=.12, inset=.92, color=GOLD, kind="glow"),
                      star(p + n * .1 - UP * .72, n + UP * .12, .34, GOLD2)]
        c.piece(name, pivot, "Torso", *parts)
    for s, name in ((1, "SkirtRight"), (-1, "SkirtLeft")):
        zs = (-1.25, .15, 1.55, 2.9)
        hits = [skin.outer((0, 4.15, z), (s, 0, 0)) for z in zs]
        hem([h[0] + np.array([s * .1, 0, 0]) for h in hits], [np.array([s * 1., 0, 0])] * 4, name, (s * 1.7, 4.3, .8), 1.36)

    # head low and forward: the horns lead
    neck = tube([(0, 5.2, -2.3), (0, 5.2, -3.4), (0, 4.9, -4.1)], [(1.35, 1.45), (1.1, 1.2), .9], 12, 5, COAT, "plain")
    head = fuse([neck, blob((0, 4.9, -4.3), (.92, .95, .95), 3, COAT, "plain"), box((0, 4.35, -5.2), (1.05, .95, 1.5), bevel=.28, taper=(.9, .8), color=COAT2, kind="plain"), blob((0, 4.15, -5.85), (.62, .46, .36), 2, "#3a2c4c", "plain")], .11, 520, 4)
    hs = Skin(head)
    face = [star(hs.ray((0, 5.15, -9), (0, 0, 1))[0] + np.array([0, .05, -.02]), (0, .45, -1), .46, GOLD), ring((0, 3.78, -6.02), (0, .35, 1), .3, .06, 14, 5, GOLD, "metal")]
    for s in (1, -1):
        q, n, _ = hs.outer((s * .5, 4.95, -4.75), (s, .1, -.6))
        face += [eye(q, n, .3, s, iris=GOLD2, socket=INK, angry=.6), leaf((s * .85, 5.2, -4.1), (s * 1, -.1, .15), UP, 1.0, .5, .12, .3, .2, COAT2, kind="plain", shape=LEAF_LOW),
                 horn([(s * .55, 5.55, -4.2), (s * 1.5, 5.85, -4.3), (s * 2.25, 6.5, -4.7), (s * 2.35, 7.35, -5.2)], .3, 8, BONE, GOLD, "plain", rings=9),
                 ring((s * 1.45, 5.84, -4.3), (s * 1, .3, -.1), .27, .06, 12, 5, GOLD, "metal"), plate(ngon(6, .1), (s * .24, 4.22, -6.18), (s * .2, 0, -1), thick=.06, inset=.8, color=INK, kind="plain"),
                 *[leaf((s * 1.5, 5.75, -4.3), (s * .1 + .12 * k, -1, .1 * k), (0, 0, -1), 1.35 - .2 * k, .22, .05, 0, .2, RIBBON[k + (s > 0)], kind="plain", shape=LEAF_LOW) for k in range(3)]]
    c.piece("Head", (0, 5.2, -2.7), "Torso", head, *face)
    c.piece("Jaw", (0, 4.05, -4.9), "Head", box((0, 3.78, -5.35), (.8, .34, 1.1), bevel=.13, color=COAT, kind="plain"))

    for name, z, up in (("RightFrontLeg", -1.9, 3.9), ("RightBackLeg", 2.9, 4.0)):
        back = z > 0
        shin = name.replace("Leg", "Shin")
        c.piece(name, (1.0, up, z), "Torso", tube([(.95, up + .2, z), (1.1, 2.9, z + (.25 if back else 0)), (1.1, 2.0, z + (.35 if back else -.05))], [(.85, 1.0), .6, .45], 10, 6, COAT, "plain"))
        c.piece(shin, (1.1, 2.05, z + (.35 if back else -.05)), name, tube([(1.1, 2.1, z + (.35 if back else -.05)), (1.1, 1.2, z + (.15 if back else 0)), (1.1, .55, z)], [.45, .34, .36], 10, 5, COAT2, "plain"),
                box((1.1, .26, z - .1), (.78, .52, .86), bevel=.12, taper=(.86, .84), color=GOLD, kind="glow"), ring((1.1, .72, z), UP, .4, .1, 12, 5, HOT, "glow"))
    c.mirror("RightFrontLeg", "RightFrontShin", "RightBackLeg", "RightBackShin")
    P = [(0, 5.0, 3.9), (0, 4.9, 4.7), (0, 4.0, 5.2), (0, 2.9, 5.2)]
    c.piece("Tail", P[0], "Torso", tube(P[:3], [.2, .16, .13], 7, 5, COAT, "plain"))
    c.piece("Tail2", P[2], "Tail", tube(P[2:], [.13, .1], 7, 3, COAT, "plain"), *[leaf((0, 3.0, 5.2), (.35 * math.cos(i * 1.26), -1, .35 * math.sin(i * 1.26)), (math.cos(i * 1.26), 0, math.sin(i * 1.26)), 1.25, .26, .05, 0, .2, RIBBON[i], kind="plain", shape=LEAF_LOW) for i in range(5)])
    c.finish(floor=.8, top=1.08, grain=.02)

    # ---- motion
    legs = ("RightFront", "LeftFront", "RightBack", "LeftBack")
    skirt = lambda a, cyc: {"SkirtRight": {"rz": wave(a, cyc, 0, a * .6)}, "SkirtLeft": {"rz": wave(-a, cyc, .1, -a * .6)}}
    tail = lambda a, cyc=1: {"Tail": {"ry": wave(a, cyc), "rx": wave(4, 1, .2, -4)}, "Tail2": {"ry": wave(a * 1.7, cyc, -.18)}}
    c.anim("Idle", 2.8, anims.merge({"Torso": {"y": wave(.06, 1)}, "Head": {"rx": wave(3, 1, -.15), "ry": wave(5, 1, .3)}, "Jaw": {"rx": wave(3, 2, 0, -3)}}, skirt(3, 1), tail(14)))
    def gait(amp, bend, phase):
        out = {}
        for n, ph in zip(legs, phase):
            out[n + "Leg"] = {"rx": wave(amp, 1, ph)}
            out[n + "Shin"] = {"rx": wave(bend, 1, ph + .22, -bend * .9 if "Front" in n else bend * .5)}
        return out
    c.anim("Walk", 1.1, anims.merge(gait(24, 18, (0, .5, .5, 0)), {"Torso": {"y": wave(.1, 2)}, "Head": {"rx": wave(5, 2, -.1)}}, skirt(6, 2), tail(16)), marks={.27: "Step", .82: "Step"})
    # gallop: both front legs reach together, both back legs push together, spine rocks; one moment in the air
    c.anim("Charge", .56, anims.merge(gait(46, 34, (0, .06, .46, .52)), {"Torso": {"y": wave(.42, 1, .2, .2), "rx": wave(8, 1, .05, -4)}, "Head": {"rx": wave(9, 1, .5, -26)}, "Jaw": {"rx": wave(4, 1, 0, -10)}},
                                     skirt(16, 2), {"Tail": {"rx": wave(8, 1, 0, 46)}, "Tail2": {"rx": wave(14, 1, -.15, 10)}}), marks={.14: "Step", .42: "Step"})
    j = lambda *x: keys((0, 0), *x)
    c.anim("Snort", 2.0, anims.merge({"Head": {"rx": j((.35, -20, "outCubic"), (1.3, -22, "linear"), (1.5, 12, "outBack"), (2.0, 0, "inOutCubic"))}, "Torso": {"rx": j((.35, -5, "outCubic"), (1.4, -5, "linear"), (2.0, 0, "inOutCubic"))},
                                      "RightFrontLeg": {"rx": j((.4, 34, "outCubic"), (.6, -26, "inQuad"), (.85, 34, "outCubic"), (1.05, -26, "inQuad"), (1.4, 0, "outCubic"), (2.0, 0, "linear"))},
                                      "RightFrontShin": {"rx": j((.4, -58, "outCubic"), (.6, -8, "inQuad"), (.85, -58, "outCubic"), (1.05, -8, "inQuad"), (1.4, 0, "outCubic"), (2.0, 0, "linear"))}}, tail(20, 2)), False, {.6: "Scrape", 1.05: "Scrape", 1.5: "Snort"})
    c.anim("Toss", 1.5, anims.merge({"Head": {"rx": j((.4, -34, "outCubic"), (.55, -36, "linear"), (.68, 42, "outExpo"), (.95, 36, "linear"), (1.5, 0, "inOutCubic"))},
                                     "Torso": {"rx": j((.4, -9, "outCubic"), (.55, -10, "linear"), (.68, 17, "outExpo"), (.95, 15, "linear"), (1.25, -4, "inQuad"), (1.5, 0, "outBack")), "y": j((.4, -.35, "outCubic"), (.68, .8, "outExpo"), (.95, .7, "linear"), (1.2, 0, "inQuad"), (1.5, 0, "linear"))},
                                     "RightFrontLeg": {"rx": j((.55, 6, "linear"), (.68, 44, "outExpo"), (.95, 40, "linear"), (1.2, 0, "inQuad"), (1.5, 0, "linear"))}, "LeftFrontLeg": {"rx": j((.55, 6, "linear"), (.68, 52, "outExpo"), (.95, 46, "linear"), (1.2, 0, "inQuad"), (1.5, 0, "linear"))},
                                     "RightFrontShin": {"rx": j((.68, -60, "outExpo"), (.95, -56, "linear"), (1.2, 0, "inQuad"), (1.5, 0, "linear"))}, "LeftFrontShin": {"rx": j((.68, -66, "outExpo"), (.95, -60, "linear"), (1.2, 0, "inQuad"), (1.5, 0, "linear"))}}, skirt(10, 3), tail(10, 2)), False, {.55: "Windup", .68: "Hit", 1.2: "Recover"})
    return c
