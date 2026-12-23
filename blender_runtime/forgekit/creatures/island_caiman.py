"""Ilha Jacare: a caiman the size of an island, forest on the back, docks along the spine. Style: realistic scale, storm light.
Map pieces are ordinary pieces, so the island breathes, blinks and turns its head."""
from blender_runtime.forgekit import *

ROCK, ROCK2, ROCK3, SKIN = "#5d6b62", "#76857a", "#3f4a45", "#38463d"
MOSS, MOSS2, EARTH = "#3f6b3a", "#5c8a45", "#4a3d2c"
TREE, TREE2, TREE3, BARK = "#23513a", "#2f6b46", "#4c8a58", "#3d2f24"
WOOD, WOOD2, LAMP, CLOTH, EYE, FOAM = "#7a5534", "#5b3d26", "#ff9a3a", "#8e1f1c", "#ffb42a", "#dff3f2"


def scutes(skin, count, size, where, gap, seed, moss=.45, flat=.55):
    """Irregular stone plates set apart like cracked mud. Higher ones carry moss."""
    rng, m = np.random.default_rng(seed), skin.mesh
    tri = np.array([(q[0], q[i], q[i + 1]) for q in m.f for i in range(1, len(q) - 1)])
    A = m.v[tri]
    n = np.cross(A[:, 1] - A[:, 0], A[:, 2] - A[:, 0])
    area = np.linalg.norm(n, axis=1)
    out, used = [], []
    for i in rng.choice(len(tri), count * 40, p=area / area.sum()):
        if len(out) >= count:
            break
        a, b = math.sqrt(rng.random()), rng.random()
        p, nn = A[i, 0] * (1 - a) + A[i, 1] * a * (1 - b) + A[i, 2] * a * b, unit(n[i])
        s = size(p) if callable(size) else size
        if not where(p, nn) or any(np.linalg.norm(p - q) < (s + r) * gap for q, r in used):
            continue
        used.append((p, s))
        k = rng.integers(5, 8)
        o = [(math.cos(2 * math.pi * (j + rng.uniform(-.22, .22)) / k) * s * rng.uniform(.82, 1.08), math.sin(2 * math.pi * (j + rng.uniform(-.22, .22)) / k) * s * rng.uniform(.82, 1.08)) for j in range(k)]
        green = np.clip(nn[1] * moss + rng.uniform(-.2, .15), 0, .8)
        out.append(plate(o, p, nn, (0, 0, -1), s * flat, .72, mix(mix(ROCK, ROCK2, rng.random()), MOSS, green), "plain", 1.1))
    return join(out)


def tree(at, height, seed):
    """Old swamp tree: leaning trunk, flat cloud canopies, curtains of hanging moss."""
    rng, b = np.random.default_rng(seed), np.asarray(at, float)
    lean = np.array([rng.uniform(-.2, .2), 0, rng.uniform(-.2, .2)]) * height
    m = [tube([b - UP * 1.5, b + UP * height * .4 + lean * .3, b + UP * height * .8 + lean], [height * .075, height * .05, height * .03], 6, 6, BARK, "plain")]
    for i in range(5):
        a, h = rng.uniform(0, 6.28), rng.uniform(.52, 1.0)
        r = height * (.36 - .22 * (h - .5))
        c = b + UP * height * h + lean * h + np.array([math.cos(a), 0, math.sin(a)]) * r * (.9 if i else 0)
        m.append(blob(c, (r, r * .42, r), 2, [TREE, TREE2, TREE3][min(2, int(h * 3.2 - 1.2))], "plain"))
        for j in range(6):
            q = a + j * 1.05
            e = c + np.array([math.cos(q) * r * .86, -r * .12, math.sin(q) * r * .86])
            m.append(leaf(e, (0, -1, 0), (math.cos(q), 0, math.sin(q)), height * rng.uniform(.16, .34), r * .42, .08, .15, .02, TREE2, tip=TREE, kind="plain", shape=LEAF_LOW))
    return m


def dock(points, width, lamps, seed=0):
    """Plank walk with posts and rope rails; lanterns on every other post."""
    rng, P = np.random.default_rng(seed), np.asarray(points, float)
    n = max(4, int(sum(np.linalg.norm(np.diff(P, axis=0), axis=1)) / 1.35))
    Q, m, lit = spline(P, n), [], []
    for i in range(n - 1):
        d = unit(Q[i + 1] - Q[i])
        flat_ = unit(np.array([d[0], 0, d[2]]))
        R = np.stack([np.cross(UP, flat_) * -1, UP, -flat_], 1)
        m.append(box(Q[i], (width * rng.uniform(.94, 1.06), .3, 1.15), R @ rot(0, rng.uniform(-3, 3), rng.uniform(-2, 2)), bevel=0, color=mix(WOOD, WOOD2, rng.random())))
        if i % 4 == 0:
            for s in (1, -1):
                p = Q[i] + R[:, 0] * s * width * .5
                m.append(box(p - UP * 1.2, (.42, 5.6, .42), R, bevel=0, color=WOOD2))
                if (i // 4 + (s > 0)) % 2 == 0 and lamps:
                    lit.append(box(p + UP * 2.0, (.62, .85, .62), R, bevel=0, color=LAMP, kind="glow"))
                    m.append(box(p + UP * 2.6, (.95, .2, .95), R, bevel=0, taper=(.4, .4), color=ROCK3))
            for s in (1, -1):
                if i + 4 < n:
                    a, b = Q[i] + R[:, 0] * s * width * .5 + UP * 1.2, Q[i + 4] + R[:, 0] * s * width * .5 + UP * 1.2
                    m.append(tube([a, (a + b) / 2 - UP * .35, b], [.09] * 3, 4, 4, WOOD, "plain"))
    return m + lit


def build():
    c = Creature("IlhaJacare", smooth=24)
    # ---- body: flat back to walk on, flanks under water
    spine = tube([(0, -1.5, 40), (0, 0, 24), (0, .8, 4), (0, .2, -18), (0, 0, -30)], [(7, 5), (15, 7.5), (19.5, 9), (15, 7.5), (9, 6)], 22, 26, SKIN, "plain", square=2.5)
    skin = Skin(spine)
    ground = spine.copy().paint(lambda p, k: mix(MOSS, MOSS2, (math.sin(p[0] * .7) + math.sin(p[2] * .5)) * .25 + .4) if p[1] > 6.2 else SKIN)
    plates = scutes(skin, 150, lambda p: 2.7 + .5 * math.sin(p[2]), lambda p, n: -1.5 < p[1] < 7.6 and n[1] < .95, .84, 4)
    ridge = [plate([(-1.5, 0), (1.5, 0), (.5, 3.0 - abs(z) * .03), (-.3, 3.4 - abs(z) * .03)], (s * (7.5 - abs(z - 4) * .1), skin.outer((s * 7.5, 0, z), (0, 1, 0))[0][1] + .2, z), (s, .1, 0), thick=1.5, inset=.7, color=mix(ROCK2, MOSS, .3), kind="plain")
             for s in (1, -1) for z in range(16, 38, 4)]
    top = lambda x, z: skin.outer((x, 0, z), (0, 1, 0))[0] + UP * .2
    rocks = [blob(top(x, z), (r, r * .8, r * .9), 2, mix(ROCK, MOSS, .35), "plain") for x, z, r in ((9, -14, 2.2), (-11, -10, 1.8), (12, 14, 2.4), (-13, 12, 1.7), (3, 20, 1.5), (-8, 22, 2.0))]
    bush = scatter(skin, 120, lambda p, n: p[1] > 6.6 and n[1] > .7, lambda p, n: (math.sin(p[2] * 3), .2, math.cos(p[0] * 3)), 2.4, 1.5, 1.4, [MOSS, MOSS2, TREE2], "#7fae5a", 1.5, 6, kind="plain", shape=LEAF_LOW)
    c.piece("Body", (0, 0, 0), None, ground, plates, *ridge, *rocks, bush)
    # the forest is one mass, tall in the middle and open near the neck, so the outline reads from far away
    spots = [(0, 10, 27), (-7, 5, 24), (7, 6, 25), (-2, 0, 21), (5, -3, 17), (-9, -2, 18), (10, 1, 17), (-5, 16, 22), (6, 17, 20), (0, 23, 16), (-11, 12, 17), (12, 11, 15)]
    trees = [tree(top(x, z), h, i) for i, (x, z, h) in enumerate(spots)]
    for g in range(3):
        c.piece(f"Forest{g + 1}", (0, 6, 8), "Body", *[m for t in trees[g::3] for m in t])
    walk = [top(-19.5, 16) * (1, 0, 1) + UP * 2.5, top(-15, 9) + UP * 1.2, top(-14, 0) + UP * 1.0, top(-9, -9) + UP * 1.0, top(-2, -15) + UP * 1.0, top(3, -24) + UP * 1.4]
    pier = [(-19.5, 2.4, 16), (-26, 1.9, 20), (-33, 1.7, 21)]
    banners = [plate([(-.8, 0), (.8, 0), (.8, -2.6), (0, -3.3), (-.8, -2.6)], top(x, z) + UP * 5.2, (-.8, 0, -.6), thick=.12, inset=.95, color=CLOTH, kind="plain") for x, z in ((-11.5, -8), (-5, -14.5), (1.4, -22))]
    poles = [tube([top(x, z) - UP, top(x, z) + UP * 5.8], [.16, .14], 5, 3, WOOD2, "plain") for x, z in ((-11.5, -7.8), (-5, -14.3), (1.4, -21.8))]
    c.piece("Docks", (0, 2, 0), "Body", *dock(walk, 4.2, True, 1), *dock(pier, 3.4, True, 2), *banners, *poles)
    falls = []
    for x, z, w in ((-18.6, -4, 2.2), (-13.6, -19, 1.7)):
        a = top(x * .82, z)
        falls += [tube([a, (x * .97, a[1] - .8, z), (x * 1.08, 3.0, z), (x * 1.12, -.2, z)], [(w * .5, .22), (w * .5, .25), (w * .62, .25), (w * .8, .3)], 6, 9, FOAM, "wing"), *[blob((x * 1.12 + math.cos(q) * w * .6, .1, z + math.sin(q) * w * .6), (w * .45, .5, w * .45), 2, FOAM, "wing") for q in range(0, 6, 1)]]
    c.piece("Falls", (0, 2, 0), "Body", *falls)

    # ---- head: long and low, one lit eye toward the visitor
    neck = tube([(0, 0, -26), (0, 1.2, -36), (0, 2.4, -44)], [(9.5, 6), (8.4, 5.6), (7.4, 4.8)], 16, 8, SKIN, "plain", square=2.4)
    skull = tube([(0, 2.6, -41), (0, 3.0, -48), (0, 2.0, -58), (0, 1.8, -70), (0, 1.9, -75)], [(7.2, 4.4), (7.0, 4.0), (4.6, 2.3), (3.9, 1.7), (3.9, 1.8)], 16, 18, SKIN, "plain", square=2.6)
    hs = Skin(join([neck, skull]))
    c.piece("Neck", (0, 0, -27), "Body", neck, scutes(Skin(neck), 46, 2.0, lambda p, n: p[1] > -1.2, .84, 7))
    lids = []
    for s in (1, -1):
        lids += [blob((s * 4.6, 6.6, -49), (2.1, 1.9, 2.9), 3, ROCK3, "plain"), blob((s * 5.75, 6.75, -49.4), (1.15, 1.15, 1.5), 3, EYE, "glow"), box((s * 6.85, 6.75, -49.6), (.35, 1.7, .5), rot(0, 0, s * -8), bevel=0, color="#120d08"),
                 tube([(s * 5.2, 7.3, -46.6), (s * 6.6, 8.2, -49), (s * 5.4, 7.5, -52)], [.6, .85, .5], 6, 8, ROCK2, "plain"), blob((s * 1.7, 3.6, -73.6), (1.1, .8, 1.3), 2, ROCK3, "plain")]
        lids += [crystal((s * (3.9 + .32 * math.sin(i * 1.2)), .75, -73 + i * 2.05), (s * .22, -1, 0), 2.3 if i % 3 == 0 else 1.5, .5, 5, .15, "#d8d2b8", seed=i) for i in range(11)]
    c.piece("Head", (0, 2, -42), "Neck", skull, scutes(Skin(skull), 90, lambda p: 1.5 + max(0, (-46 - p[2]) * -.02), lambda p, n: p[1] > .8 and not (abs(p[0]) > 3 and -53 < p[2] < -45.5 and p[1] > 4), .82, 9, .3), *lids)
    c.piece("Jaw", (0, .4, -44), "Head", tube([(0, -.2, -44), (0, -.4, -58), (0, -.2, -73)], [(5.8, 1.6), (3.9, 1.2), (3.3, 1.1)], 12, 9, mix(SKIN, ROCK2, .3), "plain", square=2.6))
    # ---- limbs and tail
    for name, x, z, turn in (("RightFront", 17, -13, -28), ("RightBack", 18, 17, 24)):
        F = rot(0, turn, 0)
        q = lambda a, b, d: np.array([x, 1.2, z]) + F @ np.array([a, b, d], float)
        arm = tube([q(-3, 1, 0), q(6, .8, -1.5), q(13, -.4, -5), q(17, -1.0, -10)], [(4.2, 3.2), (4.2, 2.7), (3.6, 1.9), (3.0, 1.1)], 12, 11, SKIN, "plain", square=2.5)
        c.piece(name, (x, 1.2, z), "Body", arm, scutes(Skin(arm), 40, 1.7, lambda p, n: p[1] > -.8, .84, 11, .3), claws(q(17.5, -.6, -11), F @ np.array([.35, -.1, -1.]), F @ np.array([4.5, 0, 1.6]), 4, 3.4, .7, "#c9c2a6", .25))
    c.mirror("RightFront", "RightBack")
    P = [(0, -1.4, 36), (1, -.6, 46), (5, -.2, 57), (12, -.4, 66), (20, -1.0, 71)]
    for i, (name, par) in enumerate((("Tail", "Body"), ("Tail2", "Tail"))):
        a = spline(P, 13)[i * 6:i * 6 + 7]
        t = tube(a, [6.4 - .55 * (i * 6 + j) for j in range(7)] if i == 0 else [max(.6, 3.1 - .42 * j) for j in range(7)], 12, 9, SKIN, "plain", square=2.4)
        fins = [plate([(-1.4, 0), (1.4, 0), (.7, 2.6 - .8 * i), (-.4, 3.0 - .8 * i)], a[j] + UP * (4.4 - .42 * (i * 6 + j) if i == 0 else max(.8, 2.0 - .25 * j)), np.cross(UP, a[min(j + 1, 6)] - a[max(j - 1, 0)]), thick=1.0, inset=.7, color=mix(ROCK2, MOSS, .25), kind="plain") for j in range(1, 7)]
        c.piece(name, a[0], par, t, *fins, scutes(Skin(t), 40 - 14 * i, 1.7 - .6 * i, lambda p, n: p[1] > -1.6, .84, 13 + i, .3))
    c.finish(floor=.7, top=1.1, grain=.05)
    c.anim("Idle", 9.0, {"Body": {"y": wave(.7, 1)}, "Neck": {"ry": wave(3, 1, .1), "rx": wave(1.4, 1, .2)}, "Head": {"ry": wave(5, 1, 0), "rx": wave(1.6, 1, .1)}, "Jaw": {"rx": wave(1.5, 1, .3, -1.5)},
                         "Tail": {"ry": wave(5, 1, -.1)}, "Tail2": {"ry": wave(9, 1, -.25)}, "RightFront": {"ry": wave(3, 1), "rz": wave(1.5, 1, .2)}, "LeftFront": {"ry": wave(-3, 1), "rz": wave(-1.5, 1, .2)}})
    return c
