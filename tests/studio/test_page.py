"""The page itself, in a real browser, with stand-in accounts and a real Blender.

Needs the ``playwright`` package and a Chromium. FORGE_TEST_CHROMIUM names one that is already
installed; otherwise Playwright's own is used (``playwright install chromium``).
"""

from __future__ import annotations

import asyncio
import io
import json
import os
import re
import socket
import threading
import time
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import pytest
from PIL import Image

from forge_studio.errors import AccountError
from forge_studio.studio import server
from forge_studio.studio.accounts import reach
from forge_studio.studio.accounts.reach import Set, Way
from tests.protocol.test_transports import free_port
from tests.studio.conftest import Window, shot
from tests.studio.standins import ClaudeProgram, Say, Vendor
from tests.studio.test_duel import both_ready
from tests.studio.test_infinity import LIMIT

playwright = pytest.importorskip("playwright.async_api", reason="playwright is not installed")
pytestmark = [pytest.mark.blender, pytest.mark.browser]

BOX = {"primitive": "cube", "name": "Box", "dimensions": [0.2, 0.2, 0.2]}
ARGUMENTS = ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"]


@pytest.fixture
async def page(window: Window) -> AsyncIterator[Any]:
    async with playwright.async_playwright() as p:
        browser = await p.chromium.launch(
            executable_path=os.environ.get("FORGE_TEST_CHROMIUM"), args=ARGUMENTS
        )
        context = await browser.new_context(viewport={"width": 1280, "height": 800}, locale="en-US")
        found = await context.new_page()
        problems: list[str] = []
        found.on("pageerror", lambda error: problems.append(str(error)))
        found.on(
            "console",
            lambda m: problems.append(m.text) if "Content Security Policy" in m.text else None,
        )
        await found.goto(window.running.address)
        await found.wait_for_selector("#write")
        yield found
        await browser.close()
    assert problems == []


async def at_rest(page: Any) -> None:
    """Wait until nothing slides or grows any more. What glows for ever does not count."""
    for _ in range(400):
        if not await page.evaluate("""() => document.getAnimations().filter((a) =>
              a.playState === "running" && a.effect.getComputedTiming().endTime !== Infinity).length"""):
            return
        await page.wait_for_timeout(25)
    raise AssertionError("the page still moves after ten seconds")


async def test_from_a_message_to_an_export(window: Window, vendor: Vendor, page: Any) -> None:
    expect = playwright.expect
    await page.get_by_role("button", name="Settings", exact=True).click()
    await page.get_by_role("button", name="Continue with ChatGPT").click()
    await expect(page.get_by_text("Finish signing in")).to_be_visible()
    other = await page.context.new_page()
    await other.goto(window.opened[-1])
    await expect(other.get_by_role("heading")).to_have_text("ChatGPT is connected")
    await other.close()
    await page.get_by_role("button", name="Got it").click()
    await page.get_by_role("button", name="Conversation", exact=True).click()

    steps = {
        0: Say("I will build **it**.", [("forge_create_project", {"name": "Crate"}),
                                       ("forge_create_3d_object", BOX)]),
        2: Say("", [("forge_delete_object", {"names": ["Box"]})]),
        3: Say("<img src=x onerror=alert(1)> The box stays."),
    }  # fmt: skip
    vendor.brain = lambda _i, _r, done: steps[done]
    await page.get_by_role("button", name=re.compile("^Who answers")).click()
    await page.locator(".menu button", has_text="ChatGPT").last.click()
    await page.get_by_label("Message").fill("A crate")
    await page.keyboard.press("Enter")
    question = page.get_by_role("group", name="Your permission is needed")
    await expect(question).to_contain_text("Box")
    await expect(page.locator(".seam .asking")).to_have_count(1)
    await question.get_by_role("button", name="Don\u2019t allow").click()
    await expect(page.get_by_text("The box stays.")).to_be_visible()
    assert await page.locator(".messages img").count() == 0  # a model's HTML stays text

    await page.get_by_role("button", name="3D studio").click()
    await expect(page.get_by_role("button", name="Crate", exact=True)).to_be_visible()
    await page.locator(".objects button").click()
    await page.get_by_role("button", name="Mention", exact=True).first.click()
    await expect(page.get_by_label("Message")).to_have_value("“Box” ")
    await page.get_by_role("button", name="Export").click()
    await page.get_by_role("button", name=re.compile("GLB")).click()
    await expect(page.get_by_text("Exported as GLB")).to_be_visible(timeout=30_000)


async def test_what_a_limit_of_the_user_ended_goes_on_with_one_click(
    window: Window, vendor: Vendor, page: Any
) -> None:
    expect = playwright.expect
    await window.send("PUT", "/api/accounts/claude/key", key="sk-ant-good")
    await window.prefer(claude={"via": "key"}, limits={"steps": 1})
    vendor.brain = lambda _i, _r, _done: Say("", [("forge_server_info", {})])
    await page.reload()
    await page.get_by_label("Message").fill("A crate")
    await page.keyboard.press("Enter")
    problem = page.locator(".problem")
    await expect(problem).to_contain_text("the most one turn may have")
    vendor.brain = lambda _i, _r, _done: Say("The crate stands.")
    await problem.get_by_role("button", name="Go on", exact=True).click()
    await expect(page.get_by_text("The crate stands.")).to_be_visible()


async def test_asking_first_is_for_one_wish_and_a_greeting_is_none(
    window: Window, program: ClaudeProgram, page: Any
) -> None:
    expect = playwright.expect
    program.steps({"text": "Hello!"})
    mode = page.locator("#mode")
    await mode.click()
    await page.locator(".menu button", has_text="Ask first").click()
    await page.get_by_label("Message").fill("oi")
    await page.keyboard.press("Enter")
    await expect(page.get_by_text("Hello!")).to_be_visible()
    await expect(mode).to_have_attribute("aria-label", re.compile("Ask first"))
    await expect(page.get_by_role("button", name="Stop the agents")).to_be_hidden()
    program.steps({"text": "Which wood?"})
    await page.get_by_label("Message").fill("A chair")
    await page.keyboard.press("Enter")
    await expect(page.get_by_text("Which wood?")).to_be_visible()
    await expect(mode).not_to_have_attribute("aria-label", re.compile("Ask first"))


async def test_a_reload_brings_the_conversation_back(
    window: Window, program: ClaudeProgram, page: Any
) -> None:
    program.steps({"text": "1. One\n2. Two\n\n`code` and *more*"})
    await page.get_by_label("Message").fill("Hello")
    await page.keyboard.press("Enter")
    await playwright.expect(page.locator(".message ol li")).to_have_count(2)
    await page.reload()
    await playwright.expect(page.locator(".message ol li")).to_have_count(2)
    await playwright.expect(page.locator(".message.you")).to_have_text("Hello")


async def test_a_new_game_is_started_by_hand(window: Window, page: Any) -> None:
    expect = playwright.expect
    await page.get_by_role("button", name="3D studio").click()
    await page.get_by_role("button", name="Create something").click()
    games = page.locator(".studio-side section", has_text="Start a game")
    await expect(games.locator("button")).to_have_text(["Tycoon", "Obby"])
    for picture in await games.locator("img").all():
        await expect(picture).to_have_js_property("naturalWidth", 560)
    await shot(page, "starter-choose")
    await games.get_by_role("button", name="Tycoon").click()
    await page.get_by_label("Theme").select_option("snow")
    await page.get_by_label("Title").fill("Ice Factory")
    await page.locator(".studio-side button.main").click()
    answer = page.locator(".studio-side .answer")
    await expect(answer).to_contain_text("Your game is ready", timeout=60_000)
    await expect(answer.get_by_role("button", name="Show file")).to_have_count(1)
    title = await answer.get_by_role("button", name="Show file").get_attribute("title")
    assert title and title.endswith("Ice_Factory.rbxlx") and Path(title).is_file()
    await at_rest(page)
    await shot(page, "starter-made")
    await page.get_by_role("button", name="All things").click()
    await games.get_by_role("button", name="Obby").click()
    await expect(page.locator(".studio-side")).to_contain_text("ten stages")


async def test_a_map_for_a_game_is_made_by_hand(window: Window, page: Any) -> None:
    expect = playwright.expect
    await page.get_by_role("button", name="3D studio").click()
    await page.get_by_role("button", name="Create something").click()
    maps = page.locator(".studio-side section", has_text="Maps for games")
    cards = maps.locator("button")
    await expect(cards).to_have_text(
        ["Steal a …", "Simulator", "Tycoon", "Obby", "Arena", "Speed run"]
    )
    for card in await cards.all():  # each shows what such a map looks like
        await expect(card.locator("img")).to_have_js_property("naturalWidth", 560)
    first, last = await cards.first.bounding_box(), await cards.last.bounding_box()
    assert last["width"] == pytest.approx(first["width"], abs=1)  # none is alone in half a row
    await maps.get_by_role("button", name="Speed run").click()
    await expect(page.get_by_label("Theme")).to_have_value("meadow")  # where such a run begins
    await expect(page.get_by_text("Land of each zone")).to_be_visible()
    await page.get_by_role("button", name="All things").click()
    await maps.get_by_role("button", name="Simulator").click()
    await expect(page.get_by_text("Land of each zone")).to_be_visible()
    await page.get_by_role("button", name="All things").click()
    await maps.get_by_role("button", name="Arena").click()
    await expect(page.locator(".studio-side .world-view")).to_be_in_viewport()
    await expect(page.get_by_text("Land of each zone")).to_be_hidden()
    await expect(page.get_by_text("Hiding places of each team")).to_be_visible()
    await page.get_by_label("Theme").select_option("snow")
    await page.get_by_label("Title").fill("Ice Battle")
    create = page.locator(".studio-side button.main")
    await create.click()
    answer = page.locator(".studio-side .answer")
    await expect(answer).to_contain_text("The map is ready", timeout=60_000)
    await expect(answer.get_by_role("button", name="Show file")).to_have_count(2)
    await create.click()  # another try takes the place of the first one
    await expect(create).to_be_enabled(timeout=60_000)
    await answer.get_by_role("button", name="Open in Roblox").click()
    await expect(page.locator("#area-roblox")).to_be_visible()
    await expect(page.locator("#area-roblox").get_by_text("Map", exact=True)).to_have_count(1)


async def test_a_figure_gets_an_animation_of_its_own(window: Window, page: Any) -> None:
    expect = playwright.expect
    await page.get_by_role("button", name="3D studio").click()
    await page.get_by_role("button", name="Create something").click()
    await page.get_by_role("button", name="Humanoid").click()
    await page.get_by_label("Name").fill("Ana")
    await page.locator(".studio-side button.main").click()
    await expect(page.get_by_text(re.compile("2 objects"))).to_be_visible(timeout=60_000)
    await page.get_by_role("button", name="Animate", exact=True).click()
    await page.get_by_role("button", name="Walk", exact=True).click()
    await expect(page.locator(".studio-side .line")).to_have_text(re.compile("Ana_Walk"))

    await page.get_by_role("button", name="Own animation").click()
    await page.keyboard.type("Hello")
    await page.keyboard.press("Enter")
    await page.locator(".joints button[title=RightUpperArm]").click()
    turn = page.locator(".studio-side .vector").first.locator("input")
    await turn.nth(2).fill("10")
    await turn.nth(2).press("Tab")
    ruler = await page.locator(".ruler").bounding_box()
    await page.mouse.click(ruler["x"] + ruler["width"] / 2, ruler["y"] + ruler["height"] / 2)
    await turn.nth(2).fill("-120")
    await turn.nth(2).press("Tab")
    await expect(page.get_by_text("2 keys")).to_be_visible()
    await page.get_by_role("button", name="Save the clip").click()
    await expect(page.get_by_text("The clip is saved")).to_be_visible(timeout=30_000)
    read = await window.post(
        "/api/tools/forge_list_animations", arguments={"keyframes_of": "Ana_Hello"}
    )
    keys = [k for k in read["data"]["keys"]["keyframes"] if k["bone"] == "RightUpperArm"]
    assert [round(k["rotation_deg"][2]) for k in keys] == [10, -120]
    assert keys[1]["time"] == pytest.approx(0.5, abs=0.05)


async def test_a_sound_and_a_drawing_are_saved(window: Window, page: Any) -> None:
    expect = playwright.expect
    await window.post("/api/tools/forge_create_project", arguments={"name": "Game"})
    await page.get_by_role("button", name="Sounds and music").click()
    await page.get_by_role("button", name="Coin", exact=True).click()
    await page.get_by_role("button", name="Save to the project").click()
    await expect(page.get_by_text("Saved as “coin”")).to_be_visible()

    await page.get_by_role("button", name="Sprites and effects").click()
    await page.locator(".easel canvas").first.wait_for()
    await at_rest(page)  # the area comes in from its side of the rail
    easel = await page.locator(".easel canvas").first.bounding_box()
    step = easel["width"] / 16
    await page.mouse.move(easel["x"] + step * 2.5, easel["y"] + step * 3.5)
    await page.mouse.down()
    await page.mouse.move(easel["x"] + step * 6.5, easel["y"] + step * 3.5, steps=6)
    await page.mouse.up()
    await page.get_by_placeholder("Name of the sprite").fill("Bar")
    await page.locator("#area-pixels").get_by_role("button", name="Save to the project").click()
    await expect(page.get_by_text("Saved as “Bar”")).to_be_visible()
    listed = await window.post("/api/tools/forge_list_media", arguments={})
    files = {f["name"]: f["info"] for f in listed["data"]["files"]}
    assert files["coin"]["preset"] == "coin"
    rows = files["Bar"]["drawing"]["frames"][0]
    assert rows[3][2:7] == rows[3][2] * 5
    assert sum(c != "." for row in rows for c in row) == 5


async def test_a_new_file_goes_where_it_was_asked_for(
    window: Window, page: Any, tmp_path: Path
) -> None:
    (tmp_path / "game" / "src").mkdir(parents=True)
    await window.send("PUT", "/api/folders/code", path=str(tmp_path / "game"))
    await page.locator("[data-area=code]").click()
    await page.get_by_role("button", name="More for “src”").click()
    await page.get_by_role("button", name="New file in here").click()
    await page.keyboard.type("Main.luau")  # the folder is there already
    await page.keyboard.press("Enter")
    await page.locator("[role=treeitem]", has_text="Main.luau").wait_for()
    assert (tmp_path / "game" / "src" / "Main.luau").is_file()
    await page.get_by_role("button", name="New file", exact=True).click()
    await page.keyboard.type("src\\server\\Pets.luau")  # as Windows writes it
    await page.keyboard.press("Enter")
    await page.locator("[role=treeitem]", has_text="Pets.luau").wait_for()
    assert (tmp_path / "game" / "src" / "server" / "Pets.luau").is_file()


async def test_notes_and_code_are_changed_on_the_disk(
    window: Window, page: Any, tmp_path: Path
) -> None:
    expect = playwright.expect
    vault, code = tmp_path / "vault", tmp_path / "code"
    (vault / ".obsidian").mkdir(parents=True)
    code.mkdir()
    (vault / "Idea.md").write_text("A [[Dragon]] in a cave", encoding="utf-8")
    (code / "main.js").write_text("const a = 1;\n", encoding="utf-8")
    await window.send("PUT", "/api/folders/vault", path=str(vault))
    await window.send("PUT", "/api/folders/code", path=str(code))

    await page.get_by_role("button", name="Obsidian vault").click()
    await page.get_by_label("Search notes").fill("cave")
    await page.locator(".found button").click()
    await page.get_by_role("button", name="Dragon").first.click()
    await page.get_by_role("button", name="Create note").click()
    await page.locator("#area-vault .cm-content").click()
    await page.keyboard.type("It sleeps by day.")
    await page.keyboard.press("Control+s")
    await expect(page.locator("#area-vault").get_by_text("Saved", exact=True)).to_be_visible()
    assert "It sleeps by day." in (vault / "Dragon.md").read_text(encoding="utf-8")

    await page.get_by_role("button", name="Code", exact=True).click()
    await page.get_by_role("button", name="main.js").first.click()
    await page.locator("#area-code .cm-content").click()
    await page.keyboard.press("Control+End")
    await page.keyboard.type("const b = 2;")
    await page.keyboard.press("Control+s")
    await expect(page.get_by_text("Not saved yet")).to_have_count(0)
    assert (code / "main.js").read_text(encoding="utf-8") == "const a = 1;\nconst b = 2;"


CROWDED = """() => {  // a workshop's choices that are cut at the side, or lie under what follows
  const seen = (at) => [...document.querySelectorAll(at)].find((el) => el.offsetParent);
  const [side, main] = [seen(".maker-side"), seen(".maker-main")];
  if (!side || !main) return "";
  if (side.scrollWidth > side.clientWidth) return "cut";
  const [a, b] = [side.getBoundingClientRect(), main.getBoundingClientRect()];
  const under = b.top > a.top + 1; // the narrow layout
  return under && side.scrollHeight > side.clientHeight + 1 ? "covered" : "";
}"""


@pytest.mark.parametrize("width", [1440, 1150, 900, 640])
async def test_every_area_fits_its_window(window: Window, page: Any, width: int) -> None:
    await page.set_viewport_size({"width": width, "height": 700})
    places = page.locator(".rail .place")
    assert await places.count() > 14
    for index in range(await places.count()):
        await places.nth(index).click()
        wide = await page.evaluate("document.documentElement.scrollWidth")
        name = await places.nth(index).get_attribute("aria-label")
        assert wide <= width, name
        await page.wait_for_timeout(150)  # the workshops arrive when they are opened first
        assert await page.evaluate(CROWDED) == "", name
        assert await page.locator(".area:not([hidden]), .talk:not([hidden])").count() >= 1


@pytest.mark.parametrize("density", [1, 1.5, 2])
async def test_the_3d_view_fills_its_place_on_sharp_screens(
    window: Window, page: Any, density: float
) -> None:
    sharp = await page.context.browser.new_context(
        viewport={"width": 1280, "height": 800}, device_scale_factor=density, locale="en-US",
        storage_state=await page.context.storage_state(),
    )  # fmt: skip
    other = await sharp.new_page()
    await other.goto(window.running.address.split("/?")[0])
    await other.get_by_role("button", name="3D studio").click()
    await playwright.expect(other.locator("#view")).to_be_visible()
    await at_rest(other)
    place, view = [await other.locator(s).bounding_box() for s in ("#stage", "#view")]
    assert view == pytest.approx(place, abs=1)
    await sharp.close()


async def test_the_3d_view_looks_at_the_map_and_not_at_the_sea_around_it(
    window: Window, page: Any
) -> None:
    made = await window.post("/api/tools/forge_create_game_map", arguments={
        "game": "steal", "theme": "candy", "places": 2, "slots": 4, "density": 0, "size": "compact",
    })  # fmt: skip
    await page.get_by_role("button", name="3D studio").click()
    await playwright.expect(page.get_by_text(re.compile("objects,"))).to_be_visible(timeout=60_000)
    wide = await page.evaluate(
        """async () => {
          const { StageView } = await import("/static/js/stage.js");
          const state = (await (await fetch("/api/state")).json()).stage;
          const place = document.body.appendChild(document.createElement("div"));
          place.style = "position: fixed; width: 300px; height: 200px";
          const quiet = { pick() {}, move() {}, time() {}, moved() {}, posed() {} };
          const view = new StageView(place.appendChild(document.createElement("canvas")), quiet);
          await view.show(state);
          return view.bounds.max.x - view.bounds.min.x;
        }"""
    )
    land = made["data"]["size_studs"][0] * 0.28
    assert land < wide < 1.5 * land


BETTER = """\
Goal
- A pine chair for a child's room, seen from the front.

What one sees
- Seat 0.45 m high, 0.4 m wide, pine (#d9b27c), legs of 4 cm.
- Back 0.9 m high with three slats.

Right when
- It is 0.9 m tall and stands on the floor.
=== CHANGES ===
- Added a size
- Named the wood
=== QUESTIONS ===
? Who sits on it? | A child | A giant | Nobody, it is decoration
? Old or new? | New, freshly oiled | Old and scratched
"""


async def test_a_better_prompt_is_offered_and_not_forced(
    window: Window, program: ClaudeProgram, page: Any
) -> None:
    expect = playwright.expect
    program.steps({"text": BETTER})
    box = page.get_by_label("Message", exact=True)
    await box.fill("a chair")
    await page.get_by_role("button", name="Improve the prompt").click()
    panel = page.get_by_role("region", name="Improved prompt")
    await expect(panel.get_by_text("Claude improved your prompt")).to_be_visible()
    await expect(panel.get_by_text("Added a size")).to_be_visible()
    await expect(box).to_have_value("a chair")
    await shot(page, "better")

    again = panel.get_by_role("button", name="Improve it again")
    await expect(again).to_be_disabled()  # nothing was said yet
    text = panel.get_by_label("The improved prompt, which you can edit")
    await text.fill("A pine chair, blue.")
    await panel.get_by_text("A giant").click()
    await panel.get_by_label("What should be different?").fill("with arms")
    await shot(page, "better-answered")
    window.studio.hub.publish("media")  # news from the server take nothing away
    program.steps({"text": "A blue pine chair for a giant.\n=== CHANGES ===\n- Arms"})
    await again.click()
    await expect(text).to_have_value("A blue pine chair for a giant.")
    asked = program.saw("last")["prompt"]
    for words in ("A pine chair, blue.", "Who sits on it?\n  A giant", "with arms"):
        assert words in asked

    program.steps({"text": "A blue pine chair for a giant, 3 m tall."})
    await panel.get_by_role("button", name="More detail").click()
    await expect(text).to_have_value("A blue pine chair for a giant, 3 m tall.")
    assert "Who sits on it?\n  A giant" in program.saw("last")["prompt"]  # still known
    await panel.get_by_role("button", name="Use this one").click()
    await expect(box).to_have_value("A blue pine chair for a giant, 3 m tall.")
    await expect(panel).to_have_count(0)


async def test_an_agent_asks_and_the_user_answers(
    window: Window, program: ClaudeProgram, page: Any
) -> None:
    expect = playwright.expect
    asks = {"questions": [
        {"question": "Which style should the dragon have?",
         "options": ["Chunky, like a toy", "Thin and elegant", "Blocks with studs"]},
        {"question": "What must move?", "options": ["Tail", "Wings", "Jaw"], "many": True},
        {"question": "What must it not look like?"},
    ]}  # fmt: skip
    program.steps(
        {"text": "Before I plan it, three things.", "calls": [("ask_user", asks)]},
        {"text": "Then I know enough."},
    )
    await page.get_by_role("button", name="How they work: Direct").click()
    await page.locator(".menu button", has_text="Ask first").click()
    await page.get_by_label("Message", exact=True).fill("A dragon for my game")
    await page.keyboard.press("Enter")
    card = page.get_by_role("group", name="Claude asks you")
    await expect(card).to_be_visible(timeout=20_000)
    assert "The user chose 'Ask first'" in program.saw("last")["prompt"]
    answer = card.get_by_role("button", name="Answer", exact=True)
    await expect(answer).to_be_disabled()
    await card.get_by_text("Thin and elegant").click()
    await card.get_by_text("Thin and elegant").click()  # taken back
    await expect(answer).to_be_disabled()
    await card.get_by_text("Thin and elegant").click()
    await page.keyboard.press("ArrowUp")
    await expect(card.get_by_label("Chunky, like a toy")).to_be_checked()
    await card.get_by_text("Thin and elegant").click()  # it was chosen before, but not any more
    await expect(card.get_by_label("Thin and elegant")).to_be_checked()
    await card.get_by_text("Chunky, like a toy").click()
    await card.get_by_text("Tail").click()
    await card.get_by_text("Wings").click()
    await shot(page, "asks")
    own = card.get_by_label("Your own answer to: What must it not look like?")
    await own.fill("a snake")
    await own.press("Enter")
    said = page.get_by_label("Your answers")
    await expect(said).to_contain_text("Tail; Wings")
    await expect(said).to_contain_text("a snake")
    await expect(page.get_by_text("Then I know enough.")).to_be_visible()
    await shot(page, "asked")
    await page.reload()  # it stands in the conversation
    await expect(page.get_by_label("Your answers")).to_contain_text("Chunky, like a toy")


async def test_the_reasoning_meter_and_the_themes(window: Window, page: Any) -> None:
    expect = playwright.expect
    await page.locator("#who").click()
    await page.locator(".menu button", has_text="Claude").last.click()
    await page.get_by_role("button", name="Reasoning: Medium").click()
    slider = page.get_by_role("slider", name="Reasoning")
    await expect(slider).to_be_enabled()
    await slider.focus()
    await page.keyboard.press("End")
    await expect(page.locator(".meter header b")).to_have_text("Maximum")
    await expect(page.get_by_role("button", name="Reasoning: Maximum")).to_be_visible()
    await expect(slider).to_be_visible()  # it stays open while one chooses
    assert window.studio.preferences.value.level == "max"
    await page.keyboard.press("Escape")

    await page.get_by_role("button", name="Settings", exact=True).click()
    await page.get_by_role("button", name="Look and language").click()
    await page.locator(".themes label", has_text="White").click()
    await expect(page.locator("html[data-light]")).to_have_count(1)
    await page.reload()
    await expect(page.locator("html[data-light]")).to_have_count(1)
    await page.get_by_role("button", name="Settings", exact=True).click()
    await page.get_by_role("button", name="Look and language").click()
    await page.locator(".themes label", has_text="Your colour").click()
    await expect(page.locator("#theme-color")).to_be_visible()


async def test_two_quick_changes_of_the_settings_both_stay(window: Window, page: Any) -> None:
    """The page hears of a change a moment later, and until then it knows the old settings."""
    await page.get_by_role("button", name="Settings", exact=True).click()
    await page.locator("#area-settings nav").get_by_role("button", name="Limits").click()
    await page.locator("#limit-steps").wait_for()
    await page.evaluate("""() => {
      for (const [name, value] of [["steps", "70"], ["run_tokens", "90000"], ["day_tokens", "800000"]]) {
        const field = document.getElementById(`limit-${name}`);
        field.value = value;
        field.dispatchEvent(new Event("change"));
      }
    }""")
    await page.wait_for_function(
        "() => document.getElementById('limit-day_tokens')?.getAttribute('value') === '800000'"
    )
    limits = window.studio.preferences.value.limits
    assert (limits.steps, limits.run_tokens, limits.day_tokens) == (70, 90_000, 800_000)


async def test_ultra_code_and_a_goal(window: Window, vendor: Vendor, page: Any) -> None:
    expect = playwright.expect
    await window.prefer(claude={"via": "key"}, chatgpt={"via": "key", "model": "gpt-9"})
    for agent, key in (("claude", "sk-ant-good"), ("chatgpt", "sk-good")):
        await window.send("PUT", f"/api/accounts/{agent}/key", key=key)

    def brain(instructions: str, request: str, _n: int) -> Say:
        now = request.rsplit("The scene now:", 1)[-1]
        if "is the lead" in instructions:
            if "acceptance criteria" in now:
                return Say('Yes.\n```json\n{"criteria": ["It has a lid"]}\n```')
            if "All work has ended" in now:
                return Say("The box is ready.")
            return Say('One part.\n```json\n{"tasks": [{"title": "Lid", "brief": "A lid"}]}\n```')
        if "is the tester" in instructions:
            proof = (
                '```json\n{"criteria": [{"n": 1, "met": true, "evidence": "Lid is there"}]}\n```'
            )
            return Say(proof if "criteria" in now else "Measured.\nVERDICT: APPROVED")
        return Say("Made.\nVERDICT: APPROVED")

    vendor.brain = brain
    await page.get_by_role("button", name="How they work: Direct").click()
    await page.locator(".menu button", has_text="Ultra Code").click()
    await page.get_by_label("Message").fill("A box")
    await page.keyboard.press("Enter")
    await expect(page.get_by_text("The box is ready.")).to_be_visible()
    await expect(page.locator(".board li")).to_have_count(5)
    await page.locator(".board button", has_text="Lid").click()
    await expect(page.locator("details.folded[open]")).to_contain_text("Made.")

    await page.get_by_role("button", name="New conversation").first.click()
    await page.locator("#mode").click()
    await page.locator(".menu button", has_text="Persistent").click()
    await page.get_by_label("Message").fill("A box")
    await page.keyboard.press("Enter")
    await expect(page.get_by_label("Criterion", exact=True)).to_have_value("It has a lid")
    await page.reload()  # the goal waits for the user, also after the window was closed
    await page.get_by_role("button", name="Confirm and start").click()
    await expect(page.locator(".goal.met")).to_contain_text("Lid is there")


async def test_a_result_is_corrected_and_marked_code_is_asked_about(
    window: Window, vendor: Vendor, page: Any, tmp_path: Path
) -> None:
    expect = playwright.expect
    code = tmp_path / "game"
    code.mkdir()
    (code / "main.lua").write_text("local coins = 1\nprint(coins)\n")
    await window.prefer(chatgpt={"via": "key", "model": "gpt-9"}, code={"path": str(code)})
    await window.send("PUT", "/api/accounts/chatgpt/key", key="sk-good")
    vendor.brain = lambda _i, request, _n: Say("Second." if "corrected" in request else "First.")
    await page.locator("#who").click()
    await page.locator(".menu button", has_text="ChatGPT").first.click()
    await page.get_by_label("Message").fill("A box")
    await page.keyboard.press("Enter")

    await page.get_by_role("button", name="Fix this").click()
    await page.get_by_label("Something is missing").check()
    await page.get_by_label("What should be different?").first.fill("The lid")
    await page.get_by_role("button", name="Make a new version").click()
    await expect(page.get_by_text("Second.")).to_be_visible()
    await expect(page.get_by_text("Version 2 of 2")).to_be_visible()
    await page.get_by_role("button", name="Compare").click()
    dialog = page.get_by_role("dialog")
    await expect(dialog.locator("article").first).to_contain_text("First.")
    await dialog.get_by_role("button", name="Go back to this version").click()
    await expect(page.get_by_text("Second.")).to_have_count(0)
    await page.reload()
    await expect(page.get_by_text("Version 1 of 2")).to_be_visible()

    await page.locator(".rail").get_by_role("button", name="Code").click()
    await page.locator(".explorer button", has_text="main.lua").click()
    await expect(page.locator(".file-tab.now")).to_contain_text("main.lua")
    await page.keyboard.press("Control+a")
    await expect(page.locator(".asks")).to_contain_text("29 characters marked")
    await page.locator(".asks button", has_text="Propose tests").click()
    await expect(page.get_by_label("Message")).to_have_value(
        re.compile(r"main\.lua[\s\S]*coins = 1")
    )


async def test_a_duel_is_fought_looked_at_and_decided(
    window: Window, vendor: Vendor, page: Any
) -> None:
    expect = playwright.expect
    await page.locator("#who").click()
    await expect(page.locator(".menu button", has_text="Duel")).to_contain_text("second AI")
    await page.keyboard.press("Escape")
    await both_ready(window)
    vendor.brain = lambda i, r, _n: Say(
        "Better."
        if "corrected" in r
        else "Hut of Claude."
        if "You are Claude" in i
        else "Hut of GPT."
    )
    await page.locator("#who").click()
    await page.locator(".menu button", has_text="Duel").click()
    await expect(page.locator("#rivals")).to_have_text("Claude × ChatGPT")  # noqa: RUF001
    await expect(page.locator("#mode")).to_have_count(0)
    await page.locator("#rivals").click()
    boxes = page.locator(".rivals input")
    await expect(boxes).to_have_count(2)
    await expect(boxes.first).to_be_disabled()  # one alone fights nobody
    await page.keyboard.press("Escape")
    await page.get_by_label("Message").fill("A hut")
    await page.keyboard.press("Enter")

    sides = page.locator(".sides button")
    await expect(sides).to_have_text(["Claude", "ChatGPT"])
    await expect(page.locator(".message.you .duel")).to_have_text("Duel")
    await expect(page.get_by_text("Hut of GPT.")).to_be_visible()
    await expect(page.get_by_text("Hut of Claude.")).to_have_count(0)
    await page.get_by_role("button", name="Compare").click()
    dialog = page.get_by_role("dialog")
    await expect(dialog.locator("article").first).to_contain_text("Hut of Claude.")
    await expect(dialog.locator("select").first).to_contain_text("Claude")
    await dialog.get_by_role("button", name="Claude wins").click()
    await expect(sides.first).to_have_attribute("aria-pressed", "true")
    await expect(page.get_by_text("Hut of Claude.")).to_be_visible()
    await expect(page.locator(".fix")).to_contain_text("Claude won.")
    await expect(page.locator("#toasts")).to_contain_text("First duel decided")

    await sides.nth(1).click()  # another look at the other one, and another opinion
    await expect(page.get_by_text("Hut of GPT.")).to_be_visible()
    await page.get_by_role("button", name="ChatGPT wins").click()
    await expect(page.locator(".fix")).to_contain_text("ChatGPT won.")
    await sides.first.click()
    await page.get_by_role("button", name="Claude wins").click()
    await expect(page.locator(".fix")).to_contain_text("Claude won.")

    await page.get_by_role("button", name="Fix this").click()
    await page.get_by_label("What should be different?").first.fill("The door")
    await expect(page.locator(".fix form")).to_contain_text("Claude makes the new one")
    await page.get_by_role("button", name="Make a new version").click()
    await expect(sides).to_have_text(["Claude", "ChatGPT", "Claude, corrected"])
    await expect(page.get_by_text("Better.")).to_be_visible()
    await page.reload()
    await expect(page.locator(".sides button")).to_have_count(3)
    await page.get_by_role("button", name="Journey", exact=True).click()
    await expect(page.locator(".duels li")).to_have_text(["Claude1"])


async def test_the_views_of_a_comparison_fill_their_places(
    window: Window, vendor: Vendor, page: Any
) -> None:
    await both_ready(window)
    await window.post("/api/tools/forge_create_project", arguments={"name": "Yard"})
    window.studio.toolbox._must_ask = lambda *_: False  # type: ignore[method-assign]

    def brain(instructions: str, _request: str, done: int) -> Say:
        high = 0.2 if "You are Claude" in instructions else 3
        thing = {**BOX, "dimensions": [0.2, 0.2, high], "color": "#ff0000"}
        return Say("Built.") if done else Say("", [("forge_create_3d_object", thing)])

    vendor.brain = brain
    await window.talk("A box", "duel")
    await page.reload()
    await page.get_by_role("button", name="Compare").click()
    views = page.locator(".compare canvas")
    await playwright.expect(views).to_have_count(2)
    await at_rest(page)
    assert await views.evaluate_all(
        """(all) => all.map((c) => c.parentElement.clientHeight - c.clientHeight)"""
    ) == [0, 0]

    async def red(at: int) -> list[int]:
        """In which rows of a view the box is."""
        picture = Image.open(io.BytesIO(await views.nth(at).screenshot())).convert("RGB")
        wide, high = picture.size
        spots = ((x, y, *picture.getpixel((x, y))) for y in range(high) for x in range(0, wide, 2))
        return sorted({y for _, y, r, g, b in spots if r > 90 and r > 3 * max(g, b)})

    async def both_fit() -> bool:
        small, tall = await red(0), await red(1)
        high = (await views.first.bounding_box())["height"]
        return bool(small and tall) and tall[0] > 2 and tall[-1] < high - 3 and len(small) < 40

    for _ in range(40):
        if await both_fit():
            break
        await page.wait_for_timeout(100)
    assert await both_fit(), (await red(0), await red(1))


async def test_the_journey_shows_days_time_and_goals(
    window: Window, vendor: Vendor, page: Any
) -> None:
    expect = playwright.expect
    await window.prefer(chatgpt={"via": "key", "model": "gpt-9"})
    await window.send("PUT", "/api/accounts/chatgpt/key", key="sk-good")
    vendor.brain = lambda _i, _r, _n: Say("Done.")
    await page.get_by_role("button", name="Journey", exact=True).click()
    await expect(page.get_by_role("heading", level=1)).to_have_text("0 days in a row")
    await window.talk("A box", "chatgpt")
    await expect(page.locator("#toasts")).to_contain_text("First answer")
    await expect(page.get_by_role("heading", level=1)).to_have_text("1 day in a row")
    await expect(page.locator(".about-day")).to_contain_text("1 answer")
    await expect(page.locator(".day.today")).to_have_class(re.compile("active"))
    await expect(page.locator(".medals li.got")).to_have_count(1)

    window.studio.journey.limit_over()
    await expect(page.locator(".streak")).to_contain_text("frozen")
    await page.locator(".days").focus()
    await page.keyboard.press("ArrowUp")
    await expect(page.locator(".about-day")).to_contain_text("No activity.")

    await page.get_by_label("Minutes a day").fill("60")
    await page.get_by_label("Minutes a day").press("Tab")
    await expect(page.locator(".goals")).to_contain_text("0 of 60 min")
    await page.get_by_label("Time zone").select_option("America/Sao_Paulo")
    await expect(page.get_by_label("Time zone")).to_have_value("America/Sao_Paulo")
    assert window.studio.preferences.value.journey.zone == "America/Sao_Paulo"


@pytest.mark.blender
async def test_a_cover_is_put_together_and_saved(window: Window, page: Any) -> None:
    expect = playwright.expect
    await window.post("/api/tools/forge_create_project", arguments={"name": "Game"})
    await window.post(
        "/api/tools/forge_create_3d_object", arguments={"primitive": "torus", "name": "Ring"}
    )
    await page.get_by_role("button", name="Covers and pictures", exact=True).click()
    area = page.locator("#area-covers")
    await area.get_by_role("button", name="Take a picture of the scene").click()
    photo = page.get_by_role("dialog")
    await expect(photo.locator("img")).to_be_visible(timeout=30_000)
    await photo.get_by_role("button", name="Take the picture").click()
    await expect(photo).to_have_count(0, timeout=30_000)
    await expect(area.locator(".shelf [aria-pressed=true]")).to_have_count(1)
    await area.get_by_label("Large, 1 to 4 words").fill("Big fight")
    await expect(area.get_by_role("button", name="Big fight")).to_be_visible(timeout=15_000)
    await area.get_by_role("button", name="Save to the project").click()
    await expect(page.get_by_text("Saved as")).to_be_visible(timeout=20_000)
    pictures = (await window.post("/api/tools/forge_list_media"))["data"]["files"]
    kept = [m["info"] for m in pictures if m["kind"] == "picture"]
    assert [info["texts"][0]["text"] for info in kept] == ["Big fight"]


@pytest.mark.blender
async def test_a_film_is_made_from_a_title_and_a_tune(window: Window, page: Any) -> None:
    expect = playwright.expect
    await window.post("/api/tools/forge_create_project", arguments={"name": "Game"})
    tune = {"mood": "adventure", "name": "tune", "bars": 4}
    await window.post("/api/tools/forge_create_music", arguments=tune)
    await page.get_by_role("button", name="Videos", exact=True).click()
    area = page.locator("#area-video")
    await area.get_by_role("tab", name="Film", exact=True).click()
    await area.get_by_role("button", name="Title", exact=True).click()
    await area.get_by_label("Quality").select_option("draft")
    await area.get_by_label("Tune").select_option("tune")
    await area.get_by_role("button", name="Make the film").click()
    await expect(area.locator("video[controls]")).to_be_visible(timeout=40_000)
    films = [
        m
        for m in (await window.post("/api/tools/forge_list_media"))["data"]["files"]
        if m["kind"] == "video"
    ]
    assert len(films) == 1


async def test_a_broken_connection_is_explained_and_tried_again(
    window: Window, vendor: Vendor, program: ClaudeProgram, page: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:  # fmt: skip
    expect = playwright.expect
    await window.sign_in_chatgpt()
    program.steps({"text": "Here I am."})
    await page.get_by_role("button", name="Got it").click()
    door = f"http://127.0.0.1:{free_port()}"
    monkeypatch.setenv("ANTHROPIC_BASE_URL", door)
    await page.get_by_role("button", name="Settings", exact=True).click()
    claude = page.get_by_role("group", name="Connection of Claude")
    await claude.get_by_role("button", name=re.compile("Check again|Try again")).click()
    await expect(claude).to_contain_text(f"should use the address {door[7:]}")
    await expect(claude).to_contain_text("The variable ANTHROPIC_BASE_URL")
    chatgpt = page.get_by_role("group", name="Connection of ChatGPT")
    await expect(chatgpt).to_contain_text("ChatGPT can be reached")

    monkeypatch.setenv("ANTHROPIC_BASE_URL", vendor.url)
    await claude.get_by_role("button", name="Try again").click()
    await expect(claude).to_contain_text("Claude can be reached")
    await claude.get_by_role("button", name="Ask for a test answer").click()
    await expect(claude).to_contain_text("claude-stand-in answered")

    # In a conversation: the turn that failed goes away when the next try works.
    program.steps(error="server_error", text="Connection refused (ECONNREFUSED)")
    await page.get_by_role("button", name="Conversation", exact=True).click()
    await page.get_by_role("button", name=re.compile("^Who answers")).click()
    await page.locator(".menu button", has_text="Claude").last.click()
    await page.get_by_label("Message").fill("Are you there?")
    await page.keyboard.press("Enter")
    problem = page.locator(".problem")
    await expect(problem.get_by_role("button", name="Ask ChatGPT instead")).to_be_visible()
    await problem.get_by_role("button", name="Error report").click()
    await expect(page.get_by_role("textbox", name="Error report")).to_have_value(
        re.compile("^Forge Studio ")
    )
    await page.keyboard.press("Escape")
    program.steps({"text": "Yes, I am here."})
    await problem.get_by_role("button", name="Try again").click()
    await expect(page.get_by_text("Yes, I am here.")).to_be_visible()
    await expect(problem).to_have_count(0)


@pytest.mark.parametrize("size", [(1100, 700), (1440, 900)])
async def test_warnings_leave_the_message_box_free(page: Any, size: tuple[int, int]) -> None:
    await page.set_viewport_size({"width": size[0], "height": size[1]})
    await page.evaluate(
        """async () => { const { toast } = await import("/static/js/dom.js");
        for (let i = 0; i < 3; i++) toast("Something to know", { hint: "And more about it", bad: true }); }"""
    )
    toasts, box = await page.locator("#toasts").bounding_box(), await page.locator(
        ".box").first.bounding_box()  # fmt: skip
    apart = toasts["y"] + toasts["height"] <= box["y"] or toasts["x"] >= box["x"] + box["width"]
    assert apart, (toasts, box)


async def test_every_cause_of_a_broken_connection_is_told_in_portuguese(page: Any) -> None:
    ways = [Way("Claude", Set("http://127.0.0.1:1", "ANTHROPIC_BASE_URL", "C:\\s.json")),
            Way("Claude", Set("https://a.example"), Set("http://127.0.0.1:2", "HTTPS_PROXY")),
            Way("ChatGPT", Set("https://a.example"), Set("http://127.0.0.1:2")),
            Way("ChatGPT", Set("https://a.example"))]  # fmt: skip
    problems = [OSError(), ConnectionRefusedError(), socket.gaierror()]
    found = [reach._closed_door(way, problem) for way in ways for problem in problems]
    found += [reach._refused_by_proxy(way, way.unusual) for way in ways if way.proxy]
    texts = {t for f in found for t in (f.message, f.hint, *f.notes) if t}
    left = await page.evaluate(
        """async (texts) => { const { setLanguage, t } = await import("/static/js/i18n.js"); setLanguage("pt");
        return texts.flatMap((text) => { const said = t(text).split("\\n");
          return text.split("\\n").filter((line, i) => line === said[i] || /[{}$]/.test(said[i])); }); }""",
        sorted(texts),
    )
    assert len(texts) > 12 and left == []


async def test_the_tour_shows_the_app_and_can_be_left_and_seen_again(
    window: Window, page: Any
) -> None:
    expect = playwright.expect
    await expect(page.locator(".tour")).to_have_count(0)  # it was seen before
    await window.prefer(toured=False)
    await page.reload()
    card = page.get_by_role("dialog")
    await expect(card.get_by_role("heading")).to_have_text("Welcome!")
    await expect(card.get_by_role("button", name="Back")).to_have_count(0)
    await card.get_by_role("button", name="Show me").click()
    await expect(card.get_by_role("heading")).to_have_text("Ask for anything")
    for name in ("Connect an AI", "Your scene in 3D", "Make things yourself"):
        await expect(card.get_by_role("button", name="Next")).to_be_focused()
        await page.keyboard.press("Enter")
        await expect(card.get_by_role("heading")).to_have_text(name)
    await expect(page.locator("#area-sound")).to_be_visible()
    await page.wait_for_function(  # the ring glides there
        """() => {
          const [ring, side] = [".tour-ring", "#area-sound .maker-side"]
            .map((at) => document.querySelector(at)?.getBoundingClientRect());
          return side && Math.abs(ring.x - side.x) < 10 && Math.abs(ring.width - side.width) < 15;
        }"""
    )
    await card.get_by_role("button", name="Back").click()
    await expect(card.get_by_role("heading")).to_have_text("Your scene in 3D")
    await page.keyboard.press("Escape")
    await expect(card).to_have_count(0)
    assert window.running.studio.preferences.value.toured
    await page.reload()
    await page.wait_for_selector("#write")
    await expect(page.locator(".tour")).to_have_count(0)
    await page.get_by_role("button", name="Settings", exact=True).click()
    await page.get_by_role("button", name="Help and updates").click()
    await page.get_by_role("button", name="See the tour again").click()
    await expect(card.get_by_role("heading")).to_have_text("Welcome!")
    for _ in range(9):
        await card.locator(".button.main").last.click()
    await expect(card.get_by_role("heading")).to_have_text("That was the tour")
    await card.get_by_role("button", name="Start creating").click()
    await expect(card).to_have_count(0)


async def test_the_rail_shows_names_and_the_low_power_mode_stops_all_movement(
    window: Window, page: Any
) -> None:
    expect = playwright.expect
    rail = page.locator("#rail")
    await expect(rail.get_by_text("Sounds and music")).to_be_visible()
    await page.get_by_role("button", name="Close the side bar").click()
    await expect(rail.get_by_text("Sounds and music")).to_have_count(0)
    assert window.running.studio.preferences.value.look.names is False
    await page.get_by_role("button", name="Sounds and music").click()

    async def pictures() -> int:
        scene = page.locator("#area-sound .banner canvas")
        found = set()
        for _ in range(5):
            found.add(await scene.evaluate("c => c.toDataURL()"))
            await page.wait_for_timeout(200)
        return len(found)

    assert await pictures() > 1
    await page.get_by_role("button", name="Settings", exact=True).click()
    await page.get_by_role("button", name="Look and language").click()
    await page.get_by_text("Low-power mode").click()
    await expect(page.locator("html")).to_have_attribute("data-motion", "off")
    await page.get_by_role("button", name="Sounds and music").click()
    await page.wait_for_timeout(300)
    assert await pictures() == 1


async def test_blender_is_offered_shown_and_cancelled(window: Window, page: Any) -> None:
    expect = playwright.expect
    studio = window.running.studio
    await page.get_by_role("button", name="3D studio", exact=True).click()
    now = {"possible": True, "version": "4.5.0"}
    studio.hub.publish("stage", **{**studio.stage.state, "blender": "missing"})
    await expect(page.get_by_role("button", name="Install Blender for me")).to_be_visible()
    downloading = {**now, "phase": "downloading", "done": 90_000_000, "total": 360_000_000}
    studio.hub.publish("blender_setup", setup=downloading)
    await expect(page.get_by_text("90 of 360 MB")).to_be_visible()
    async with page.expect_response("**/api/blender/cancel") as answer:
        await page.get_by_role("button", name="Cancel").click()
    assert (await answer.value).ok
    problem = {"message": "The downloaded file is damaged.", "hint": None}
    studio.hub.publish("blender_setup", setup={**now, "phase": "failed", "problem": problem})
    await expect(page.get_by_role("alert").get_by_text("is damaged")).to_be_visible()
    await expect(page.get_by_role("button", name="Try again")).to_be_visible()


async def test_files_are_attached_seen_and_brought_into_the_scene(
    window: Window, program: ClaudeProgram, page: Any, tmp_path: Path
) -> None:
    expect = playwright.expect
    folder = tmp_path / "castle"
    (folder / ".git").mkdir(parents=True)
    (folder / ".git" / "config").write_text("hidden")
    (folder / "notes.md").write_text("Three towers")
    cube = "v 0 0 0\nv 1 0 0\nv 0 1 0\nv 0 0 1\nf 1 3 2\nf 1 2 4\nf 2 3 4\nf 1 4 3\n"
    (folder / "tower.obj").write_text(cube)
    Image.new("RGB", (80, 60), "teal").save(tmp_path / "look.png")

    plus = page.get_by_role("button", name="Attach or mention")
    await plus.click()
    async with page.expect_file_chooser() as chooser:
        await page.get_by_role("button", name="Attach files").click()
    await (await chooser.value).set_files([tmp_path / "look.png"])
    await plus.click()
    async with page.expect_file_chooser() as chooser:
        await page.get_by_role("button", name="Attach a folder").click()
    await (await chooser.value).set_files(folder)
    chips = page.locator(".attached li")
    await expect(chips).to_have_count(3)  # what is hidden stays out

    # dropped and pasted
    await page.evaluate("""() => {
        const data = new DataTransfer();
        data.items.add(new File(["return 1"], "hit.luau"));
        const over = new DragEvent("dragover", { dataTransfer: data, bubbles: true, cancelable: true });
        document.body.dispatchEvent(over);
        window.dropzoneShown = !document.querySelector(".dropzone").hidden;
        document.body.dispatchEvent(new DragEvent("drop", { dataTransfer: data, bubbles: true, cancelable: true }));
        const clip = new DataTransfer();
        clip.items.add(new File([new Uint8Array([1, 2, 3])], "odd.bin"));
        document.getElementById("write").dispatchEvent(new ClipboardEvent("paste", { clipboardData: clip, bubbles: true, cancelable: true }));
    }""")
    assert await page.evaluate("window.dropzoneShown")
    await expect(chips).to_have_count(5)
    await chips.filter(has_text="odd.bin").get_by_role("button").click()
    await expect(chips).to_have_count(4)

    await page.get_by_label("Message", exact=True).fill("Build this")
    await page.keyboard.press("Enter")
    await expect(page.get_by_text("Hello from the program.")).to_be_visible()
    await expect(chips).to_have_count(0)
    tiles = page.locator(".message.you .tile")
    await expect(tiles).to_have_count(4)
    asked = json.loads(program.saw("last")["prompt"])["message"]["content"]
    assert [p["type"] for p in asked] == ["image", "text"]
    assert "Three towers" in asked[1]["text"]
    assert "castle/tower.obj" in asked[1]["text"]

    await page.get_by_role("button", name="Open “look.png”").click()
    picture = page.locator(".file-view img")
    await expect(picture).to_be_visible()
    assert (
        await picture.evaluate("async (el) => { await el.decode(); return el.naturalWidth; }") == 80
    )
    await page.locator("dialog").get_by_role("button", name="Close").click()
    await page.get_by_role("button", name="Open “notes.md”").click()
    await expect(page.locator(".file-view pre")).to_have_text("Three towers")
    await page.locator("dialog").get_by_role("button", name="Close").click()
    await page.get_by_role("button", name="Open “tower.obj”").click()
    await page.get_by_role("button", name="Put it into the scene").click()
    await expect(page.get_by_text("“tower.obj” is in the scene")).to_be_visible(timeout=20_000)
    await expect(page.locator(".objects button")).to_have_count(1)
    await page.reload()
    await expect(page.locator(".message.you .tile")).to_have_count(4)


async def test_the_marketplace_says_what_is_missing_when_nobody_can_sign_in(page: Any) -> None:
    expect = playwright.expect
    rail = page.locator(".rail")
    await expect(rail.get_by_role("button", name="Moderation")).to_have_count(0)
    await rail.get_by_role("button", name="Marketplace").click()
    await expect(page.get_by_text("The marketplace is not connected")).to_be_visible()


async def test_everybody_sees_forge_infinity(page: Any) -> None:
    expect = playwright.expect
    await expect(page.locator(".rail").get_by_role("button", name="ForgeInfinity")).to_be_visible()
    await page.locator("#who").click()
    await expect(page.locator(".menu")).to_contain_text("Team")
    await expect(page.locator(".menu")).to_contain_text("ForgeInfinity")


async def test_news_does_not_take_a_row_out_of_the_hand(chain: Window, page: Any) -> None:
    expect = playwright.expect
    await page.locator(".rail").get_by_role("button", name="ForgeInfinity").click()
    rows = page.locator(".links > li")
    await expect(rows).to_have_count(3)
    await rows.nth(2).hover()  # it waits until the page has glided to its place
    row, first = await rows.nth(2).bounding_box(), await rows.nth(0).bounding_box()
    x = row["x"] + 200
    await page.mouse.move(x, row["y"] + row["height"] / 2)
    await page.mouse.down()
    pressed = await rows.nth(2).element_handle()
    # As often as somebody answers:
    chain.studio.hub.publish("limits", limits=chain.studio.book.state())
    await rows.nth(1).evaluate("() => new Promise((done) => setTimeout(done, 400))")
    assert await pressed.evaluate("(row) => row.isConnected")  # the list waits for the hand
    for part in (0.2, 0.6, 1):
        await page.mouse.move(x, row["y"] + (first["y"] + 4 - row["y"]) * part, steps=4)
    await page.mouse.up()
    await expect(rows.first).to_contain_text("Claude")
    chain.studio.hub.publish("limits", limits=chain.studio.book.state())
    await expect(rows.first).to_contain_text("Claude")


async def test_news_waits_while_something_in_the_list_is_pressed(chain: Window, page: Any) -> None:
    expect = playwright.expect
    await page.locator(".rail").get_by_role("button", name="ForgeInfinity").click()
    rows = page.locator(".links > li")
    await expect(rows).to_have_count(3)
    await page.get_by_role("button", name="Later: Another server").hover()
    await page.mouse.down()
    chain.studio.chain.ran_out("own", AccountError("That server is busy."))
    await rows.nth(1).evaluate("() => new Promise((done) => setTimeout(done, 400))")
    await expect(rows.first).not_to_contain_text("It is tried again")
    await page.mouse.up()
    # The click counts, and then the news is shown.
    await expect(rows.first).to_contain_text("ChatGPT")
    await expect(rows.nth(1)).to_contain_text("It is tried again")


async def test_a_rest_that_ends_does_not_take_a_row_out_of_the_hand(
    chain: Window, page: Any
) -> None:
    expect = playwright.expect
    await page.locator(".rail").get_by_role("button", name="ForgeInfinity").click()
    rows = page.locator(".links > li")
    await expect(rows).to_have_count(3)
    # The page draws the list again by itself when the rest is over, without any news.
    chain.studio.chain.ran_out(
        "own",
        AccountError("The limit is used up.", code="USAGE_LIMIT", back_at=time.time() + 1.5),
    )
    await expect(rows.first).to_contain_text("It is tried again")
    await rows.nth(2).hover()
    row, first = await rows.nth(2).bounding_box(), await rows.nth(0).bounding_box()
    x = row["x"] + 200
    await page.mouse.move(x, row["y"] + row["height"] / 2)
    await page.mouse.down()
    await page.mouse.move(x, row["y"], steps=4)  # the drag has begun
    await rows.nth(1).evaluate("() => new Promise((done) => setTimeout(done, 2500))")
    for part in (0.6, 1):
        await page.mouse.move(x, row["y"] + (first["y"] + 4 - row["y"]) * part, steps=4)
    await page.mouse.up()
    await expect(rows.first).to_contain_text("Claude")


async def test_the_order_is_changed_and_the_next_one_goes_on(
    chain: Window, vendor: Vendor, page: Any
) -> None:
    expect = playwright.expect
    await page.locator(".rail").get_by_role("button", name="ForgeInfinity").click()
    rows = page.locator(".links > li")
    await expect(rows).to_have_count(3)
    await expect(page.locator(".infinity-now")).to_have_text(
        "Another server answers now. When it runs out, ChatGPT goes on."
    )
    await shot(page, "infinity")
    await page.get_by_role("button", name="Later: Another server").click()
    await expect(rows.first).to_contain_text("ChatGPT")
    await expect(page.get_by_role("button", name="Later: Another server")).to_be_focused()
    assert chain.studio.preferences.value.infinity.order[:3] == ["chatgpt", "own", "claude"]
    # With the mouse: the last one to the first place, once the rows have glided to theirs. (Playwright
    # scrolls when another row still covers the goal, and a page that scrolls ends the drag.)
    await rows.nth(0).hover()
    await rows.nth(2).drag_to(rows.nth(0), target_position={"x": 200, "y": 4})
    await expect(rows.first).to_contain_text("Claude")
    await expect(page.locator(".loop li.now")).to_contain_text("Claude")
    await page.get_by_label("Claude takes part").uncheck()
    await expect(page.locator(".loop li")).to_have_count(2)
    assert chain.studio.preferences.value.infinity.use == {"claude": False}

    # ChatGPT runs out in the middle; the own server has rested, Claude is off.
    await page.get_by_label("Claude takes part").check()
    vendor.fails_with = LIMIT
    chain.studio.chain.ran_out(
        "claude",
        AccountError("You've hit your limit", code="USAGE_LIMIT", back_at=time.time() + 9000),
    )
    await expect(rows.first).to_contain_text("It is tried again at")
    await page.get_by_role("button", name="Talk here").click()
    await expect(page.locator("#who")).to_contain_text("ForgeInfinity")
    await page.get_by_label("Message").fill("A red chair")
    await page.keyboard.press("Enter")
    note = page.locator(".handover")
    await expect(note).to_contain_text("Another server goes on.")
    await expect(page.locator(".problem")).to_contain_text("can be tried again at")
    await shot(page, "infinity_talk")
    await page.locator(".problem").get_by_role("button", name="Open ForgeInfinity").click()
    await expect(page.locator(".infinity-now")).to_contain_text("All of them have run out.")
    await expect(page.locator(".moves li")).to_have_count(1)
    await shot(page, "infinity_empty")
    vendor.fails_with = None
    await rows.filter(has_text="Another server").get_by_role("button", name="Try it now").click()
    await expect(page.locator(".loop li.now")).to_contain_text("Another server")


async def test_a_model_is_named_by_hand_where_a_server_has_no_list(
    window: Window, vendor: Vendor, page: Any
) -> None:
    expect = playwright.expect
    vendor.names_no_models = True
    await page.locator("#who").click()
    await page.get_by_role("button", name="Connect another provider").click()
    await expect(page.locator("#provider-opencode")).to_contain_text("OpenCode Zen")
    own = page.locator("#provider-own")
    await own.locator("summary").click()
    await own.get_by_label("Address").fill(f"{vendor.url}/chat/v1")
    await own.get_by_role("button", name="Use this address").click()
    await own.get_by_label("Name of the model").fill(" big ")
    await shot(page, "by_hand")
    await own.get_by_role("button", name="Use this model").click()
    await expect(own.locator("summary")).to_contain_text("big")
    assert window.studio.preferences.value.provider("own").model == "big"


async def test_quick_changes_do_not_hold_up_the_app(
    window: Window, page: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A browser keeps six connections to the app. A tune takes seconds, and each change of a knob
    asks for another one: only the newest may count, or the whole app waits for all of them."""
    expect = playwright.expect
    going_on = threading.Event()
    asked: list[Any] = []
    make = server._make

    def slowly(arguments: Any, picture: Any) -> Any:
        asked.append(arguments)
        going_on.wait(30)
        return make(arguments, picture)

    monkeypatch.setattr(server, "_make", slowly)
    try:
        await page.get_by_role("button", name="Sounds and music").click()
        await page.locator("#area-sound [data-kind=music]").click()
        for mood in ("heroic", "happy", "calm", "battle", "boss", "mystery", "horror", "sad"):
            await page.locator(f"#area-sound [data-name={mood}]").click()
        await page.get_by_role("button", name="Skills", exact=True).click()
        await expect(page.locator("#area-skills .line").first).to_be_visible(timeout=5000)
    finally:
        going_on.set()
    await page.get_by_role("button", name="Sounds and music").click()
    await expect(page.locator("#area-sound .spin")).to_have_count(0, timeout=20_000)
    assert asked[-1].mood == "sad"
    assert len(asked) <= 3  # the others were called off before their turn


async def test_every_page_of_the_settings_opens(window: Window, vendor: Vendor, page: Any) -> None:
    expect = playwright.expect
    vendor.brain = lambda _i, _r, _done: Say("Here I am.")
    await window.prefer(chatgpt={"via": "key", "model": "gpt-9"})
    await window.send("PUT", "/api/accounts/chatgpt/key", key="sk-good")
    await window.talk("A box", "chatgpt")
    await page.get_by_role("button", name="Settings", exact=True).click()
    pages = page.locator("#area-settings nav button")
    for number in range(await pages.count()):
        await pages.nth(number).click()
        title = (await pages.nth(number).inner_text()).strip()
        await expect(page.locator("#area-settings h2").first).to_have_text(title)
    await page.get_by_role("button", name="Limits and use").click()
    await expect(page.locator("#area-settings .bars .bar")).to_have_count(1)


async def test_a_message_during_the_work_waits_in_line(
    window: Window, vendor: Vendor, page: Any
) -> None:
    expect = playwright.expect
    hold = iter([Say("", [("forge_delete_object", {"names": ["Box"]})])])
    vendor.brain = lambda _i, _r, _done: next(hold, Say("The work is done."))
    await window.prefer(chatgpt={"via": "key", "model": "gpt-9"})
    await window.send("PUT", "/api/accounts/chatgpt/key", key="sk-good")
    box, waiting = page.locator("#write"), page.locator(".queue li")
    # The page learns that ChatGPT is connected a moment later. Before that, Claude answers alone.
    await expect(page.get_by_role("button", name="Who answers: Team")).to_be_visible()
    await box.fill("A box")
    await page.keyboard.press("Enter")
    await expect(page.locator(".part.ask")).to_be_visible()
    await expect(page.get_by_role("button", name="Put in line")).to_be_hidden()
    await box.fill("A lid for the box")
    await page.keyboard.press("Enter")
    await expect(waiting).to_have_count(1)
    await expect(waiting).to_contain_text("A lid for the box")
    await expect(box).to_have_value("")
    await box.fill("Paint it red")
    await page.get_by_role("button", name="Put in line").click()
    await expect(waiting).to_have_count(2)
    await box.fill("A mistake")
    await page.keyboard.press("Enter")
    await waiting.nth(2).get_by_role("button", name="Take out").click()
    await expect(waiting).to_have_count(2)

    await page.get_by_role("button", name="Stop the agents").click()
    await expect(page.locator(".queue")).to_contain_text("You stopped the agents.")
    await page.locator(".queue").get_by_role("button", name="Go on").click()
    await expect(waiting).to_have_count(0)
    await expect(page.locator(".message.you")).to_have_count(3)
    await expect(page.locator(".message.you").last).to_contain_text("Paint it red")
    await expect(page.locator(".message.chatgpt").last).to_contain_text("The work is done.")


async def test_what_is_written_while_a_message_is_on_its_way_is_kept(
    window: Window, vendor: Vendor, page: Any
) -> None:
    expect = playwright.expect
    vendor.brain = lambda _i, _r, _done: Say("The work is done.")
    await window.prefer(chatgpt={"via": "key", "model": "gpt-9"})
    await window.send("PUT", "/api/accounts/chatgpt/key", key="sk-good")
    box, sent = page.locator("#write"), page.locator(".message.you")
    slow = asyncio.Event()

    async def hold(route: Any) -> None:
        await slow.wait()
        await route.continue_()

    await page.route("**/messages", hold)
    await box.fill("A box")
    await page.keyboard.press("Enter")
    await expect(box).to_have_value("")  # it is on its way
    await box.fill("A lid")
    await page.keyboard.press("Enter")
    await box.fill("Not sent yet")
    slow.set()
    await expect(sent).to_have_count(2)
    await expect(sent.last).to_contain_text("A lid")
    await expect(box).to_have_value("Not sent yet")

    await page.unroute("**/messages")
    await page.route("**/messages", lambda route: route.abort())
    await page.keyboard.press("Enter")
    await expect(page.locator(".bad-toast")).to_be_visible()
    await expect(box).to_have_value("Not sent yet")  # what could not be sent comes back


async def test_two_clicks_open_an_area_only_once(window: Window, page: Any) -> None:
    expect = playwright.expect

    async def late(route: Any) -> None:
        await asyncio.sleep(0.5)
        await route.continue_()

    await page.route("**/areas/sound.js", late)
    await page.dblclick('[data-area="sound"]')
    await expect(page.locator("#area-sound .piano, #area-sound button").first).to_be_visible()
    await expect(page.locator("#area-sound")).to_have_count(1)
