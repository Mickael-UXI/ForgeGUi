"""Stylised sci-fi pistol. Run: python pistola.py <out_dir>
Origin = palm of the grip, barrel towards +Y (front). About 1.9 studs long. Slide is a separate mesh."""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "scripts"))
import forge3d as f

OUT = sys.argv[-1] if len(sys.argv) > 1 else "build"
f.reset()
dark = f.mat("dark", "#2a2f3a", 0.35, 0.45, edge=0.35, ao=0.7, bevel=0.015, ao_dist=0.18)
shell = f.mat("shell", "#e8ebf0", 0.1, 0.35, edge=0.15, ao=0.6, bevel=0.015, ao_dist=0.18, top="#cfd6e2")
accent = f.mat("accent", "#ff6a1f", 0.1, 0.4, edge=0.4, ao=0.5, bevel=0.012, ao_dist=0.15)
steel = f.mat("steel", "#8b95a5", 0.9, 0.28, edge=0.4, ao=0.6, bevel=0.01, ao_dist=0.12)
energy = f.mat("energy", "#46e6ff", glow=3.0, edge=0, ao=0)
rubber = f.mat("rubber", "#171a21", 0, 0.8, edge=0.25, ao=0.7, bevel=0.012, ao_dist=0.1)

# Outlines are drawn in the YZ plane (y = forward, z = up), like tracing a side view.
frame = f.plate("frame", [(-0.42, 0.34), (-0.36, 0.24), (-0.22, 0.2), (0.12, 0.2), (0.2, 0.26), (0.5, 0.27),
                          (0.92, 0.3), (1.02, 0.36), (1.02, 0.48), (-0.4, 0.48)], 0.25, dark, 0.028, 2, "YZ")
grip = f.plate("grip", [(-0.2, 0.26), (-0.36, 0.22), (-0.35, 0.1), (-0.42, -0.12), (-0.5, -0.36), (-0.47, -0.42), (-0.2, -0.46),
                        (-0.15, -0.42), (-0.12, -0.2), (-0.05, -0.04), (-0.02, 0.1), (0.06, 0.22)], 0.23, dark, 0.045, 3, "YZ")
panels = []
for s in (-1, 1):
    p = f.plate("panel", [(-0.17, 0.12), (-0.3, 0.1), (-0.37, -0.12), (-0.43, -0.33), (-0.22, -0.36), (-0.17, -0.16), (-0.1, 0.02)],
                0.05, rubber, 0.016, 2, "YZ")
    grooves = []
    for i in range(5):
        g = f.soft_box("g", (0.05, 0.5, 0.022), None, 0.004, 1)
        f.rotate(g, x=12)
        grooves.append(f.move(g, x=s * 0.032, y=-0.28 - i * 0.022, z=0.03 - i * 0.078))
    f.cut(p, grooves)
    panels.append(f.move(p, x=s * 0.115))
magazine = f.plate("magazine", [(-0.52, -0.38), (-0.17, -0.42), (-0.13, -0.49), (-0.18, -0.525), (-0.53, -0.49), (-0.56, -0.43)],
                   0.25, accent, 0.02, 2, "YZ")
guard_path = f.spline([(0, -0.08, -0.02), (0, 0.06, -0.09), (0, 0.24, -0.08), (0, 0.33, 0.04), (0, 0.32, 0.16), (0, 0.36, 0.27)], 18)
guard = f.sweep("guard", guard_path, f.circle(8, 0.06, 0.026, 3), None, dark, up=(1, 0, 0))
f.shade(guard, 40)
trigger = f.sweep("trigger", f.spline([(0, 0.13, 0.24), (0, 0.15, 0.14), (0, 0.12, 0.06), (0, 0.15, 0.0)], 10),
                  f.circle(8, 0.034, 0.03, 3), [1.2, 1.15, 1.1, 1, 1, 0.95, 0.9, 0.85, 0.8, 0.6], accent, up=(1, 0, 0))
rail = f.plate("rail", [(0.46, 0.27), (0.5, 0.2), (0.86, 0.22), (0.9, 0.3)], 0.17, steel, 0.015, 1, "YZ")
body = f.join("Pistol", [frame, grip, *panels, magazine, guard, trigger, rail])

# Slide: superellipse shell with chamfered nose, vents cut with booleans and an energy cell inside.
ys = [-0.47, -0.44, -0.3, 0.4, 0.86, 1.0, 1.05]
scale = [(0.86, 0.8), (1, 1), (1, 1), (1, 1), (1, 1), (0.92, 0.9), (0.78, 0.7)]
slide = f.sweep("slide", [(0, y, 0.63) for y in ys], f.circle(20, 0.155, 0.165, 4.5), scale, shell, up=(0, 0, 1))
cuts = []
for i in range(4):
    c = f.soft_box("c", (0.6, 0.075, 0.13), dark, 0.02, 1)
    f.rotate(c, x=-25)
    cuts.append(f.move(c, y=0.3 + i * 0.145, z=0.665))
for i in range(5):
    c = f.soft_box("c", (0.6, 0.026, 0.24), dark, 0.006, 1)
    f.rotate(c, x=-14)
    cuts += [f.move(c, x=0.44, y=-0.36 + i * 0.055, z=0.63), f.move(f.copy(c), x=-0.88 + 0, y=0, z=0)]
f.cut(slide, cuts)
f.add_bevel(slide, 0.008, 1, 35, 40)
cell = f.lathe("cell", [(0.05, 0.12), (0.085, 0.16), (0.085, 0.86), (0.05, 0.9)], energy, 14, axis="Y")
f.move(cell, z=0.655)
muzzle = f.lathe("muzzle", [(0.045, 0.7), (0.1, 0.9), (0.118, 1.02), (0.118, 1.1), (0.135, 1.115), (0.135, 1.2), (0.115, 1.22),
                            (0.07, 1.22), (0.055, 1.18), (0.05, 1.0)], steel, 20, axis="Y")
f.move(muzzle, z=0.62)
core = f.lathe("core", [(0.01, 1.05), (0.052, 1.06), (0.052, 1.1), (0.01, 1.11)], energy, 14, axis="Y")
f.move(core, z=0.62)
stripe = [f.move(f.plate("stripe", [(-0.02, 0.0), (0.16, 0.0), (0.11, 0.075), (-0.07, 0.075)], 0.03, accent, 0.008, 1, "YZ"),
                 x=s * 0.153, y=0.06, z=0.53) for s in (-1, 1)]
sights = [f.plate("rear", [(-0.42, 0.77), (-0.4, 0.86), (-0.3, 0.86), (-0.24, 0.77)], 0.13, dark, 0.012, 1, "YZ"),
          f.plate("front", [(0.8, 0.77), (0.84, 0.87), (0.89, 0.87), (0.93, 0.77)], 0.05, accent, 0.01, 1, "YZ")]
notch = f.move(f.soft_box("n", (0.045, 0.4, 0.08), dark, 0.004, 1), y=-0.35, z=0.86)
f.cut(sights[0], notch)
slide = f.join("PistolSlide", [slide, cell, muzzle, core, *stripe, *sights])

for ob in (body, slide):
    f.bake(ob, os.path.join(OUT, "textures"), 1024)
f.audit([body, slide], 6000)
f.export([body, slide], os.path.join(OUT, "Pistol"))
f.sheet([body, slide], os.path.join(OUT, "pistola.png"), views=[((1, 0.8, 0.35), False), ((1, 0.01, 0.0), False), ((-0.9, -0.7, 0.5), False), ((1, 0.8, 0.35), True)])
