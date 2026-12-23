"""Katana + saya (sheath). Run: python katana.py <out_dir>
Origin = centre of the grip, blade +Z, cutting edge +Y (front). Total length about 5.1 studs."""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "scripts"))
import forge3d as f

OUT = sys.argv[-1] if len(sys.argv) > 1 else "build"
GRIP, BLADE, CURVE = 0.62, 3.7, 0.026          # half grip, blade length, backward curve
f.reset()
steel = f.mat("steel", "#5d6675", 0.9, 0.28, edge=0.25, ao=0.25, bevel=0.012, ao_dist=0.15)
hamon = f.mat("hamon", "#e6eef6", 0.9, 0.16, edge=0.0, ao=0.1)
gold = f.mat("gold", "#d9a441", 0.85, 0.3, edge=0.6, ao=0.7, bevel=0.012, ao_dist=0.12)
silk = f.mat("silk", "#1d2233", 0, 0.75, edge=0.14, ao=0.75, bevel=0.012, ao_dist=0.09)
ray = f.mat("ray", "#e9dcc0", 0, 0.7, edge=0.1, ao=0.7, ao_dist=0.09)
lacquer = f.mat("lacquer", "#8f1420", 0.05, 0.16, edge=0.3, ao=0.4, top="#3b0711", bevel=0.02)
cord = f.mat("cord", "#e2b04a", 0, 0.7, edge=0.3, ao=0.7, bevel=0.012, ao_dist=0.08)


def bend(z):
    return -CURVE * max(z - GRIP, 0) ** 2


# Blade: 9-point section (edge, hamon line, ridge, back) lofted along the curve. The tip sweeps the
# edge back to the spine in the last 9%, which is what makes it a katana and not a long triangle.
sections = []
steps = [i / 26 for i in range(24)] + [0.915, 0.935, 0.955, 0.972, 0.986, 0.996]
for t in steps:
    z = GRIP + 0.1 + BLADE * t
    w = 0.27 * (1 - 0.22 * t)
    th = 0.075 * (1 - 0.3 * t)
    tip = max(0.0, (t - 0.905) / 0.095)
    front = w * 0.5 - w * tip ** 1.7
    back = -w * 0.5
    span = front - back
    th *= max(1 - tip ** 3, 0.12)
    y = bend(z)
    half = [(0, front), (th * 0.30, front - span * 0.27), (th * 0.5, back + span * 0.30), (th * 0.32, back + span * 0.05)]
    ring = half + [(0, back)] + [(-x, yy) for x, yy in reversed(half[1:])]
    sections.append([(x, yy + y, z) for x, yy in ring])
blade = f.loft("blade", sections, [steel, hamon], seg_mats=[1, 0, 0, 0, 0, 0, 0, 1], smooth=12)
habaki = f.sweep("habaki", [(0, 0, GRIP + 0.06), (0, 0, GRIP + 0.13), (0, 0, GRIP + 0.27), (0, 0, GRIP + 0.29)],
                 f.circle(16, 0.062, 0.155, 3), [1, 1.05, 0.97, 0.9], gold, up=(0, 1, 0))

# Guard: four-lobed outline with two slots, bevelled. Drawn like a logo, not a disc.
outline = []
for i in range(48):
    a = math.tau * i / 48
    r = 0.36 + 0.045 * math.cos(4 * a) - 0.02 * math.cos(8 * a)
    outline.append((r * 0.92 * math.cos(a), r * math.sin(a)))
guard = f.plate("guard", outline, 0.07, gold, 0.0, plane="XY")
slots = []
for s in (-1, 1):
    pts = [(s * (0.2 + 0.05 * math.cos(math.tau * k / 14)), 0.11 * math.sin(math.tau * k / 14)) for k in range(14)]
    slots.append(f.plate("slot", pts, 0.3, None, 0, plane="XY"))
f.cut(guard, slots)
f.add_bevel(guard, 0.014, 2)
f.move(guard, z=GRIP + 0.035)

# Grip: oval core, waisted, with two flat ribbons wound in opposite directions (diamond pattern).
def radius(z):
    return 1.0 - 0.09 * math.cos(math.pi * z / GRIP * 0.5) + 0.05 * abs(z / GRIP) ** 3


RX, RY = 0.088, 0.135
zs = [-GRIP + 2 * GRIP * i / 14 for i in range(15)]
core = f.sweep("core", [(0, 0, z) for z in zs], f.circle(16, RX, RY, 2.4), [radius(z) for z in zs], ray, up=(0, 1, 0))
wraps = []
TURNS, N = 5, 5 * 14
for direction in (1, -1):
    path, normals = [], []
    for i in range(N + 1):
        t = i / N
        a = direction * math.tau * TURNS * t + math.pi / 2
        z = (-GRIP + 0.03) + (2 * GRIP - 0.06) * t
        lift = 1.0 + (0.05 if direction > 0 else 0.0)
        k = radius(z) * lift
        path.append((RX * k * 1.06 * math.cos(a), RY * k * 1.06 * math.sin(a), z))
        normals.append((math.cos(a) / RX, math.sin(a) / RY, 0))
    ribbon = [(-0.052, -0.012), (0.052, -0.012), (0.044, 0.014), (-0.044, 0.014)]
    wraps.append(f.sweep("wrap", path, ribbon, None, silk, normals=normals))
collar = f.sweep("fuchi", [(0, 0, GRIP - 0.09), (0, 0, GRIP - 0.07), (0, 0, GRIP - 0.01), (0, 0, GRIP + 0.005)],
                 f.circle(18, 0.108, 0.16, 2.4), [0.95, 1.05, 1.08, 1.0], gold, up=(0, 1, 0))
cap = f.sweep("kashira", [(0, 0, -GRIP - 0.1), (0, 0, -GRIP - 0.085), (0, 0, -GRIP - 0.03), (0, 0, -GRIP + 0.05), (0, 0, -GRIP + 0.06)],
              f.circle(18, 0.108, 0.16, 2.4), [0.6, 0.88, 1.06, 1.08, 1.0], gold, up=(0, 1, 0))
charm = f.gem("menuki", 0.03, 0.2, gold, 5)
f.move(charm, x=RX + 0.012, z=-0.1)
katana = f.join("Katana", [blade, habaki, guard, core, *wraps, collar, cap, charm])

# Saya: superellipse sleeve that follows the same curve, with mouth, cord knot and end cap.
SX, SY = 0.08, 0.165
L0, L1 = GRIP + 0.075, GRIP + 0.1 + BLADE + 0.12
zs = [L0 + (L1 - L0) * i / 26 for i in range(27)]
path = [(0, bend(z), z) for z in zs]
sleeve = f.sweep("sleeve", path, f.circle(18, SX, SY, 2.8),
                 [1.0 if i < 22 else 1 - 0.05 * (i - 21) for i in range(27)], lacquer, up=(0, 1, 0))


def ring_at(name, z0, z1, grow, material):
    zz = [z0, z0 + 0.012, z1 - 0.012, z1]
    return f.sweep(name, [(0, bend(z), z) for z in zz], f.circle(18, SX, SY, 2.8),
                   [grow * 0.95, grow, grow, grow * 0.95], material, up=(0, 1, 0))


mouth = ring_at("mouth", L0 - 0.005, L0 + 0.13, 1.14, gold)
band = ring_at("band", L0 + 1.0, L0 + 1.06, 1.1, gold)
kz = L1 - 0.3
chape = f.sweep("chape", [(0, bend(z), z) for z in (kz, kz + 0.015, L1 - 0.02, L1 + 0.03, L1 + 0.045)],
                f.circle(18, SX, SY, 2.8), [1.0, 1.05, 0.9, 0.72, 0.4], gold, up=(0, 1, 0))
knob = f.plate("knob", [(0.08, 0), (0.15, 0.05), (0.18, 0.14), (0.18, 0.26), (0.15, 0.35), (0.08, 0.4)], 0.13, gold, 0.03, plane="YZ")
f.scaled(knob, y=-1)
f.move(knob, y=bend(L0 + 0.6), z=L0 + 0.42)
cords = []
for i in range(5):
    z = L0 + 0.34 + i * 0.062 + (0.28 if i > 1 else 0)
    loop = [(0.094 * math.cos(math.tau * k / 18), bend(z) + 0.18 * math.sin(math.tau * k / 18), z + 0.02 * math.sin(math.tau * k / 18))
            for k in range(18)]
    cords.append(f.sweep("cord", loop, f.circle(6, 0.026), None, cord, closed=True))
saya = f.join("Saya", [sleeve, mouth, band, chape, knob, *cords])

for ob, size in ((katana, 1024), (saya, 1024)):
    f.bake(ob, os.path.join(OUT, "textures"), size)
f.audit([katana, saya], 7000)
f.export([katana], os.path.join(OUT, "Katana"))
f.export([saya], os.path.join(OUT, "Saya"))
f.move(saya, y=-1.1)
f.sheet([katana, saya], os.path.join(OUT, "katana.png"), views=[((1, 0.12, 0.05), False), ((1, 0.12, 0.05), True)], cell=(520, 1100))
