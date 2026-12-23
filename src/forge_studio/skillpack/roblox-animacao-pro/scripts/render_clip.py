"""Preview clips without Studio.  python render_clip.py <out_dir> [clip ...] [--gif] [--view=front|side|back] [--frames=10]
Writes a film strip (and a GIF) per clip. Needs numpy and Pillow."""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

import clips
from rig import FLOOR, SIZES, rx

VIEWS = {"front": (0.75, 0.32, -1.0), "side": (1.0, 0.15, -0.12), "left": (-0.8, 0.25, -1.0), "back": (0.7, 0.4, 1.0)}
SKIN, SHIRT, PANTS, DARK = (244, 200, 150), (74, 92, 150), (46, 52, 74), (34, 36, 50)
COLORS = {"Head": SKIN, "UpperTorso": SHIRT, "LowerTorso": PANTS}
for side in ("Right", "Left"):
    COLORS.update({side + "UpperArm": SHIRT, side + "LowerArm": SKIN, side + "Hand": (225, 178, 130), side + "UpperLeg": PANTS,
                   side + "LowerLeg": PANTS, side + "Foot": DARK})
STEEL, GOLD, RED, INK = (222, 232, 245), (222, 170, 70), (170, 34, 46), (30, 34, 50)


def box(size, center=(0, 0, 0)):
    x, y, z = (s / 2 for s in size)
    v = np.array([(a * x, b * y, c * z) for a in (-1, 1) for b in (-1, 1) for c in (-1, 1)]) + center
    return v, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]


def curved(length, start, bend, width, thick, segments=8):
    out = []
    for i in range(segments):
        a, b = start + length * i / segments, start + length * (i + 1) / segments
        v, f = box((thick, b - a, width), (0, (a + b) / 2, 0))
        v[:, 2] += bend * np.maximum(v[:, 1] - 0.6, 0) ** 2      # curves away from the edge (-Z)
        if i == segments - 1 and width > 0.2 and thick < 0.1:
            v[v[:, 1] > a + 0.01, 2] = v[v[:, 1] > a + 0.01, 2] * 0.15 + (bend * (b - 0.6) ** 2 + width * 0.4)
        out.append((v, f))
    return out


WEAPONS = {
    "katana": {"held": [(m, STEEL) for m in curved(3.7, 0.72, 0.026, 0.27, 0.07)]
               + [(box((0.2, 1.3, 0.27)), INK), (box((0.6, 0.08, 0.68), (0, 0.66, 0)), GOLD)],
               "case": [(m, RED) for m in curved(3.85, 0.72, 0.026, 0.33, 0.17)]},
    "greatsword": {"held": [(box((0.14, 3.9, 0.62), (0, 2.8, 0)), STEEL), (box((0.12, 0.5, 0.36), (0, 4.95, 0)), STEEL),
                            (box((0.2, 1.7, 0.2), (0, -0.05, 0)), INK), (box((0.3, 0.24, 1.5), (0, 0.85, 0)), GOLD)], "case": []},
    "pistol": {"held": [(box((0.24, 0.72, 0.26), (0, -0.1, 0.1)), INK), (box((0.32, 0.42, 1.5), (0, 0.5, -0.35)), STEEL)],
               "case": [(box((0.4, 0.5, 1.0), (0, 0.45, -0.45)), (92, 58, 36))]},
    "none": {"held": [], "case": []},
}


class Canvas:
    def __init__(self, w, h, view, scale, center):
        self.w, self.h, self.scale, self.center = w, h, scale, np.array(center, float)
        d = np.array(view, float)
        self.d = d / np.linalg.norm(d)
        self.r = np.cross((0, 1, 0), self.d)
        self.r /= np.linalg.norm(self.r)
        self.u = np.cross(self.d, self.r)
        self.img = np.empty((h, w, 3), np.float32)
        self.img[:] = np.linspace(58, 34, h)[:, None, None] * np.array((0.92, 0.96, 1.18))
        self.z = np.full((h, w), -1e9, np.float32)

    def project(self, v):
        q = v - self.center
        return np.stack([self.w / 2 + q @ self.r * self.scale, self.h / 2 - q @ self.u * self.scale, q @ self.d], 1)

    def tri(self, p, color):
        x0, x1 = max(int(p[:, 0].min()), 0), min(int(p[:, 0].max()) + 2, self.w)
        y0, y1 = max(int(p[:, 1].min()), 0), min(int(p[:, 1].max()) + 2, self.h)
        area = (p[1, 0] - p[0, 0]) * (p[2, 1] - p[0, 1]) - (p[2, 0] - p[0, 0]) * (p[1, 1] - p[0, 1])
        if x0 >= x1 or y0 >= y1 or abs(area) < 1e-6:
            return
        X, Y = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5)
        b = ((X - p[0, 0]) * (p[2, 1] - p[0, 1]) - (p[2, 0] - p[0, 0]) * (Y - p[0, 1])) / area
        c = ((p[1, 0] - p[0, 0]) * (Y - p[0, 1]) - (X - p[0, 0]) * (p[1, 1] - p[0, 1])) / area
        z = p[0, 2] + b * (p[1, 2] - p[0, 2]) + c * (p[2, 2] - p[0, 2])
        view = self.z[y0:y1, x0:x1]
        hit = (b >= 0) & (c >= 0) & (b + c <= 1) & (z > view)
        view[hit] = z[hit]
        self.img[y0:y1, x0:x1][hit] = color

    def solid(self, v, faces, color, flat=False):
        q, mid = self.project(v), v.mean(0)
        for f in faces:
            n = np.cross(v[f[1]] - v[f[0]], v[f[2]] - v[f[0]])
            n /= np.linalg.norm(n) + 1e-9
            if n @ (v[list(f)].mean(0) - mid) < 0:
                n = -n
            if n @ self.d <= 0 and not flat:
                continue
            light = 1.0 if flat else 0.52 + 0.4 * max(0, n @ np.array((0.35, 0.85, -0.4))) + 0.12 * max(0, n @ self.d)
            c = np.minimum(np.array(color) * light, 255)
            for i in range(1, len(f) - 1):
                self.tri(q[[f[0], f[i], f[i + 1]]], c)

    def image(self):
        return Image.fromarray(self.img.astype(np.uint8))


def draw(clip, t, w, h, view, trail=True, scale=None):
    S = 2
    cv = Canvas(w * S, h * S, VIEWS[view], (scale or h / 9.6) * S, (0, -0.35, 0))
    disc = np.array([(1.7 * math.cos(a), FLOOR - 0.01, 1.7 * math.sin(a)) for a in np.linspace(0, math.tau, 25)[:-1]])
    cv.solid(disc, [tuple(range(24))], (30, 33, 48), True)
    pose = clip.at(t)
    for part, size in SIZES.items():
        R, p = pose.parts[part]
        k = next((v for key, v in (("UpperArm", 0.95), ("LowerArm", 0.89), ("Hand", 0.83), ("UpperLeg", 0.95), ("LowerLeg", 0.9), ("Foot", 0.97)) if key in part), 1)
        v, f = box(np.array(size) * (k, 1.0, k))
        cv.solid(v @ R.T + p, f, COLORS[part])
    R, p = pose.parts["Head"]
    for x in (-0.24, 0.24):
        v, f = box((0.13, 0.26, 0.04), (x, 0.08, -0.61))
        cv.solid(v @ R.T + p, f, (24, 22, 34))
    v, f = box((1.3, 0.42, 1.3), (0, 0.5, 0.03))
    cv.solid(v @ R.T + p, f, (58, 40, 44))
    look = WEAPONS[clip.weapon]
    if trail and clip.attached(t) == "hand" and clip.weapon in ("katana", "greatsword"):
        tip = 4.4 if clip.weapon == "katana" else 5.1
        poses = [clip.at(max(t - k / 90, 0)) for k in range(6)]
        poses = [q for k, q in enumerate(poses) if clip.attached(max(t - k / 90, 0)) == "hand"]
        ends = [(q.weapon[1] + q.weapon[0][:, 1] * tip, q.weapon[1] + q.weapon[0][:, 1] * tip * 0.55) for q in poses]
        for i, (a, b) in enumerate(zip(ends, ends[1:])):
            if np.linalg.norm(a[0] - b[0]) > 0.22:
                cv.solid(np.array([a[0], a[1], b[1], b[0]]), [(0, 1, 2, 3)], np.array((150, 225, 255)) * (1 - i * 0.14), True)
    for (R, p), group in ((pose.weapon, look["held"]), (pose.sheath, look["case"])):
        for (v, f), color in group:
            cv.solid(v @ R.T + p, f, color)
    return cv.image().resize((w, h), Image.LANCZOS)


def times(clip, count):
    """Every marker plus the widest gaps filled in, so the fast part is never skipped."""
    ts = sorted({0.0, clip.length, *(m for m, _, _ in clip.markers)})
    while len(ts) < count:
        i = max(range(len(ts) - 1), key=lambda k: ts[k + 1] - ts[k])
        ts.insert(i + 1, (ts[i] + ts[i + 1]) / 2)
    return ts


def strip(clip, path, view, count=10, w=240, h=270):
    ts = times(clip, count)
    cols = min(5, len(ts))
    rows = math.ceil(len(ts) / cols)
    out = Image.new("RGB", (cols * w, rows * h + 26), (22, 24, 34))
    d = ImageDraw.Draw(out)
    d.text((8, 7), f"{clip.name}  {clip.length:.2f}s  {'loop' if clip.loop else ''}  {clip.note}", fill=(255, 255, 255))
    for i, t in enumerate(ts):
        x, y = (i % cols) * w, (i // cols) * h + 26
        out.paste(draw(clip, t, w, h, view), (x, y))
        names = " ".join(n for m, n, _ in clip.markers if abs(m - t) < 0.01)
        d.text((x + 6, y + 5), f"{t:.2f} {names}", fill=(255, 214, 120) if names else (190, 200, 220))
    out.save(path)


def gif(clip, path, view, w=360, h=400, fps=25):
    n = max(2, round(clip.length * fps))
    frames = [draw(clip, clip.length * i / n, w, h, view) for i in range(n + (0 if clip.loop else 1))]
    if not clip.loop:
        frames += [frames[-1]] * 12
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=1000 // fps, loop=0)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    opts = dict((a[2:].split("=") + ["1"])[:2] for a in sys.argv[1:] if a.startswith("--"))
    out, names = args[0], args[1:] or list(clips.CLIPS)
    os.makedirs(out, exist_ok=True)
    for name in names:
        clip = clips.CLIPS[name]
        view = opts.get("view", clip.view)
        strip(clip, os.path.join(out, name + ".png"), view, int(opts.get("frames", 10)))
        if "gif" in opts:
            gif(clip, os.path.join(out, name + ".gif"), view)
        print("wrote", name)
