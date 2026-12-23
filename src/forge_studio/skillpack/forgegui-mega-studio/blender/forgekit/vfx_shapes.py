"""Shapes of the effects. Each one fits a unit cube, so the game only sets size, color and position.
Shapes that must rotate around their base, or that overlap as a family, keep their own origin (fit=False)."""
from __future__ import annotations
import math
import numpy as np
from .geo import (FRONT, UP, Mesh, blob, box, crystal, frame, horn, join, leaf, ngon, plate, ring, spline, tube, unit)
from .surface import ribbon

SHAPES = {}


def shape(fit=True):
    def deco(fn):
        SHAPES[fn.__name__] = (fn, fit)
        return fn
    return deco


def all_shapes():
    out = {}
    for name, (fn, fit) in SHAPES.items():
        m = fn()
        if fit:
            lo, hi = m.v.min(0), m.v.max(0)
            m.v = (m.v - (lo + hi) / 2) / np.maximum(hi - lo, 1e-6)
        out[name] = m
    return out


def slab(outline, z=.5):
    """Flat drawing with thickness, in the XY plane, facing the viewer on both sides. Star-shaped around its center."""
    O = np.asarray(outline, float)
    n, mid = len(O), O.mean(0)
    v = [(x, y, s * z) for s in (-1, 1) for x, y in O] + [(*mid, -z), (*mid, z)]
    f = []
    for i in range(n):
        j = (i + 1) % n
        f += [(2 * n, j, i), (2 * n + 1, i + n, j + n), (i, j, j + n, i + n)]
    return Mesh(v, f, "#fff", "plain")


def strip(inner, outer, z=.5, closed=True):
    """Band between two outlines with the same number of points."""
    a, b = np.asarray(inner, float), np.asarray(outer, float)
    n = len(a)
    v = [(x, y, s * z) for s in (-1, 1) for P in (a, b) for x, y in P]
    f, at = [], lambda s, o, i: s * 2 * n + o * n + i % n
    for i in range(n if closed else n - 1):
        j = i + 1
        f += [(at(0, 0, i), at(0, 1, i), at(0, 1, j), at(0, 0, j)), (at(1, 0, i), at(1, 0, j), at(1, 1, j), at(1, 1, i)),
              (at(0, 1, i), at(1, 1, i), at(1, 1, j), at(0, 1, j)), (at(0, 0, i), at(0, 0, j), at(1, 0, j), at(1, 0, i))]
    if not closed:
        f += [(at(0, 0, 0), at(1, 0, 0), at(1, 1, 0), at(0, 1, 0)), (at(0, 0, n - 1), at(0, 1, n - 1), at(1, 1, n - 1), at(1, 0, n - 1))]
    m = Mesh(v, f, "#fff", "plain")
    q = m.f[0]
    if np.cross(m.v[q[1]] - m.v[q[0]], m.v[q[2]] - m.v[q[0]])[2] > 0:
        m.f = [x[::-1] for x in m.f]
    return m


def flat(m):
    """XY drawing laid on the ground."""
    return m.move(R=np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], float))


def circle(r, n=48):
    return [(math.cos(2 * math.pi * i / n) * r, math.sin(2 * math.pi * i / n) * r) for i in range(n)]


@shape()
def Petal():
    return leaf((0, 0, .5), (0, 0, -1), UP, 1, .8, .05, .35, .3, "#fff", kind="plain", shape=((0, .3), (.45, 1.), (.82, .7)))


@shape()
def Star():
    return slab([(math.cos(math.pi * i / 4) * (1 if i % 2 == 0 else .13), math.sin(math.pi * i / 4) * (1 if i % 2 == 0 else .13)) for i in range(8)])


@shape()
def Ring():
    return ring((0, 0, 0), UP, 1, .02, 56, 4, "#fff", "plain")


@shape()
def Circle():
    """Ground seal: three rims, sun rays, small lozenges."""
    m = [strip(circle(.965), circle(1.)), strip(circle(.83), circle(.85)), strip(circle(.4), circle(.43))]
    for i in range(16):
        a = 2 * math.pi * i / 16
        c, s = math.cos(a), math.sin(a)
        R = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
        long = i % 2 == 0
        m.append(slab([(.45, -.012), (.82 if long else .66, -.004), (.82 if long else .66, .004), (.45, .012)]).move(R=R))
        m.append(slab([(.875, 0), (.905, -.03), (.94, 0), (.905, .03)]).move(R=R) if long else slab([(.7, 0), (.74, -.035), (.8, 0), (.74, .035)]).move(R=R))
    m += [strip([(x * .9, y * .9) for x, y in ngon(8, .3, q)], ngon(8, .3, q)) for q in (0, 22.5)]
    return flat(join(m))


@shape()
def Helix():
    n = 54
    k = np.linspace(0, 1, n)
    a = k * 2 * math.pi * 2.25
    P = np.stack([np.cos(a), k * 2 - 1, np.sin(a)], 1)
    N = np.stack([np.cos(a), np.zeros(n), np.sin(a)], 1)
    return ribbon(P, N, .16 * np.sin(np.pi * k) ** .6 + .004, "#fff", "plain", .03, .03)


@shape()
def Beam():
    return crystal((0, 0, 0), UP, 1, .5, 5, .12, "#fff", seed=1)


@shape()
def Shard():
    return crystal((0, 0, 0), UP, 1, .5, 5, .3, "#fff", seed=4)


@shape(False)
def Spike():
    """Grows out of the ground: origin at the base."""
    return crystal((0, -.06, 0), UP, 1.06, .5, 5, .07, "#fff", seed=6)


@shape()
def Drop():
    return tube([(0, 0, 0), (0, .35, 0), (0, .7, 0), (0, 1, 0)], [.3, .42, .2, .02], 7, 7, "#fff", "plain")


@shape()
def Ember():
    return crystal((0, 0, 0), UP, 1, .5, 4, .35, "#fff", seed=2)


@shape()
def Chip():
    return box((0, 0, 0), (1, 1, 1), bevel=0, taper=(.8, .9))


@shape()
def Cloud():
    """Scroll cloud: soft lobes with a curl carved in front."""
    m = [blob(p, r, 2, "#fff", "plain") for p, r in (((0, .3, 0), (.75, .55, .5)), ((-.7, .12, .02), (.55, .4, .42)), ((.72, .15, 0), (.6, .45, .42)), ((1.25, 0, .05), (.35, .25, .3)), ((-1.2, 0, .05), (.35, .22, .3)))]
    for x, s in ((-.55, 1), (.62, -1)):
        a = np.linspace(0, 1.6 * 2 * math.pi, 16)
        r = np.linspace(.36, .06, 16)
        m.append(tube([(x + s * math.cos(q) * w, .22 + math.sin(q) * w, -.46) for q, w in zip(a, r)], [.075] * 15 + [.03], 5, 24, "#fff", "plain"))
    return join(m)


@shape(False)
def LotusPetal():
    """Base at the origin, tip up, hollow side facing outward (-z)."""
    n, W = 7, []
    for i in range(n):
        t = i / (n - 1)
        w = .5 * math.sin(math.pi * min(1, .16 + t * .84)) ** .75 if i < n - 1 else 0
        W.append((t, w, -.5 * (t - .35) ** 2 + .06))
    v, f = [], []
    for t, w, z in W:
        for x, d in ((-1, .16), (-.5, .03), (0, 0), (.5, .03), (1, .16)):
            v += [(x * w, t, z - d * w * 2)]
        for x, d in ((1, .16), (.5, .03), (0, 0), (-.5, .03), (-1, .16)):
            v += [(x * w, t, z - d * w * 2 + .06 * (1 - abs(x) * .8))]
    for i in range(n - 1):
        for j in range(10):
            a, b = i * 10 + j, i * 10 + (j + 1) % 10
            f.append((a, b, b + 10, a + 10))
    f += [tuple(range(10))[::-1], tuple(range((n - 1) * 10, n * 10))]
    m = Mesh(v, f, "#fff", "plain")
    m.f = [q[::-1] for q in m.f]
    return m


@shape()
def Trunk():
    m = [tube([(0, 0, 0), (.25, 1.4, 0), (-.15, 2.9, .1), (.1, 4.2, 0)], [.85, .55, .5, .42], 9, 12, "#fff", "plain")]
    for i in range(6):
        a = i * math.pi / 3 + .3
        m.append(horn([(math.cos(a) * .4, .5, math.sin(a) * .4), (math.cos(a) * 1.1, .12, math.sin(a) * 1.1), (math.cos(a) * 1.9, -.12, math.sin(a) * 1.9)], .4, 6, "#fff"))
        m.append(horn([(0, 3.7 + .1 * i, 0), (math.cos(a) * 1.2, 4.9, math.sin(a) * 1.2), (math.cos(a) * 2.3, 5.9 + .3 * (i % 2), math.sin(a) * 2.1)], .34, 6, "#fff"))
    return join(m)


def _canopy(shift, scale, top):
    rng, m = np.random.default_rng(11), []
    for i in range(46):
        y = 1 - 1.55 * (i + .5) / 46
        a, r = i * 2.39996, math.sqrt(max(0, 1 - max(y, 0) ** 2)) * (1 if y > 0 else 1 + y * .5)
        p = np.array([math.cos(a) * r, y * .72, math.sin(a) * r])
        s = .3 * rng.uniform(.8, 1.15)
        if y < top - rng.uniform(0, .25):
            continue
        m.append(blob(p + np.asarray(shift) * s, np.array([1, .82, 1]) * s * scale, 2, "#fff", "plain"))
    return join(m)


@shape()
def CanopyDark():
    return _canopy((0, 0, 0), 1., -2)


@shape()
def CanopyMid():
    return _canopy((-.12, .28, -.2), .93, -.45)


@shape()
def CanopyLight():
    return _canopy((-.24, .52, -.34), .74, .2)


@shape(False)
def Crescent():
    """Swing in the XZ plane around the origin; the edge leads and the tail breaks into strokes."""
    n, m = 22, []
    a = np.radians(np.linspace(-78, 78, n))
    lead = np.linspace(0, 1, n)
    w = .2 * np.sin(np.pi * lead) ** .8 * (.35 + .65 * lead) + .002
    out = [(math.sin(q) * .5, math.cos(q) * .5) for q in a]
    m.append(strip([(math.sin(q) * (.5 - x), math.cos(q) * (.5 - x)) for q, x in zip(a, w)], out, closed=False))
    for r, a0, a1, t in ((.285, -58, 34, .02), (.245, -34, 46, .014), (.325, -76, 4, .014), (.2, -20, 40, .01)):
        q = np.radians(np.linspace(a0, a1, 10))
        k = np.sin(np.linspace(0, math.pi, 10)) * t + .001
        m.append(strip([(math.sin(x) * (r - y), math.cos(x) * (r - y)) for x, y in zip(q, k)], [(math.sin(x) * (r + y), math.cos(x) * (r + y)) for x, y in zip(q, k)], closed=False))
    return join(m).move(R=np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], float))


@shape()
def Burst():
    rng = np.random.default_rng(7)
    n = 13
    return slab([(math.cos(math.pi * (i + rng.uniform(-.2, .2)) / n) * r, math.sin(math.pi * (i + rng.uniform(-.2, .2)) / n) * r)
                 for i in range(2 * n) for r in [rng.uniform(.72, 1) if i % 2 == 0 else rng.uniform(.38, .5)]])


@shape()
def TornRing():
    rng = np.random.default_rng(3)
    n, wob = 64, rng.uniform(0, 6.28, 6)
    r = lambda a, s: 1 + s * (.03 * math.sin(7 * a + wob[0]) + .025 * math.sin(13 * a + wob[1]) + .018 * math.sin(23 * a + wob[2]))
    A = [2 * math.pi * i / n for i in range(n)]
    return strip([(math.cos(a) * (r(a, 1.6) - .13 - .05 * math.sin(3 * a + wob[3])), math.sin(a) * (r(a, 1.6) - .13 - .05 * math.sin(3 * a + wob[3]))) for a in A],
                 [(math.cos(a) * r(a, 1), math.sin(a) * r(a, 1)) for a in A])


@shape()
def Splat():
    rng, m = np.random.default_rng(5), []
    o = []
    for i in range(11):
        a, l = 2 * math.pi * i / 11 + rng.uniform(-.15, .15), rng.uniform(.6, 1.)
        for da, r in ((-.26, .36), (-.075, l * .8), (0, l), (.075, l * .8)):
            o.append((math.cos(a + da) * r, math.sin(a + da) * r))
        m.append(slab(ngon(8, rng.uniform(.05, .11))).move((math.cos(a) * l * 1.22, math.sin(a) * l * 1.22, 0)))
    return join([slab(o), *m])


@shape()
def Bolt():
    P = [(0, 5), (.5, 3.9), (.05, 3.6), (.8, 2.1), (.2, 1.8), (.9, .2), (.25, 0), (.6, -1.8), (.1, -2.0), (.35, -3.6), (-.05, -3.75), (0, -5)]
    w = [.12, .22, .26, .3, .32, .34, .32, .28, .26, .2, .16, .03]
    m = [strip([(x - k, y) for (x, y), k in zip(P, w)], [(x + k, y) for (x, y), k in zip(P, w)], closed=False)]
    for a, b in (((.8, 2.1), [(1.6, 1.2), (1.4, .9), (2.2, -.3)]), ((.25, 0), [(-.7, -.7), (-.55, -1.0), (-1.4, -2.2)])):
        Q = [a, *b]
        m.append(strip([(x - .13 * (1 - i / 3.2), y) for i, (x, y) in enumerate(Q)], [(x + .13 * (1 - i / 3.2), y) for i, (x, y) in enumerate(Q)], closed=False))
    return join(m)


# ---- serpent family: one frame (front -z), three colors that overlap

@shape(False)
def SerpentBody():
    m = [tube([(0, 0, .55), (0, 0, -.55)], [(.42, .42), (.42, .42)], 10, 3, "#fff", "plain")]
    for row in range(3):
        for j in range(6):
            a = math.pi * (j + (.5 if row % 2 else 0)) / 5.5 - .1
            p = np.array([math.cos(a) * .41, math.sin(a) * .41, -.36 + row * .34])
            m.append(leaf(p, (0, 0, 1), (math.cos(a), math.sin(a), 0), .46, .3, .03, .3, .14, "#fff", kind="plain", shape=((0, .7), (.5, 1.))))
    return join(m)


@shape(False)
def SerpentBelly():
    return join([box((0, -.3, z), (.62, .3, .5), R=None, bevel=.07, taper=(1.12, .94)) for z in (-.27, .27)])


@shape(False)
def SerpentFire():
    return join([leaf((x, .36, z), (x * 1.5, .75, .75), (0, .4, -1), l, .3, .03, .3, .18, "#fff", kind="plain", shape=((0, .7), (.45, 1.))) for x, z, l in ((0, -.3, .6), (0, .1, .5), (.14, -.1, .4), (-.14, -.1, .4))])


@shape(False)
def SerpentTail():
    return join([leaf((0, 0, -.4), (x, y, 1), (0, 1, 0), 1.1 - abs(x) * .4, .34, .05, .3, .1, "#fff", kind="plain") for x, y in ((0, 0), (.45, .1), (-.45, .1), (0, .5))])


@shape(False)
def SerpentHead():
    m = [blob((0, .1, .12), (.27, .22, .28), 3, "#fff", "plain", 2.6), tube([(0, .1, 0), (0, .07, -.3), (0, .06, -.5)], [(.21, .14), (.15, .1), (.13, .085)], 10, 7, "#fff", "plain", square=2.7),
         tube([(0, 0, .5), (0, .04, .2)], [.19, .21], 10, 3, "#fff", "plain")]
    for s in (1, -1):
        m += [horn([(s * .08, .24, -.18), (s * .2, .31, -.02), (s * .3, .33, .2)], .075, 6, "#fff"), blob((s * .075, .14, -.5), (.055, .05, .06), 2, "#fff", "plain"),
              leaf((s * .24, .02, .0), (s * .9, -.1, .8), (0, 1, 0), .3, .16, .02, .3, .1, "#fff", kind="plain")]
    return join(m)


@shape(False)
def SerpentFace():
    m = [tube([(0, -.1, .1), (0, -.2, -.2), (0, -.2, -.42)], [(.19, .07), (.13, .05), (.1, .035)], 8, 6, "#fff", "plain", square=2.6)]
    for s in (1, -1):
        m += [crystal((s * (.085 + .018 * i), .0, -.5 + i * .075), (0, -1, 0), .13 if i % 2 == 0 else .08, .026, 4, .15, "#fff", seed=i) for i in range(5)]
        m += [crystal((s * (.07 + .02 * i), -.19, -.4 + i * .08), (0, 1, 0), .09, .022, 4, .15, "#fff", seed=i) for i in range(4)]
        m += [horn([(s * .14, .26, .16), (s * .24, .42, .34), (s * .22, .5, .56)], .055, 6, "#fff"), horn([(s * .2, .36, .28), (s * .34, .44, .32), (s * .4, .54, .42)], .03, 5, "#fff")]
    return join(m)


@shape(False)
def SerpentMane():
    m = []
    for i in range(13):
        a = math.radians(-25 + 230 * i / 12)
        d = np.array([math.cos(a), math.sin(a), 0])
        m.append(leaf(d * .19 + np.array([0, .06, .22]), d * .75 + np.array([0, 0, 1]), d - np.array([0, 0, .4]), .42 + .12 * (i % 2), .15, .02, .3, .2, "#fff", kind="plain", shape=((0, .6), (.45, 1.))))
    for s in (1, -1):
        m.append(horn([(s * .11, .08, -.5), (s * .3, .02, -.56), (s * .42, .14, -.3), (s * .5, .05, .05), (s * .62, .16, .3)], .022, 5, "#fff", rings=14, taper=.7))
    m.append(tube([(0, -.13, -.02), (0, -.15, -.25), (0, -.12, -.44)], [(.07, .02), (.07, .02), (.03, .015)], 6, 6, "#fff", "plain"))
    return join(m)


@shape(False)
def SerpentEyes():
    m = []
    for s in (1, -1):
        m.append(plate([(x * .062 * 1.5, y * .062) for x, y in ((-1, .1), (-.2, -.6), (.9, -.3), (.8, .3), (-.2, .5))][::s], (s * .205, .165, -.13), (s, .15, -.55), (s * .3, 1, 0), .03, .85, "#fff", "plain"))
    return join(m)


# ------------------------------------------------------------------ strikes, seals and portals

def band(points, width, z=.06):
    """Closed line of constant width along a drawing: the way to turn any silhouette into a neon seal."""
    P = np.asarray(points, float)
    back, ahead = P - np.roll(P, 1, 0), np.roll(P, -1, 0) - P
    n = np.array([unit(unit(a) + unit(b)) for a, b in zip(back, ahead)])
    n = np.stack([n[:, 1], -n[:, 0]], 1)
    return strip(P - n * width / 2, P + n * width / 2, z)


@shape()
def HexRing():
    return strip([(x * .8, y * .8) for x, y in ngon(6, 1)], ngon(6, 1), .1)


@shape()
def Square():
    """Frame on the ground, corners thicker than the sides."""
    q = ngon(4, 1, 45)
    corner = lambda a: slab([(.99, -.0), (.86, .13), (.80, .07), (.88, 0), (.80, -.07), (.86, -.13)], .05).move(R=np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]]))
    return flat(join([strip([(x * .93, y * .93) for x, y in q], q, .05)] + [corner(math.radians(45 + 90 * i)) for i in range(4)]))


@shape(False)
def Vein():
    """Lightning that runs over the ground: starts at the origin, one unit long towards -z, with two forks."""
    def line(P, w):
        P = np.array([(x, .02, -z) for x, z in P], float)
        return ribbon(P, [UP] * len(P), [w * (1 - .8 * i / (len(P) - 1)) for i in range(len(P))], "#fff", "plain", .012, .012)
    main = [(0, 0), (.05, .13), (-.04, .24), (.06, .38), (-.01, .5), (.09, .63), (.03, .76), (.1, .88), (.07, 1)]
    return join([line(main, .035), line([(-.04, .24), (-.13, .34), (-.1, .45), (-.2, .56)], .022), line([(.09, .63), (.2, .7), (.18, .8), (.28, .9)], .02)])


@shape()
def Arc():
    """Thin streak of 150 degrees around the center, pointed at both ends."""
    a = np.radians(np.linspace(-75, 75, 26))
    P = np.stack([np.sin(a), np.zeros(26), -np.cos(a)], 1)
    m = ribbon(P, [UP] * 26, .05 * np.cos(a / 1.309 * math.pi / 2) ** .7 + .002, "#fff", "plain", .012, .012)
    m.v = np.concatenate([m.v, [[-1, 0, 1], [1, 0, 1]]])      # keeps the unit cube of the whole circle, so size is its diameter
    return m


@shape()
def Cloth():
    """Cape hanging from its top edge: soft folds, torn hem."""
    nx, ny, v, f = 25, 7, [], []
    for side in (-1, 1):
        for j in range(ny):
            for i in range(nx):
                x, y = i / (nx - 1), j / (ny - 1)
                hem = (.10 * (i % 4 in (1, 2)) + .06 * math.sin(i * 1.9)) * (y ** 3)
                v.append((x - .5, .5 - y - hem, .16 * math.sin(x * math.tau * 3) * (.35 + .65 * y) + .012 * side))
    at = lambda s, i, j: s * nx * ny + j * nx + i
    for j in range(ny - 1):
        for i in range(nx - 1):
            f += [(at(0, i, j), at(0, i, j + 1), at(0, i + 1, j + 1), at(0, i + 1, j)), (at(1, i, j), at(1, i, j + 1), at(1, i + 1, j + 1), at(1, i + 1, j))[::-1]]
    rim = [(i, 0) for i in range(nx)] + [(nx - 1, j) for j in range(1, ny)] + [(i, ny - 1) for i in range(nx - 2, -1, -1)] + [(0, j) for j in range(ny - 2, 0, -1)]
    f += [(at(0, *a), at(0, *b), at(1, *b), at(1, *a)) for a, b in zip(rim, rim[1:] + rim[:1])]
    return Mesh(v, [q[::-1] for q in f], "#fff", "plain")


@shape()
def Frog():
    """Muiraquita, the green stone frog of the Amazon, as a neon seal."""
    half = [(0, .98), (.15, .97), (.24, 1.08), (.4, 1.06), (.47, .92), (.42, .76), (.47, .62), (.72, .72), (.95, .6), (1.0, .34), (.86, .26), (.8, .44), (.62, .46), (.5, .28), (.5, .06), (.64, .0), (.96, .08), (1.12, -.18), (1.0, -.5),
            (.74, -.62), (.94, -.8), (.8, -.95), (.52, -.74), (.34, -.62), (.18, -.78), (0, -.8)]
    P = half + [(-x, y) for x, y in half[-2:0:-1]]
    m = [band(P, .055)]
    for s in (1, -1):
        m += [strip(circle(.05, 14), circle(.095, 14), .06).move((s * .3, .9, 0)), slab([(s * x, y) for x, y in ((.1, .62), (.34, .52), (.34, .46), (.1, .54))], .05), slab([(s * x, y) for x, y in ((.1, .5), (.34, .4), (.34, .34), (.1, .42))], .05)]
    a = np.linspace(0, math.tau * 2.1, 40)
    r = .04 + .24 * a / a[-1]
    S = np.stack([np.cos(a) * r, np.sin(a) * r - .14, np.zeros(40)], 1)
    m.append(ribbon(S, [np.array([0, 0, 1.])] * 40, [.045] * 40, "#fff", "plain", .05, .05))
    return join(m)
