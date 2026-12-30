"""Painted voxels with one stud per cell: maps, props and block pets. Coordinates are whole cells; cell (0, 0, 0) goes from 0 to 1,
so an even width is centered with x from -n to n - 1. The result is an ordinary Mesh, so rig, preview and export work as usual."""
from __future__ import annotations
import contextlib
import math
import numpy as np
from .geo import Mesh, rgb

ROUNDED = "rounded"                   # the kind of a face that soft_mesh made
_soft = False


@contextlib.contextmanager
def soft(on: bool):
    """While on, block shapes come out as rounded bodies instead of little cubes."""
    global _soft
    before, _soft = _soft, on
    try:
        yield
    finally:
        _soft = before

SHADES = (.70, .85, 1., 1.12)         # few steps, so a whole map fits in one palette texture
DIRS = (((1, 0, 0), (0, 1, 0), (0, 0, 1)), ((-1, 0, 0), (0, 1, 0), (0, 0, -1)), ((0, 1, 0), (0, 0, 1), (1, 0, 0)),
        ((0, -1, 0), (0, 0, -1), (1, 0, 0)), ((0, 0, 1), (0, 1, 0), (-1, 0, 0)), ((0, 0, -1), (0, 1, 0), (1, 0, 0)))


def dice(x, y, z, seed=0):
    """Same cell, same number in 0..1."""
    h = (int(x) * 374761393 + int(y) * 668265263 + int(z) * 2147483647 + int(seed) * 1274126177) & 0xffffffff
    h = ((h ^ h >> 13) * 1103515245) & 0xffffffff
    return ((h ^ h >> 16) & 0xffff) / 65535


def _touching(cells):
    """The cells in groups that share faces, each group sorted."""
    left, groups = set(cells), []
    while left:
        group, waiting = [], [min(left)]
        left.discard(waiting[0])
        while waiting:
            x, y, z = p = waiting.pop()
            group.append(p)
            near = {(x + 1, y, z), (x - 1, y, z), (x, y + 1, z), (x, y - 1, z), (x, y, z + 1), (x, y, z - 1)} & left
            left -= near
            waiting += near
        groups.append(sorted(group))
    return groups


def _most(looks):
    return max(sorted(set(looks)), key=looks.count)


class Vox:
    def __init__(self, cell=1., studs=1, seed=0):
        """cell: studs per voxel. studs: bumps per side of a face; use 2 with cell 2 so every bump of the map has one size."""
        self.cell, self.studs, self.seed, self.d = cell, studs, seed, {}

    # -------------------------------------------------------- building

    def put(self, x, y, z, color, kind="stud"):
        """color: '#hex', a list (one is drawn per cell) or fn(x, y, z). None erases."""
        if callable(color):
            color = color(x, y, z)
        if isinstance(color, (list, tuple)):
            color = color[int(dice(x, y, z, self.seed) * len(color) * .9999)]
        if color is None:
            self.d.pop((x, y, z), None)
        else:
            self.d[x, y, z] = (color, kind)
        return self

    def box(self, x, y, z, w, h, d, color, kind="stud"):
        for i in range(w):
            for j in range(h):
                for k in range(d):
                    self.put(x + i, y + j, z + k, color, kind)
        return self

    def ball(self, center, radii, color, kind="stud", rough=0., flat=None, power=2.):
        """rough: 0..1 ragged surface. flat: nothing below this height. power 4 gives a pillow, 2 an ellipsoid."""
        c, r = np.asarray(center, float), np.broadcast_to(np.asarray(radii, float), 3)
        lo, hi = np.floor(c - r - 1).astype(int), np.ceil(c + r + 1).astype(int)
        for x in range(lo[0], hi[0]):
            for y in range(lo[1] if flat is None else max(lo[1], flat), hi[1]):
                for z in range(lo[2], hi[2]):
                    q = (np.abs(np.array([x, y, z]) + .5 - c) / r) ** power
                    if q.sum() <= 1 - rough * dice(x, y, z, self.seed + 7) * .55:
                        self.put(x, y, z, color, kind)
        return self

    def line(self, points, thick, color, kind="stud"):
        """Tube through the points; thick in cells, a number or one per point."""
        P = [np.asarray(p, float) for p in points]
        T = list(np.broadcast_to(np.asarray(thick, float), len(P)))
        for a, b, s, t in zip(P, P[1:], T, T[1:]):
            n = max(1, int(np.linalg.norm(b - a) * 2))
            for i in range(n + 1):
                k = i / n
                p, r = a + (b - a) * k, (s + (t - s) * k) / 2
                lo = np.round(p - r).astype(int)
                m = max(1, int(round(2 * r)))
                self.box(*lo, m, m, m, color, kind)
        return self

    def mirror(self):
        for (x, y, z), v in list(self.d.items()):
            self.d.setdefault((-1 - x, y, z), v)
        return self

    def add(self, other, x=0, y=0, z=0):
        for (i, j, k), v in other.d.items():
            self.d[i + x, j + y, k + z] = v
        return self

    def coarse(self, n=2):
        """Same shape with cells n times larger, for things seen from far: about n * n fewer triangles, studs of the same size."""
        groups = {}
        for (x, y, z), look in self.d.items():
            groups.setdefault((math.floor(x / n), y // n, math.floor(z / n)), []).append(look)
        out = Vox(self.cell * n, self.studs * n, self.seed)
        layers = {}
        for p, looks in groups.items():
            if len(looks) * 3 >= n ** 3 or p[1] == 0:
                out.d[p] = _most(looks)
            else:
                layers.setdefault(p[1], set()).add(p)
        for _, thin in sorted(layers.items()):    # a trunk or a branch must not vanish: of each thin spot one cell stays, on top of what is below
            for spot in _touching(thin):
                if not any((x + i, y, z + k) in out.d for x, y, z in spot for i, k in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                    p = min(spot, key=lambda q: ((q[0], q[1] - 1, q[2]) not in out.d, -len(groups[q]), q))
                    out.d[p] = _most(groups[p])
        return out._held(groups)._filled()

    def _held(self, groups):
        """What stood on something still does: a spot that lost all that was below it gets one cell of it back."""
        for y in range(max((p[1] for p in self.d), default=0), 0, -1):
            for spot in _touching(p for p in self.d if p[1] == y):
                below = [(x, y - 1, z) for x, _, z in spot]
                lost = [q for q in below if q in groups]
                if lost and not any(q in self.d for q in below):
                    q = min(lost, key=lambda q: (-len(groups[q]), q))
                    self.d[q] = _most(groups[q])
        return self

    def _filled(self):
        """Where empty cells around a point do not touch, the skin would pinch itself there. The smaller hole is closed."""
        waiting = {(x + i, y + j, z + k) for x, y, z in self.d for i in (0, 1) for j in (0, 1) for k in (0, 1)}
        while waiting:
            px, py, pz = point = min(waiting)
            waiting.discard(point)
            around = {(px - i, py - j, pz - k) for i in (0, 1) for j in (0, 1) for k in (0, 1)}
            full = _touching(around & self.d.keys())
            for solid in full:
                holes = _touching(around - set(solid))
                if len(holes) > 1:
                    near = min(solid)
                    for q in min(holes, key=lambda h: (len(h), h)):
                        self.d[q] = self.d[near]
                        waiting |= {(q[0] + i, q[1] + j, q[2] + k) for i in (0, 1) for j in (0, 1) for k in (0, 1)}
                    break
        return self

    def recolor(self, fn):
        """fn(x, y, z, color) -> color, for spots, stripes and gradients on what is already there."""
        for p, (c, k) in list(self.d.items()):
            self.d[p] = (fn(*p, c), k)
        return self

    def pillow(self, x, y, z, w, h, d, color, step=1, kind="stud"):
        """Box with stepped edges, the body of every block pet. step: how many cells are taken from each edge."""
        for i in range(w):
            for j in range(h):
                for k in range(d):
                    a, b, c = sorted((min(i, w - 1 - i), min(j, h - 1 - j), min(k, d - 1 - k)))[:3]
                    if a + b >= step:
                        self.put(x + i, y + j, z + k, color, kind)
        return self

    # -------------------------------------------------------- surface

    def _joined(self, point, cell, known):
        """Cells that only touch at a corner or an edge get corners of their own, so the skin stays closed around each."""
        if point not in known:
            px, py, pz = point
            around = {(px - i, py - j, pz - k) for i in (0, 1) for j in (0, 1) for k in (0, 1)} & self.d.keys()
            known[point] = {a: group[0] for group in _touching(around) for a in group}
        return known[point][cell]

    def _toned(self):
        """Cell colours with near tones made one: single lighter cells look like a chequered cloth."""
        count = {}
        for color, kind in self.d.values():
            key = (tuple(rgb(color)), kind)
            count[key] = count.get(key, 0) + 1
        kept, to = [], {}
        for key in sorted(count, key=count.get, reverse=True):
            color, kind = key
            to[key] = next((k for k in kept if k[1] == kind and np.abs(np.subtract(k[0], color)).max() < .16), key)
            if to[key] == key:
                kept.append(key)
        return {cell: to[tuple(rgb(color)), kind] for cell, (color, kind) in self.d.items()}

    def soft_mesh(self, rounds=14) -> Mesh:
        """The same shape with round edges, without steps or studs."""
        v, f, c, kinds, index, joined = [], [], [], [], {}, {}
        for cell, (color, kind) in self._toned().items():
            for n, u, w in DIRS:
                if (cell[0] + n[0], cell[1] + n[1], cell[2] + n[2]) in self.d:
                    continue
                a, b = np.array(u), np.array(w)
                first = np.array(cell) + np.maximum(n, 0) - np.minimum(a, 0) - np.minimum(b, 0)
                corners = [first, first + b, first + a + b, first + a]
                if np.dot(np.cross(corners[1] - corners[0], corners[2] - corners[0]), n) < 0:
                    corners = corners[::-1]
                ids = []
                for p in corners:
                    key = (tuple(p), self._joined(tuple(int(i) for i in p), cell, joined))
                    if key not in index:
                        index[key] = len(v)
                        v.append(p)
                    ids.append(index[key])
                f.append(tuple(ids))
                c.append(color)
                kinds.append(kind if kind in ("glow", "metal") else ROUNDED)
        m = Mesh(_rounded(np.array(v, float), f, rounds) * self.cell if v else (), f)
        m.c, m.k = np.array(c) if c else np.zeros((0, 3)), kinds
        return m

    def smooth_mesh(self, bump=.4, every=4, size=2, keep=lambda x, y, z, n: True, ao=1., tones=.05) -> Mesh:
        """Flat faces joined into big rectangles, with few raised studs of size x size cells: the look of a sculpted block pet.
        bump: height of a stud in cells, 0 for none. keep(x, y, z, normal): False where no stud may sit, as on the face."""
        if _soft:
            return self.soft_mesh()
        grid = {}                                  # (axis, sign, layer) -> {(u, w): (color, kind)}
        for (x, y, z), (color, kind) in self.d.items():
            base = rgb(color)
            for n, u, w in DIRS:
                if (x + n[0], y + n[1], z + n[2]) in self.d:
                    continue
                shade = 1.
                if kind != "glow" and ao:
                    q = (x + n[0], y + n[1], z + n[2])
                    near = sum((q[0] + u[0] * a + w[0] * b, q[1] + u[1] * a + w[1] * b, q[2] + u[2] * a + w[2] * b) in self.d for a in (-1, 0, 1) for b in (-1, 0, 1) if a or b)
                    shade -= ao * (.10 * (near >= 2) + .08 * (near >= 5))
                if tones and kind != "glow":       # soft patches of 4 cells, never noise per cell
                    shade += tones * (round(dice(x // 4, y // 4, z // 4, self.seed + 5) * 2) - 1)
                axis = abs(n[1]) + 2 * abs(n[2])
                p = (x, y, z)
                a, b = [i for i in range(3) if i != axis]
                grid.setdefault((axis, sum(n), p[axis]), {})[p[a], p[b]] = (tuple(np.round(np.clip(base * shade, 0, 1), 4)), "glow" if kind == "glow" else "plain")
        plates, studs = [], []                     # (axis, sign, layer, s, t, height, width, look), and the same with a rise
        for (axis, sign, at), cells in grid.items():
            normal = tuple(sign if i == axis else 0 for i in range(3))
            a, b = [i for i in range(3) if i != axis]
            left = dict(cells)
            while left:
                (s, t) = min(left)
                look = left[s, t]
                w = 1
                while left.get((s, t + w)) == look:
                    w += 1
                h = 1
                while all(left.get((s + h, t + k)) == look for k in range(w)):
                    h += 1
                for i in range(h):
                    for k in range(w):
                        del left[s + i, t + k]
                plates.append((axis, sign, at, s, t, h, w, look))
            if not bump:
                continue
            for (s, t), look in cells.items():
                if look[1] == "glow" or (s - 1) % every or (t - 1) % every:
                    continue
                spot = [(s + i, t + k) for i in range(size) for k in range(size)]
                if any(q not in cells or cells[q][1] == "glow" or np.abs(np.subtract(cells[q][0], look[0])).max() > .12 for q in spot):
                    continue
                p = [0, 0, 0]
                p[axis], p[a], p[b] = at, s, t
                if keep(*p, normal):
                    studs.append((axis, sign, at, s, t, look))

        # Around every plate run all corners of its neighbours too. Without them the skin has hairline cracks that sparkle in a game.
        joined, used, rims = {}, set(), []
        for axis, sign, at, s, t, h, w, _ in plates:
            a, b = [i for i in range(3) if i != axis]
            around = [(i, 0) for i in range(h)] + [(h, k) for k in range(w)] + [(i, w) for i in range(h, 0, -1)] + [(0, k) for k in range(w, 0, -1)]
            rim = []
            for i, k in around:
                point, cell = [0, 0, 0], [0, 0, 0]
                point[axis], point[a], point[b] = at + (sign > 0), s + i, t + k
                cell[axis], cell[a], cell[b] = at, s + min(i, h - 1), t + min(k, w - 1)
                rim.append(((*point, self._joined(tuple(point), tuple(cell), joined)), i / h, k / w))
                if i in (0, h) and k in (0, w):
                    used.add(rim[-1][0])
            rims.append(rim)
        v, f, c, kinds, uv, index = [], [], [], [], [], {}
        for (axis, sign, *_, look), rim in zip(plates, rims):
            corners = [q for q in rim if q[0] in used]
            face = []
            for key, *_ in corners:
                if key not in index:
                    index[key] = len(v)
                    v.append(key[:3])
                face.append(index[key])
            step = -1 if (sign > 0) == (axis == 1) else 1
            f.append(tuple(face[::step])); c.append(look[0]); kinds.append(look[1]); uv.append(tuple(q[1:] for q in corners[::step]))
        m, sunk = .12, .1
        for axis, sign, at, s, t, look in studs:   # small closed boxes that stand a little in the skin
            a, b = [i for i in range(3) if i != axis]
            first = len(v)
            for rise in (-sunk, bump):
                for i, k in ((m, m), (size - m, m), (size - m, size - m), (m, size - m)):
                    q = [0., 0., 0.]
                    q[axis], q[a], q[b] = at + (sign > 0) + sign * rise, s + i, t + k
                    v.append(q)
            light, dark = tuple(np.clip(np.array(look[0]) * 1.1, 0, 1)), tuple(np.array(look[0]) * .78)
            step = -1 if (sign > 0) == (axis == 1) else 1
            for face, color in (((4, 5, 6, 7), light), ((3, 2, 1, 0), dark), ((0, 1, 5, 4), dark), ((1, 2, 6, 5), dark), ((2, 3, 7, 6), dark), ((3, 0, 4, 7), dark)):
                f.append(tuple(first + i for i in face[::step])); c.append(color); kinds.append("plain"); uv.append(((0, 0), (1, 0), (1, 1), (0, 1)))
        m = Mesh(np.array(v, float) * self.cell if v else (), f)
        m.c, m.k, m.uv = np.array(c) if c else np.zeros((0, 3)), kinds, uv
        return m

    def mesh(self, skip=(), jitter=.14, ao=1.) -> Mesh:
        """Only visible faces. skip: directions never seen, as '-y' for things that lie on the ground. Corners get darker, some cells lighter."""
        if _soft:
            return self.soft_mesh()
        v, f, c, kinds, uv, index, joined = [], [], [], [], [], {}, {}
        n = self.studs
        for (x, y, z), (color, kind) in self.d.items():
            base = rgb(color)
            for (dx, dy, dz), u, w in DIRS:
                if (x + dx, y + dy, z + dz) in self.d or ("+" if dx + dy + dz > 0 else "-") + "xyz"[abs(dy) + 2 * abs(dz)] in skip:
                    continue
                step = 2
                if kind != "glow":
                    q = np.array((x + dx, y + dy, z + dz))
                    near = sum(tuple(q + np.array(u) * a + np.array(w) * b) in self.d for a in (-1, 0, 1) for b in (-1, 0, 1) if a or b)
                    step -= (near >= 2) * (ao > 0) + (near >= 5) * (ao > .5)
                    r = dice(x, y, z, self.seed + 31)
                    step += (r > 1 - jitter * .6) - (r < jitter * .4)
                o = np.array((x, y, z)) + np.maximum((dx, dy, dz), 0)
                a, b = np.array(u), np.array(w)
                first = o - np.minimum(a, 0) - np.minimum(b, 0)
                corners = [first, first + b, first + a + b, first + a]
                if np.dot(np.cross(corners[1] - corners[0], corners[2] - corners[0]), (dx, dy, dz)) < 0:
                    corners = corners[::-1]
                ids = []
                for p in corners:
                    t = (tuple(p), self._joined(tuple(int(n) for n in p), (x, y, z), joined))
                    if t not in index:
                        index[t] = len(v)
                        v.append(p * self.cell)
                    ids.append(index[t])
                f.append(tuple(ids))
                c.append(np.clip(base * SHADES[int(np.clip(step, 0, 3))], 0, 1) if kind != "glow" else base)
                kinds.append(kind)
                # upright studs on walls: the vertical axis of the texture follows the world
                up = [float(np.dot(p - first, a)) for p in corners]
                side = [float(np.dot(p - first, b)) for p in corners]
                uv.append(tuple((s * n, t * n) for s, t in zip(side, up)))
        m = Mesh(np.array(v, float) if v else (), f)
        m.c, m.k, m.uv = np.array(c) if c else np.zeros((0, 3)), kinds, uv
        return m

    @property
    def size(self):
        p = np.array(list(self.d))
        return (np.ptp(p, 0) + 1) * self.cell


def _rounded(points, faces, rounds):
    """Each corner moves towards its neighbours; then every closed part gets its old size back."""
    edges = np.array(sorted({tuple(sorted((face[i - 1], face[i]))) for face in faces for i in range(len(face))}))
    near = np.zeros(len(points))
    np.add.at(near, edges.ravel(), 1)
    out = points.copy()
    for _ in range(rounds):
        total = np.zeros_like(out)
        np.add.at(total, edges[:, 0], out[edges[:, 1]])
        np.add.at(total, edges[:, 1], out[edges[:, 0]])
        out += .6 * (total / near[:, None] - out)
    head = list(range(len(points)))

    def find(i):
        while head[i] != i:
            head[i] = i = head[head[i]]
        return i

    for a, b in edges:
        head[find(a)] = find(b)
    parts = {}
    for i in range(len(points)):
        parts.setdefault(find(i), []).append(i)
    for part in parts.values():
        was, now = points[part], out[part]
        size, new = np.ptp(was, axis=0), np.ptp(now, axis=0)
        middle = (now.max(0) + now.min(0)) / 2
        out[part] = (now - middle) * (size / np.maximum(new, 1e-6)) + (was.max(0) + was.min(0)) / 2
    return out


def disc(v: Vox, center, r, h, color, rough=0., kind="stud"):
    """Flat round layer, the building block of umbrella trees and lily pads."""
    cx, cy, cz = center
    R = math.ceil(r) + 1
    for x in range(int(cx) - R, int(cx) + R):
        for z in range(int(cz) - R, int(cz) + R):
            if math.hypot(x + .5 - cx, z + .5 - cz) <= r - rough * dice(x, 0, z, v.seed + 3):
                v.box(x, cy, z, 1, h, 1, color, kind)
    return v
