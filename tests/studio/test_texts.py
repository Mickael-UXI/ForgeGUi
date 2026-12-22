"""The page's texts, without a browser."""

from __future__ import annotations

import re
from pathlib import Path

WEB = Path(__file__).parents[2] / "src/forge_studio/studio/web"


def test_every_text_of_the_page_has_a_translation() -> None:
    code = "".join(p.read_text(encoding="utf-8") for p in (WEB / "js").glob("*.js"))
    portuguese = (WEB / "js" / "pt.js").read_text(encoding="utf-8")
    known = {a or b for a, b in re.findall(r'^\s+(?:"((?:[^"\\]|\\.)*)"|(\w+)):', portuguese, re.M)}
    assert set(re.findall(r'\bt\("([^"]+)"', code)) - known == set()


def test_the_page_loads_nothing_from_elsewhere() -> None:
    for path in [WEB / "index.html", WEB / "app.css", WEB / "callback.css"]:
        text = path.read_text(encoding="utf-8").replace("http://www.w3.org/2000/svg", "")
        assert not re.search(r"(src|href)=.https?:|url\(.?https?:|@import", text), path
