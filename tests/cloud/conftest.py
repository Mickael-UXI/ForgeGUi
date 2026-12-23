from __future__ import annotations

from collections.abc import AsyncIterator, Iterator
from pathlib import Path
from typing import Any

import httpx2
import pytest

from forge_studio.studio.cloud import Place
from forge_studio.studio.server import RunningStudio
from tests.cloud.platform import MISSING, PUBLIC, Database, Platform, platform_running
from tests.conftest import make_settings
from tests.studio.conftest import Window, no_real_accounts  # noqa: F401 - used by itself

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 40


@pytest.fixture(scope="session")
def shared() -> Iterator[Platform]:
    if MISSING:
        pytest.skip(f"not installed: {', '.join(MISSING)}")
    with platform_running() as running:
        yield running


@pytest.fixture
def platform(shared: Platform) -> Platform:
    """The same servers, without the people and things of the test before."""
    shared.db.sql(
        "truncate auth.users, storage.objects, public.moderation_log cascade; "
        "delete from public.app_limits; insert into public.app_limits default values"
    )
    fresh = Platform(shared.db, 0, 0)
    kept = ("db", "_rest", "_function", "url")
    vars(shared).update({k: v for k, v in vars(fresh).items() if k not in kept})
    return shared


@pytest.fixture
def db(platform: Platform) -> Database:
    return platform.db


@pytest.fixture
async def locked(platform: Platform, forge_home: Path) -> AsyncIterator[Window]:
    opened: list[str] = []
    place = Place(platform.url, PUBLIC, f"{platform.url}/pictures")
    async with RunningStudio(
        make_settings(forge_home, "auto"), cloud_place=place,
        open_browser=lambda url: opened.append(url) or True,
    ) as running:  # fmt: skip
        base = running.address.split("/?")[0]
        async with httpx2.AsyncClient(
            base_url=base, headers={"Origin": base}, follow_redirects=True, timeout=30
        ) as http:
            await http.get(running.address)
            yield Window(running, http, opened)


async def come_back(window: Window, **headers: str) -> str:
    """What the system browser does. It has no cookie of the app."""
    async with httpx2.AsyncClient(follow_redirects=True, headers=headers) as browser:
        return (await browser.get(window.opened[-1])).text


async def sign_in(window: Window) -> dict[str, Any]:
    await window.post("/api/cloud/sign-in")
    assert "You are signed in" in await come_back(window)
    found: dict[str, Any] = (await window.get("/api/state"))["cloud"]
    return found
