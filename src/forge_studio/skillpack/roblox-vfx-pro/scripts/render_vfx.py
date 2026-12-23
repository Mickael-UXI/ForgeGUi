"""python3 render_vfx.py <dir>   Screenshots <ability>.html and turns <ability>_play.html into a GIF.
Needs Chrome or Chromium (and Pillow for the GIF). The pages also open in any browser."""
import glob
import json
import os
import re
import shutil
import subprocess
import sys

out = os.path.abspath(sys.argv[1])
chrome = next((c for c in ("google-chrome", "chromium", "chromium-browser", "chrome") if shutil.which(c)), None)
if not chrome:
    sys.exit("no Chrome found: open the .html files in a browser")


def shot(page, png, w, h):
    subprocess.run([chrome, "--headless", "--no-sandbox", "--disable-gpu", "--hide-scrollbars", f"--window-size={w},{h}",
                    f"--screenshot={png}", "file://" + page], capture_output=True, check=True)


for page in sorted(glob.glob(os.path.join(out, "*.html"))):
    text = open(page, encoding="utf-8").read()
    count = len(json.loads(re.search(r'"labels":(\[.*?\])', text).group(1)))
    rows = -(-count // 3)
    png = page[:-5] + ".png"
    if page.endswith("_play.html"):
        from PIL import Image
        shot(page + "#sheet", png, 1920, rows * 400)
        sheet = Image.open(png).convert("RGB")
        frames = [sheet.crop((i % 3 * 640, i // 3 * 400, i % 3 * 640 + 640, i // 3 * 400 + 400)).resize((480, 300)) for i in range(count)]
        frames[0].save(page[:-10] + ".gif", save_all=True, append_images=frames[1:], duration=42, loop=0)
        os.remove(png)
        print(page[:-10] + ".gif")
    else:
        shot(page, png, 1920, rows * 400)
        print(png)
