"""The colours of every theme, computed by the page's own script in Node."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

SCRIPT = Path(__file__).parents[2] / "src/forge_studio/studio/web/js/themes.js"
LOOKS = [{"theme": t} for t in ("white", "black", "purple", "blue", "cyan")] + [
    {"theme": "custom", "color": c, "light": light}
    for c in ("#000000", "#ffffff", "#ffff00", "#0000ff", "#ff0000", "#808080", "#00ff66")
    for light in (False, True)
]
TEXTS = ("chalk", "ash", "accent", "straw", "violet", "blue", "hot", "good", "other")
GROUNDS = ("void", "pane", "box", "lift", "lift-up")


@pytest.fixture(scope="module")
def palettes(tmp_path_factory: pytest.TempPathFactory) -> list[dict[str, Any]]:
    node = shutil.which("node")
    if node is None:
        pytest.skip("needs Node")
    folder = tmp_path_factory.mktemp("themes")
    shutil.copy(SCRIPT, folder / "themes.mjs")
    (folder / "run.mjs").write_text(
        "import { palette } from './themes.mjs';\n"
        "console.log(JSON.stringify(JSON.parse(process.argv[2]).map(palette)));"
    )
    done = subprocess.run(
        [node, str(folder / "run.mjs"), json.dumps(LOOKS)], capture_output=True, check=True
    )
    found: list[dict[str, Any]] = json.loads(done.stdout)
    return found


def contrast(one: str, two: str) -> float:
    def weight(colour: str) -> float:
        parts = [int(colour[i : i + 2], 16) / 255 for i in (1, 3, 5)]
        r, g, b = (p / 12.92 if p <= 0.04045 else ((p + 0.055) / 1.055) ** 2.4 for p in parts)
        return 0.2126 * r + 0.7152 * g + 0.0722 * b

    low, high = sorted((weight(one), weight(two)))
    return (high + 0.05) / (low + 0.05)


@pytest.mark.parametrize("number", range(len(LOOKS)), ids=[json.dumps(x) for x in LOOKS])
def test_text_can_be_read_in_every_theme(palettes: list[dict[str, Any]], number: int) -> None:
    colours = palettes[number]["colours"]
    for ground in GROUNDS:
        for text in TEXTS:
            assert contrast(colours[text], colours[ground]) >= 4.5, (text, ground)
    assert contrast(colours["ink"], colours["accent"]) >= 4.5
