"""Creature = rigid pieces on joints. The same animation data drives Blender, the glTF export and the Luau player."""
from __future__ import annotations
import json, math, os
import bpy
import numpy as np
from mathutils import Matrix
from . import look
from .geo import Mesh, join, rot

EASE = {
    "linear": lambda x: x, "hold": lambda x: 0. if x < 1 else 1.,
    "inQuad": lambda x: x * x, "outQuad": lambda x: 1 - (1 - x) ** 2, "inCubic": lambda x: x ** 3, "outCubic": lambda x: 1 - (1 - x) ** 3,
    "inOutSine": lambda x: .5 - .5 * math.cos(math.pi * x), "inOutCubic": lambda x: 4 * x ** 3 if x < .5 else 1 - (2 - 2 * x) ** 3 / 2,
    "inOutQuad": lambda x: 2 * x * x if x < .5 else 1 - (2 - 2 * x) ** 2 / 2, "inBack": lambda x: 2.70158 * x ** 3 - 1.70158 * x * x,
    "inExpo": lambda x: 0. if x <= 0 else 2 ** (10 * x - 10), "outExpo": lambda x: 1. if x >= 1 else 1 - 2 ** (-10 * x),
    "outBack": lambda x: 1 + 2.70158 * (x - 1) ** 3 + 1.70158 * (x - 1) ** 2,
    "outElastic": lambda x: x if x in (0, 1) else 2 ** (-10 * x) * math.sin((x * 10 - .75) * 2 * math.pi / 3) + 1,
}
CHANNELS = ("rx", "ry", "rz", "x", "y", "z", "s")


def wave(amp, cycles=1, phase=0., offset=0.):
    """Looping sine. cycles must be a whole number in a looping animation."""
    return {"wave": [amp, cycles, phase, offset]}


def keys(*k, wave=None):
    """(time in seconds, value, ease that arrives there). First key needs no ease."""
    d = {"keys": [[float(x[0]), float(x[1]), x[2] if len(x) > 2 else "inOutSine"] for x in k]}
    if wave:
        d["wave"] = list(wave)
    return d


def value(ch, t, duration):
    out = 0.
    k = ch.get("keys")
    if k:
        if t <= k[0][0]:
            out = k[0][1]
        elif t >= k[-1][0]:
            out = k[-1][1]
        else:
            for a, b in zip(k, k[1:]):
                if t <= b[0]:
                    out = a[1] + (b[1] - a[1]) * EASE[b[2]]((t - a[0]) / max(b[0] - a[0], 1e-6))
                    break
    if "wave" in ch:
        amp, cycles, phase, offset = (*ch["wave"], 0., 0., 0.)[:4]
        out += offset + amp * math.sin(2 * math.pi * (cycles * t / duration + phase))
    return out


class Piece:
    def __init__(self, name, parent, pivot):
        self.name, self.parent, self.pivot, self.parts = name, parent, np.asarray(pivot, float), []

    def add(self, *meshes):
        self.parts += meshes
        return self

    @property
    def mesh(self):
        if len(self.parts) != 1:
            self.parts = [join(self.parts)]
        return self.parts[0]


class Creature:
    """pitch: stud size on the skin. outline: thickness of the black ink line in previews (0 = none).
    smooth: angle in degrees under which edges are shaded smooth (0 = every facet visible)."""

    def __init__(self, name, pitch=.4, outline=0., smooth=32., toon=False):
        self.name, self.pitch, self.outline, self.smooth, self.toon = name, pitch, outline, smooth, toon
        self.pieces: dict[str, Piece] = {}
        self.anims: dict[str, dict] = {}
        self.objects = {}
        self.hidden = set()

    def piece(self, name, pivot, parent=None, *meshes) -> Piece:
        if parent is not None and parent not in self.pieces:
            raise ValueError(f"{name}: parent {parent} must be created first")
        self.pieces[name] = Piece(name, parent, pivot)
        return self.pieces[name].add(*meshes)

    def mirror(self, *names, a="Right", b="Left"):
        """Create the left side from the right side."""
        for n in names:
            p = self.pieces[n]
            q = self.piece(n.replace(a, b), p.pivot * (-1, 1, 1), p.parent.replace(a, b) if p.parent else None)
            q.add(p.mesh.mirror())

    def hide(self, *names):
        """Pieces that exist only inside an animation that gives them scale (channel s), as the ball of an armadillo. Call it before anim()."""
        self.hidden |= set(names)

    def anim(self, name, duration, tracks, loop=True, marks=None):
        tracks = {n: dict(ch) for n, ch in tracks.items()}
        for n in self.hidden:
            tracks.setdefault(n, {}).setdefault("s", keys((0, 0), (duration, 0, "linear")))
        for piece, chans in tracks.items():
            if piece not in self.pieces:
                raise ValueError(f"{name}: unknown piece {piece}")
            for c in chans:
                if c not in CHANNELS:
                    raise ValueError(f"{name}.{piece}: unknown channel {c}")
                for k in chans[c].get("keys", ()):
                    if k[2] not in EASE:
                        raise ValueError(f"{name}.{piece}.{c}: unknown ease {k[2]}, use one of {', '.join(EASE)}")
        self.anims[name] = dict(duration=duration, loop=loop, tracks=tracks, marks=[[t, m] for t, m in sorted((marks or {}).items())])

    # ------------------------------------------------------------ finishing

    def finish(self, floor=.74, top=1.08, grain=.05, seed=5):
        """Light from above painted into the colors, plus a little variation per facet. Neon stays pure."""
        rng = np.random.default_rng(seed)
        lo, hi = self.bounds()
        for p in self.pieces.values():
            m = p.mesh
            h = np.array([(m.v[list(q)].mean(0)[1] - lo[1]) / (hi[1] - lo[1]) for q in m.f])
            k = (floor + (top - floor) * np.clip(h, 0, 1) ** .8) * (1 + rng.uniform(-grain, grain, len(m.f)))
            hot = np.array([x == "glow" for x in m.k])
            m.c = np.where(hot[:, None], m.c, np.clip(m.c * k[:, None], 0, 1))
        return self

    def bounds(self):
        v = np.concatenate([p.mesh.v for p in self.pieces.values() if len(p.mesh.v)])
        return v.min(0), v.max(0)

    @property
    def tris(self):
        return sum(p.mesh.tris for p in self.pieces.values())

    # ------------------------------------------------------------ posing

    def pose(self, anim=None, t=0.):
        """World matrix (Roblox space) of every joint. Scale belongs to one piece and never reaches its children, as with Motor6D in the game."""
        a, out, bare = self.anims.get(anim), {}, {}
        for n, p in self.pieces.items():
            ch = a["tracks"].get(n, {}) if a else {}
            g = lambda c, z=0.: value(ch[c], t, a["duration"]) if c in ch else z
            M = np.eye(4)
            base = self.pieces[p.parent].pivot if p.parent else np.zeros(3)
            M[:3, :3] = rot(g("rx"), g("ry"), g("rz"))
            M[:3, 3] = p.pivot - base + (g("x"), g("y"), g("z"))
            bare[n] = bare[p.parent] @ M if p.parent else M
            out[n] = bare[n] @ np.diag([*[max(g("s", 0. if n in self.hidden else 1.), 1e-3)] * 3, 1.])
        return out

    def build(self):
        for n, p in self.pieces.items():
            if len(p.mesh.f):
                self.objects[n] = look.to_object(p.mesh, f"{self.name}_{n}", self.pitch, p.pivot, self.smooth, self.outline, self.toon)
        self.show()
        return self

    def show(self, anim=None, t=0., at=(0, 0, 0), yaw=0.):
        B, G = look.TO_BLENDER, np.eye(4)
        G[:3, :3], G[:3, 3] = rot(0, yaw, 0), at
        for n, M in self.pose(anim, t).items():
            if n in self.objects:
                self.objects[n].matrix_world = B @ Matrix((G @ M).tolist()) @ B.inverted()

    # ------------------------------------------------------------ export

    def data(self):
        """What Studio needs: joints, sizes, neon colors and animations. Same names as the meshes in the GLB."""
        pieces = []
        for n, p in self.pieces.items():
            parts = []
            for name, m, neon in self.split(n):
                lo, hi = m.v.min(0), m.v.max(0)
                parts.append(dict(name=name, center=_r((lo + hi) / 2 - p.pivot), size=_r(hi - lo), neon=_r(neon) if neon is not None else None, tris=m.tris))
            pieces.append(dict(name=n, parent=p.parent, pivot=_r(p.pivot), parts=parts))
        lo, hi = self.bounds()
        return dict(name=self.name, pitch=self.pitch, low=_r(lo), high=_r(hi), pieces=pieces, anims=self.anims)

    def split(self, n):
        """Body of a piece, then one mesh per neon color (a Neon MeshPart has a single color)."""
        m = self.pieces[n].mesh
        out, body = [], [i for i, k in enumerate(m.k) if k != "glow"]
        if body:
            out.append((n, _subset(m, body), None))
        groups = {}
        for i, k in enumerate(m.k):
            if k == "glow":
                hue = m.c[i] / max(m.c[i].max(), 1e-3)          # shades of one neon color count as one part
                groups.setdefault(tuple(np.round(hue * 5).astype(int)), []).append(i)
        for j, (_, idx) in enumerate(sorted(groups.items(), key=lambda g: -len(g[1])), 1):
            out.append((f"{n}_Neon{j}", _subset(m, idx), m.c[idx][m.c[idx].sum(1).argmax()]))
        return out


def _r(v):
    return [round(float(x), 4) for x in v]


def _subset(m, idx) -> Mesh:
    used = sorted({i for j in idx for i in m.f[j]})
    at = {o: k for k, o in enumerate(used)}
    out = Mesh(m.v[used], [tuple(at[i] for i in m.f[j]) for j in idx])
    out.c, out.k, out.uv = m.c[idx], [m.k[j] for j in idx], [m.uv[j] for j in idx]
    return out
