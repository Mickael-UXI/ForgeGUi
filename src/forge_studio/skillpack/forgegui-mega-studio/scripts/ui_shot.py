#!/usr/bin/env python3
"""Picture of the real interface code, without Studio (needs lune and Chrome or Chromium).
  python3 scripts/ui_shot.py out.png store Studs                    one screen
  python3 scripts/ui_shot.py out.png hud+store Natal --size 844x390 HUD behind the store, on a phone
  python3 scripts/ui_shot.py out.png store --all                    the same screen in every theme
  python3 scripts/ui_shot.py --audit                                every screen on a phone: letters and buttons too small, and errors when they are pressed (--all: in every theme)
Screens: hud store event select settings tree rewards claimed loading failed pets nopets egg hatch boss. Letters come from assets/fonts, the same families Roblox has."""
import argparse, html, json, os, re, shutil, subprocess, sys, tempfile
from PIL import Image

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SCREENS = ("hud", "store", "event", "select", "settings", "tree", "rewards", "pets", "nopets", "egg", "hatch", "boss")
LETTER, TOUCH = 10, 40        # pixels on a screen 844 x 390: smaller letters can not be read, smaller buttons are missed by the thumb
BROWSERS = ("google-chrome", "chromium", "chromium-browser", "chrome", "microsoft-edge")


def draw(lune, chrome, folder, page, screens, theme, w, h, fonts, what):
    subprocess.run([lune, "run", "scripts/ui_preview.luau", page, screens, theme, str(w), str(h), os.path.abspath(fonts)], cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
    return subprocess.run([chrome, "--headless=new", "--no-sandbox", "--disable-gpu", "--allow-file-access-from-files", "--hide-scrollbars", f"--window-size={w},{h}", "--virtual-time-budget=4000",
                           f"--user-data-dir={folder}/profile", what, "file://" + page], check=True, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=90, text=True).stdout


def audit(lune, chrome, theme, fonts, w=844, h=390):
    bad = 0
    with tempfile.TemporaryDirectory() as folder:
        for screen in SCREENS:
            dom = draw(lune, chrome, folder, os.path.join(folder, "page.html"), screen, theme, w, h, fonts, "--dump-dom")
            found = json.loads(html.unescape(re.search(r'id="audit">(.*?)</script>', dom, re.S).group(1)))
            small = [f"  letters {z:4.1f} px  {t[:50]}" for t, z in sorted(found["texts"].items(), key=lambda x: x[1]) if z < LETTER] + [f"  button  {z:4.1f} px  {t}" for t, z in sorted(found["hits"].items(), key=lambda x: x[1]) if z < TOUCH]
            for size in ("1280", "720"), (str(w), str(h)):
                run = subprocess.run([lune, "run", "scripts/ui_preview.luau", "-", screen + "!", theme, *size], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
                if run.returncode:
                    small.append(f"  error when pressed at {size[0]} x {size[1]}: " + run.stdout.strip()[-600:])
            print(f"{screen}: {'ok' if not small else ''}", *small, sep="\n" if small else "")
            bad += len(small)
    print(f"{theme}: {bad} problems at {w} x {h}")
    return 1 if bad else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out", nargs="?"); ap.add_argument("screens", nargs="?", default="store"); ap.add_argument("theme", nargs="?", default="Studs")
    ap.add_argument("--size", default="1280x720"); ap.add_argument("--all", action="store_true"); ap.add_argument("--audit", action="store_true"); ap.add_argument("--fonts", default=os.path.join(ROOT, "assets", "fonts"))
    a = ap.parse_args()
    lune = os.environ.get("LUNE") or shutil.which("lune") or sys.exit("lune not found: run scripts/setup.sh")
    chrome = os.environ.get("CHROME") or next((p for p in map(shutil.which, BROWSERS) if p), None) or sys.exit("no Chrome: open the .html made by ui_preview.luau in any browser")
    if not a.out and not a.audit:
        ap.error("where to save the picture?")
    w, h = map(int, a.size.split("x"))
    names = re.findall(r"^\t([A-Z]\w+) = \{", open(os.path.join(ROOT, "luau/shared/Themes.luau"), encoding="utf8").read().split("local Themes", 1)[1], re.M) if a.all else [a.theme]
    if a.audit:
        sys.exit(max(audit(lune, chrome, name, a.fonts) for name in names))
    pictures = []
    with tempfile.TemporaryDirectory() as folder:
        for name in names:
            page, png = os.path.join(folder, name + ".html"), os.path.join(folder, name + ".png")
            draw(lune, chrome, folder, page, a.screens, name, w, h, a.fonts, f"--screenshot={png}")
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
