"""Two-handed fantasy greatsword. Run: python espadao.py <out_dir>
Origin = main hand (second hand 0.6 below), blade +Z, edge +Y. Fits the clips costas_* and espadao_*."""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "scripts"))
import forge3d as f

OUT = sys.argv[-1] if len(sys.argv) > 1 else "build"
os.makedirs(OUT, exist_ok=True)
f.reset()
steel = f.mat("steel", "#56606f", 0.9, 0.34, edge=0.45, ao=0.5, bevel=0.02, ao_dist=0.25, grime=0.18, top="#7d8a9c")
edge = f.mat("edge", "#dbe6f2", 0.9, 0.18, edge=0.0, ao=0.1)
brass = f.mat("brass", "#c58a3a", 0.85, 0.34, edge=0.6, ao=0.7, bevel=0.018, ao_dist=0.2, grime=0.2)
leather = f.mat("leather", "#4a2a20", 0, 0.75, edge=0.25, ao=0.75, bevel=0.012, ao_dist=0.1, grime=0.2)
rune = f.mat("rune", "#ff8a2a", glow=3.0, edge=0, ao=0)

# Blade: each section is a hollow-ground diamond. The outline does the storytelling: narrow above the guard, a
# hook (parrying lug), then widening towards a heavy tip, so the weight is visible before it swings.
Z0 = 0.95
front = [(0.0, 0.20), (0.10, 0.20), (0.16, 0.36), (0.19, 0.40), (0.215, 0.26), (0.34, 0.27), (0.6, 0.31), (0.82, 0.36), (0.9, 0.35), (1.0, 0.02)]
back = [(0.0, 0.20), (0.10, 0.20), (0.15, 0.30), (0.175, 0.32), (0.2, 0.24), (0.34, 0.25), (0.6, 0.28), (0.78, 0.30), (0.86, 0.22), (1.0, 0.0)]
LENGTH = 4.15


def at(profile, t):
    for (a, x), (b, y) in zip(profile, profile[1:]):
        if t <= b:
            k = (t - a) / (b - a)
            return x + (y - x) * k
    return profile[-1][1]


steps = sorted({round(i / 30, 4) for i in range(31)} | {p[0] for p in front} | {p[0] for p in back})
sections = []
for t in steps:
    z = Z0 + LENGTH * t
    fy, by = at(front, t), -at(back, t)
    th = 0.105 * (1 - 0.35 * t) * (0.25 if t >= 0.999 else 1)
    span = fy - by
    half = [(0.0, fy), (th * 0.42, fy - span * 0.15), (th, fy - span * 0.34), (th, by + span * 0.34), (th * 0.42, by + span * 0.15)]
    ring = half + [(0.0, by)] + [(-x, y) for x, y in reversed(half[1:])]
    sections.append([(x, y, z) for x, y in ring])
blade = f.loft("blade", sections, [steel, edge], seg_mats=[1, 0, 0, 0, 1, 1, 0, 0, 0, 1], smooth=14)
# Fuller cut into both faces, runes lying at its bottom.
cutters = []
for s in (-1, 1):
    c = f.sweep("fuller", [(0, 0, z) for z in (Z0 + 0.95, Z0 + 1.05, Z0 + 2.95, Z0 + 3.12)], f.circle(10, 0.07, 0.075, 2.5),
                [0.35, 1, 0.85, 0.2], steel, up=(0, 1, 0))
    cutters.append(f.move(c, x=s * 0.115))
f.cut(blade, cutters)
GLYPHS = [[(0, 0, 0, 6), (0, 1, 3, 3), (3, 3, 0, 5)], [(2, 0, 0, 3), (0, 3, 2, 6), (2, 6, 4, 3)], [(0, 6, 2, 0), (2, 0, 4, 6), (1, 3, 3, 3)],
          [(3, 0, 1, 2), (1, 2, 3, 4), (3, 4, 1, 6)], [(2, 0, 2, 6), (0, 1, 4, 1), (0, 5, 2, 3)]]
runes = []
for s in (-1, 1):
    for i, glyph in enumerate(GLYPHS):
        for x0, y0, x1, y1 in glyph:
            a, b = ((x0 - 2) * 0.022, (3 - y0) * 0.036), ((x1 - 2) * 0.022, (3 - y1) * 0.036)
            z = Z0 + 1.22 + i * 0.37
            runes.append(f.sweep("rune", [(s * 0.052, a[0], z + a[1]), (s * 0.052, (a[0] + b[0]) / 2, z + (a[1] + b[1]) / 2), (s * 0.052, b[0], z + b[1])],
                                 f.circle(6, 0.014, 0.022), [0.7, 1.1, 0.7], rune, up=(1, 0, 0)))

# Guard: one swept silhouette, thick in the middle, tips turned towards the enemy.
outline = [(0.0, 1.06), (0.2, 1.0), (0.42, 0.98), (0.62, 1.08), (0.76, 1.27), (0.8, 1.24), (0.76, 1.0), (0.62, 0.84), (0.4, 0.76), (0.2, 0.74), (0.0, 0.68)]
outline = outline + [(-y, z) for y, z in outline[-2:0:-1]]
guard = f.plate("guard", outline, 0.24, brass, 0.0, plane="YZ", taper=0.8)
f.add_bevel(guard, 0.022, 2)
gem = f.ball("gem", (0, 0, 0.88), (0.17, 0.085, 0.11), rune, 14)
collar = [f.sweep("ring", [(0, 0, z) for z in (z0, z0 + 0.02, z0 + 0.08, z0 + 0.1)], f.circle(16, 0.125, 0.15, 2.4), [0.9, 1.05, 1.05, 0.9], brass, up=(0, 1, 0))
          for z0 in (0.62, -0.32)]

# Grip: 1.6 long, waisted twice (one waist per hand), leather strap wound over it.
zs = [-1.02 + 1.76 * i / 24 for i in range(25)]
swell = [1 + 0.1 * math.cos((z + 0.27) * math.tau / 0.88) for z in zs]
core = f.sweep("core", [(0, 0, z) for z in zs], f.circle(14, 0.09, 0.115, 2.3), swell, leather, up=(0, 1, 0))
strap_path, normals = [], []
TURNS = 11
for i in range(TURNS * 12 + 1):
    t = i / (TURNS * 12)
    a, z = math.tau * TURNS * t, -0.98 + 1.58 * t
    k = 1.05 * (1 + 0.1 * math.cos((z + 0.27) * math.tau / 0.88))
    strap_path.append((0.09 * k * math.cos(a), 0.115 * k * math.sin(a), z))
    normals.append((math.cos(a) / 0.09, math.sin(a) / 0.115, 0))
strap = f.sweep("strap", strap_path, [(-0.055, -0.014), (0.055, -0.014), (0.044, 0.016), (-0.044, 0.016)], None, leather, normals=normals)
pommel = f.lathe("pommel", [(0.1, -0.97), (0.14, -1.02), (0.14, -1.07), (0.1, -1.13), (0.17, -1.24), (0.2, -1.34), (0.17, -1.44), (0.08, -1.5), (0.05, -1.56), (0.02, -1.6)], brass, 16, squash=0.75)
sword = f.join("Greatsword", [blade, *runes, guard, gem, *collar, core, strap, pommel])

f.silhouette([sword], os.path.join(OUT, "silhueta.png"))
f.bake(sword, os.path.join(OUT, "textures"), 1024)
f.audit([sword], 7000)
f.export([sword], os.path.join(OUT, "Greatsword"))
f.sheet([sword], os.path.join(OUT, "espadao.png"), views=[((1, 0.25, 0.1), False), ((1, 0.25, 0.1), True)], cell=(480, 1100))
