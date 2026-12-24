"""Help when something goes wrong: a report to pass on, and word of a newer version."""

from __future__ import annotations

import json
import platform
import re
import sys
from collections import deque
from pathlib import Path
from typing import TYPE_CHECKING, Any

import httpx2

from forge_studio import __version__
from forge_studio.logging_setup import get_logger
from forge_studio.security.secrets import redact_text

if TYPE_CHECKING:
    from forge_studio.studio.app import Studio

log = get_logger("studio.support")
# The public place of the finished files. The source code lives elsewhere and is private.
DOWNLOADS = "Mickael-UXI/ForgeStudio"
LATEST = f"https://api.github.com/repos/{DOWNLOADS}/releases/latest"
PAGES = f"https://github.com/{DOWNLOADS}/releases/"
NEWEST = PAGES + "latest"
LOG_LINES = 40
LINE_LENGTH = 600
# Keys as the providers write them, in case one ever stands alone in a message.
_KEY = re.compile(r"\b(sk|gsk|xai|ghp|gho|github_pat|AIza|eyJ|sb_secret|nvapi|hf)[-_]?[\w.-]{12,}")
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")


def _private(text: str) -> str:
    """Without keys, the user's name in paths, and e-mail addresses."""
    home = str(Path.home())
    for shape in {home, home.replace("\\", "/"), home.replace("\\", "\\\\")}:
        text = re.sub(re.escape(shape), "~", text, flags=re.IGNORECASE)
    return _EMAIL.sub("(e-mail)", _KEY.sub("(key)", redact_text(text)))


def _problems(file: Path) -> list[str]:
    """The last warnings and errors of the log."""
    found: deque[str] = deque(maxlen=LOG_LINES)
    try:
        with file.open(encoding="utf-8", errors="replace") as lines:
            for line in lines:
                try:
                    entry = json.loads(line)
                except ValueError:
                    continue
                if isinstance(entry, dict) and entry.get("level") in (
                    "WARNING",
                    "ERROR",
                    "CRITICAL",
                ):
                    end = str(entry.get("exc") or "").strip().rpartition("\n")[2]
                    text = f"{entry.get('ts')} {entry['level']} {entry.get('logger')}: {entry.get('msg')}"
                    found.append(f"{text} {end}".strip()[:LINE_LENGTH])
    except OSError:
        return []
    return list(found)


def _account(name: str, state: dict[str, Any], *, by_key: bool) -> list[str]:
    way = "API key" if by_key else "plan"
    lines = [f"- {name} ({way}): {'connected' if state['ready'] else 'not connected'}"]
    reach = state.get("reach")
    if reach:
        lines.append(
            f"    way to the service: {'free' if reach['ok'] else 'blocked'}, seen {reach['at']}"
        )
        said = [reach["message"], reach["hint"], *reach["notes"]]
        lines += [f"    {' '.join(text.split())}" for text in said if text]
    return lines


def report(studio: Studio) -> str:
    """What somebody needs to find a fault. It holds no messages, keys or project names."""
    accounts = studio.accounts()
    code = accounts["claude"]["account"]
    blender = studio.stage.state["blender"]
    look = studio.preferences.value
    lines = [
        f"Forge Studio {__version__}{' (installed program)' if getattr(sys, 'frozen', False) else ''}",
        f"System: {platform.platform()}, Python {platform.python_version()}",
        f"Blender: {blender}",
        f"Claude Code: {code.get('version') or ('found' if code.get('installed') else 'not found')}",
        f"Language {look.language}, theme {look.look.theme}",
        "",
        "Accounts",
    ]
    for agent, name in (("claude", "Claude"), ("chatgpt", "ChatGPT")):
        lines += _account(name, accounts[agent], by_key=accounts[agent]["via"] == "key")
    for provider in accounts["providers"]:
        if provider["ready"]:
            lines += _account(provider["name"], provider, by_key=True)
    lines += ["", "Last warnings and errors"]
    lines += _problems(studio.app.home / "logs" / "forge-studio.log") or ["(none)"]
    return _private("\n".join(lines))


def _number(version: str) -> tuple[int, ...]:
    """1.10 comes after 1.9. What follows the numbers ("-rc1") does not count."""
    found = re.match(r"v?(\d+(?:\.\d+)*)", version)
    return tuple(int(part) for part in found[1].split(".")) if found else ()


def is_older(version: str, than: str) -> bool:
    """1.2 and 1.2.0 are the same."""
    one, other = _number(version), _number(than)
    size = max(len(one), len(other))
    return one + (0,) * (size - len(one)) < other + (0,) * (size - len(other))


async def newest_version() -> dict[str, str] | None:
    """The newest published version. Asks GitHub and sends nothing about the user; drafts and trial
    versions are never named there."""
    try:
        async with httpx2.AsyncClient(timeout=10, headers={"User-Agent": "forge-studio"}) as http:
            answer = await http.get(LATEST)
        found = answer.json() if answer.status_code == httpx2.codes.OK else {}
    except (httpx2.HTTPError, ValueError) as exc:
        log.info("no word of newer versions: %s", type(exc).__name__)
        return None
    version = str(found.get("tag_name") or "") if isinstance(found, dict) else ""
    page = str(found.get("html_url") or "") if isinstance(found, dict) else ""
    if not _number(version) or not page.startswith(PAGES):
        return None
    return {"version": version.removeprefix("v")[:40], "page": page}


async def newer_version() -> dict[str, str] | None:
    """The newest published version when it is newer than this one."""
    found = await newest_version()
    return found if found and is_older(__version__, found["version"]) else None
