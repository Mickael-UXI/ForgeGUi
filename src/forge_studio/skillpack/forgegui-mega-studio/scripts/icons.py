#!/usr/bin/env python3
"""Render the interface icons (transparent PNG with ink line).
  python3 scripts/icons.py assets/ui/icons                 all of them
  python3 scripts/icons.py out/ Gem Potion --size 512      some of them
To add one: write a function in blender/props/icons.py and put its name in NAMES."""
import argparse, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", "blender"), os.path.join(HERE, "..", "blender", "props")]
import bpy
import numpy as np
from PIL import Image, ImageEnhance


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder"); ap.add_argument("names", nargs="*"); ap.add_argument("--size", type=int, default=256); ap.add_argument("--samples", type=int, default=16); ap.add_argument("--sheet")
    a = ap.parse_args()
    import icons
    from forgekit import geo, look
    os.makedirs(a.folder, exist_ok=True)
    look.reset()
    look.LOOKS["sheet"].update(sun=3.1, amb=1.0)
    look.stage("sheet", floor=-1000)
    made = []
    for n in a.names or icons.NAMES + list(icons.VARIANTS):
        yaw, pitch, roll = icons.POSE.get(n, icons.POSE.get("Star" if n.startswith("Star") else "Gem" if n.startswith("Gem") else "", (24, 14, 0)))
        m = icons.build(n)
        rng = np.random.default_rng(3)
        h = np.array([m.v[list(q)].mean(0)[1] for q in m.f])
        k = .86 + .24 * (h - h.min()) / max(np.ptp(h), 1e-6)            # lit from above, like hand-painted icons
        m.c = np.clip(m.c * k[:, None], 0, 1)
        ob = look.to_object(m.move(R=geo.rot(0, 0, roll)), n, smooth=38, outline=.034)
        look.fit((0, 0, 0), 8.5, yaw, pitch, room=.86)
        img = look.cutout(a.size, a.samples, ink=max(4, a.size // 36), rim=0)
        alpha = img.getchannel("A")
        img = ImageEnhance.Contrast(ImageEnhance.Color(img.convert("RGB")).enhance(1.5)).enhance(1.12).convert("RGBA")
        img.putalpha(alpha)
        img.save(os.path.join(a.folder, n + ".png"))
        made.append(img)
        bpy.data.objects.remove(ob)
    if a.sheet:
        cols = 8
        s = Image.new("RGB", (cols * 170, -(-len(made) // cols) * 170), (58, 96, 190))
        for i, im in enumerate(made):
            im = im.resize((150, 150), Image.LANCZOS)
            s.paste(im, (i % cols * 170 + 10, i // cols * 170 + 10), im)
        s.save(a.sheet)
    print(len(made), "icons ->", a.folder)


main()
