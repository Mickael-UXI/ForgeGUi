"""Things that live on a surface: organic fusion, layered scales and feathers, glowing cracks, faces, hands."""
from __future__ import annotations
import math
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from . import geo
from .geo import Mesh, UP, frame, join, leaf, mix, rgb, unit


class Skin:
    """Nearest point and ray queries over a mesh."""

    def __init__(self, mesh):
        self.mesh = mesh
        self.tree = BVHTree.FromPolygons(mesh.v.tolist(), mesh.f)

    def near(self, p):
        q, n, i, _ = self.tree.find_nearest(Vector(p))
        return np.array(q), np.array(n), i

    def ray(self, origin, direction):
        q, n, i, _ = self.tree.ray_cast(Vector(origin), Vector(direction))
        return (np.array(q), np.array(n), i) if q is not None else None

    def outer(self, center, direction, reach=40.):
        """The outermost point seen from outside when looking at `center` against `direction`."""
        d = unit(direction)
        return self.ray(np.asarray(center, float) + d * reach, -d) or self.near(center)


def fuse(meshes, voxel=.16, faces=1400, smooth=6, seed=0) -> Mesh:
    """Melt overlapping tubes and blobs into one organic body, then cut it down to a low-poly facet count.
    Colors and materials come back from the nearest source face, so paint the pieces first."""
    src = join(meshes)
    data = bpy.data.meshes.new("fuse")
    data.from_pydata(src.v.tolist(), [], src.f)
    ob = bpy.data.objects.new("fuse", data)
    bpy.context.scene.collection.objects.link(ob)
    r = ob.modifiers.new("r", "REMESH"); r.mode, r.voxel_size = "VOXEL", voxel
    s = ob.modifiers.new("s", "SMOOTH"); s.factor, s.iterations = .5, smooth
    d = ob.modifiers.new("d", "DECIMATE")
    dg = bpy.context.evaluated_depsgraph_get()
    d.ratio = 1.
    ev = ob.evaluated_get(dg)
    total = sum(len(p.vertices) - 2 for p in ev.data.polygons)
    d.ratio = min(1., faces / max(total, 1))
    dg = bpy.context.evaluated_depsgraph_get()
    m = ob.evaluated_get(dg).to_mesh()
    v = np.empty(len(m.vertices) * 3); m.vertices.foreach_get("co", v)
    v, f = v.reshape(-1, 3), [tuple(p.vertices) for p in m.polygons]
    ob.evaluated_get(dg).to_mesh_clear()
    bpy.data.objects.remove(ob); bpy.data.meshes.remove(data)
    out, skin = Mesh(v, f), Skin(src)
    for i, q in enumerate(f):
        _, _, j = skin.near(v[list(q)].mean(0))
        out.c[i], out.k[i] = src.c[j], src.k[j]
    return out


def _palette(color):
    return [color] if isinstance(color, str) or np.isscalar(color[0]) and not isinstance(color[0], str) else list(color)


def shingles(limb, t=(0., 1.), a=(0., 1.), rows=6, count=9, length=.9, width=.6, lift=.3, flow=1., droop=0., color="#4a9", tip=None,
             skin=None, jitter=.16, seed=1, sink=.05, taper=1., **kw) -> Mesh:
    """Overlapping rows of leaves, feathers or scales along a limb: the detail that makes a creature stop looking empty.
    a: arc covered (0 top, .25 right, .5 under, .75 left). color: one color or a list picked per leaf. flow -1 points to the start."""
    rng = np.random.default_rng(seed)
    colors = _palette(color)
    full, out = abs(a[1] - a[0]) >= .999, []
    for i in range(rows):
        k = i / max(rows - 1, 1)
        for j in range(count):
            tt = t[0] + (t[1] - t[0]) * np.clip(k + rng.uniform(-.25, .25) / max(rows, 2), 0, 1)
            u = (j + (.5 if i % 2 else 0) + rng.uniform(-jitter, jitter)) / (count if full else max(count - .5, 1))
            aa = a[0] + (a[1] - a[0]) * u
            if not full and not -.02 <= u <= 1.02:
                continue
            p, n, d = limb.at(tt, aa)
            if skin is not None:
                c = limb.at(tt, aa, -1e-3)[0] - n * .8 * limb.r.mean()
                p, n2, _ = skin.outer(c, n)
                n = unit(n * .5 + n2 * .5)
            size = rng.uniform(1 - jitter, 1 + jitter) * (1 + (taper - 1) * k)
            way = unit(d * flow + n * lift + np.array([0, -droop, 0]) + limb.frames[0][:, 0] * rng.uniform(-.12, .12))
            out.append(leaf(p - n * sink, way, n, length * size, width * size, color=colors[rng.integers(len(colors))], tip=tip, **kw))
    return join(out)


def scatter(skin, count, where, flow, length=.7, width=.5, lift=.35, color="#4a9", tip=None, gap=.4, seed=2, sink=.05, **kw) -> Mesh:
    """Leaves over any surface. where(p, n) -> bool chooses the zone, flow(p, n) -> direction combs them."""
    rng, m = np.random.default_rng(seed), skin.mesh
    colors = _palette(color)
    tri = [(q[0], q[i], q[i + 1]) for q in m.f for i in range(1, len(q) - 1)]
    A = m.v[np.array(tri)]
    n = np.cross(A[:, 1] - A[:, 0], A[:, 2] - A[:, 0])
    area = np.linalg.norm(n, axis=1)
    out, used = [], []
    for i in rng.choice(len(tri), count * 12, p=area / area.sum()):
        if len(out) >= count:
            break
        r1, r2 = math.sqrt(rng.random()), rng.random()
        p, nn = A[i, 0] * (1 - r1) + A[i, 1] * r1 * (1 - r2) + A[i, 2] * r1 * r2, unit(n[i])
        if not where(p, nn) or any(((p - q) ** 2).sum() < gap * gap for q in used):
            continue
        used.append(p)
        d = np.asarray(flow(p, nn), float)
        d = unit(unit(d - nn * (d @ nn)) + nn * lift)
        s = rng.uniform(.8, 1.2)
        out.append(leaf(p - nn * sink, d, nn, length * s, width * s, color=colors[rng.integers(len(colors))], tip=tip, **kw))
    return join(out)


def ribbon(points, normals, widths, color, kind="glow", lift=.05, sink=.06) -> Mesh:
    P, W = np.asarray(points, float), widths
    v, f, n = [], [], len(P)
    T = np.gradient(P, axis=0)
    for p, t, nn, w in zip(P, T, normals, W):
        s = unit(np.cross(nn, t))
        v += [p - s * w / 2 - nn * sink, p + nn * lift, p + s * w / 2 - nn * sink]
    for i in range(n - 1):
        a, b = 3 * i, 3 * i + 3
        f += [(a, a + 1, b + 1, b), (a + 1, a + 2, b + 2, b + 1), (a + 2, a, b, b + 2)]
    f += [(0, 2, 1), (3 * n - 3, 3 * n - 2, 3 * n - 1)]
    m = Mesh(v, f, color, kind)
    q = m.f[0]
    if np.cross(m.v[q[1]] - m.v[q[0]], m.v[q[2]] - m.v[q[0]]) @ normals[0] < 0:
        m.f = [x[::-1] for x in m.f]
    return m


def crack(skin, start, heading, length=3., step=.42, zig=42., width=.17, color="#ff6a1a", core="#ffd35a", branch=.35, seed=0, depth=2,
          pull=None) -> Mesh:
    """Lightning-shaped glowing vein that hugs the surface and forks. pull: direction the walk keeps drifting to."""
    rng = np.random.default_rng(seed)
    p, n, _ = skin.near(start)
    d = unit(np.asarray(heading, float) - n * (np.asarray(heading, float) @ n))
    P, N, out, side, steps = [p], [n], [], rng.choice((-1, 1)), max(3, int(length / step))
    for i in range(steps):
        turn = math.radians(zig * rng.uniform(.5, 1.2)) * side
        side = -side if rng.random() < .85 else side
        go = d * math.cos(turn) + np.cross(n, d) * math.sin(turn)
        q, n, _ = skin.near(p + go * step * rng.uniform(.7, 1.35))
        if np.linalg.norm(q - p) < step * .25:
            break
        if pull is not None:
            d = unit(d + np.asarray(pull, float) * .25)
        d = unit(d - n * (d @ n))
        if depth and 0 < i < steps - 1 and rng.random() < branch:
            out.append(crack(skin, q, d * .6 + np.cross(n, d) * -side, length * .42, step, zig, width * .7, color, core, .15,
                             int(rng.integers(1 << 30)), depth - 1))
        p = q
        P.append(p); N.append(n)
    if len(P) < 3:
        return join(out)
    k = np.linspace(0, 1, len(P))
    W = width * (1 - k ** 2 * .85) * (.75 + .5 * rng.random(len(P)))
    out.append(ribbon(P, N, W, color))
    if core is not None:
        out.append(ribbon(P, N, W * .45, core, lift=.075))
    return join(out)


def eye(center, normal, size=.5, side=1, up=UP, iris="#ffb01f", socket="#141016", angry=.35, pupil=None) -> Mesh:
    """Slanted glowing eye in a dark socket. side: 1 right, -1 left, 0 single centered eye. angry tilts the inner corner down."""
    c, n = np.asarray(center, float), unit(normal)
    if side == 0:
        out, white = [(-1, 0), (-.55, -.5), (0, -.68), (.55, -.5), (1, 0), (.6, .42), (0, .55), (-.6, .42)], .8
    else:
        out, white = [(-1, -.18), (-.4, -.55), (.45, -.45), (1, .1), (.55, .42), (-.3, .28)], .72
    turn = -angry if side else 0
    ca, sa = math.cos(turn * .6), math.sin(turn * .6)
    pts = [(x * ca + y * sa, -x * sa + y * ca) for x, y in out]
    pts = [(x * size * (side or 1), y * size) for x, y in pts]
    if side < 0:
        pts = pts[::-1]
    m = [geo.plate([(x * 1.28, y * 1.38) for x, y in pts], c, n, up, .16 * size, .9, socket, "plain"),
         geo.plate([(x * white, y * white) for x, y in pts], c + n * .1 * size, n, up, .16 * size, .8, iris, "glow")]
    if pupil:
        m.append(geo.plate([(x * .13 * size, y * .5 * size) for x, y in geo.ngon(6, 1)], c + n * .2 * size, n, up, .1 * size, .8, pupil, "plain"))
    return join(m)


def fangs(points, direction, length=.4, radius=.12, color="#f4ead6", pattern=(1., .55, .7), sides=4) -> Mesh:
    d = [direction] * len(points) if np.ndim(direction) == 1 else direction
    return join([geo.crystal(p, d[i], length * pattern[i % len(pattern)], radius * (.7 + .3 * pattern[i % len(pattern)]), sides, .12, color, seed=i)
                 for i, p in enumerate(points)])


def claws(base, direction, spread, count=3, length=.7, radius=.16, color="#e9dfc8", drop=.5) -> Mesh:
    """Row of curved claws. spread: vector from the first to the last claw."""
    out, d, s = [], unit(direction), np.asarray(spread, float)
    for i in range(count):
        k = i / max(count - 1, 1) - .5
        p, w = np.asarray(base, float) + s * k, unit(d + s * k * .25)
        out.append(geo.horn([p - w * length * .15, p + w * length * .5 + UP * length * .06, p + w * length - UP * length * drop], radius, 5, color, rings=4))
    return join(out)


def hand(wrist, palm_dir, across, size=1., fingers=4, color="#7a5a3c", kind="stud", curl=.45, thumb=1, nail="#e9dfc8", nail_len=.5) -> Mesh:
    """Chunky fist-like hand: palm, fingers with one bend, thumb, nails. across: from little finger to index."""
    w, d, s = np.asarray(wrist, float), unit(palm_dir), unit(across)
    n = unit(np.cross(s, d))       # back of the hand
    out = [geo.box(w + d * .45 * size, (1.05 * size, .95 * size, .6 * size), np.stack([s, d, np.cross(s, d)], 1), (1.12, .9), .18 * size, color, kind)]
    for i in range(fingers):
        k = i / (fingers - 1) - .5
        a = w + d * .85 * size + s * k * .85 * size
        b = a + d * .42 * size + s * k * .12 * size
        c = b + unit(d * (1 - curl) - n * curl) * .42 * size
        out.append(geo.tube([a, b, c], [.16 * size, .165 * size, .12 * size], 6, 5, color, kind))
        if nail:
            out.append(geo.crystal(c, unit(d * (1 - curl) - n * curl), nail_len * size, .09 * size, 4, .2, nail, seed=i))
    if thumb:
        a = w + d * .35 * size + s * thumb * .5 * size
        out.append(geo.tube([a, a + unit(d + s * thumb) * .38 * size, a + unit(d * 1.6 + s * thumb * .6 - n * .5) * .72 * size], [.17 * size, .17 * size, .12 * size], 6, 5, color, kind))
    return join(out)


def band(limb, t, height=.3, lift=.08, segments=10, color="#dca72e", kind="metal", skin=None, bulge=.1) -> Mesh:
    """Bracer or belt that follows the real cross-section of a limb."""
    rows = ((-.5, 0.), (-.38, 1.), (.38, 1.), (.5, 0.))
    p0 = limb.at(t, 0)[2]
    v, f, m = [], [], len(rows)
    for i in range(segments):
        p, n, d = limb.at(t, i / segments)
        if skin is not None:
            q = skin.outer(p - n * .5, n)[0]
            p = p + n * max(0, (q - p) @ n)
        for y, o in rows:
            v.append(p + d * y * height + n * (lift * o + (bulge * o)))
        v.append(p + d * .4 * height - n * .12)
        v.append(p - d * .4 * height - n * .12)
    k = m + 2
    order = [0, 1, 2, 3, 4, 5]
    for i in range(segments):
        for j in range(k):
            a, b = order[j], order[(j + 1) % k]
            f.append((i * k + a, i * k + b, ((i + 1) % segments) * k + b, ((i + 1) % segments) * k + a))
    out = Mesh(v, f, color, kind)
    q = out.v[list(out.f[1])]
    if np.cross(q[1] - q[0], q[2] - q[0]) @ limb.at(t, .5 / segments)[1] < 0:
        out.f = [x[::-1] for x in out.f]
    return out.paint(lambda p, c: c)
