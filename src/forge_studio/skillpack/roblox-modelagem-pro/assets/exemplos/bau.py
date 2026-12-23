"""Stylised treasure chest, lid apart so it can open. Run: python bau.py <out_dir>
Front = +Y, feet at z = 0. The lid's origin is on the hinge: rotate it there in Roblox."""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "scripts"))
import forge3d as f

OUT = sys.argv[-1] if len(sys.argv) > 1 else "build"
f.reset()
wood = f.mat("wood", "#7a4526", 0, 0.7, edge=0.3, ao=0.7, bevel=0.03, ao_dist=0.35, grime=0.22, top="#a3622f")
dark = f.mat("dark", "#4c2a1b", 0, 0.8, edge=0.2, ao=0.7, bevel=0.03, ao_dist=0.3, grime=0.2)
iron = f.mat("iron", "#4d5566", 0.85, 0.42, edge=0.55, ao=0.6, bevel=0.025, ao_dist=0.25, grime=0.15)
gold = f.mat("gold", "#e8ab3c", 0.85, 0.28, edge=0.6, ao=0.6, bevel=0.02, ao_dist=0.2)
glow = f.mat("glow", "#ffd36b", glow=2.0, edge=0, ao=0)
W, D, H = 1.5, 0.95, 1.35                     # half width, half depth, height of the box
HINGE = (0, -D + 0.04, H)


def plank(x0, x1, y, z0, z1, thick, lean, tone, seed):
    """A board with its own width, a wavy long side and a slight tilt: no two are equal."""
    n = 5
    wave = lambda i, s: 0.012 * math.sin(i * 2.1 + seed * s)
    lower = [(x0 + (x1 - x0) * i / n, z0 + wave(i, 1.7)) for i in range(n + 1)]
    upper = [(x0 + (x1 - x0) * i / n, z1 + wave(i, 2.9)) for i in range(n, -1, -1)]
    b = f.plate("plank", lower + upper, thick, tone, 0.026, 2, "XZ")
    f.rotate(b, x=lean, y=0.5 * math.sin(seed * 3.3), pivot=((x0 + x1) / 2, 0, z0))
    return f.move(b, y=y)


body = []
heights = [(0.16, 0.575), (0.555, 0.92), (0.9, H)]            # uneven boards, slightly overlapped (no slits); the box narrows downwards
for k, (z0, z1) in enumerate(heights):
    inset = 0.1 * (1 - (z0 + z1) / 2 / H)
    for s in (1, -1):
        body.append(plank(-W + inset, W - inset, s * (D - inset), z0, z1, 0.12, -s * 5, [wood, dark, wood][k] if s > 0 else wood, k * 2 + s))
        side = plank(-D + inset, D - inset, 0, z0, z1, 0.12, -5 * s, wood, k * 3 + s + 7)
        f.rotate(side, z=90 * s)
        body.append(f.move(side, x=-s * (W - inset)))
floor = f.plate("floor", [(-W + 0.1, -D + 0.1), (W - 0.1, -D + 0.1), (W - 0.1, D - 0.1), (-W + 0.1, D - 0.1)], 0.12, dark, 0.02, 1, "XY")
body.append(f.move(floor, z=0.24))
# Corner irons wrap around the edge and end in a foot.
for sx in (-1, 1):
    for sy in (-1, 1):
        path = [(sx * (W - 0.12), sy * (D - 0.12), 0.0), (sx * (W - 0.1), sy * (D - 0.1), 0.18), (sx * (W - 0.045), sy * (D - 0.045), 0.7), (sx * (W + 0.0), sy * (D + 0.0), H + 0.01)]
        body.append(f.sweep("corner", f.spline(path, 9), f.circle(12, 0.15, 0.15, 5), [1.35, 1.2, 1.02, 0.95, 0.92, 0.92, 0.95, 1.05, 1.12], iron, up=(0, 1, 0)))
rim = f.spline([(-W, D, H - 0.03), (W, D, H - 0.03), (W, -D, H - 0.03), (-W, -D, H - 0.03)], 4)
for a, b in (((-W, D), (W, D)), ((-W, -D), (W, -D)), ((-W, -D), (-W, D)), ((W, -D), (W, D))):
    body.append(f.sweep("rim", [(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, H - 0.05) for t in (0, 0.02, 0.98, 1)],
                        f.circle(10, 0.075, 0.075, 4), [0.8, 1, 1, 0.8], iron, up=(0, 0, 1)))
# Treasure: a heap that rises above the rim, coins at random angles, one crown jewel.
import numpy as np
rng = np.random.default_rng(4)
HEAP = [(1.0, 0.27), (0.97, 1.0), (0.7, 1.2), (0.36, 1.33), (0.05, 1.37)]
heap = f.lathe("heap", HEAP, gold, 22, squash=0.76)
f.scaled(heap, x=1.32)
body.append(heap)
for i in range(30):
    a, r = rng.uniform(0, math.tau), rng.uniform(0.05, 0.9)
    x, y = 1.32 * r * math.cos(a), 0.76 * r * math.sin(a)
    z = np.interp(r, [p[0] for p in HEAP][::-1], [p[1] for p in HEAP][::-1]) + 0.01      # lying on the heap, not above it
    coin = f.lathe("coin", [(0.12, -0.026), (0.155, -0.02), (0.162, 0.0), (0.155, 0.02), (0.125, 0.026), (0.115, 0.014)], gold, 12)
    f.rotate(coin, x=rng.uniform(-32, 32), y=rng.uniform(-32, 32))
    body.append(f.move(coin, x, y, z))
jewel = f.gem("jewel", 0.13, 0.36, glow, 6, seed=3)
f.rotate(jewel, x=24, y=-18)
body.append(f.move(jewel, 0.3, 0.22, 1.2))
plate_ = f.plate("lockplate", [(-0.2, 0.96), (0.2, 0.96), (0.27, 1.12), (0.22, H + 0.02), (-0.22, H + 0.02), (-0.27, 1.12)], 0.08, gold, 0.02, 2, "XZ")
body.append(f.move(plate_, y=D + 0.09))
box = f.join("Chest", body)

# Lid: barrel boards on an arc, thicker iron bands with a raised edge, a lock tongue. Built closed, then opened.
lid = []
arc = [math.pi * (i + 0.5) / 7 for i in range(7)]
for i, a in enumerate(arc):
    y, z = D * 1.0 * math.cos(a), 0.62 * math.sin(a)
    tone = dark if i in (1, 4) else wood
    b = plank(-W, W, 0, -0.235, 0.235, 0.12, 0, tone, i + 11)
    slope = math.degrees(math.atan2(0.62 * math.cos(a), -D * math.sin(a)))
    f.rotate(b, x=slope - 90)
    lid.append(f.move(b, y=y, z=H + 0.03 + z))
for x, big in ((-W + 0.02, 1.15), (-0.62, 1), (0.62, 1), (W - 0.02, 1.15)):
    path = [(x, (D + 0.05) * math.cos(t), H + 0.03 + 0.69 * math.sin(t)) for t in [math.pi * i / 16 for i in range(17)]]
    lid.append(f.sweep("band", path, f.circle(10, 0.12 * big, 0.055, 4), None, iron, up=(0, 0, 1)))
    for t in (0.12, 0.34, 0.66, 0.88):
        a = math.pi * t
        rivet = f.lathe("rivet", [(0.045, 0), (0.05, 0.02), (0.035, 0.045), (0.01, 0.055)], gold, 8)
        f.rotate(rivet, x=-90 + 180 * t)
        lid.append(f.move(rivet, x, (D + 0.1) * math.cos(a), H + 0.03 + 0.74 * math.sin(a)))
for s in (-1, 1):                              # closed ends
    end = f.plate("end", [((D - 0.02) * math.cos(math.pi * i / 12), 0.6 * math.sin(math.pi * i / 12)) for i in range(13)], 0.1, dark, 0.02, 1, "YZ")
    lid.append(f.move(end, x=s * (W - 0.1), z=H + 0.03))
tongue = f.plate("tongue", [(-0.12, 1.1), (0.12, 1.1), (0.15, 1.3), (0.13, 1.5), (-0.13, 1.5), (-0.15, 1.3)], 0.09, iron, 0.022, 2, "XZ")
lid.append(f.move(tongue, y=D + 0.15))
top = f.join("ChestLid", lid)
f.move(top, *(-c for c in HINGE))              # origin on the hinge
top.location = HINGE

f.bake(box, os.path.join(OUT, "textures"), 1024)
f.bake(top, os.path.join(OUT, "textures"), 1024)
f.audit([box, top], 9000)
f.export([box, top], os.path.join(OUT, "Chest"))
top.rotation_euler = (math.radians(62), 0, 0)
f.silhouette([box, top], os.path.join(OUT, "silhueta.png"))
f.sheet([box, top], os.path.join(OUT, "bau.png"))
