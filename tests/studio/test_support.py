"""The error report and the word of a newer version."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx2
import pytest

from forge_studio import __version__
from forge_studio.studio import support
from tests.studio.conftest import Window

KEY = "sk-ant-api03-" + "a1B2" * 8


async def test_the_report_says_what_helps_and_nothing_private(
    window: Window, monkeypatch: pytest.MonkeyPatch
) -> None:
    home = Path.home()
    log = window.studio.app.home / "logs" / "forge-studio.log"
    log.parent.mkdir(exist_ok=True)
    entries: list[dict[str, Any]] = [
        {"ts": "T1", "level": "INFO", "logger": "a", "msg": "a quiet line"},
        {"ts": "T2", "level": "ERROR", "logger": "a", "msg": f"key {KEY} ann@example.org",
         "exc": f"Traceback\n  File {home}/x.py\nOSError: {home}/secret-place is full"},
    ]  # fmt: skip
    log.write_text("not json\n" + "\n".join(json.dumps(e) for e in entries), encoding="utf-8")
    talk = await window.talk("A sentence of mine", "claude")
    assert talk["messages"]
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "http://ann:hush@127.0.0.1:1")
    await window.post("/api/accounts/claude/check")
    text = (await window.get("/api/report"))["text"]
    assert text.startswith(f"Forge Studio {__version__}")
    assert "way to the service: blocked" in text and "127.0.0.1:1" in text
    assert "T2 ERROR a:" in text and "OSError: ~/secret-place is full" in text
    for private in (str(home), KEY, "ann@example.org", "hush", "A sentence", "a quiet line"):
        assert private not in text


def test_windows_paths_lose_the_name(monkeypatch: pytest.MonkeyPatch) -> None:
    class Home:
        def __str__(self) -> str:
            return "C:\\Users\\Ann"

    monkeypatch.setattr(support.Path, "home", Home)
    text = "C:\\Users\\Ann\\a c:/users/ann/b C:\\\\Users\\\\Ann\\\\c"
    assert "ann" not in support._private(text).lower()


Answering = Callable[[int, Any], None]


@pytest.fixture
def github(monkeypatch: pytest.MonkeyPatch) -> Answering:
    def answer(status: int, content: Any) -> None:
        def reply(request: httpx2.Request) -> httpx2.Response:
            assert request.headers["user-agent"] == "forge-studio"
            return httpx2.Response(status, json=content)

        real = httpx2.AsyncClient
        monkeypatch.setattr(
            support.httpx2, "AsyncClient",
            lambda **k: real(transport=httpx2.MockTransport(reply), **k),
        )  # fmt: skip

    return answer


@pytest.mark.parametrize(
    ("status", "tag", "page", "found"),
    [
        (200, "v99.1.0", support.PAGES + "tag/v99.1.0", True),
        (200, f"v{__version__}", support.PAGES + "x", False),
        (200, "v0.0.1", support.PAGES + "x", False),
        (200, "v99.0", "https://example.org/fake", False),
        (200, None, None, False),
        (404, "v99.0", support.PAGES + "x", False),
    ],
)
async def test_only_a_newer_version_is_told(
    github: Answering, status: int, tag: str | None, page: str | None, found: bool
) -> None:
    github(status, {"tag_name": tag, "html_url": page})
    assert (await support.newer_version() is not None) is found


async def test_versions_are_compared_as_numbers() -> None:
    assert support._number("v1.10") > support._number("1.9.3")
    assert support._number("rubbish") == ()
    assert support.is_older("0.9.9", "0.10") and not support.is_older("0.1.0", "0.1")
    assert not support.is_older("0.1", "0.1.0") and not support.is_older("0.1.0", "")


async def test_no_word_without_internet_or_when_it_is_turned_off(
    window: Window, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(support, "LATEST", "http://127.0.0.1:1/")
    assert await support.newer_version() is None
    asked = []

    async def newer() -> dict[str, str]:
        asked.append(1)
        return {"version": "99.0", "page": support.PAGES}

    monkeypatch.setattr("forge_studio.studio.app.newer_version", newer)
    await window.prefer(updates=False)
    await window.studio.check_updates()
    assert not asked
    assert (await window.post("/api/update"))["update"]["version"] == "99.0"
    assert (await window.get("/api/state"))["update"]["version"] == "99.0"
