"""Onca Eclipse: jaguar guardian. Style: chiselled facets, gold trim, neon rosettes, a stone halo that becomes the attack."""
from blender_runtime.forgekit import *
from blender_runtime.forgekit import anims

D, M, L = "#081022", "#0f3148", "#35a09c"           # body: deep, middle, lit
GOLD, GOLD2 = "#e8a51c", "#ffd765"
GLOW, CORE = "#1dffa8", "#d9fff0"
CLOTH, CLOTH2, BONE = "#c0143f", "#ff4a63", "#f7efdc"
HALO = 9


def stone(m, seed=0):
    return chisel(m, D, M, L, seed=seed)


def gold(m):
    return chisel(m, "#8a4c08", GOLD, GOLD2, .04)


def rosette(skin, p, n, r, turn=0.):
    """Jaguar spot as neon: three uneven strokes of a broken ring, never a flower."""
    q, nn, _ = skin.outer(p, n)
    m = []
    for a0, span, thick in ((20, 118, .3), (165, 82, .27), (270, 78, .32)):
        a = [math.radians(a0 + turn + span * k) for k in (0, .33, .67, 1)]
        R = (r * 1.0, r * 1.28)
        o = [(math.cos(x) * R[0], math.sin(x) * R[1]) for x in a] + [(math.cos(x) * R[0] * (1 - thick), math.sin(x) * R[1] * (1 - thick)) for x in a[2:0:-1]]
        m.append(plate(o, q, nn, thick=.14, inset=.97, color=GLOW, kind="glow"))
    return join(m)


def gem(p, n, r, up=UP):
    p, n = np.asarray(p, float), unit(n)
    return join([gold(plate(ngon(4, r * 1.5, squash=(.82, 1.15)), p, n, up, .3, .82)), plate(ngon(4, r, squash=(.8, 1.15)), p + n * .14, n, up, .3, .55, GLOW, "glow", 1.4),
                 plate(ngon(4, r * .42, squash=(.8, 1.15)), p + n * .3, n, up, .1, .6, CORE, "glow")])


def build():
    c = Creature("OncaEclipse", smooth=0)

    # ---- torso
    spine = tube([(0, 5.3, .25), (0, 6.5, .1), (0, 8.5, -.15), (0, 10.0, -.1)], [(1.35, 1.05), (1.25, 1.0), (2.45, 1.55), (1.15, 1.0)], 10, 9, up=(0, 0, 1), kind="plain")
    body = fuse([spine, *[blob((s * 1.05, 8.8, -1.15), (1.2, .85, .6), 2, kind="plain") for s in (1, -1)], *[blob((s * .45, y, -.85), (.5, .38, .3), 2, kind="plain") for s in (1, -1) for y in (7.3, 6.6)],
                 *[blob((s * 2.25, 9.55, .1), (1.15, .85, .95), 2, kind="plain") for s in (1, -1)]], .16, 560, 3)
    skin = Skin(body)
    stone(body)
    collar = []
    for s in (1, -1):
        o = [(0, -1.25), (.72, -.78), (2.0, -.1), (2.35, .8), (1.75, .66), (.8, .12), (0, -.55)]
        o = o if s > 0 else [(-x, y) for x, y in o][::-1]
        collar.append(gold(plate(o, (0, 9.4, -1.85), (0, .2, -1), thick=.38, inset=.86)))
        collar.append(gold(horn([(s * 1.5, 9.9, -.8), (s * 2.2, 10.6, -.5), (s * 2.3, 11.6, .1)], .3, 5, kind="metal")))
    marks = [rosette(skin, p, n, r) for p, n, r in (((1.55, 7.9, -.3), (1, 0, -.55), .36), ((-1.55, 7.9, -.3), (-1, 0, -.55), .36), ((1.0, 6.2, 0), (1, 0, -.6), .28),
                                                    ((-1.0, 6.2, 0), (-1, 0, -.6), .28), ((0, 8.6, .5), (0, 0, 1), .5), ((.9, 7.6, .5), (.5, 0, 1), .38), ((-.9, 7.6, .5), (-.5, 0, 1), .38))]
    belt = gold(band(spine, .1, .5, .1, 12, kind="metal", skin=skin))
    c.piece("Torso", (0, 5.6, .2), None, body, *collar, gem((0, 8.7, -2.0), (0, .1, -1), .56), *marks, belt, gem((0, 5.55, -1.28), (0, 0, -1), .34))
    # cloth: two panels that lag behind the walk
    for name, z, n, w in (("ClothFront", -1.15, -1, 1.15), ("ClothBack", 1.1, 1, 1.5)):
        o = [(-w * .62, 0), (-w * .8, -2.4), (0, -3.5), (w * .8, -2.4), (w * .62, 0)]
        panel = plate(o, (0, 5.4, z), (0, .06, n), thick=.14, inset=.97, color=CLOTH, kind="plain")
        trim = [gold(ribbon([np.array([x0 * n * -1, 5.4 + y0, z + n * .08]), np.array([(x0 + x1) / 2 * n * -1, 5.4 + (y0 + y1) / 2, z + n * .1]), np.array([x1 * n * -1, 5.4 + y1, z + n * .08])],
                            [np.array([0, 0, n * 1.])] * 3, [.24] * 3, GOLD, "metal", .1)) for (x0, y0), (x1, y1) in zip(o, o[1:])]
        stripe = plate([(-w * .2, -.3), (-w * .26, -2.3), (0, -2.8), (w * .26, -2.3), (w * .2, -.3)], (0, 5.4, z + n * .06), (0, .06, n), thick=.12, inset=.9, color=CLOTH2, kind="plain")
        c.piece(name, (0, 5.4, z * .9), "Torso", panel, *trim, stripe)

    # ---- head
    skull = fuse([blob((0, 11.15, -.55), (1.0, .92, 1.05), 2, kind="plain"), blob((0, 10.78, -1.45), (.74, .44, .72), 2, kind="plain"), *[blob((s * .72, 10.78, -.8), (.52, .5, .52), 2, kind="plain") for s in (1, -1)],
                  tube([(0, 9.8, 0), (0, 10.9, -.35)], [.85, .75], 8, 4, kind="plain")], .1, 420, 2)
    stone(skull, 2)
    hs = Skin(skull)
    ears = []
    for s in (1, -1):
        ears += [stone(crystal((s * .72, 11.6, -.25), (s * .75, 1, .1), .95, .42, 5, .45, kind="plain", seed=3)), plate([(-.17, 0), (.17, 0), (0, .42)], (s * .93, 11.88, -.52), (s * .15, 0, -1), (s * .7, 1, 0), .1, .8, GLOW, "glow")]
    face = [eye(hs.ray((s * .45, 11.2, -5), (0, 0, 1))[0] + np.array([s * .03, 0, -.02]), (s * .55, .2, -1), .42, s, iris="#8dffd2", socket="#03090c", angry=.95) for s in (1, -1)]
    for s in (1, -1):
        for k, (y, l) in enumerate(((10.98, .62), (10.72, .5))):
            q, n, _ = hs.outer((s * .55, y, -.9), (s, 0, -.75))
            face.append(plate([(-l / 2, -.05), (l / 2, -.09), (l / 2, .09), (-l / 2, .03)], q, n, (0, 1, .3 * s), .1, .8, GLOW, "glow"))
    nose = chisel(plate([(-.26, .1), (0, -.18), (.26, .1), (.14, .2), (-.14, .2)], hs.ray((0, 11.0, -5), (0, 0, 1))[0], (0, .3, -1), thick=.16, color="#0a0f12", kind="plain"), "#050809", "#0d1518", "#2a3b40")
    whisk = [leaf((s * .85, 10.75 - k * .28, -.55), (s * 1, -.12 - .25 * k, .35), (0, .5, -1), 1.5 - .22 * k, .55, color=D, tip=L, kind="plain", shape=LEAF_LOW) for s in (1, -1) for k in range(3)]
    crown = [gold(crystal((x, 11.85 - abs(x) * .22, -1.05 + abs(x) * .55), (x * .55, 1, -.06), 1.5 - abs(x) * .85, .24, 4, .3, kind="metal", seed=i)) for i, x in enumerate((-.66, -.34, 0, .34, .66))]
    brow = gold(plate([(-.82, .12), (0, -.42), (.82, .12), (.6, .34), (0, .12), (-.6, .34)], (0, 11.62, -1.42), (0, .35, -1), thick=.26, inset=.84))
    fang = fangs([(s * .27, 10.68, -1.95) for s in (1, -1)], (0, -1, -.05), .52, .11, BONE, (1.,))
    c.piece("Head", (0, 10.2, -.1), "Torso", skull, *ears, *face, nose, *whisk, *crown, brow, fang, gem((0, 11.75, -1.52), (0, .3, -1), .2))
    c.piece("Jaw", (0, 10.65, -.9), "Head", stone(fuse([blob((0, 10.45, -1.35), (.5, .24, .62), 2, kind="plain")], .09, 120, 1), 3), fangs([(s * .22, 10.55, -1.78) for s in (1, -1)], UP, .3, .08, BONE, (1.,)))

    # ---- halo: a neon ring and nine stone blades that can leave it
    H = np.array([0, 11.4, 1.35])
    c.piece("Halo", H, "Torso", ring(H, (0, .12, 1), 2.1, .07, 28, 4, GLOW, "glow"))
    for i in range(HALO):
        a = math.radians(-20 + 220 * i / (HALO - 1))
        d = np.array([math.cos(a), math.sin(a), 0])
        p = H + d * 2.25
        size = 1.15 + .6 * math.sin(math.pi * i / (HALO - 1))
        blade = stone(crystal(p - d * .35, d, 1.55 * size, .34 * size, 5, .32, kind="plain", seed=i), i)
        vein = plate([(-.07, 0), (.07, 0), (.03, .8 * size), (-.03, .8 * size)], p - d * .02 + np.array([0, 0, -.3 * size]), (0, 0, -1), d, .12, .8, GLOW, "glow")
        c.piece(f"Blade{i + 1}", p, "Halo", blade, vein, gold(ring(p - d * .02, d, .27 * size, .07, 6, 4)))

    # ---- arms
    arm = tube([(2.2, 9.6, 0), (3.05, 8.6, .1), (3.4, 7.2, .2)], [1.1, 1.06, .74], 8, 6, kind="plain")
    a1 = stone(fuse([arm], .13, 200, 2), 4)
    pads = []
    for k in range(3):
        o = [(-.95 + .1 * k, -.35), (0, -.8), (.95 - .1 * k, -.35), (.72, .42), (0, .7), (-.72, .42)]
        pads.append((gold if k != 1 else stone)(plate(o, (2.75 + .36 * k, 10.15 - .7 * k, .0), (.72 + .1 * k, .75 - .22 * k, -.12), UP, .38, .8).move(scale=1.22, pivot=(2.75 + .36 * k, 10.15 - .7 * k, 0))))
    c.piece("RightUpperArm", (2.3, 9.5, 0), "Torso", a1, *pads, gold(horn([(3.1, 10.4, .1), (4.1, 11.2, .3), (4.35, 12.5, .8)], .38, 5, kind="metal")),
            rosette(Skin(a1), (3.25, 8.0, 0), (1, 0, -.7), .42))
    fore = tube([(3.4, 7.3, .2), (3.7, 6.2, -.15), (3.65, 4.9, -.6)], [.78, 1.0, .66], 8, 6, kind="plain")
    f1 = stone(fuse([fore], .12, 200, 2), 5)
    fsk = Skin(f1)
    c.piece("RightLowerArm", (3.4, 7.2, .2), "RightUpperArm", f1, gold(band(fore, .28, .34, .06, 8, skin=fsk)), gold(band(fore, .86, .5, .08, 8, skin=fsk)),
            gold(horn([(4.0, 6.4, .5), (4.4, 6.9, 1.4), (4.4, 7.9, 2.0)], .32, 5, kind="metal")), rosette(fsk, (3.65, 6.0, -.1), (1, 0, -.5), .36, 40))
    c.piece("RightHand", (3.65, 4.85, -.6), "RightLowerArm", stone(hand((3.65, 5.0, -.58), (0, -1, -.3), (0, .3, -1), 1.15, 4, kind="plain", curl=.3, nail=None), 6),
            *[horn([(3.75, 3.8 - .05 * i, -1.55 + .32 * i), (3.85, 3.0, -1.95 + .37 * i), (3.6, 2.35 + .06 * i, -2.4 + .4 * i)], .16, 5, GLOW, CORE, "glow") for i in range(4)])

    # ---- legs: three bends, like a cat standing up
    th = tube([(.85, 5.7, .2), (1.25, 4.4, -.35), (1.3, 3.2, -.55)], [(.98, 1.05), (.92, 1.0), .6], 8, 6, kind="plain")
    t1 = stone(fuse([th], .13, 210, 2), 7)
    c.piece("RightUpperLeg", (.9, 5.5, .2), "Torso", t1, rosette(Skin(t1), (1.2, 4.6, -.2), (1, 0, -.6), .4), gold(plate(ngon(5, .5, 90), (1.32, 3.3, -1.1), (0, .1, -1), thick=.34)))
    sh = tube([(1.3, 3.3, -.55), (1.35, 2.4, .25), (1.35, 1.35, .55), (1.35, .75, .15)], [.6, .56, .4, .42], 8, 7, kind="plain")
    paw = fuse([box((1.35, .42, -.4), (1.25, .8, 1.7), bevel=.26, taper=(.8, .7), kind="plain"), blob((1.35, .6, .15), (.55, .5, .6), 2, kind="plain")], .11, 190, 2)
    c.piece("RightLowerLeg", (1.3, 3.2, -.55), "RightUpperLeg", stone(fuse([sh], .11, 170, 2), 8), stone(paw, 9), gold(band(sh, .62, .36, .07, 8)),
            claws((1.35, .32, -1.15), (0, -.05, -1), (.85, 0, 0), 3, .55, .15, GOLD2, .3))
    head = lambda m: m.move(scale=1.28, pivot=(0, 10.0, .1))
    for n in ("Head", "Jaw"):
        c.pieces[n].parts = [head(c.pieces[n].mesh)]
    c.pieces["Jaw"].pivot = np.array([0, 10.0, .1]) + (c.pieces["Jaw"].pivot - np.array([0, 10.0, .1])) * 1.28
    c.mirror("RightUpperArm", "RightLowerArm", "RightHand", "RightUpperLeg", "RightLowerLeg")

    # ---- tail
    P = [(0, 5.6, 1.0), (0, 4.6, 2.4), (.2, 4.2, 3.9), (.3, 5.2, 5.1), (.1, 6.6, 5.4)]
    for i, (name, parent) in enumerate((("Tail", "Torso"), ("Tail2", "Tail"), ("Tail3", "Tail2"))):
        a, b = spline(P, 13)[i * 4:i * 4 + 5], (.42 - .07 * i, .36 - .07 * i)
        t = tube(a, [b[0]] * 4 + [b[1]], 7, 5, kind="plain")
        extra = [ring(a[2], a[3] - a[2], b[0] * .98, .06, 7, 4, GLOW, "glow", .1)] if i < 2 else [blob(a[-1], (.42, .62, .42), 2, GLOW, "glow")]
        c.piece(name, a[0], parent, stone(t, 10 + i), *extra)

    c.finish(floor=.82, top=1.06, grain=.02)
    anims.biped(c)
    # signature move: the halo leaves the body, hangs in the sky, rains down, then grows back
    T, tracks = 4.2, {}
    up = lambda *x: keys((0, 0), *x)
    for i in range(HALO):
        go, fall, side = .35 + .09 * i, 1.9 + .07 * ((i * 4) % HALO), i - (HALO - 1) / 2
        a = math.radians(-20 + 220 * i / (HALO - 1))
        home = 90 - math.degrees(a)
        tracks[f"Blade{i + 1}"] = {
            "x": up((go, 0, "linear"), (go + .45, side * 1.35 - math.cos(a) * 2.25, "outCubic"), (3.3, side * 1.35 - math.cos(a) * 2.25, "linear"), (3.31, 0, "hold")),
            "y": up((go, 0, "linear"), (go + .45, 4.6 + .5 * math.cos(side) - math.sin(a) * 2.25, "outCubic"), (fall, 5.0 - math.sin(a) * 2.25, "linear"), (fall + .2, -7.7 - math.sin(a) * 2.25, "inQuad"), (3.3, -7.7 - math.sin(a) * 2.25, "linear"), (3.31, 0, "hold")),
            "z": up((fall, 0, "linear"), (fall + .2, -5.5 - 1.6 * math.cos(side * .8), "inQuad"), (3.3, -5.5 - 1.6 * math.cos(side * .8), "linear"), (3.31, 0, "hold")),
            "rz": up((go, 0, "linear"), (go + .4, home + 180, "outBack"), (3.3, home + 180, "linear"), (3.31, 0, "hold")),
            "s": keys((0, 1), (go, 1, "linear"), (go + .45, 1.75, "outBack"), (3.0, 1.75, "linear"), (3.3, .02, "inCubic"), (3.34 + .05 * i, .02, "linear"), (3.62 + .05 * i, 1, "outBack"))}
    k = lambda rise, drop: keys((0, 0), (.5, rise, "outCubic"), (1.75, rise * 1.05, "linear"), (1.95, drop, "inExpo"), (3.2, drop, "linear"), (4.2, 0, "inOutCubic"))
    tracks |= {"Torso": {"rx": k(8, -16), "y": k(.35, -.9)}, "Head": {"rx": k(14, 10)}, "Jaw": {"rx": k(-8, -26)},
               "RightUpperArm": {"rz": k(62, 22), "rx": k(20, -26)}, "LeftUpperArm": {"rz": k(-62, -22), "rx": k(20, -26)}, "RightLowerArm": {"rx": k(46, 10)}, "LeftLowerArm": {"rx": k(46, 10)},
               "RightUpperLeg": {"rx": k(-6, 34)}, "LeftUpperLeg": {"rx": k(-6, 14)}, "RightLowerLeg": {"rx": k(0, -28)}, "LeftLowerLeg": {"rx": k(0, -10)}, "Halo": {"rz": wave(0)}}
    c.anim("Special", T, tracks, False, {.35: "Release", 1.75: "Windup", 2.1: "Hit", 3.3: "Regrow"})
    return c
