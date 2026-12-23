"""Pure geometry: numpy only, no Blender. Everything is authored in Roblox space:
x = right, y = up, -z = front, 1 unit = 1 stud."""
from __future__ import annotations
import math
import numpy as np

LITE = False   # forge.py --lite: fewer triangles for pets shown many at a time or for weak phones
UP, FRONT = np.array([0., 1., 0.]), np.array([0., 0., -1.])


def rgb(color) -> np.ndarray:
    """'#rrggbb' or (r, g, b) in 0..1, kept in sRGB until the mesh is written."""
    if isinstance(color, str):
        h = color.lstrip("#")
        h = "".join(x * 2 for x in h) if len(h) == 3 else h
        return np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)])
    return np.asarray(color, float)


def mix(a, b, t):
    return rgb(a) * (1 - t) + rgb(b) * t


def shade(color, k):
    return np.clip(rgb(color) * k, 0, 1)


def unit(v):
    v = np.asarray(v, float)
    n = np.linalg.norm(v)
    return v / n if n > 1e-9 else v


def rot(rx=0., ry=0., rz=0.) -> np.ndarray:
    """Degrees. Same order as CFrame.fromOrientation: R = Ry * Rx * Rz."""
    a, b, c = (math.radians(x) for x in (rx, ry, rz))
    X = np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])
    Y = np.array([[math.cos(b), 0, math.sin(b)], [0, 1, 0], [-math.sin(b), 0, math.cos(b)]])
    Z = np.array([[math.cos(c), -math.sin(c), 0], [math.sin(c), math.cos(c), 0], [0, 0, 1]])
    return Y @ X @ Z


def frame(direction, normal=UP) -> np.ndarray:
    """Columns: side, normal, direction."""
    d = unit(direction)
    n = np.asarray(normal, float)
    if abs(d @ unit(n)) > .97:
        n = FRONT if abs(d @ FRONT) < .9 else UP
    s = unit(np.cross(n, d))
    return np.stack([s, np.cross(d, s), d], 1)


class Mesh:
    """v: vertices, f: faces, c: sRGB per face, k: material per face, uv: stud space per corner or None."""

    def __init__(self, v=(), f=(), color="#ffffff", kind="stud", uv=None):
        self.v = np.asarray(v, float).reshape(-1, 3)
        self.f = [tuple(int(i) for i in q) for q in f]
        self.c = np.tile(rgb(color), (len(self.f), 1)) if len(self.f) else np.zeros((0, 3))
        self.k = [kind] * len(self.f)
        self.uv = list(uv) if uv is not None else [None] * len(self.f)

    def __add__(self, other):
        return join([self, other])

    def move(self, offset=(0, 0, 0), R=None, scale=1., pivot=(0, 0, 0)):
        out, p = self.copy(), np.asarray(pivot, float)
        v = (self.v - p) * np.asarray(scale, float)
        out.v = (v @ np.asarray(R).T if R is not None else v) + p + np.asarray(offset, float)
        if np.prod(np.broadcast_to(scale, 3)) < 0:
            out.f = [q[::-1] for q in out.f]
            out.uv = [u[::-1] if u is not None else None for u in out.uv]
        return out

    def mirror(self):
        """Copy on the other side of the body (x -> -x)."""
        return self.move(scale=(-1, 1, 1))

    def copy(self):
        out = Mesh()
        out.v, out.f, out.c, out.k, out.uv = self.v.copy(), list(self.f), self.c.copy(), list(self.k), list(self.uv)
        return out

    def paint(self, fn):
        """fn(center xyz, current color) -> color. For gradients, spots, warpaint."""
        for i, q in enumerate(self.f):
            self.c[i] = rgb(fn(self.v[list(q)].mean(0), self.c[i]))
        return self

    @property
    def tris(self):
        return sum(len(q) - 2 for q in self.f)


def join(meshes) -> Mesh:
    out, meshes, base = Mesh(), [m for m in meshes if m is not None and len(m.f)], 0
    if not meshes:
        return out
    out.v = np.concatenate([m.v for m in meshes])
    out.c = np.concatenate([m.c for m in meshes])
    for m in meshes:
        out.f += [tuple(i + base for i in q) for q in m.f]
        out.k += m.k
        out.uv += m.uv
        base += len(m.v)
    return out


def spline(points, n):
    """Catmull-Rom through the control points (any number of columns)."""
    P = np.asarray(points, float)
    if P.ndim == 1:
        P = P[:, None]
    if len(P) == 1:
        return np.repeat(P, n, 0)
    Q = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
    out = []
    for s in np.linspace(0, len(P) - 1, n):
        i = min(int(s), len(P) - 2)
        t = s - i
        a, b, c, d = Q[i], Q[i + 1], Q[i + 2], Q[i + 3]
        out.append(.5 * ((2 * b) + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return np.array(out)


class Limb(Mesh):
    """A lofted tube that remembers its own surface, so scales, bands and claws can be placed on it."""

    def at(self, t, a, lift=0.):
        """Point, outward normal and tangent. t: 0..1 along, a: 0..1 around (0 top, .25 right, .5 bottom, .75 left)."""
        x = np.clip(t, 0, 1) * (len(self.path) - 1)
        i = min(int(x), len(self.path) - 2)
        w = x - i
        p = self.path[i] * (1 - w) + self.path[i + 1] * w
        F = self.frames[i] * (1 - w) + self.frames[i + 1] * w
        r = self.r[i] * (1 - w) + self.r[i + 1] * w
        th = 2 * math.pi * a
        s, u = _super(math.sin(th), self.square), _super(math.cos(th), self.square)
        q = p + F[:, 0] * s * r[0] + F[:, 1] * u * r[1]
        n = unit(F[:, 0] * s / max(r[0], 1e-3) + F[:, 1] * u / max(r[1], 1e-3))
        return q + n * lift, n, unit(F[:, 2])


def _super(x, e):
    return math.copysign(abs(x) ** (2 / e), x)


def tube(path, radii, sides=8, rings=None, color="#999999", kind="stud", up=UP, square=2., caps=(True, True),
         pitch=None, phase=.5) -> Limb:
    """Body, neck, arm, tail, branch. radii: one value or (width, height) per control point.
    color may be fn(t, a). square > 2 gives a boxier section."""
    path = np.asarray(path, float)
    rings = rings or max(3, 3 * (len(path) - 1) + 1)
    R = np.array([(r, r) if np.isscalar(r) else r for r in radii], float)
    P, R = spline(path, rings), np.maximum(spline(R, rings), .01)
    T = np.gradient(P, axis=0)
    F, normal = [], np.asarray(up, float)
    for d in T:
        f = frame(d, normal)
        normal = f[:, 1]
        F.append(f)
    ring_p, ring_r, ring_f, ring_t = list(P), list(R), list(F), list(np.linspace(0, 1, rings))
    for end in (0, 1):  # rounded ends
        if caps[end]:
            i, sgn = (0, -1) if end == 0 else (-1, 1)
            for k, (out, shrink) in enumerate(((.55, .78), (.85, .38))):
                p = P[i] + F[i][:, 2] * sgn * R[i].mean() * out * .8
                if end == 0:
                    ring_p.insert(0, p); ring_r.insert(0, R[i] * shrink); ring_f.insert(0, F[i]); ring_t.insert(0, 0.)
                else:
                    ring_p.append(p); ring_r.append(R[i] * shrink); ring_f.append(F[i]); ring_t.append(1.)
    v, f, uv, cols = [], [], [], []
    for p, r, fr in zip(ring_p, ring_r, ring_f):
        for j in range(sides):
            th = 2 * math.pi * (j + phase) / sides
            v.append(p + fr[:, 0] * _super(math.sin(th), square) * r[0] + fr[:, 1] * _super(math.cos(th), square) * r[1])
    arc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(np.array(ring_p), axis=0), axis=1))])
    m = len(ring_p)
    paint = color if callable(color) else (lambda t, a: color)
    around = max(3, round(2 * math.pi * float(np.median(R)) / pitch)) if pitch else None
    for i in range(m - 1):
        for j in range(sides):
            a, b = i * sides + j, i * sides + (j + 1) % sides
            f.append((a + sides, b + sides, b, a))
            cols.append(rgb(paint((ring_t[i] + ring_t[i + 1]) / 2, ((j + .5 + phase) / sides) % 1)))
            if around:
                u0, u1, v0, v1 = j / sides * around, (j + 1) / sides * around, arc[i] / pitch, arc[i + 1] / pitch
                uv.append(((u0, v1), (u1, v1), (u1, v0), (u0, v0)))
            else:
                uv.append(None)
    f.append(tuple(range(sides))); cols.append(rgb(paint(0, 0))); uv.append(None)
    f.append(tuple(range((m - 1) * sides, m * sides))[::-1]); cols.append(rgb(paint(1, 0))); uv.append(None)
    out = Limb(v, f, kind=kind, uv=uv)
    out.c, out.path, out.r, out.frames, out.square = np.array(cols), P, R, np.array(F), square
    return out


def blob(center, radii, detail=2, color="#999999", kind="stud", square=2.) -> Mesh:
    """Muscle, belly, eyeball, leaf cluster: a faceted ellipsoid."""
    g = (1 + 5 ** .5) / 2
    v = [unit(p) for p in ((-1, g, 0), (1, g, 0), (-1, -g, 0), (1, -g, 0), (0, -1, g), (0, 1, g), (0, -1, -g), (0, 1, -g),
                           (g, 0, -1), (g, 0, 1), (-g, 0, -1), (-g, 0, 1))]
    f = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8),
         (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
    for _ in range(min(detail, 2 if LITE else 9) - 1):
        cache, g2 = {}, []
        def half(a, b):
            key = (min(a, b), max(a, b))
            if key not in cache:
                v.append(unit(v[a] + v[b])); cache[key] = len(v) - 1
            return cache[key]
        for a, b, c in f:
            x, y, z = half(a, b), half(b, c), half(c, a)
            g2 += [(a, x, z), (b, y, x), (c, z, y), (x, y, z)]
        f = g2
    v = np.array(v)
    if square != 2:
        v = np.sign(v) * np.abs(v) ** (2 / square)
        v /= np.abs(v).max(0)
    r = np.broadcast_to(np.asarray(radii, float), 3)
    return Mesh(v * r + np.asarray(center, float), f, color, kind)


def box(center, size, R=None, taper=(1., 1.), bevel=.1, color="#999999", kind="plain", shear=(0., 0.)) -> Mesh:
    """Brick with bevelled edges. taper scales x and z at the top, shear slides the top. R rotates around the center."""
    h = np.asarray(size, float) / 2
    b = 0 if LITE and bevel < .12 else min(bevel, h.min() * .95)
    v, f = [], []
    if b <= 0:
        for y in (-1, 1):
            for x, z in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                v.append((x * h[0], y * h[1], z * h[2]))
        f = [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]
    else:
        idx = {}
        for sx in (-1, 1):
            for sy in (-1, 1):
                for sz in (-1, 1):
                    for ax in range(3):
                        p = np.array([sx, sy, sz]) * (h - b)
                        p[ax] += (sx, sy, sz)[ax] * b
                        idx[sx, sy, sz, ax] = len(v)
                        v.append(p)
        S = (-1, 1)
        for ax in range(3):
            o = [i for i in range(3) if i != ax]
            for s in S:
                q = []
                for a, c in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                    k = [0, 0, 0]; k[ax] = s; k[o[0]] = a; k[o[1]] = c
                    q.append(idx[(*k, ax)])
                f.append(tuple(q))
            for s in S:  # edges parallel to ax
                for t in S:
                    k = [0, 0, 0]; k[o[0]] = s; k[o[1]] = t
                    q = []
                    for a, face in ((-1, 0), (1, 0), (1, 1), (-1, 1)):
                        k[ax] = a
                        q.append(idx[(*k, o[face])])
                    f.append(tuple(q))
        for sx in S:
            for sy in S:
                for sz in S:
                    f.append(tuple(idx[sx, sy, sz, ax] for ax in range(3)))
        v = np.array(v)
        fixed = []
        for q in f:  # outward winding
            p = v[list(q)]
            n = np.cross(p[1] - p[0], p[2] - p[0])
            fixed.append(q if n @ p.mean(0) > 0 else q[::-1])
        f = fixed
    v = np.array(v, float)
    if b <= 0:
        f = [q if np.cross(v[q[1]] - v[q[0]], v[q[2]] - v[q[0]]) @ v[list(q)].mean(0) > 0 else q[::-1] for q in f]
    k = (v[:, 1] / h[1] + 1) / 2
    v[:, 0] = v[:, 0] * (1 + (taper[0] - 1) * k) + shear[0] * k
    v[:, 2] = v[:, 2] * (1 + (taper[1] - 1) * k) + shear[1] * k
    return Mesh(v, f, color, kind).move(center, R)


LEAF_LOW = ((0, .45), (.5, 1.))   # 14 triangles instead of 22, for crowded or small leaves


def leaf(base, direction, normal, length, width, thick=.06, fold=.3, curl=.25, color="#4a9", tip=None, kind="stud",
         shape=((0, .35), (.38, 1.), (.74, .62))) -> Mesh:
    """Leaf, feather, scale, fur tuft, flame lick: closed, folded along the middle, ~20 triangles."""
    F = frame(direction, normal)
    s, n, d = F[:, 0], F[:, 1], F[:, 2]
    shape = LEAF_LOW if LITE else shape
    top, low = [], []
    for t, w in shape:
        c = np.asarray(base, float) + d * length * t + n * curl * length * t * t
        half = s * width * .5 * w
        top.append((c - half, c + n * fold * width * .5 * w, c + half))
        low.append(c - n * thick)
    end = np.asarray(base, float) + d * length + n * curl * length
    v = [p for row in top for p in row] + low + [end]
    m, L, E = len(shape), 3 * len(shape), 4 * len(shape)
    f, tone = [], []
    def add(q, k, t):
        f.append(q[::-1]); tone.append((k, t))
    for i in range(m - 1):
        a, b, t = 3 * i, 3 * i + 3, shape[i + 1][0]
        add((a, a + 1, b + 1, b), 1.06, t); add((a + 1, a + 2, b + 2, b + 1), .92, t)
        add((L + i, a, b, L + i + 1), .8, t); add((a + 2, L + i, L + i + 1, b + 2), .8, t)
    a = 3 * (m - 1)
    add((a, a + 1, E), 1.1, 1); add((a + 1, a + 2, E), .96, 1); add((L + m - 1, a, E), .7, 1); add((a + 2, L + m - 1, E), .7, 1)
    add((1, 0, L), .7, 0); add((2, 1, L), .7, 0)
    out = Mesh(v, f, kind=kind)
    out.c = np.array([np.clip((mix(color, tip, t) if tip is not None else rgb(color)) * k, 0, 1) for k, t in tone])
    return out


def lathe(profile, sides=16, center=(0, 0, 0), color="#999999", kind="plain", phase=.5) -> Mesh:
    """Turned on a potter's wheel around the y axis: hats, jars, plates, bells. profile: (radius, height) from the bottom center to the top center,
    starting and ending at radius 0. color may be fn(t, a)."""
    v, rows = [], []
    for r, y in profile:
        rows.append(list(range(len(v), len(v) + (1 if r <= 1e-6 else sides))))
        v += [(0, y, 0)] if r <= 1e-6 else [(math.sin(math.tau * (j + phase) / sides) * r, y, math.cos(math.tau * (j + phase) / sides) * r) for j in range(sides)]
    f, c, paint = [], [], color if callable(color) else (lambda t, a: color)
    for i, (a, b) in enumerate(zip(rows, rows[1:])):
        for j in range(sides):
            k = (j + 1) % sides
            q = [a[j % len(a)], a[k % len(a)], b[k % len(b)], b[j % len(b)]]
            q = tuple(x for n, x in enumerate(q) if x not in q[:n])
            if len(q) > 2:
                f.append(q)
                c.append(rgb(paint((i + .5) / (len(rows) - 1), ((j + .5 + phase) / sides) % 1)))
    out = Mesh(np.array(v) + np.asarray(center, float), f, kind=kind)
    out.c = np.array(c)
    return out


def crystal(base, direction, length, radius, sides=5, belly=.35, color="#55f", tip=None, kind="plain", seed=0) -> Mesh:
    """Shard, tooth, claw, spike: two pyramids with uneven sides."""
    rng = np.random.default_rng(seed)
    F = frame(direction)
    base = np.asarray(base, float)
    ring = [base + F[:, 2] * length * belly * (1 + rng.uniform(-.12, .12)) +
            (F[:, 0] * math.cos(2 * math.pi * i / sides) + F[:, 1] * math.sin(2 * math.pi * i / sides)) * radius * rng.uniform(.85, 1.1)
            for i in range(sides)]
    v = [base, *ring, base + F[:, 2] * length]
    f = [(0, 1 + (i + 1) % sides, 1 + i) for i in range(sides)] + [(sides + 1, 1 + i, 1 + (i + 1) % sides) for i in range(sides)]
    out = Mesh(v, f, kind=kind)
    k = [1 - .28 * (i % 2) for i in range(sides)]
    out.c = np.array([np.clip(rgb(color) * k[i % sides] * .8, 0, 1) for i in range(sides)] +
                     [np.clip(rgb(tip if tip is not None else color) * k[i % sides], 0, 1) for i in range(sides)])
    return out


def horn(points, radius, sides=6, color="#ddd", tip=None, kind="plain", rings=None, taper=1.) -> Limb:
    """Curved cone: horn, claw, tusk, branch tip."""
    n = len(points)
    radii = [max(radius * (1 - (i / (n - 1)) ** taper), radius * .04) for i in range(n)]
    return tube(points, radii, sides, rings, (lambda t, a: mix(color, tip, t)) if tip is not None else color, kind, caps=(False, False))


def plate(outline, center, normal, up=UP, thick=.2, inset=.75, color="#dca72e", kind="metal", dome=1.) -> Mesh:
    """Armour plate, gem, emblem. outline: 2D points (right, up) counter-clockwise; the front face is inset (bevel)."""
    F = frame(normal, up)
    s, u, n = -F[:, 0], F[:, 1], F[:, 2]
    O, c = np.asarray(outline, float), np.asarray(center, float)
    m, mid = len(O), O.mean(0)
    I = mid + (O - mid) * inset
    v = [c + s * x + u * y - n * thick * .5 for x, y in O] + [c + s * x + u * y + n * thick * .1 for x, y in O] + \
        [c + s * x + u * y + n * thick * .5 * dome for x, y in I]
    f, k = [tuple(range(m))[::-1], tuple(range(2 * m, 3 * m))], [.6, 1.]
    for i in range(m):
        j = (i + 1) % m
        f += [(i, j, j + m, i + m), (i + m, j + m, j + 2 * m, i + 2 * m)]
        edge = s * (O[j] - O[i])[1] - u * (O[j] - O[i])[0]
        k += [.6, .92 + .28 * float(unit(edge) @ UP)]
    out = Mesh(v, f, kind=kind)
    p = out.v[list(f[1])]
    if np.cross(p[1] - p[0], p[2] - p[0]) @ n < 0:
        out.f = [q[::-1] for q in out.f]
    out.c = np.array([np.clip(rgb(color) * x, 0, 1) for x in k])
    return out


def ngon(n, r, turn=0., squash=(1., 1.)):
    return [(math.cos(2 * math.pi * i / n + math.radians(turn)) * r * squash[0],
             math.sin(2 * math.pi * i / n + math.radians(turn)) * r * squash[1]) for i in range(n)]


def ring(center, axis, radius, thickness, segments=16, sides=6, color="#dca72e", kind="metal", height=None) -> Mesh:
    """Bracer, halo, collar."""
    F = frame(axis)
    height = height or thickness
    v, f = [], []
    rx, rz = (radius, radius) if np.isscalar(radius) else radius
    for i in range(segments):
        a = 2 * math.pi * i / segments
        out = F[:, 0] * math.cos(a) + F[:, 1] * math.sin(a)
        c = np.asarray(center, float) + F[:, 0] * math.cos(a) * rx + F[:, 1] * math.sin(a) * rz
        for j in range(sides):
            b = 2 * math.pi * (j + .5) / sides
            v.append(c + out * math.cos(b) * thickness + F[:, 2] * math.sin(b) * height)
    for i in range(segments):
        for j in range(sides):
            a, b, c, d = i * sides + j, i * sides + (j + 1) % sides, ((i + 1) % segments) * sides + (j + 1) % sides, ((i + 1) % segments) * sides + j
            f.append((d, c, b, a))
    return Mesh(v, f, color, kind)


def chisel(mesh, dark, mid, light, grain=.07, toward=(.35, .85, -.45), seed=0) -> Mesh:
    """Hand-painted facet look: planes facing the light go pale, planes under it go deep. Use with smooth=0 and few faces."""
    rng, L = np.random.default_rng(seed), unit(toward)
    for i, q in enumerate(mesh.f):
        if mesh.k[i] == "glow":
            continue
        n = unit(np.cross(mesh.v[q[1]] - mesh.v[q[0]], mesh.v[q[2]] - mesh.v[q[0]]))
        x = np.clip(n @ L * .5 + .5 + rng.uniform(-grain, grain), 0, 1)
        mesh.c[i] = mix(dark, mid, x * 2) if x < .5 else mix(mid, light, x * 2 - 1)
    return mesh


# ---------------------------------------------------------------- bricks

def brick(center, size, R=None, color="#666", chips=3, bevel=.07, seed=0, taper=(1., 1.), kind="plain", vary=.16, shear=(0., 0.)) -> Mesh:
    """Block for the chunky style: a bevelled box with a few raised chips in neighbouring tones."""
    rng, s = np.random.default_rng(abs(seed)), np.asarray(size, float)
    out = [box((0, 0, 0), s, None, taper, bevel, color, kind, shear)]
    for _ in range(chips):
        ax, sg = rng.integers(3), rng.choice((-1, 1))
        z = np.maximum(s * rng.uniform(.18, .42, 3), .12)
        z[ax] = .16
        p = rng.uniform(-.5, .5, 3) * np.maximum(s * .92 - z, 0)
        k = p[1] / s[1] + .5
        t = np.array([1 + (taper[0] - 1) * k, 1, 1 + (taper[1] - 1) * k])
        p[ax] = sg * s[ax] / 2 * t[ax]
        p = p * np.where(np.arange(3) == ax, 1, t) + np.array([shear[0], 0, shear[1]]) * k
        out.append(box(p, z, None, (1, 1), 0, np.clip(rgb(color) * rng.uniform(1 - vary, 1 + vary * 1.6), 0, 1), kind))
    m = join(out)
    return m.move(center, R)


def studs(center, size, R=None, color="#666", grid=(2, 2), axis=1, side=1, r=.22, h=.12) -> Mesh:
    """Raised round studs on one face of a brick, like the concept sheets."""
    s, out = np.asarray(size, float), []
    o = [i for i in range(3) if i != axis]
    for i in range(grid[0]):
        for j in range(grid[1]):
            p = np.zeros(3)
            p[axis] = side * s[axis] / 2
            p[o[0]] = ((i + .5) / grid[0] - .5) * s[o[0]] * .94
            p[o[1]] = ((j + .5) / grid[1] - .5) * s[o[1]] * .94
            d = np.zeros(3); d[axis] = side
            F = frame(d, FRONT if axis == 1 else UP)
            ring_ = [p + (F[:, 0] * math.cos(a) + F[:, 1] * math.sin(a)) * r for a in np.arange(8) * math.pi / 4]
            v = [q - d * .03 for q in ring_] + [q + d * h for q in ring_]
            f = [tuple(range(8))[::-1], tuple(range(8, 16))] + [(k, (k + 1) % 8, (k + 1) % 8 + 8, k + 8) for k in range(8)]
            out.append(Mesh(v, f, color, "plain"))
    return join(out).move(center, R)


def blockflame(base, direction, height, width, colors=("#2b6bff", "#35d0ff", "#eaffff"), steps=4, seed=0, kinds=("plain", "glow", "glow")) -> Mesh:
    """Fire made of stacked cubes: wide and dark below, thin and bright on top, leaning."""
    rng, F, out = np.random.default_rng(abs(seed)), frame(direction), []
    R = np.stack([F[:, 0], F[:, 2], np.cross(F[:, 0], F[:, 2])], 1)
    lean, y = rng.uniform(-.18, .18, 2), 0.
    for i in range(steps):
        k = i / max(steps - 1, 1)
        h, w = height / steps * (1.25 - .35 * k), width * (1 - .72 * k) * rng.uniform(.85, 1.1)
        c = min(int(k * len(colors)), len(colors) - 1)
        out.append(box((lean[0] * y, y + h * .4, lean[1] * y), (w, h, w), None, (.82, .82), .05, colors[c], kinds[c]))
        y += h * .78
    return join(out).move(np.asarray(base, float), R)
