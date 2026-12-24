"""Nothing is cut off, whatever the size of the window. The first one is a screen of 1920 x 1080
where Windows enlarges everything to 150 %, which is what most laptops do."""

from __future__ import annotations

from typing import Any

import pytest

from tests.studio.conftest import Window
from tests.studio.test_page import page, playwright  # noqa: F401 - a fixture

pytestmark = [pytest.mark.blender, pytest.mark.browser]

SIZES = [(1278, 650), (960, 620), (1500, 850)]
OUTSIDE = """el => {
  const { left, top, right, bottom, width, height } = el.getBoundingClientRect();
  if (left >= 0 && top >= 0 && right <= innerWidth && bottom <= innerHeight && width && height) return null;
  return `${el.className} at ${[left, top, right, bottom].map(Math.round)} of ${innerWidth} x ${innerHeight}`;
}"""


@pytest.mark.parametrize(("width", "height"), SIZES)
async def test_menus_and_the_reasoning_meter_stay_inside(
    page: Any,  # noqa: F811
    width: int,
    height: int,
) -> None:
    await page.set_viewport_size({"width": width, "height": height})
    found = {}
    for area in ("Conversation", "3D studio"):  # alone, and with the conversation beside it
        await page.get_by_role("button", name=area, exact=True).click()
        await page.wait_for_selector("#write")
        buttons = page.locator("[aria-haspopup]:visible")
        assert await buttons.count() > 4
        for number in range(await buttons.count()):
            button = buttons.nth(number)
            name = await button.get_attribute("aria-label") or await button.inner_text()
            await button.click()
            menu = page.locator(".menu")
            await menu.wait_for()
            found[f"{area}, {name}"] = await menu.evaluate(OUTSIDE)
            await page.keyboard.press("Escape")
            await menu.wait_for(state="detached")
    assert {name: problem for name, problem in found.items() if problem} == {}


@pytest.mark.parametrize(("width", "height"), SIZES)
async def test_the_side_bar_opens_in_every_window(
    window: Window,
    page: Any,  # noqa: F811
    width: int,
    height: int,
) -> None:
    expect = playwright.expect
    await page.set_viewport_size({"width": width, "height": height})
    rail = page.locator("#rail")
    opened = rail.get_by_text("Sounds and music")
    if not await opened.is_visible():
        await page.get_by_role("button", name="Open the side bar").click()
    await expect(opened).to_be_visible()
    for place in await rail.locator("button").all():  # all of them, without scrolling
        assert await place.evaluate(OUTSIDE) is None
    await page.get_by_role("button", name="Close the side bar").click()
    await expect(opened).to_have_count(0)
    for place in await rail.locator("button").all():
        assert await place.evaluate(OUTSIDE) is None
