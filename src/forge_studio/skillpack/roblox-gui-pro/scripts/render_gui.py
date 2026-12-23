"""python3 render_gui.py <dir with the .html files>   Screenshots every page with Chrome or Chromium and prints an
audit: cut text, weak contrast, touch targets that are too small, buttons outside the screen.
Without a browser the .html files still open anywhere. Fonts are fetched from npm once, if npm exists."""
import base64
import glob
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile

out = os.path.abspath(sys.argv[1])
css = os.path.join(out, "fonts.css")
if not os.path.exists(css):
    rules = []
    if shutil.which("npm"):
        with tempfile.TemporaryDirectory() as tmp:
            for pkg, family, weights in (("oswald", "Oswald", (700,)), ("montserrat", "Montserrat", (500, 600, 700)), ("fredoka", "Fredoka", (500,))):
                run = subprocess.run(["npm", "pack", "--silent", f"@fontsource/{pkg}"], cwd=tmp, capture_output=True, text=True)
                if run.returncode:
                    continue
                with tarfile.open(os.path.join(tmp, run.stdout.split()[-1])) as tar:
                    for w in weights:
                        data = tar.extractfile(f"package/files/{pkg}-latin-{w}-normal.woff2").read()
                        rules.append(f"@font-face{{font-family:'{family}';font-weight:{'100 900' if len(weights) == 1 else w};"
                                     f"src:url(data:font/woff2;base64,{base64.b64encode(data).decode()})}}")
    open(css, "w").write("\n".join(rules))
chrome = next((c for c in ("google-chrome", "chromium", "chromium-browser", "chrome") if shutil.which(c)), None)
if not chrome:
    sys.exit("no Chrome found: open the .html files in a browser")
total = 0
for page in sorted(glob.glob(os.path.join(out, "*.html"))):
    png = page[:-5] + ".png"
    size = re.search(r'name="size" content="(\d+),(\d+)"', open(page, encoding="utf-8").read()).groups()
    base = [chrome, "--headless", "--no-sandbox", "--disable-gpu", "--hide-scrollbars", "--virtual-time-budget=3000"]
    # Chrome refuses very small windows, so phones are shot in a larger one and cropped.
    w, h = max(int(size[0]), 900), max(int(size[1]), 600)
    subprocess.run(base + [f"--window-size={w},{h}", f"--screenshot={png}", "file://" + page], capture_output=True, check=True)
    dom = subprocess.run(base + [f"--window-size={w},{h}", "--dump-dom", "file://" + page], capture_output=True, text=True).stdout
    found = re.search(r'<pre id="audit">(.*?)</pre>', dom, re.S)
    problems = json.loads(html.unescape(found.group(1))) if found else ["auditoria nao rodou"]
    total += len(problems)
    if (w, h) != (int(size[0]), int(size[1])):
        try:
            from PIL import Image
            with Image.open(png) as im:
                im.crop((0, 0, int(size[0]), int(size[1]))).save(png)
        except ImportError:
            pass
    print(("ok    " if not problems else "VER   ") + os.path.basename(png))
    for p in problems:
        print("        -", p)
print(f"{total} problemas")
