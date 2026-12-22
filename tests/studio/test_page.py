"""The page itself, in a real browser, with stand-in accounts and a real Blender.

Needs the ``playwright`` package and a Chromium. FORGE_TEST_CHROMIUM names one that is already
installed; otherwise Playwright's own is used (``playwright install chromium``).
"""

from __future__ import annotations

import os
import re
from collections.abc import AsyncIterator
from typing import Any

import pytest

from tests.studio.conftest import Window
from tests.studio.standins import ClaudeProgram, Say, Vendor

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


async def test_from_a_message_to_an_export(window: Window, vendor: Vendor, page: Any) -> None:
    expect = playwright.expect
    await page.get_by_role("button", name="Connect").last.click()
    await page.get_by_role("button", name="Continue with ChatGPT").click()
    await expect(page.get_by_text("Finish signing in")).to_be_visible()
    other = await page.context.new_page()
    await other.goto(window.opened[-1])
    await expect(other.get_by_role("heading")).to_have_text("ChatGPT is connected")
    await other.close()
    await page.get_by_role("button", name="Got it").click()
    await page.keyboard.press("Escape")

    steps = {
        0: Say("I will build **it**.", [("forge_create_project", {"name": "Crate"}),
                                       ("forge_create_3d_object", BOX)]),
        2: Say("", [("forge_delete_object", {"names": ["Box"]})]),
        3: Say("<img src=x onerror=alert(1)> The box stays."),
    }  # fmt: skip
    vendor.brain = lambda _i, _r, done: steps[done]
    await page.get_by_text("ChatGPT", exact=True).last.click()
    await page.get_by_label("Message").fill("A crate")
    await page.keyboard.press("Enter")
    question = page.get_by_role("group", name="Your permission is needed")
    await expect(question).to_contain_text("Box")
    await expect(page.locator(".seam .asking")).to_have_count(1)
    await question.get_by_role("button", name="Don\u2019t allow").click()
    await expect(page.get_by_text("The box stays.")).to_be_visible()
    assert await page.locator(".messages img").count() == 0  # a model's HTML stays text

    await expect(page.get_by_role("button", name="Crate", exact=True)).to_be_visible()
    await page.locator(".objects button").click()
    await page.get_by_role("button", name="Mention").click()
    await expect(page.get_by_label("Message")).to_have_value("“Box” ")
    await page.get_by_role("button", name="Export").click()
    await page.get_by_role("button", name=re.compile("GLB")).click()
    await expect(page.get_by_text("Exported as GLB")).to_be_visible(timeout=30_000)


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
