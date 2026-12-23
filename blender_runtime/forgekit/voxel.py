"""Painted voxels with one stud per cell: maps, props and block pets. Coordinates are whole cells; cell (0, 0, 0) goes from 0 to 1,
so an even width is centered with x from -n to n - 1. The result is an ordinary Mesh, so rig, preview and export work as usual."""
from __future__ import annotations
import math
import numpy as np
from .geo import Mesh, rgb

SHADES = (.70, .85, 1., 1.12)         # few steps, so a whole map fits in one palette texture
DIRS = (((1, 0, 0), (0, 1, 0), (0, 0, 1)), ((-1, 0, 0), (0, 1, 0), (0, 0, -1)), ((0, 1, 0), (0, 0, 1), (1, 0, 0)),
        ((0, -1, 0), (0, 0, -1), (1, 0, 0)), ((0, 0, 1), (0, 1, 0), (-1, 0, 0)), ((0, 0, -1), (0, 1, 0), (1, 0, 0)))


def dice(x, y, z, seed=0):
    """Same cell, same number in 0..1."""
    h = (int(x) * 374761393 + int(y) * 668265263 + int(z) * 2147483647 + int(seed) * 1274126177) & 0xffffffff
    h = ((h ^ h >> 13) * 1103515245) & 0xffffffff
    return ((h ^ h >> 16) & 0xffff) / 65535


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

    def recolor(self, fn):
        """fn(x, y, z, color) -> color, for spots, stripes and gradients on what is already there."""
        for p, (c, k) in list(self.d.items()):
            self.d[p] = (fn(*p, c), k)
        return self

    # -------------------------------------------------------- surface

    def _joined(self, point, cell, known):
        """Cells that only touch at a corner or an edge get corners of their own, so the skin stays closed around each."""
        if point not in known:
            px, py, pz = point
            left = {(px - i, py - j, pz - k) for i in (0, 1) for j in (0, 1) for k in (0, 1)} & self.d.keys()
            groups = known[point] = {}
            while left:
                first = min(left)
                left.discard(first)
                waiting = [first]
                while waiting:
                    a = waiting.pop()
                    groups[a] = first
                    near = [b for b in left if abs(a[0] - b[0]) + abs(a[1] - b[1]) + abs(a[2] - b[2]) == 1]
                    left.difference_update(near)
                    waiting += near
        return known[point][cell]

    def mesh(self, skip=(), jitter=.14, ao=1.) -> Mesh:
        """Only visible faces. skip: directions never seen, as '-y' for things that lie on the ground. Corners get darker, some cells lighter."""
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


def disc(v: Vox, center, r, h, color, rough=0., kind="stud"):
    """Flat round layer, the building block of umbrella trees and lily pads."""
    cx, cy, cz = center
    R = math.ceil(r) + 1
    for x in range(int(cx) - R, int(cx) + R):
        for z in range(int(cz) - R, int(cz) + R):
            if math.hypot(x + .5 - cx, z + .5 - cz) <= r - rough * dice(x, 0, z, v.seed + 3):
                v.box(x, cy, z, 1, h, 1, color, kind)
    return v
