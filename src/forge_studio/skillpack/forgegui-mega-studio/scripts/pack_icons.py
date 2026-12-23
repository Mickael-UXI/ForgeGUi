#!/usr/bin/env python3
"""Put the icons of assets/ui/icons into the few pictures listed in `sheets` of luau/shared/Assets.luau.
  python3 scripts/pack_icons.py                 writes assets/ui/icons1.png, icons2.png, creatures.png
To add an icon: save it in assets/ui/icons, write its name at the END of a sheet with a free cell (the others keep their places), run this and upload that picture again."""
import os, re, sys
from PIL import Image
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SIDE = 1024


def sheets(text=None):
    text = text or open(os.path.join(ROOT, "luau/shared/Assets.luau"), encoding="utf8").read()
    body = re.search(r"^local sheets\b.*?^\}", text, re.M | re.S).group(0)
    return {n: (int(c), int(k), re.findall(r'"(\w+)"', names)) for n, c, k, names in re.findall(r'^\t(\w+) = \{ id = "[^"]*", columns = (\d+), cell = (\d+), icons = \{(.*?)\} \}', body, re.M | re.S)}


def main():
    if len(sys.argv) > 1:
        sys.exit(__doc__)
    found = sheets()
    placed = [n for _, _, names in found.values() for n in names]
    if len(placed) != len(set(placed)):
        sys.exit("written twice: " + ", ".join(sorted({n for n in placed if placed.count(n) > 1})))
    folder = os.path.join(ROOT, "assets/ui/icons")
    files = {f[:-4] for f in os.listdir(folder) if f.endswith(".png")}
    if set(placed) - files:
        sys.exit("no picture for: " + ", ".join(sorted(set(placed) - files)))
    for name, (columns, cell, icons) in found.items():
        if len(icons) > columns ** 2 or columns * cell > SIDE:
            sys.exit(f"{name}: {len(icons)} icons do not fit in {columns} x {columns} cells of {cell} px")
        sheet = Image.new("RGBA", (SIDE, SIDE))
        for i, icon in enumerate(icons):
            im = Image.open(os.path.join(folder, icon + ".png")).convert("RGBA").resize((cell - 4, cell - 4), Image.LANCZOS)     # 2 px of air: neighbours never bleed
            sheet.paste(im, (i % columns * cell + 2, i // columns * cell + 2))
        sheet.save(os.path.join(ROOT, "assets/ui", name + ".png"))
        print(f"{name}.png: {len(icons)} of {columns ** 2} cells")
    if files - set(placed):
        print("in no sheet:", ", ".join(sorted(files - set(placed))))


main()
