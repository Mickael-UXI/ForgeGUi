"""The page that the system browser shows after a sign-in somewhere else."""

from __future__ import annotations

import functools
import html
import json
import re
from pathlib import Path
from typing import TYPE_CHECKING

from starlette.requests import Request
from starlette.responses import HTMLResponse, Response

if TYPE_CHECKING:
    from forge_studio.studio.app import Studio

WEB = Path(__file__).parent / "web"
SIGN_IN_PAGE = """<!doctype html><html lang="{language}"><meta charset="utf-8">
<meta name="viewport" content="width=device-width"><title>Forge Studio</title>
<link rel="stylesheet" href="/static/callback.css">
<main><h1>{title}</h1><p>{text}</p></main></html>"""
BACK_TO_THE_APP = "You can close this tab and go back to Forge Studio."


@functools.cache
def _portuguese() -> dict[str, str]:
    """The page's own translations, for the one page that runs no script."""
    lines = (WEB / "js" / "pt.js").read_text(encoding="utf-8").splitlines()
    pairs = (re.fullmatch(r'  ("(?:[^"\\]|\\.)*"): ("(?:[^"\\]|\\.)*"),', line) for line in lines)
    return {json.loads(pair[1]): json.loads(pair[2]) for pair in pairs if pair}


def returned(studio: Studio, request: Request, title: str, text: str) -> Response:
    """The page the system browser shows. It never repeats anything from the address."""
    chosen = studio.preferences.value.language
    if chosen == "auto":
        chosen = "pt" if request.headers.get("accept-language", "").startswith("pt") else "en"
    words = _portuguese() if chosen == "pt" else {}
    page = SIGN_IN_PAGE.format(
        language="pt-BR" if chosen == "pt" else "en",
        title=html.escape(words.get(title, title)), text=html.escape(words.get(text, text)),
    )  # fmt: skip
    headers = {
        "Content-Security-Policy": "default-src 'none'; style-src 'self'",
        "Referrer-Policy": "no-referrer", "Cache-Control": "no-store",
    }  # fmt: skip
    return HTMLResponse(page, headers=headers)
