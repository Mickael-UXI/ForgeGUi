"""Raizame: a stump that got up and left on eight roots. Style: studs with ink line and one glow color. Lesson: tentacles, each one a chain of three."""
from blender_runtime.forgekit import *
from blender_runtime.forgekit import anims

BARK, BARK2, BARK3, RINGS = "#7a4a2a", "#5d3620", "#965f38", "#e6b878"
MOSS, MOSS2, GLOW, CORE, CAP = "#5fc23a", "#3f9a30", "#7dff5a", "#e8ffd8", "#e8432f"
LEGS = 8


def build():
    c = Creature("Raizame", pitch=.32, outline=.07)
    bark = lambda t, a: (BARK3 if int(a * 14) % 3 == 0 else BARK2 if int(a * 14) % 3 == 1 else BARK)
    trunk = tube([(0, 2.9, 0), (0, 3.9, 0), (0, 5.8, 0), (0, 8.0, .1), (0, 9.1, .1)], [2.7, 2.3, 2.1, 2.15, 2.5], 14, 10, bark, square=2.4, caps=(True, False))
    skin = Skin(trunk)
    roof = 9.0
    top = [plate(ngon(14, r), (0, roof - .06 + .03 * i, .1), UP, (0, 0, -1), .12, .97, col, "plain") for i, (r, col) in enumerate(((2.42, RINGS), (1.75, "#cf9a5a"), (1.2, RINGS), (.7, "#cf9a5a"), (.45, RINGS)))]
    # the face is a hole with light inside: two slanted eyes and a jagged mouth
    face = [eye(skin.ray((s * .95, 7.35, -9), (0, 0, 1))[0] + np.array([0, 0, -.03]), (s * .4, 0, -1), .86, s, iris=GLOW, socket="#1a120c", angry=.8) for s in (1, -1)]
    lip = [(-1.25, .3), (-.8, -.15), (-.45, .1), (0, -.3), (.45, .1), (.8, -.15), (1.25, .3), (.85, .62), (.4, .32), (0, .66), (-.4, .32), (-.85, .62)]
    q = skin.ray((0, 5.95, -9), (0, 0, 1))[0]
    face += [plate([(x * 1.12, (y - .15) * 1.3 + .15) for x, y in lip], q, (0, .05, -1), thick=.16, inset=.96, color="#1a120c", kind="plain"), plate(lip, q + np.array([0, 0, -.07]), (0, .05, -1), thick=.14, inset=.9, color=GLOW, kind="glow")]
    moss = [scatter(skin, 60, lambda p, n: p[1] > 7.3 and n[1] < .8 and (n[2] > -.35 or p[1] > 8.6), lambda p, n: (n[0] * .4, -1, n[2] * .4), .85, .6, .3, [MOSS, MOSS2], seed=4, shape=LEAF_LOW)]
    shrooms = []
    for p, h, r in (((1.1, roof, .7), .8, .72), ((-1.0, roof, .9), 1.25, .95), ((.2, roof, 1.35), .5, .5)):
        p = np.array(p)
        shrooms += [tube([p, p + UP * h], [.2 * r + .06, .16 * r + .05], 8, 2, "#f4ead6"), blob(p + UP * h, (r, r * .62, r), 2, CAP), *[blob(p + UP * (h + r * .5) + np.array([math.cos(a) * r * .5, -.05, math.sin(a) * r * .5]), (.13, .08, .13), 1, "#fff4df", "plain") for a in (.4, 2.3, 4.4)]]
    sprout = [tube([(.35, roof - .1, -.6), (.5, roof + .9, -.7), (.3, roof + 1.7, -.65)], [.13, .1, .07], 6, 4, MOSS2, "plain"), leaf((.3, roof + 1.6, -.65), (1, .45, -.1), UP, 1.0, .6, color=MOSS, kind="stud"), leaf((.3, roof + 1.6, -.65), (-.8, .7, .1), UP, .85, .52, color=MOSS, kind="stud")]
    c.piece("Torso", (0, 3.4, 0), None, trunk, *top, *face, *moss, *shrooms)
    c.piece("Sprout", (.35, roof, -.6), "Torso", *sprout)

    c.chains = []
    for i in range(LEGS):
        a = (i + .5) * math.tau / LEGS
        d, side = np.array([math.sin(a), 0, -math.cos(a)]), np.array([math.cos(a), 0, math.sin(a)])
        L = 1. if i % 2 == 0 else .86
        P = spline([d * 1.1 + UP * 3.7, d * 2.9 * L + UP * 4.1, d * 4.5 * L + UP * 2.4 + side * .3, d * 5.5 * L + UP * .6 + side * .1, d * 6.9 * L + UP * .22 - side * .7, d * 7.6 * L + UP * .55 - side * 1.5], 13)
        R = [1.0, .95, .88, .8, .72, .65, .58, .5, .43, .36, .28, .2, .1]
        names = [f"RootA{i + 1}", f"RootB{i + 1}", f"RootC{i + 1}"]
        for j, (n, parent) in enumerate(zip(names, ["Torso"] + names)):
            seg, rr = P[j * 4:j * 4 + 5], R[j * 4:j * 4 + 5]
            t = tube(seg, rr, 8, 5, lambda t, u, j=j: BARK3 if .3 < u < .7 else (BARK if int(t * 5 + j) % 2 else BARK2))
            # veins of light under the root: they show where the next step falls
            vein = ribbon([t.at(x, .02 + .03 * (k % 2))[0] for k, x in enumerate(np.linspace(.08, .95, 5))], [t.at(x, .02)[1] for x in np.linspace(.08, .95, 5)], [.12, .2, .14, .18, .08], GLOW)
            knot = [blob(seg[0], np.array([1, 1, 1]) * rr[0] * 1.02, 2, BARK2)] if j else []
            c.piece(n, seg[0], parent, t, vein, *knot)
        c.chains.append(names)
    c.finish(floor=.76, top=1.08)

    # ---- motion
    wavey = lambda ax, ay, cyc: anims.merge(*[anims.chain(n, (ax, ay), cyc, i / LEGS * 3 % 1, .14) for i, n in enumerate(c.chains)])
    c.anim("Idle", 3.2, anims.merge({"Torso": {"y": wave(.12, 1), "rz": wave(2, 1, .2)}, "Sprout": {"rz": wave(9, 2), "rx": wave(6, 1)}}, wavey(2.2, 4, 1)))
    steps = {}
    for i, n in enumerate(c.chains):
        ph = (i * 3 / LEGS) % 1                       # never two neighbours in the air
        steps |= {n[0]: {"rx": wave(9, 1, ph, 4), "ry": wave(13, 1, ph + .25)}, n[1]: {"rx": wave(12, 1, ph - .1)}, n[2]: {"rx": wave(14, 1, ph - .2), "ry": wave(8, 1, ph)}}
    c.anim("Walk", 1.3, anims.merge({"Torso": {"y": wave(.16, 3), "rz": wave(3, 1), "rx": wave(2, 2)}, "Sprout": {"rx": wave(12, 3, .2)}}, steps), marks={.2: "Step", .55: "Step", .9: "Step"})
    # the lash: two front roots go up tip last, hang, and crack down base first
    T, up = 2.2, (1, LEGS)
    lash = [anims.strike_chain(c.chains[k - 1], .95 + .16 * m, 62, -14, (10, -10)[m], T) for m, k in enumerate(up)]
    hold = lambda *x: keys((0, 0), *x)
    c.anim("Lash", T, anims.merge(wavey(1.5, 3, 1), {"Torso": {"rx": hold((.65, 14, "outCubic"), (.85, 15, "linear"), (.98, -12, "inExpo"), (1.3, -8, "outQuad"), (T, 0, "inOutCubic")), "y": hold((.65, .5, "outCubic"), (.98, -.4, "inExpo"), (T, 0, "inOutCubic"))}}, *lash),
           False, {.85: "Windup", .95: "Hit", 1.11: "Hit", 1.5: "Recover"})
    c.anim("Whirl", 1.6, anims.merge({"Torso": {"ry": keys((0, 0), (.35, -30, "outCubic"), (1.25, 720, "inOutCubic"), (1.6, 720, "linear")), "y": hold((.35, -.5, "outCubic"), (.7, .9, "outQuad"), (1.25, 0, "inQuad"), (1.6, 0, "linear"))}},
                                     *[{n[0]: {"rx": hold((.35, -8, "outCubic"), (.7, 26, "outBack"), (1.1, 24, "linear"), (1.6, 0, "inOutCubic"))}, n[1]: {"rx": hold((.7, 30, "outCubic"), (1.1, 28, "linear"), (1.6, 0, "inOutCubic"))}, n[2]: {"ry": hold((.7, 34, "outCubic"), (1.1, 30, "linear"), (1.6, 0, "inOutCubic"))}} for n in c.chains]),
           False, {.35: "Windup", .7: "Hit", 1.25: "Recover"})
    return c
