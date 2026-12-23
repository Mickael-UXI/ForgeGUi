"""Objective checks for clips. python check_clip.py [clip ...]   Exit code 1 when something fails."""
import math
import sys

import numpy as np

import clips
from rig import FLOOR, SIZES, angle_axis

FPS = 60


def check(clip):
    bad, notes = [], []
    n = round(clip.length * FPS)
    poses = [clip.at(clip.length * i / n) for i in range(n + 1)]
    grabs = [(m, name) for m, name, _ in clip.markers if name in ("Grab", "Store")]
    for m, name in grabs:                                      # the swap must be invisible
        p = clip.at(m)
        d = np.linalg.norm(p.in_hand[1] - p.sheath[1])
        a = math.degrees(angle_axis(p.in_hand[0].T @ p.sheath[0])[0])
        notes.append(f"{name} {d:.2f} studs {a:.0f} deg")
        if d > 0.12 or a > 8:
            bad.append(f"weapon pops at {name}: {d:.2f} studs, {a:.0f} deg (hand is not on the stored grip)")
    reach = {}
    for i, p in enumerate(poses):
        t = clip.length * i / n
        armed = clip.weapon != "none" and clip.attached(t) == "hand"
        R, c = p.parts["RightHand"]
        miss = np.linalg.norm(p.goal["RightHand"] - (c + R @ (0, -0.15, 0)))
        if armed and p.aim is not None and miss > 0.4:
            reach["hand"] = max(reach.get("hand", (0, 0)), (miss, t))
        for side in ("Right", "Left"):
            R, c = p.parts[side + "Foot"]
            sx, sy, sz = (s / 2 for s in SIZES[side + "Foot"])
            low = min((c + R @ (x, -sy, z))[1] for x in (-sx, sx) for z in (-sz, sz))
            if low < FLOOR - 0.18:
                reach["floor"] = max(reach.get("floor", (0, 0)), (FLOOR - low, t))
        if armed and clip.weapon in ("katana", "greatsword"):  # blade against the head
            W, g = p.weapon
            H, h = p.parts["Head"]
            for s in np.linspace(0.9, 4.2, 12):
                q = H.T @ (g + W[:, 1] * s - h)
                if np.all(np.abs(q) < 0.5):
                    reach["head"] = max(reach.get("head", (0, 0)), (1, t))
    if "hand" in reach:
        bad.append("palm misses its target by %.2f studs at %.2fs (too far from, or too close to, the shoulder)" % reach["hand"])
    if "floor" in reach:
        bad.append("foot %.2f studs under the floor at %.2fs" % reach["floor"])
    if "head" in reach:
        bad.append("blade goes through the head at %.2fs" % reach["head"][1])
    # A limb that snaps shows as a burst of speed, even when it happens between two frames.
    m = round(clip.length * 240)
    fine = [clip.at(clip.length * i / m) for i in range(m + 1)]
    for joint in poses[0].local:
        d, i = max((math.degrees(angle_axis(a.local[joint].T @ b.local[joint])[0]), i) for i, (a, b) in enumerate(zip(fine, fine[1:])))
        if d > 45:
            bad.append(f"{joint} snaps {d:.0f} deg in 1/240 s at {clip.length * i / m:.2f}s")
    if clip.loop:
        d = max(math.degrees(angle_axis(poses[0].local[j].T @ poses[-1].local[j])[0]) for j in poses[0].local)
        if d > 1:
            bad.append(f"loop does not close ({d:.0f} deg)")
    return bad, notes


if __name__ == "__main__":
    failed = 0
    for name in sys.argv[1:] or list(clips.CLIPS):
        bad, notes = check(clips.CLIPS[name])
        print(("FAIL " if bad else "ok   ") + name, "|", ", ".join(notes))
        for b in bad[:6]:
            print("      -", b)
        failed += bool(bad)
    sys.exit(1 if failed else 0)
