#!/usr/bin/env python3
"""Build, preview and export a creature.
  python3 scripts/forge.py mapinguari --shot out.png                  one 3/4 picture
  python3 scripts/forge.py mapinguari --sheet out.png                 front, 3/4, side, back + two action poses
  python3 scripts/forge.py mapinguari --strip out.png --anim Slam     the animation frame by frame
  python3 scripts/forge.py mapinguari --icon icon.png                 transparent square icon for shop and index
  python3 scripts/forge.py mapinguari --export build/ [--skinned]     GLB + texture + rig data for Roblox
  python3 scripts/forge.py --textures build/                          stud textures alone (shade, overlay, normal)
New creature: copy blender/creatures/molde.py, change build(), run with the new file name."""
import argparse, importlib, math, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", "blender"), os.path.join(HERE, "..", "blender", "creatures")]
import numpy as np
from PIL import Image


def frame_box(c):
    lo, hi = c.bounds()
    mid, size = (lo + hi) / 2, hi - lo
    return mid, max(size[1], math.hypot(size[0], size[2]) * .9)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("creature", nargs="?")
    for x in ("shot", "sheet", "strip", "export", "icon", "textures"):
        ap.add_argument("--" + x)
    ap.add_argument("--anim", default="Slam"); ap.add_argument("--time", type=float, default=0); ap.add_argument("--pose")
    ap.add_argument("--look", default="studio", choices=("studio", "pastel", "sheet", "comic", "storm", "night", "proto", "dusk"))
    ap.add_argument("--yaw", type=float, default=32); ap.add_argument("--pitch", type=float, default=8); ap.add_argument("--zoom", type=float, default=1)
    ap.add_argument("--target", help="x,y,z to look at"); ap.add_argument("--size", type=int, default=720); ap.add_argument("--wide", action="store_true", help="16:9 picture"); ap.add_argument("--samples", type=int, default=24)
    ap.add_argument("--skinned", action="store_true", help="also export one skinned GLB with bones and animations"); ap.add_argument("--atlas", type=int, default=1024)
    ap.add_argument("--lite", action="store_true", help="fewer triangles, for pets and phones")
    a = ap.parse_args()
    from forgekit import geo, look
    geo.LITE = a.lite
    if a.textures:
        look.write_stud_textures(a.textures)
        print("stud_shade, stud_overlay, stud_normal and stud_height ->", a.textures)
    if not a.creature:
        return
    t0 = time.time()
    look.reset()
    c = importlib.import_module(a.creature).build().build()
    if getattr(c, "mannequin", None) and not a.export:         # outfits are shown on a body that is not exported
        look.to_object(geo.join(c.mannequin), "Mannequin", smooth=30)
    lo, hi = c.bounds()
    print(f"{c.name}: {c.tris} triangles, {len(c.pieces)} pieces, {hi[1] - lo[1]:.1f} studs tall, biggest piece {max(p.mesh.tris for p in c.pieces.values())} ({time.time() - t0:.1f}s)")
    for one, other, area, at in c.flicker():
        print(f"  flickers: {one} and {other} share a plane near ({at[0]:.2f}, {at[1]:.2f}, {at[2]:.2f}), {area:.2f} square studs; move one of them .03 or change its thickness")
    if a.icon:
        look.stage("sheet", floor=lo[1] - 1000)
        c.show(a.pose, a.time)
        m, sp = frame_box(c)
        look.fit(m, sp * 2.2, a.yaw, a.pitch)
        look.cutout(512, a.samples).save(a.icon)
        look.unstage()
    if a.shot or a.sheet or a.strip:
        look.stage(a.look, size=700 if a.look == "storm" else 120, floor=0 if a.look == "storm" else lo[1])
    mid, span = frame_box(c)
    if a.target:
        mid = np.array([float(x) for x in a.target.split(",")])
    far = span / 2 / math.tan(math.radians(16)) * 1.12 / a.zoom
    if a.shot:
        c.show(a.pose, a.time)
        look.camera(mid, far, a.yaw, a.pitch)
        Image.fromarray(look.shoot(a.size * 16 // 9 // 4 * 4 if a.wide else a.size, a.size, a.samples)).save(a.shot)
    if a.sheet:
        cells, k = [], a.size // 2
        acts = [n for n in ("Slam", "Strike", "Bite", "Special", "Roar") if n in c.anims][:2] or [None]
        for yaw, anim in ((0, None), (35, None), (90, None), (180, None), (35, acts[0]), (35, acts[-1])):
            marks = dict((m, t) for t, m in c.anims[anim]["marks"]) if anim else {}
            c.show(anim, marks.get("Windup", marks.get("Hit", marks.get("Roar", 0) + .3)))
            look.camera(mid, far * 1.05, yaw, 6 if yaw != 35 else 12)
            cells.append(look.shoot(k, k, a.samples))
        Image.fromarray(look.tile(cells, 3)).save(a.sheet)
    if a.strip:
        an, k = c.anims[a.anim], a.size // 3
        cells = []
        for i in range(12):
            c.show(a.anim, an["duration"] * i / (12 if an["loop"] else 11))
            look.camera(mid, far * 1.15, a.yaw, a.pitch)
            cells.append(look.shoot(k // 4 * 4, k // 4 * 4, max(8, a.samples // 2)))
        Image.fromarray(look.tile(cells, 6)).save(a.strip)
    if a.export:
        from forgekit import export
        export.creature(c, a.export, a.atlas, a.skinned)
    print(f"done in {time.time() - t0:.1f}s")


main()
