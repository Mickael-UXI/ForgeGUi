"""Nothing is cut off, whatever the size of the window. The first one is a screen of 1920 x 1080
where Windows enlarges everything to 150 %, which is what most laptops do."""

from __future__ import annotations

from typing import Any

import pytest

from tests.studio.conftest import Window
from tests.studio.test_page import at_rest, page, playwright  # noqa: F401 - a fixture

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
    await at_rest(page)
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


async def test_a_click_counts_when_its_button_is_drawn_anew(
    window: Window,
    page: Any,  # noqa: F811
) -> None:
    """News of the agents draw the side bar again, also between pressing a button and letting go."""
    expect = playwright.expect
    await page.set_viewport_size({"width": 960, "height": 620})

    async def press(name: str, meanwhile: Any) -> None:
        await at_rest(page)
        box = await page.get_by_role("button", name=name, exact=True).bounding_box()
        await page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
        await page.mouse.down()
        await meanwhile
        await page.mouse.up()

    async def news(names: bool) -> None:
        await page.evaluate("""() => { window.drawn = false;
          new MutationObserver(() => { window.drawn = true; }).observe(document.querySelector("#rail"), { childList: true }); }""")
        await window.prefer(look={"names": names})
        for _ in range(100):
            if await page.evaluate("window.drawn"):
                return
            await page.wait_for_timeout(20)
        raise AssertionError("the side bar was not drawn again")

    opened = page.locator("#rail").get_by_text("Sounds and music")
    await press("Open the side bar", news(False))
    await expect(opened).to_be_visible()
    await press("Close the side bar", news(True))
    await expect(opened).to_have_count(0)
    await press("Sounds and music", news(False))
    await expect(page.locator("#area-sound")).to_be_visible()

    # Another button in the same place gets nothing.
    await page.evaluate("""() => {
      window.clicked = [];
      window.put = (name) => { document.querySelector("#trial")?.remove();
        const el = Object.assign(document.createElement("button"), { id: "trial", textContent: name, onclick: () => clicked.push(name) });
        el.style = "position: fixed; left: 300px; top: 300px; width: 120px; height: 40px; z-index: 99";
        document.body.append(el); };
      put("Keep");
    }""")
    await press("Keep", page.evaluate("put('Delete')"))
    await page.wait_for_timeout(100)
    assert await page.evaluate("clicked") == []
    await page.get_by_role("button", name="Delete", exact=True).click()
    await page.wait_for_timeout(100)
    assert await page.evaluate("clicked") == ["Delete"]
