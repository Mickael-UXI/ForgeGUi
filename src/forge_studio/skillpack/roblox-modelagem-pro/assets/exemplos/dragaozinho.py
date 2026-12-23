"""Baby dragon: organic workflow (fuse -> paint -> decimate -> bake from high). python dragaozinho.py <out_dir>
Front = +Y. Feet at z = 0. About 3.6 studs tall. Wings are separate meshes so they can be animated."""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "scripts"))
import forge3d as f

OUT = sys.argv[-1] if len(sys.argv) > 1 else "build"
f.reset()
SKIN, DEEP, BELLY, PINK = "#2fb58c", "#137a72", "#ffe6b0", "#ff8f9c"
skin = f.mat("skin", SKIN, 0, 0.55, edge=0, ao=0.5, ao_dist=0.7, vertex=True)
horn = f.mat("horn", "#c98a4b", 0, 0.45, edge=0.2, ao=0.5, top="#fff1d0", ao_dist=0.3)
claw = f.mat("claw", "#fff1d0", 0, 0.4, edge=0.1, ao=0.5, ao_dist=0.15)
spike = f.mat("spike", "#ff7a3c", 0, 0.5, edge=0.25, ao=0.5, top="#ffc04d", ao_dist=0.3)
bone = f.mat("bone", DEEP, 0, 0.5, edge=0.2, ao=0.5, ao_dist=0.3)
web = f.mat("web", "#ff7a3c", 0, 0.6, edge=0.1, ao=0.4, top="#ffc04d", ao_dist=0.4)
white = f.mat("white", "#ffffff", 0, 0.15, edge=0, ao=0.2, ao_dist=0.2)
iris = f.mat("iris", "#ff9d1e", 0, 0.15, edge=0, ao=0, top="#8a2a00")
pupil = f.mat("pupil", "#16101f", 0, 0.1, edge=0, ao=0)
shine = f.mat("shine", "#ffffff", glow=1.0, edge=0, ao=0)

# 1. Volumes. The head is 45% of the height and the pear body leans back: that is the "baby" read.
parts = [
    f.ball("belly", (0, 0, 0.92), (0.66, 0.6, 0.72)),
    f.ball("chest", (0, 0.04, 1.4), (0.47, 0.44, 0.45)),
    f.ball("skull", (0, 0.1, 2.32), (0.86, 0.76, 0.72)),
    f.ball("cheeks", (0, 0.42, 2.08), (0.76, 0.5, 0.42)),
    f.ball("snout", (0, 0.78, 2.06), (0.44, 0.38, 0.27)),
    f.ball("chin", (0, 0.62, 1.9), (0.4, 0.36, 0.18)),
    f.tube("tail", [(0, -0.3, 0.62), (0, -0.95, 0.36), (0.18, -1.5, 0.3), (0.55, -1.85, 0.5), (0.72, -1.95, 0.95)],
           [0.42, 0.33, 0.23, 0.15, 0.09], None, 14, 26, smooth=180),
]
for s in (-1, 1):
    parts += [
        f.ball("thigh", (s * 0.5, 0.08, 0.5), (0.34, 0.42, 0.44)),
        f.ball("foot", (s * 0.54, 0.34, 0.17), (0.27, 0.42, 0.18)),
        f.tube("arm", [(s * 0.4, 0.12, 1.42), (s * 0.68, 0.32, 1.22), (s * 0.6, 0.6, 1.14)], [0.19, 0.16, 0.15], None, 12, 12, smooth=180),
        f.ball("hand", (s * 0.58, 0.63, 1.13), (0.17, 0.17, 0.16)),
        f.rotate(f.ball("brow", (s * 0.44, 0.62, 2.7), (0.3, 0.2, 0.12)), y=-s * 14, pivot=(s * 0.44, 0.62, 2.7)),
        f.ball("nostril", (s * 0.17, 1.06, 2.2), (0.1, 0.08, 0.075)),
        f.tube("ear", [(s * 0.72, 0.0, 2.3), (s * 1.08, -0.12, 2.42), (s * 1.42, -0.3, 2.62)], [0.17, 0.15, 0.03], None, 12, 12, squash=0.45, smooth=180),
    ]


def paint(p, n):
    """Belly and muzzle in cream, back darker, cheeks blushed. Soft edges come from blend()."""
    base = f.blend(DEEP, SKIN, (p.z * 0.28 + p.y * 0.55 + 0.35))
    front = 0.0
    if p.z < 1.85:                                         # torso stripe, following the body width
        width = 0.44 * math.sin(max(0.0, min(1.0, (p.z - 0.12) / 1.75)) * math.pi) ** 0.5
        front = max(0.0, min(1.0, (width - abs(p.x)) / 0.07)) * max(0.0, min(1.0, (n.y - 0.05) / 0.2)) * (p.y > 0)
        if p.z > 0.9 and p.y > 0.4 and abs(p.x) > 0.36:    # hands rest in front of the belly
            front = 0.0
    if p.y < -0.3 and p.z < 1.1:                           # underside of the tail
        front = max(0.0, min(1.0, (-n.z - 0.35) / 0.25)) * max(0.0, min(1.0, (-0.3 - p.y) / 0.3))
    if p.z > 1.6 and p.y > 0.55:                           # lower muzzle
        front = max(front, max(0.0, min(1.0, (2.04 - p.z) / 0.06)))
    c = [a + (b - a) * front for a, b in zip(base, f.rgb(BELLY)[:3])]
    if front > 0.5 and p.z < 1.8 and p.y > 0:              # belly plates
        c = [v * (0.78 if (p.z * 5.2) % 1 < 0.13 else 1) for v in c]
    for s in (-1, 1):
        d = (p - f.Vector((s * 0.66, 0.74, 2.04))).length
        k = max(0.0, 1 - d / 0.2) * 0.9
        c = [a + (b - a) * min(1, k * 1.6) for a, b in zip(c, f.rgb(PINK)[:3])]
    return c


high = f.fuse("Body", parts, skin, voxel=0.028, relax=16, paint=paint)

# 2. Hard details stay as separate clean volumes so they keep crisp edges after the bake.
extra = []
for s in (-1, 1):
    extra.append(f.tube("horn", [(s * 0.4, -0.05, 2.86), (s * 0.56, -0.28, 3.2), (s * 0.6, -0.62, 3.4), (s * 0.5, -0.92, 3.42)],
                        [0.17, 0.14, 0.09, 0.015], horn, 9, 14, smooth=30))
    eye = f.ball("eye", (0, 0, 0), (0.25, 0.13, 0.3), white, 20)
    ring = f.ball("iris", (0, 0.055, -0.01), (0.185, 0.1, 0.235), iris, 20)
    dot = f.ball("pupil", (0, 0.105, -0.01), (0.095, 0.068, 0.17), pupil, 16)
    glint = f.ball("glint", (0.07, 0.155, 0.1), (0.055, 0.03, 0.065), shine, 10)
    glint2 = f.ball("glint", (-0.06, 0.158, -0.1), (0.028, 0.02, 0.032), shine, 8)
    for part in (eye, ring, dot, glint, glint2):
        f.rotate(part, x=6, z=-s * 24)
        extra.append(f.move(part, s * 0.45, 0.73, 2.4))
    for i in range(3):
        extra.append(f.tube("toe", [(s * 0.54 + (i - 1) * 0.16, 0.66, 0.13), (s * 0.54 + (i - 1) * 0.18, 0.8, 0.12), (s * 0.54 + (i - 1) * 0.19, 0.87, 0.04)],
                            [0.07, 0.055, 0.012], claw, 7, 5, smooth=40))
        extra.append(f.tube("nail", [(s * 0.58 + (i - 1) * 0.085, 0.75, 1.1), (s * 0.58 + (i - 1) * 0.09, 0.84, 1.07), (s * 0.58 + (i - 1) * 0.09, 0.88, 1.0)],
                            [0.042, 0.034, 0.008], claw, 6, 4, smooth=40))
    extra.append(f.tube("fang", [(s * 0.27, 0.99, 1.97), (s * 0.27, 1.01, 1.9), (s * 0.27, 1.0, 1.83)], [0.05, 0.04, 0.008], claw, 7, 4, smooth=40))
# Back crest: size swells then fades, spacing follows the curve. Repetition with variation.
crest = f.spline([(0, 0.12, 3.02), (0, -0.42, 2.84), (0, -0.62, 2.3), (0, -0.42, 1.72), (0, -0.62, 1.1), (0, -0.98, 0.66), (0.17, -1.48, 0.5)], 10)
for i, (x, y, z) in enumerate(crest):
    h = [0.24, 0.34, 0.36, 0.3, 0.3, 0.36, 0.34, 0.28, 0.22, 0.16][i]
    a = crest[max(i - 1, 0)]
    b = crest[min(i + 1, 9)]
    t = f.Vector(b - a).normalized()
    n = f.Vector((0, -t.z, t.y)) * (1 if -t.z * -1 > 0 or t.y > 0 else 1)
    n = n if n.y < 0.2 and (n.z > -0.2 or n.y < 0) else -n
    p = f.Vector((x, y, z)) - n * 0.08
    out = p + n * (h + 0.08) + t * h * 0.35
    extra.append(f.sweep("spike", [p, p.lerp(out, 0.4), p.lerp(out, 0.8), out], f.circle(7, 0.055, 1.0), [(1, h * 0.55), (0.9, h * 0.42), (0.5, h * 0.18), (0.1, 0.01)],
                         spike, up=t, smooth=40))
tip = f.plate("tailtip", [(0, -0.1), (0.2, 0.08), (0.26, 0.3), (0.1, 0.42), (0, 0.66), (-0.1, 0.42), (-0.26, 0.3), (-0.2, 0.08)], 0.13, spike, 0, taper=0.35)
f.rotate(tip, x=6, y=10, z=25)
extra.append(f.move(tip, 0.74, -1.97, 0.96))

# 3. Low poly from the high one, details shared by both, then project colour + normals.
low = f.copy(high, "BodyLow")
low.data.materials.clear()
f.decimate(low, 4700)
high = f.join("DragonHigh", [high, *[f.copy(e) for e in extra]])
low = f.join("BabyDragon", [low, *extra])
f.bake(low, os.path.join(OUT, "textures"), 1024, high=high)

# 4. Wings: three finger bones and a scalloped membrane with thickness.
wings = []
root, wrist = (0.0, 0.0, 0.0), (0.72, -0.1, 0.52)
tips = [(1.75, -0.3, 0.85), (1.72, -0.34, 0.12), (1.22, -0.26, -0.42), (0.42, -0.12, -0.42)]
bones = [f.tube("bone", [root, (0.4, -0.02, 0.36), wrist], [0.1, 0.075, 0.075], bone, 9, 10)]
bones += [f.tube("bone", [wrist, tuple((a + b) / 2 + (0.06 if k == 2 else 0) for k, (a, b) in enumerate(zip(wrist, t))), t], [0.062, 0.045, 0.014], bone, 8, 10) for t in tips[:3]]
rim = [root, (0.4, -0.02, 0.36), wrist, tips[0]]
for a, b in zip(tips, tips[1:]):
    mid = [(p + q) / 2 for p, q in zip(a, b)]
    pull = [m + (w - m) * 0.24 for m, w in zip(mid, wrist)]
    quarter = [[p + (q - p) * 0.45 for p, q in zip(e, pull)] for e in (a, b)]
    rim += [tuple(v + (w - v) * 0.04 for v, w in zip(quarter[0], wrist)), tuple(pull), tuple(v + (w - v) * 0.04 for v, w in zip(quarter[1], wrist)), b]
rows = [[tuple(w + (r - w) * k for w, r in zip((0.62, -0.08, 0.3), p)) for p in rim] for k in (0.02, 0.35, 0.7, 1.0)]
off = lambda ring, d: [(x, y + d, z) for x, y, z in ring]
membrane = f.loft("membrane", [off(r, 0.022) for r in rows] + [off(r, -0.022) for r in reversed(rows)], web, smooth=60)
nail = f.tube("thumb", [wrist, (0.78, -0.04, 0.7), (0.72, 0.02, 0.82)], [0.055, 0.045, 0.01], claw, 7, 6)
wing = f.join("WingR", [membrane, *bones, nail])
f.rotate(wing, z=-22)
f.bake(wing, os.path.join(OUT, "textures"), 512)
left = f.scaled(f.copy(wing, "WingL"), x=-1)
for w, s in ((wing, 1), (left, -1)):
    w.location = (s * 0.3, -0.36, 1.5)     # object origin = shoulder, so Roblox can rotate it there
wings = [wing, left]

model = [low, *wings]
f.audit(model, 9000)
f.export(model, os.path.join(OUT, "BabyDragon"))
f.sheet(model, os.path.join(OUT, "dragaozinho.png"), views=[((0.75, 1.35, 0.3), False), ((1, 0.02, 0.05), False), ((-0.9, -1.2, 0.5), False), ((0.75, 1.35, 0.3), True)])
