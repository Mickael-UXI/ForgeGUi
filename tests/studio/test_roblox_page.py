"""The area Roblox in a real browser, with a stand-in for Roblox and for the plugin."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

import pytest

from tests.studio.conftest import Window, shot
from tests.studio.roblox_standin import KEY, Roblox
from tests.studio.test_page import page  # noqa: F401  (a fixture)
from tests.studio.test_studio_link import Door, plugin, with_map  # noqa: F401  (a fixture)

pytestmark = pytest.mark.filterwarnings("ignore::ResourceWarning")


async def test_from_nothing_to_a_game_with_ids(
    window: Window, plugin: Path, roblox: Roblox, page: Any  # noqa: F811
) -> None:  # fmt: skip
    coin = {"name": "Coin", "palette": {"y": "#FFCC00"}, "frames": [["yy", "yy"]], "scale": 4}
    made = await window.post("/api/tools/forge_create_sprite", arguments=coin)
    assert made["ok"], made
    await page.locator(".rail [data-area=roblox]").click()
    say = page.locator(".cable-say h2")
    assert await say.inner_text() == "Install the plugin first"
    put = page.locator(".goes li", has_text="The list of ids").get_by_role("button")
    assert await put.is_disabled()
    await shot(page, "roblox-nothing")
    await page.get_by_role("button", name="Install the plugin").click()
    await page.locator(".toast", has_text="The plugin is installed").wait_for()
    assert plugin.exists() and await say.inner_text() == "Waiting for Roblox Studio"

    await page.locator(".roblox summary").click()  # signing in comes first where it is possible
    key = page.locator(".key-form input")
    await key.fill("wrong")
    await key.press("Enter")
    await page.locator(".toast", has_text="Roblox does not know this key.").wait_for()
    assert await key.input_value() == "wrong"  # it can be put right
    await key.fill(KEY)
    await key.press("Enter")
    await page.locator(".account-now", has_text="With your own API key").wait_for()
    await page.locator(".account-now select").select_option("4242")

    await page.get_by_role("button", name="Upload files").click()
    await page.locator(".choose-files label", has_text="Coin").click()
    await shot(page, "roblox-choose")
    await page.get_by_role("button", name="Upload 1").click()
    await page.locator(".sent li", has_text="rbxassetid://9001").wait_for()
    assert roblox.uploads[0]["creationContext"] == {"creator": {"groupId": "4242"}}

    door = Door(window)
    session = await door.hello("Lendas")
    await page.locator(".cable .wire.on").wait_for()
    assert await say.inner_text() == "Connected with “Lendas”"
    await page.wait_for_timeout(600)
    await shot(page, "roblox-connected")
    await put.click()
    job = (await door.post("next", {"session": session})).json()["job"]
    assert job["kind"] == "scripts" and "rbxassetid://9001" in str(job["args"])
    done = {"id": job["id"], "ok": True, "value": {"files": [{"path": "ForgeAssets", "state": "new"}]}}  # fmt: skip
    waiting = asyncio.create_task(door.post("next", {"session": session, "done": done}))
    await page.locator(".toast", has_text="1 new, 0 changed, 0 the same").wait_for()
    waiting.cancel()

    await page.get_by_role("button", name="Take “Coin” off this list").click()
    await page.get_by_role("button", name="Take it off").click()
    await page.locator(".sent li").wait_for(state="detached")
    await door.post("bye", {"session": session})
    await page.locator(".cable .wire:not(.on)").wait_for()


async def test_a_map_goes_into_the_game_without_an_account(
    window: Window, plugin: Path, page: Any  # noqa: F811
) -> None:  # fmt: skip
    await with_map(window)
    await window.post("/api/roblox/plugin")
    door = Door(window)
    session = await door.hello("Lendas")
    await page.locator(".rail [data-area=roblox]").click()
    row = page.locator(".goes li", has_text="Candies")
    await row.wait_for()
    await shot(page, "roblox-map")
    await row.get_by_role("button", name="Put in").click()
    job = (await door.post("next", {"session": session})).json()["job"]
    assert (job["kind"], job["args"]["node"]["name"]) == ("map", "Candies")
    assert job["args"]["light"]["class"] == "Lighting"
    done = {"id": job["id"], "ok": True, "value": {"paths": ["Workspace/Candies"], "ground": "out"}}
    waiting = asyncio.create_task(door.post("next", {"session": session, "done": done}))
    toast = page.locator(".toast", has_text="It is in the game: Workspace/Candies")
    await toast.wait_for()
    assert "baseplate" in await toast.inner_text()
    waiting.cancel()


async def test_it_fits_a_small_window(window: Window, plugin: Path, page: Any) -> None:  # noqa: F811
    await window.prefer(language="pt")
    await page.set_viewport_size({"width": 420, "height": 780})
    await page.reload()
    await page.locator(".rail [data-area=roblox]").click()
    await page.locator(".cable-say h2").wait_for()
    await shot(page, "roblox-small")
    wide = await page.evaluate("[document.querySelector('.roblox').scrollWidth, document.querySelector('.roblox').clientWidth]")  # fmt: skip
    assert wide[0] <= wide[1]
