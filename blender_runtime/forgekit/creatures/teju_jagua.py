"""Teju Jagua: guardian lizard of the caves with seven caramel dog heads. Style: studs with ink line. Lesson: many heads, none in step with another."""
from blender_runtime.forgekit import *
from blender_runtime.forgekit import anims, geo

SKIN, SKIN2, BELLY = "#1f8f78", "#176c5e", "#f0cf6a"
FUR, FUR2, MUZZLE, INK = "#d98a3d", "#b56a28", "#f3d3a0", "#1a1220"
EYE, TONGUE, BONE, GEM, GEM2 = "#ffe14a", "#ff5a7a", "#f7efdc", "#5af0ff", "#d8fbff"


def dog():
    """Skull and jaw around the origin: neck enters from behind, nose to -z."""
    skull = fuse([blob((0, .5, -.75), (.82, .74, .86), 2, FUR), box((0, .22, -1.75), (.86, .56, 1.15), bevel=.18, taper=(.85, .8), color=MUZZLE, kind="stud"), blob((0, .82, -1.25), (.42, .3, .5), 2, FUR)], .1, 230, 3)
    parts = [skull, blob((0, .5, -2.34), (.24, .18, .16), 2, INK, "plain")]
    for s in (1, -1):
        parts += [leaf((s * .62, 1.05, -.55), (s * .75, -.55, .12), (s * .6, .7, -.2), 1.15, .72, .16, .25, .5, FUR2, kind="stud", shape=LEAF_LOW),
                  eye((s * .44, .78, -1.42), (s * .42, .28, -1), .3, s, iris=EYE, socket=INK, angry=.55),
                  fangs([(s * .3, -.02, -2.15), (s * .34, -.02, -1.75)], (0, -1, 0), .36, .09, BONE, (1., .6))]
    jaw = join([box((0, -.22, -1.5), (.7, .26, 1.2), bevel=.1, taper=(.85, .9), color=MUZZLE, kind="stud"), box((0, -.07, -1.5), (.44, .1, .95), bevel=.04, color=TONGUE), fangs([(s * .24, -.1, -2.0) for s in (1, -1)], UP, .3, .08, BONE, (1.,))])
    return join(parts), jaw


def build():
    c = Creature("TejuJagua", pitch=.32, outline=.07)
    belly = lambda t, a: BELLY if .33 < a < .67 else SKIN
    trunk = tube([(0, 2.7, 4.2), (0, 3.2, 2.0), (0, 3.5, -.4), (0, 4.2, -2.3)], [(1.2, 1.0), (1.9, 1.5), (2.1, 1.7), (1.9, 1.6)], 12, 10, belly)
    skin = Skin(trunk)
    spikes = [crystal(skin.outer((0, 3.4, z), (x, 1, 0))[0] - np.array([0, .25, 0]), (x * .7, 1, .35), h, .34, 5, .3, GEM if i % 2 else GEM2, GEM2, "glow" if i % 2 == 0 else "plain", seed=i)
              for i, (z, x, h) in enumerate(((3.2, 0, .9), (2.4, .35, 1.1), (1.6, -.3, 1.5), (.7, .25, 1.9), (-.2, -.35, 1.6), (.4, -.8, 1.0), (1.4, .85, .9)))]
    c.piece("Torso", (0, 3.0, 1.4), None, fuse([trunk], .12, 460, 3), *spikes,
            shingles(trunk, (.1, .92), (-.27, .27), 6, 7, .8, .62, .26, 1, 0, [SKIN, SKIN2], seed=3, shape=LEAF_LOW))

    # seven necks in a fan: the middle one is the tallest and closest, the outer ones lower and turned out
    skull, jaw = dog()
    fan = ((0, 4.6, 1.15), (1, 3.9, 1.), (-1, 3.9, 1.), (2, 3.1, .92), (-2, 3.1, .92), (3, 2.2, .84), (-3, 2.2, .84))
    c.chains = []
    for i, (side, tall, size) in enumerate(fan):
        a = side * 27
        base = np.array([side * .5, 4.4 - abs(side) * .28, -2.35 + abs(side) * .22])
        out = np.array([math.sin(math.radians(a)), 0, -math.cos(math.radians(a))])
        mid, top = base + out * (.9 + .25 * abs(side)) + UP * tall * .55, base + out * (1.2 + .55 * abs(side)) + UP * tall
        neck = tube([base - out * .5 - UP * .3, base + out * .55 + UP * tall * .25, mid, top - out * .1], [.78 * size, .66 * size, .58 * size, .56 * size], 9, 7, lambda t, u: BELLY if .32 < u < .68 else SKIN)
        P = spline([base - out * .5 - UP * .3, base + out * .55 + UP * tall * .25, mid, top], 9)
        cut = 4
        r = [.78, .74, .68, .64, .6, .58, .57, .56, .55]
        lower = tube(P[:cut + 1], [x * size for x in r[:cut + 1]], 9, 4, lambda t, u: BELLY if .32 < u < .68 else SKIN)
        upper = tube(P[cut:], [x * size for x in r[cut:]], 9, 4, lambda t, u: BELLY if .32 < u < .68 else SKIN2)
        k = i + 1
        ruff = shingles(upper, (.55, .98), (0, 1), 2, 8, .75 * size, .55 * size, .45, -1, 0, [FUR, FUR2], seed=k, shape=LEAF_LOW)
        c.piece(f"NeckA{k}", P[0], "Torso", lower)
        c.piece(f"NeckB{k}", P[cut], f"NeckA{k}", upper, ruff)
        R = geo.rot(-4, -a * .8, 0)
        put = lambda m: m.move(top + UP * .05, R, size)
        gem = [plate(ngon(4, .26, squash=(.8, 1.15)), (0, 1.22, -1.12), (0, .9, -1), thick=.16, inset=.6, color=GEM, kind="glow")] if side == 0 else []
        c.piece(f"Head{k}", top, f"NeckB{k}", *[put(m) for m in (skull, *gem)])
        c.piece(f"Jaw{k}", top + (R @ np.array([0, -.05, -.75])) * size, f"Head{k}", put(jaw))
        c.chains.append((f"NeckA{k}", f"NeckB{k}", f"Head{k}"))

    for name, z in (("RightFrontLeg", -1.5), ("RightBackLeg", 2.9)):
        c.piece(name, (1.5, 3.0, z), "Torso", tube([(1.3, 3.2, z), (2.7, 2.7, z - .1), (3.0, 1.4, z - .1), (3.0, .5, z - .25)], [1.0, .82, .58, .52], 9, 7, SKIN),
                box((3.0, .28, z - .55), (1.35, .55, 1.5), bevel=.18, taper=(.85, .8), color=SKIN2, kind="stud"), claws((3.0, .24, z - 1.2), (0, -.05, -1), (.95, 0, 0), 3, .55, .15, BONE, .3))
    c.mirror("RightFrontLeg", "RightBackLeg")
    P = spline([(0, 2.7, 3.9), (0, 2.1, 5.8), (.3, 1.5, 7.8), (1.3, 1.3, 9.8), (2.6, 1.7, 11.2)], 13)
    for i, (name, parent) in enumerate((("Tail", "Torso"), ("Tail2", "Tail"), ("Tail3", "Tail2"))):
        a = P[i * 4:i * 4 + 5]
        rr = [1.15 - .36 * i, .8 - .33 * i]
        t = tube(a, list(np.linspace(rr[0], max(rr[1], .12), len(a))), 9, 5, lambda t, u: BELLY if .34 < u < .66 else (SKIN if int(t * 4) % 2 else SKIN2))
        c.piece(name, a[0], parent, t, shingles(t, (.05, .95), (-.08, .08), 4, 1, .7 - .12 * i, .5, .9, 1, 0, [GEM], seed=i, shape=LEAF_LOW, kind="plain"))
    c.finish(floor=.8, top=1.06)

    # ---- motion
    heads = range(1, 8)
    starts = {k: (k * .618) % 1 for k in heads}                 # golden ratio: no two alike, no visible order
    jaws = lambda amp, cyc=1: {f"Jaw{k}": {"rx": wave(amp, cyc, starts[k] + .2, -amp)} for k in heads}
    tail = lambda amp: {n: {"ry": wave(amp * (1 + .35 * i), 1, -.13 * i)} for i, n in enumerate(("Tail", "Tail2", "Tail3"))}
    every = lambda ax, ay, cyc: anims.merge(*[anims.chain(c.chains[k - 1], (ax, ay), cyc, starts[k]) for k in heads])
    c.anim("Idle", 3.6, anims.merge({"Torso": {"y": wave(.08, 1)}}, every(4, 5, 1), jaws(5), tail(9)))
    leg = lambda p: {"rx": wave(26, 1, p), "rz": wave(6, 1, p + .25)}
    c.anim("Walk", 1.1, anims.merge({"Torso": {"y": wave(.14, 2), "rz": wave(3, 1), "ry": wave(4, 1, .25)}, "RightFrontLeg": leg(0), "LeftBackLeg": leg(0), "LeftFrontLeg": leg(.5), "RightBackLeg": leg(.5)}, every(5, 4, 1), tail(14)), marks={.27: "Step", .82: "Step"})
    # bites travel through the fan like a wave in a stadium; the middle head bites last and hardest
    order, T = (6, 4, 2, 3, 5, 7, 1), 3.0
    bites, marks = [], {}
    for i, k in enumerate(order):
        at = .7 + .17 * i + (.35 if k == 1 else 0)
        bites.append(anims.strike_chain(c.chains[k - 1], at, 13 if k > 1 else 20, -17 if k > 1 else -24, 0, T))
        bites.append({f"Jaw{k}": {"rx": keys((0, 0), (at - .2, -34, "outCubic"), (at + .02, 4, "inExpo"), (T, 0, "linear"))}})
        marks[round(at, 3)] = "Hit" if k > 1 else "BigHit"
    c.anim("Frenzy", T, anims.merge({"Torso": {"rx": keys((0, 0), (.45, 6, "outCubic"), (1.9, 9, "linear"), (2.07, -8, "inExpo"), (T, 0, "inOutCubic")), "z": keys((0, 0), (1.9, .5, "outCubic"), (2.07, -1.1, "inExpo"), (T, 0, "inOutCubic"))}}, *bites, tail(6)), False, marks)
    howl = {}
    for k in heads:
        d = .09 * abs(fan[k - 1][0])
        for i, n in enumerate(c.chains[k - 1]):
            howl[n] = {"rx": keys((0, 0), (.4 + d, -10, "outQuad"), (.75 + d, (12, 14, 34)[i], "outBack"), (2.1 + d * .5, (12, 14, 34)[i], "linear"), (2.8, 0, "inOutCubic"), wave=(1.6, 9, starts[k], 0))}
        howl[f"Jaw{k}"] = {"rx": keys((0, 0), (.6 + d, 0, "linear"), (.8 + d, -30, "outBack"), (2.1 + d * .5, -26, "linear"), (2.4 + d * .5, 0, "inQuad"), (2.8, 0, "linear"))}
    c.anim("Howl", 2.8, anims.merge(howl, tail(5)), False, {.8: "Roar", 2.4: "Recover"})
    return c
