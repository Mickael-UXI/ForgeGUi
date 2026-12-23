"""Vaqueiro Encourado: leather outfit of the cowboys of the caatinga, made to be worn by an R6 character. Style: clean low poly with painted folds.
Lesson: an outfit is six shells, named after the limbs, a little larger than the body. One accent color repeated five times ties it together."""
from blender_runtime.forgekit import *

HIDE, HIDE2, HIDE3, SEAM = "#b8682e", "#96501f", "#d08a48", "#ffd98a"
SHIRT, SHIRT2, PANTS, PANTS2 = "#efe3cc", "#d9c7a6", "#4a3a52", "#372a40"
ACCENT, METAL, SKIN, INK = "#ff4b3a", "#ffc83a", "#c98a5e", "#1a1220"
FRONT_, BACK_, RIGHT = np.array([0, 0, -1.]), np.array([0, 0, 1.]), np.array([1., 0, 0])


def shell(center, size, color, bevel=.1, taper=(1., 1.)):
    return box(center, size, bevel=bevel, taper=taper, color=color, kind="plain")


def fold(p, n, w, h, turn=0., color=HIDE2):
    """Painted wrinkle: a thin dark wedge lying on the cloth. Three or four per limb, all pointing to the joint that bends."""
    a = math.radians(turn)
    o = [(-w / 2, .03), (0, h / 2), (w / 2, .05), (w * .1, -h * .1)]
    return plate([(x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)) for x, y in o], p, n, thick=.03, inset=.95, color=color, kind="plain")


def lace(p, n, w, h, rows=3, color=ACCENT):
    """Crossed cord through metal eyelets."""
    p, n = np.asarray(p, float), unit(n)
    s = unit(np.cross(UP, n))
    m = []
    for i in range(rows + 1):
        y = h * (i / rows - .5)
        for k in (-1, 1):
            e = p + s * k * w / 2 + UP * y
            m.append(ring(e, n, .055, .025, 8, 4, METAL, "metal"))
            if i < rows:
                m.append(tube([e + n * .03, p + UP * (y + h / rows / 2) + n * (.09 if k > 0 else .05), p - s * k * w / 2 + UP * (y + h / rows) + n * .03], [.03] * 3, 5, 3, color, "plain"))
    return join(m)


def stitch(points, normal, color=SEAM, gap=.16):
    """Dashed seam."""
    out, n = [], unit(normal)
    for a, b in zip(points, points[1:]):
        a, b = np.asarray(a, float), np.asarray(b, float)
        L = np.linalg.norm(b - a)
        for i in range(int(L / gap)):
            q = a + (b - a) * ((i + .5) * gap / L)
            out.append(box(q + n * .012, (.035, .09, .03), frame(n, b - a), bevel=0, color=color, kind="plain"))
    return join(out)


def build():
    c = Creature("Vaqueiro", smooth=30)
    c.mannequin = [box((0, 3, 0), (2, 2, 1), bevel=.05, color="#8b8fa0", kind="plain"), *[box((s * 1.5, 3, 0), (1, 2, 1), bevel=.05, color="#8b8fa0", kind="plain") for s in (1, -1)],
                   *[box((s * .5, 1, 0), (1, 2, 1), bevel=.05, color="#8b8fa0", kind="plain") for s in (1, -1)], blob((0, 4.6, 0), (.6, .6, .6), 3, SKIN, "plain", 3.4)]

    # ---- jacket: open V, shirt below, laced chest, stitched yoke
    t = [shell((0, 3.0, 0), (2.14, 2.06, 1.16), HIDE, .12, (1.03, 1.03)), plate([(-.42, 1.0), (0, -.35), (.42, 1.0)], (0, 3.0, -.6), FRONT_, thick=.05, inset=.98, color=SHIRT, kind="plain"),
         plate([(-.16, .98), (0, .45), (.16, .98)], (0, 3.0, -.63), FRONT_, thick=.04, inset=.96, color=SKIN, kind="plain")]
    for s in (1, -1):
        t += [plate([(-.09, 1.02), (.2, 1.02), (.14, .1), (-.1, -.42), (-.2, -.3)][::s], (s * .42 - s * .06, 3.0, -.64), FRONT_, thick=.07, inset=.9, color=HIDE3, kind="plain") if s > 0 else plate([(.09, 1.02), (-.2, 1.02), (-.14, .1), (.1, -.42), (.2, -.3)][::-1], (-.36, 3.0, -.64), FRONT_, thick=.07, inset=.9, color=HIDE3, kind="plain"),
              shell((s * .62, 3.95, 0), (.98, .22, 1.24), HIDE3, .09), stitch([(s * .2, 3.8, -.64), (s * 1.05, 3.8, -.64)], FRONT_), stitch([(s * .2, 3.8, .64), (s * 1.05, 3.8, .64)], BACK_),
              *[fold((s * x, y, -.6), FRONT_, .7, .2, s * r) for x, y, r in ((.75, 3.35, 24), (.7, 2.95, 14), (.78, 2.62, -8))], *[fold((s * x, y, .6), BACK_, .8, .22, -s * r) for x, y, r in ((.6, 3.3, 30), (.55, 2.9, 18))],
              # flower tooled in the leather, the mark of the craft
              *[plate([(0, 0), (.09, .1), (0, .24), (-.09, .1)], (s * .74, 3.28, -.62), FRONT_, (math.sin(a), math.cos(a), 0), .06, .8, HIDE3 if k % 2 else ACCENT, "plain") for k, a in enumerate(np.arange(6) * math.tau / 6)], plate(ngon(8, .07), (s * .74, 3.28, -.66), FRONT_, thick=.05, inset=.8, color=METAL, kind="metal")]
    t += [lace((0, 2.66, -.63), FRONT_, .34, .62, 3), shell((0, 2.02, 0), (2.2, .26, 1.24), "#4c2b16", .06), plate(ngon(8, .24), (0, 2.02, -.63), FRONT_, thick=.12, inset=.82, color=METAL, kind="metal"), plate([(math.sin(math.pi * i / 5) * (.15 if i % 2 == 0 else .065), math.cos(math.pi * i / 5) * (.15 if i % 2 == 0 else .065)) for i in range(10)][::-1], (0, 2.02, -.7), FRONT_, thick=.05, inset=.8, color=ACCENT, kind="plain"),
          *[ring((1.16, 1.62, -.1), (1, .1, 0), r, .055, 16, 6, SEAM, "plain") for r in (.3, .36, .42)]]
    c.piece("Torso", (0, 3, 0), None, *t)

    # ---- head: folded brim, chin cord, bandana up to the nose
    P = [(math.cos(a), math.sin(a)) for a in np.linspace(0, math.tau, 21)[:-1]]
    lift = lambda x: .5 * max(0, abs(x) - .5) ** 1.3            # the sides of the brim curl up, the crown is pinched along the middle
    brim = lathe([(0, 4.98), (.6, 4.98), (.9, 4.98), (1.2, 4.98), (1.24, 5.02), (1.2, 5.06), (.9, 5.06), (.6, 5.06), (0, 5.06)], 24, color=lambda t, a: HIDE2 if t < .4 else HIDE)
    brim.v[:, 1] += [lift(x) for x in brim.v[:, 0]]
    crown = lathe([(0, 5.0), (.74, 5.0), (.71, 5.3), (.62, 5.62), (.5, 5.72), (.25, 5.74), (0, 5.74)], 20, color=HIDE)
    crown.v[:, 1] -= [.22 * math.exp(-(x / .2) ** 2) * (y > 5.5) for x, y in crown.v[:, :2]]
    band_ = ring((0, 5.13, 0), UP, .73, .06, 20, 5, ACCENT, "plain", .12)
    cloth = tube([(0, 3.98, 0), (0, 4.2, -.02), (0, 4.42, -.03), (0, 4.56, -.03)], [.78, .7, .67, .64], 16, 6, ACCENT, "plain", caps=(False, False))
    tip = plate([(-.52, .3), (0, -.5), (.52, .3)], (0, 4.12, -.72), (0, .12, -1), thick=.06, inset=.96, color="#e03a2b", kind="plain")
    dots = [plate(ngon(6, .045), (x, y, -.76 + abs(x) * .06), (0, .12, -1), thick=.04, inset=.8, color="#fff1d6", kind="plain") for x, y in ((-.25, 4.28), (.25, 4.28), (0, 4.1), (0, 4.36), (-.12, 3.9), (.12, 3.9))]
    eyes = [plate([(-.12, -.05), (.1, -.09), (.13, .04), (-.1, .08)] if s > 0 else [(-.13, .04), (-.1, -.09), (.12, -.05), (.1, .08)], (s * .24, 4.74, -.62), FRONT_, thick=.05, inset=.9, color=INK, kind="plain") for s in (1, -1)]
    c.piece("Head", (0, 4.0, 0), "Torso", brim, crown, band_, cloth, tip, *dots, *eyes, *[stitch([(x0 * 1.06, 5.1 + lift(x0 * 1.06), z0 * 1.06), (x1 * 1.06, 5.1 + lift(x1 * 1.06), z1 * 1.06)], UP) for (x0, z0), (x1, z1) in zip(P, P[1:] + P[:1])],
            *[tube([(s * .66, 5.0, -.1), (s * .7, 4.4, -.3), (s * .2, 3.96, -.62)], [.025] * 3, 5, 5, SEAM, "plain") for s in (1, -1)])

    # ---- sleeve with shoulder cap, laced bracer, open-finger glove
    x = 1.5
    arm = [shell((x + .02, 3.42, 0), (1.12, 1.24, 1.12), HIDE, .12, (1.02, 1.02)), shell((x + .06, 3.98, 0), (1.2, .2, 1.2), HIDE3, .09), plate([(-.5, .3), (-.34, -.3), (0, -.48), (.34, -.3), (.5, .3)], (x + .6, 3.72, 0), RIGHT, thick=.1, inset=.9, color=HIDE3, kind="plain"),
           stitch([(x + .66, 3.98, -.42), (x + .66, 3.42, -.28), (x + .66, 3.28, 0), (x + .66, 3.42, .28), (x + .66, 3.98, .42)], RIGHT),
           *[fold((x + d, y, -.57), FRONT_, .8, .2, r) for d, y, r in ((0, 3.4, 20), (.1, 3.12, 8))], *[fold((x + d, y, .57), BACK_, .8, .2, -r) for d, y, r in ((0, 3.42, 24), (.05, 3.1, 10))], fold((x + .58, 3.1, 0), RIGHT, .7, .2, 12),
           shell((x + .02, 2.56, 0), (1.18, .52, 1.18), "#5e3418", .07, (1.03, 1.03)), *[shell((x + .02, y, 0), (1.24, .08, 1.24), METAL, .03) for y in (2.33, 2.8)], lace((x + .02, 2.56, -.6), FRONT_, .6, .3, 2), lace((x + .62, 2.56, 0), RIGHT, .6, .3, 2), lace((x + .02, 2.56, .6), BACK_, .6, .3, 2),
           shell((x, 2.14, 0), (1.06, .34, 1.06), "#5e3418", .1), plate(ngon(4, .14), (x + .02, 2.14, -.55), FRONT_, thick=.06, inset=.8, color=ACCENT, kind="plain")]
    c.piece("Right Arm", (1.5, 3, 0), "Torso", *arm)

    # ---- leg: trousers, open leather chap with fringe, wrapped boot
    x = .5
    leg = [shell((x, 1.12, 0), (1.04, 1.76, 1.06), PANTS, .08), *[fold((x + d, y, -.54), FRONT_, .7, .2, r, PANTS2) for d, y, r in ((0, 1.62, -16), (0, 1.36, 10))], *[fold((x, y, .54), BACK_, .7, .2, r, PANTS2) for y, r in ((1.6, 18), (1.3, -12))],
           shell((x + .28, 1.1, 0), (.58, 1.62, 1.18), HIDE, .08), stitch([(x + .06, 1.82, -.6), (x + .06, .42, -.6)], FRONT_), stitch([(x + .06, 1.82, .6), (x + .06, .42, .6)], BACK_),
           *[leaf((x + .56, 1.75 - .17 * i, .34), (.35, -.8, .25), RIGHT, .34, .13, .04, 0, .1, HIDE3 if i % 2 else HIDE2, kind="plain", shape=LEAF_LOW) for i in range(8)],
           fold((x + .58, 1.3, -.1), RIGHT, .6, .2, 14), shell((x, .3, -.03), (1.12, .6, 1.2), "#5e3418", .1), shell((x, .08, -.1), (1.16, .16, 1.34), "#3a2010", .05), *[shell((x, .24 + .16 * i, -.02), (1.18, .07, 1.24), HIDE3, .03) for i in range(3)], shell((x, .62, -.02), (1.2, .1, 1.26), ACCENT, .04),
           ring((x, .3, .72), RIGHT, .12, .035, 10, 5, METAL, "metal")]
    c.piece("Right Leg", (.5, 1, 0), "Torso", *leg)
    c.mirror("Right Arm", "Right Leg")
    c.unstick().finish(floor=.82, top=1.06, grain=.015)
    return c
