"""The app is alive: what is new arrives, what is hit throws sparks, and nothing moves for somebody
who wants no movement."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from typing import Any

import pytest

from tests.studio.conftest import Window
from tests.studio.standins import Say, Vendor
from tests.studio.test_page import BOX, page, playwright  # noqa: F401 - a fixture

pytestmark = [pytest.mark.blender, pytest.mark.browser]

# Writes down every movement that the page begins, and every burst of sparks.
WATCH = """
window.seen = [];
const nameOf = (el) => (el.id ? `#${el.id}` : `${el.tagName.toLowerCase()}.${String(el.className.baseVal ?? el.className).trim().split(/\\s+/).join(".")}`);
const animate = Element.prototype.animate;
Element.prototype.animate = function (frames, options) {
  const first = [frames].flat()[0];
  seen.push({ who: nameOf(this), first, ms: options.duration, text: this.textContent.slice(0, 60) });
  return animate.call(this, frames, options);
};
new MutationObserver((changes) => {
  for (const { addedNodes } of changes) for (const el of addedNodes) if (el.className === "sparks") seen.push({ who: "sparks" });
}).observe(document, { childList: true, subtree: true });
"""
# Movements of the style sheet that take time: the ones a user would see.
RUNNING = """() => document.getAnimations().filter((a) => a.effect.getComputedTiming().activeDuration > 0)
  .map((a) => `${a.animationName ?? a.transitionProperty} of ${a.effect.target.className}`)"""


@pytest.fixture
async def watched(page: Any) -> Any:  # noqa: F811
    await page.add_init_script(WATCH)
    await page.reload()
    await page.wait_for_selector("#write")
    return page


async def seen(page: Any, fits: Callable[[dict[str, Any]], bool]) -> dict[str, Any]:  # noqa: F811
    """The first movement that fits. Waits for it a moment."""
    for _ in range(60):
        for one in await page.evaluate("seen"):
            if fits(one):
                found: dict[str, Any] = one
                return found
        await asyncio.sleep(0.05)
    raise AssertionError([one["who"] for one in await page.evaluate("seen")])


async def connected(window: Window, vendor: Vendor, *turns: Say) -> None:
    await window.prefer(chatgpt={"via": "key", "model": "gpt-9"})
    await window.send("PUT", "/api/accounts/chatgpt/key", key="sk-good")
    vendor.brain = lambda _i, _r, done: turns[min(done, len(turns) - 1)]


async def test_the_app_opens_with_a_blow_on_the_anvil(watched: Any) -> None:
    await seen(watched, lambda one: "struck" in one["who"])
    await seen(watched, lambda one: one["who"] == "sparks")
    await playwright.expect(watched.locator(".sparks")).to_have_count(0)  # they burn out


async def test_an_area_comes_from_where_it_lies_in_the_side_bar(watched: Any) -> None:
    async def way(name: str, who: str) -> float:
        await watched.evaluate("seen.length = 0")
        await watched.get_by_role("button", name=name, exact=True).click()
        one = await seen(watched, lambda one: one["who"] == who and "transform" in one["first"])
        return float(one["first"]["transform"].split("(")[1].split("px")[0])

    assert await way("Settings", "#area-settings") > 0  # it lies further down
    assert await way("Skills", "#area-skills") < 0
    assert await way("Conversation", "#talk") < 0


async def test_a_message_flies_out_of_the_box_and_the_answer_is_forged(
    window: Window, vendor: Vendor, watched: Any
) -> None:
    expect = playwright.expect
    await connected(
        window, vendor, Say("I look at it.", [("forge_server_info", {})]), Say("Here it is.")
    )
    await watched.get_by_label("Message").fill("A box")
    await watched.evaluate("seen.length = 0")
    await watched.keyboard.press("Enter")
    await expect(watched.get_by_text("Here it is.")).to_be_visible()

    flight = await seen(watched, lambda one: one["who"] == "article.message.you")
    assert "translate" in flight["first"]["transform"]
    await seen(watched, lambda one: one["who"] == "#composer")  # from the middle to its foot
    await seen(watched, lambda one: one["who"] == "sparks")
    await seen(watched, lambda one: one["who"].startswith("article.message.chatgpt"))
    await seen(watched, lambda one: "part.action" in one["who"])
    await seen(watched, lambda one: one["who"].startswith("svg.icon.done"))
    struck = [one for one in await watched.evaluate("seen") if "struck" in one["who"]]
    assert struck == []  # the greeting is over


async def test_streamed_words_come_out_hot_and_stay_the_same_text(
    window: Window, vendor: Vendor, watched: Any
) -> None:
    await connected(window, vendor, Say("One **two** three.\n\n- four\n- five"))
    vendor.pace = 0.1  # as a service does it, also when this computer is slow
    await watched.evaluate("""() => {
      window.fresh = new Set();
      new MutationObserver(() => { for (const el of document.querySelectorAll(".body .fresh")) fresh.add(el.textContent); })
        .observe(document, { childList: true, subtree: true });
    }""")
    await watched.get_by_label("Message").fill("Count")
    await watched.keyboard.press("Enter")
    body = watched.locator(".message.chatgpt .body")
    await playwright.expect(body).to_have_text("One two three.fourfive")
    assert await watched.evaluate("fresh.size") > 0
    # The last piece is plain text again as soon as the answer is there.
    await playwright.expect(watched.locator(".body .fresh")).to_have_count(0)


async def test_words_glow_also_when_the_whole_answer_comes_before_the_next_drawing(
    window: Window, vendor: Vendor, watched: Any
) -> None:
    await connected(window, vendor, Say("One two three."))
    # A busy computer draws late: the pieces and the end of the answer arrive in the same frame.
    await watched.evaluate("""() => {
      window.requestAnimationFrame = (draw) => setTimeout(() => draw(performance.now()), 700);
      window.fresh = new Set();
      new MutationObserver(() => { for (const el of document.querySelectorAll(".body .fresh")) fresh.add(el.textContent); })
        .observe(document, { childList: true, subtree: true });
    }""")
    await watched.get_by_label("Message").fill("Count")
    await watched.keyboard.press("Enter")
    await playwright.expect(watched.locator(".message.chatgpt .body")).to_have_text(
        "One two three."
    )
    assert await watched.evaluate("fresh.size") > 0


async def test_who_works_hammers_and_rests_afterwards(
    window: Window, vendor: Vendor, watched: Any
) -> None:
    expect = playwright.expect
    await connected(
        window, vendor, Say("", [("forge_delete_object", {"names": ["Box"]})]), Say("Done.")
    )
    await window.post("/api/tools/forge_create_project", arguments={"name": "Crate"})
    await window.post("/api/tools/forge_create_3d_object", arguments=BOX)
    await watched.get_by_label("Message").fill("Take the box away")
    await watched.keyboard.press("Enter")
    await expect(watched.get_by_role("group", name="Your permission is needed")).to_be_visible()
    smith = watched.locator("canvas.smith")
    await expect(smith).to_have_count(1)
    looks = {
        await smith.evaluate("el => el.toDataURL()")
        for _ in range(8)
        if not await asyncio.sleep(0.2)
    }
    assert len(looks) > 1
    await watched.get_by_role("button", name="Allow", exact=True).click()
    await expect(watched.get_by_text("Done.")).to_be_visible()
    await expect(smith).to_have_count(0)


async def test_tabs_grow_and_the_mark_glides(window: Window, vendor: Vendor, watched: Any) -> None:
    await connected(window, vendor, Say("Done."))
    await window.talk("A box", "chatgpt")
    await watched.reload()
    await playwright.expect(watched.locator(".tab")).to_have_text("A box")
    await watched.evaluate("seen.length = 0")
    await watched.get_by_role("button", name="New conversation").last.click()
    await seen(watched, lambda one: one["who"].startswith("div.tab"))
    await watched.evaluate("seen.length = 0")
    await watched.locator(".tab").first.click()
    await seen(watched, lambda one: one["who"] == "i.here")


async def test_an_achievement_shines(window: Window, vendor: Vendor, watched: Any) -> None:
    await connected(window, vendor, Say("Done."))
    await watched.evaluate("seen.length = 0")
    await window.talk("A box", "chatgpt")
    toast = watched.locator(".toast", has_text="First answer")
    await playwright.expect(toast.locator("canvas.medal")).to_be_visible()
    await seen(watched, lambda one: one["who"].startswith("div.toast"))
    await seen(watched, lambda one: one["who"] == "canvas.medal")
    await seen(watched, lambda one: one["who"] == "sparks")


async def test_the_numbers_of_the_journey_count_up_to_the_right_ones(
    window: Window, vendor: Vendor, watched: Any
) -> None:
    await connected(window, vendor, Say("Done."))
    await window.talk("A box", "chatgpt")
    await watched.get_by_role("button", name="Journey", exact=True).click()
    await seen(watched, lambda one: one["who"].startswith("i.day"))
    await seen(watched, lambda one: one["who"].startswith("canvas.medal"))
    await playwright.expect(watched.get_by_role("heading", level=1)).to_have_text("1 day in a row")


async def test_what_is_new_in_the_3d_view_pops_up(window: Window, page: Any) -> None:  # noqa: F811
    make = "/api/tools/forge_create_3d_object"
    await window.post("/api/tools/forge_create_project", arguments={"name": "Crate"})
    await window.post(make, arguments=BOX)
    await page.evaluate("""async () => {
      const { StageView } = await import("/static/js/stage.js");
      const canvas = document.createElement("canvas");
      const holder = document.createElement("div");
      holder.style.cssText = "position: fixed; inset: 0 auto auto 0; width: 300px; height: 200px;";
      holder.append(canvas);
      document.body.append(holder);
      window.view = new StageView(canvas, { pick() {}, move() {}, time() {}, moved() {}, posed() {} });
      window.look = async () => view.show((await (await fetch("/api/state")).json()).stage);
      await look();
    }""")
    await page.wait_for_timeout(700)
    ball = {"primitive": "uv_sphere", "name": "Ball", "dimensions": [0.2, 0.2, 0.2]}
    await window.post("/api/tools/forge_transform_object",
                      arguments={"names": ["Box"], "location": [1, 0, 0.1]})  # fmt: skip
    await window.post(make, arguments=ball)
    for _ in range(100):  # the view gets its model a moment after the tool answered
        objects = (await window.get("/api/state"))["stage"]["objects"]
        if any(o["name"] == "Ball" for o in objects):
            break
        await asyncio.sleep(0.05)
    found = await page.evaluate("""async () => {
      await look();
      const found = [];
      const end = performance.now() + 1200;
      while (performance.now() < end) {
        found.push({ ball: view.find("Ball").scale.x, box: view.find("Box").position.x, size: view.find("Box").scale.x });
        await new Promise(requestAnimationFrame);
      }
      return found;
    }""")
    assert found[0]["ball"] < 0.5
    assert found[-1]["ball"] == pytest.approx(1)
    assert found[0]["box"] < 0.5  # it goes to its new place instead of being there at once
    assert found[-1]["box"] == pytest.approx(1)
    assert {round(one["size"], 3) for one in found} == {1.0}


async def test_nothing_moves_for_somebody_who_wants_no_movement(
    window: Window, vendor: Vendor, watched: Any
) -> None:
    expect = playwright.expect
    await connected(
        window, vendor, Say("I look at it.", [("forge_server_info", {})]), Say("Here it is.")
    )
    await window.prefer(look={"motion": False})
    await watched.reload()
    await watched.wait_for_selector("#write")
    await watched.get_by_label("Message").fill("A box")
    await watched.keyboard.press("Enter")
    await expect(watched.get_by_text("Here it is.")).to_be_visible()
    await expect(watched.locator(".toast", has_text="First answer")).to_be_visible()
    for area in ("Settings", "Journey", "3D studio", "Marketplace", "Conversation"):
        await watched.get_by_role("button", name=area, exact=True).click()
        assert await watched.evaluate(RUNNING) == []
    await watched.locator("#who").click()
    assert await watched.evaluate(RUNNING) == []
    assert await watched.evaluate("seen") == []
