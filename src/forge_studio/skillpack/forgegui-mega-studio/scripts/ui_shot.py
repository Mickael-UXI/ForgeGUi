#!/usr/bin/env python3
"""Picture of the real interface code, without Studio (needs lune and Chrome or Chromium).
  python3 scripts/ui_shot.py out.png store Studs                    one screen
  python3 scripts/ui_shot.py out.png hud+store Natal --size 844x390 HUD behind the store, on a phone
  python3 scripts/ui_shot.py out.png store --all                    the same screen in every theme
Screens: hud store event select settings tree rewards claimed loading failed. Letters come from assets/fonts, the same families Roblox has."""
import argparse, os, re, shutil, subprocess, sys, tempfile
from PIL import Image

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
BROWSERS = ("google-chrome", "chromium", "chromium-browser", "chrome", "microsoft-edge")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out"); ap.add_argument("screens"); ap.add_argument("theme", nargs="?", default="Studs")
    ap.add_argument("--size", default="1280x720"); ap.add_argument("--all", action="store_true"); ap.add_argument("--fonts", default=os.path.join(ROOT, "assets", "fonts"))
    a = ap.parse_args()
    lune = os.environ.get("LUNE") or shutil.which("lune") or sys.exit("lune not found: run scripts/setup.sh")
    chrome = os.environ.get("CHROME") or next((p for p in map(shutil.which, BROWSERS) if p), None) or sys.exit("no Chrome: open the .html made by ui_preview.luau in any browser")
    w, h = map(int, a.size.split("x"))
    names = re.findall(r"^\t([A-Z]\w+) = \{", open(os.path.join(ROOT, "luau/shared/Themes.luau"), encoding="utf8").read().split("local Themes", 1)[1], re.M) if a.all else [a.theme]
    pictures = []
    with tempfile.TemporaryDirectory() as folder:
        for name in names:
            page, png = os.path.join(folder, name + ".html"), os.path.join(folder, name + ".png")
            subprocess.run([lune, "run", "scripts/ui_preview.luau", page, a.screens, name, str(w), str(h)] + [os.path.abspath(a.fonts)], cwd=ROOT, check=True)
            subprocess.run([chrome, "--headless=new", "--no-sandbox", "--disable-gpu", "--allow-file-access-from-files", "--hide-scrollbars", f"--window-size={w},{h}", "--virtual-time-budget=4000",
                            f"--user-data-dir={folder}/profile", f"--screenshot={png}", "file://" + page], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=90)
            pictures.append(Image.open(png).convert("RGB"))
    if len(pictures) == 1:
        pictures[0].save(a.out)
    else:
        cw, ch = w * 2 // 3, h * 2 // 3
        sheet = Image.new("RGB", (cw * 2, ch * -(-len(pictures) // 2)))
        for i, p in enumerate(pictures):
            sheet.paste(p.resize((cw, ch), Image.LANCZOS), (i % 2 * cw, i // 2 * ch))
        sheet.save(a.out)
    print(", ".join(names), "->", a.out)


main()
