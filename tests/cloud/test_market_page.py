"""The marketplace and the staff's panel in a real browser, with the real database behind the app."""

from __future__ import annotations

import os
import re
from collections.abc import AsyncIterator
from typing import Any

import pytest

from forge_studio import __version__
from forge_studio.studio import support
from tests.cloud.conftest import sign_in
from tests.cloud.platform import Database, Platform
from tests.cloud.test_market import GLB, offered, picture, promote
from tests.studio.conftest import Window, shot

playwright = pytest.importorskip("playwright.async_api", reason="playwright is not installed")
pytestmark = pytest.mark.browser

HOSTILE = "<img src=x onerror=alert(1)>"


@pytest.fixture
async def page(locked: Window) -> AsyncIterator[Any]:
    """The app of somebody who has signed in."""
    await sign_in(locked)
    await locked.prefer(toured=True)
    async with playwright.async_playwright() as p:
        browser = await p.chromium.launch(
            executable_path=os.environ.get("FORGE_TEST_CHROMIUM"),
            args=["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"],
        )
        context = await browser.new_context(viewport={"width": 1280, "height": 800}, locale="en-US")
        found = await context.new_page()
        problems: list[str] = []
        found.on("pageerror", lambda error: problems.append(str(error)))
        found.on("dialog", lambda box: problems.append(f"a script ran: {box.message}"))
        found.on(
            "console",
            lambda m: problems.append(m.text) if "Content Security Policy" in m.text else None,
        )
        await found.goto(locked.running.address)
        await found.wait_for_selector("#write")
        yield found
        await browser.close()
    assert problems == []


async def area(page: Any, name: str) -> None:
    await page.locator(".rail").get_by_role("button", name=name, exact=True).click()


async def choose(page: Any, place: int, *files: tuple[str, bytes]) -> None:
    async with page.expect_file_chooser() as asked:
        await page.locator(".taker").nth(place).click()
    kept = [{"name": n, "mimeType": "application/octet-stream", "buffer": d} for n, d in files]
    await (await asked.value).set_files(kept)


async def test_somebody_offers_a_model_and_takes_it_offline_again(
    locked: Window, page: Any
) -> None:
    expect = playwright.expect
    await area(page, "Marketplace")
    await expect(page.get_by_text("Nobody has offered anything yet.")).to_be_visible()
    await page.get_by_role("button", name="Offer something").click()
    await page.get_by_role("button", name="Publish", exact=True).click()
    await expect(page.get_by_text("Give it a name first.")).to_be_visible()

    await page.get_by_label("Name", exact=True).fill("Stone fox")
    await page.get_by_label("In one sentence").fill("A fox for a garden")
    await page.get_by_label("More about it").fill(f"Stands **well**. {HOSTILE}")
    await page.get_by_label("Tags").fill("Fox, Low Poly, Pedra Sabão")
    await page.get_by_role("radio", name=re.compile("CC BY-SA")).check()
    await page.get_by_role("button", name="Publish", exact=True).click()
    await expect(page.get_by_text("There is nothing to download yet.")).to_be_visible()

    await choose(page, 0, ("front.jpg", picture()))
    await choose(page, 1, ("fox.glb", GLB), ("notes.exe", b"MZ" + b"0" * 60))
    await expect(page.get_by_text("Some files were left out.")).to_be_visible()
    await expect(page.locator(".offer-files li")).to_have_count(2)
    await expect(page.locator(".offer-files .spin")).to_have_count(0)
    await page.get_by_role("button", name="Publish", exact=True).click()

    await expect(page.get_by_role("heading", name="Stone fox")).to_be_visible()
    await expect(page.locator(".goods .body strong")).to_have_text("well")
    await expect(page.get_by_text(HOSTILE)).to_be_visible()  # as words
    await expect(page.locator(".chips button")).to_have_text(["#fox", "#low-poly", "#pedra-sabao"])
    size = await page.locator(".goods-stage img").evaluate(
        "async (image) => (await image.decode(), image.naturalWidth)"
    )
    assert size == 900

    await page.get_by_role("button", name="Download", exact=True).click()
    await expect(page.get_by_text("Downloaded")).to_be_visible()
    (folder,) = (locked.studio.app.home / "downloads").iterdir()
    assert (folder / "fox.glb").read_bytes() == GLB

    await page.get_by_role("button", name="Back to the list").click()
    await expect(page.locator(".thing")).to_have_count(1)
    await page.locator(".thing-open").click()
    await page.get_by_role("button", name="Take it offline").click()
    await expect(page.get_by_text("Only you see it until you publish it.")).to_be_visible()
    await page.get_by_role("button", name="Delete", exact=True).click()
    await page.locator("dialog").get_by_role("button", name="Delete").click()
    await expect(page.get_by_text("Your drafts and what you published stay here.")).to_be_visible()


async def test_somebody_finds_likes_comments_and_reports(
    page: Any, platform: Platform, db: Database
) -> None:
    expect = playwright.expect
    lia, rafa = db.person("Lia"), db.person(f"Rafa {HOSTILE}")
    offered(platform, rafa, "Old lamp", "prompt", {}, "Build a lamp of brass.")
    offered(platform, lia, "Forest light", "skill", {}, "---\nname: forest-light\ndescription: "
            "Use when a dark map cannot be read.\n---\n# Forest light\n\nBegin with the moon.")  # fmt: skip
    await area(page, "Marketplace")
    await expect(page.locator(".thing")).to_have_count(2)
    await page.get_by_label("Search the marketplace").fill("lamp")
    await expect(page.locator(".thing")).to_have_count(1)
    await page.locator(".thing-open").click()

    await page.get_by_role("button", name=re.compile("^Like")).click()
    await expect(page.get_by_role("button", name=re.compile("^Like"))).to_have_attribute(
        "aria-pressed", "true"
    )
    await page.get_by_role("button", name="Save", exact=True).click()
    await expect(page.get_by_role("button", name="Saved", exact=True)).to_be_visible()
    await page.get_by_label("Your comment").fill(f"Shines well {HOSTILE}")
    await page.get_by_role("button", name="Send", exact=True).click()
    await expect(page.locator(".remarks li")).to_contain_text(f"Shines well {HOSTILE}")
    await page.get_by_role("button", name="Report", exact=True).click()
    await page.get_by_label("It was made by somebody else").check()
    await page.get_by_role("button", name="Send the report").click()
    await expect(page.get_by_text("Thank you. A moderator will look at it.")).to_be_visible()
    assert db.sql("select reason from reports") == "stolen"
    await page.get_by_role("button", name="Put it into the message").click()
    await expect(page.get_by_label("Message")).to_have_value(re.compile("Build a lamp of brass."))

    await area(page, "Marketplace")
    await page.get_by_role("button", name="Saved by you").click()
    await expect(page.locator(".thing")).to_have_count(1)
    await page.locator(".market-side").get_by_role("button", name="Skills").click()
    await page.locator(".thing-open", has_text="Forest light").click()
    await page.get_by_role("button", name="Add to my skills").click()
    await page.locator("dialog").get_by_role("button", name="Add it").click()
    await expect(page.get_by_text("The skill is added")).to_be_visible()
    await page.get_by_role("button", name="See it").click()
    await expect(page.locator(".skill-list")).to_contain_text(re.compile("forest.light", re.I))


async def test_staff_hides_and_bans_and_the_log_says_so(
    locked: Window, page: Any, platform: Platform, db: Database
) -> None:
    expect = playwright.expect
    rail = page.locator(".rail").get_by_role("button", name="Moderation", exact=True)
    await expect(rail).to_have_count(0)  # not for everybody
    bad, *others = [db.person(n) for n in ("Scam", "Ana", "Bia", "Caio")]
    its = offered(platform, bad, "Free coins", "prompt")
    for one in others:
        db.as_person(one, f"insert into reports (item, reason) values ('{its}', 'spam')")
    assert db.sql(f"select status from items where id = '{its}'") == "hidden"  # three are enough
    promote(db, db.sql("select id from profiles where name = 'Mika'"), "admin")
    await locked.post("/api/cloud/retry")

    await rail.click()
    await expect(page.locator(".cases li").first).to_contain_text("Free coins")
    await expect(page.locator(".staff nav .count")).to_have_text("1")
    await page.get_by_role("button", name="Leave it hidden").click()
    await expect(page.get_by_text("No open reports.")).to_be_visible()
    await page.get_by_role("button", name="Hidden offers").click()
    await expect(page.locator(".cases li").first).to_contain_text("Free coins")

    await page.locator(".staff nav").get_by_role("button", name="People").click()
    await expect(page.locator(".people > li")).to_have_count(5)
    await page.get_by_label("Search by name").fill("sca")
    await expect(page.locator(".people > li")).to_have_count(1)
    await page.get_by_role("button", name="What to do with Scam").click()
    await page.get_by_role("button", name="Ban …").click()
    await page.get_by_label("One day").check()
    await page.get_by_label("The reason, which they read").fill("Sells coins that do not exist")
    await page.get_by_role("button", name="Ban", exact=True).click()
    await expect(page.locator(".people > li")).to_contain_text("Sells coins that do not exist")
    left = db.sql(f"select banned_until - now() from standing where id = '{bad}'")
    assert left.startswith("23:59")

    await page.get_by_role("button", name="What was decided").click()
    lines = page.locator(".record tbody tr")
    await expect(lines).to_have_count(3)
    await expect(lines.nth(0)).to_contain_text(re.compile("Mika banned Scam.*Sells coins"))
    await expect(lines.nth(2)).to_contain_text(re.compile("The app hid an offer of Scam"))

    await page.get_by_role("button", name="Limits").click()
    await page.get_by_label("Largest file (MB)").fill("10")
    await page.get_by_role("button", name="Save", exact=True).click()
    await expect(page.get_by_text("The limits are saved")).to_be_visible()
    assert db.sql("select file_bytes from app_limits") == str(10 * 2**20)


async def test_an_administrator_gives_and_takes_forge_infinity(
    locked: Window, page: Any, platform: Platform
) -> None:
    db, expect = platform.db, playwright.expect
    lia = db.person("Lia")
    await expect(page.locator(".rail")).not_to_contain_text("ForgeInfinity")
    promote(db, db.sql("select id from profiles where name = 'Mika'"), "admin")
    await locked.post("/api/cloud/retry")
    await area(page, "ForgeInfinity")
    await expect(page.locator(".infinity-now")).to_contain_text("Claude answers now")
    await page.get_by_role("button", name="Choose people").click()
    line = page.locator(".people li").filter(has_text="Lia")
    await line.get_by_role("button").last.click()
    await page.get_by_role("button", name="Let them use ForgeInfinity").click()
    await expect(page.locator(".toasts")).to_contain_text("Lia can use ForgeInfinity now")
    await expect(line).to_contain_text("May use ForgeInfinity")
    await shot(page, "infinity_people")
    assert db.sql(f"select infinity from standing where id = '{lia}'") == "t"
    await line.get_by_role("button").last.click()
    await page.get_by_role("button", name="Take ForgeInfinity away").click()
    await expect(line).not_to_contain_text("May use ForgeInfinity")
    await page.get_by_role("button", name="What was decided").click()
    lines = page.locator(".record tbody tr")
    await expect(lines.nth(0)).to_contain_text("Mika took ForgeInfinity from Lia")
    await expect(lines.nth(1)).to_contain_text("Mika gave ForgeInfinity to Lia")


async def test_a_muted_person_only_looks(locked: Window, page: Any, platform: Platform) -> None:
    db, expect = platform.db, playwright.expect
    offered(platform, db.person("Lia"), "Old lamp", "prompt")
    me = db.sql("select id from profiles where name = 'Mika'")
    db.sql(f"update standing set muted_until = 'infinity' where id = '{me}'")
    await locked.post("/api/cloud/retry")
    await area(page, "Marketplace")
    await page.get_by_role("button", name="Offer something").click()
    await expect(page.locator(".toasts")).to_contain_text("You are muted in the marketplace.")
    await page.locator(".thing-open").click()
    await expect(page.locator(".remarks")).to_contain_text("You are muted in the marketplace.")
    await expect(page.get_by_label("Your comment")).to_have_count(0)


async def test_the_owner_ends_an_old_version_and_the_app_asks_for_the_update(
    locked: Window, page: Any, platform: Platform, monkeypatch: pytest.MonkeyPatch
) -> None:
    db, expect = platform.db, playwright.expect

    async def newest() -> dict[str, str]:
        return {"version": __version__, "page": support.PAGES}

    monkeypatch.setattr("forge_studio.studio.market.newest_version", newest)
    promote(db, db.sql("select id from profiles where name = 'Mika'"), "admin")
    await locked.post("/api/cloud/retry")
    await area(page, "Moderation")
    await page.get_by_role("button", name="Limits").click()
    await expect(page.get_by_text("Every version works.")).to_be_visible()
    await page.get_by_label("Oldest version that works").fill("99.0")
    await page.get_by_role("button", name="Require this version").click()
    await expect(page.get_by_text("you would lock yourself out")).to_be_visible()
    await page.get_by_role("button", name="Only the newest").click()
    await expect(page.get_by_text(f"Works from version {__version__} on.")).to_be_visible()
    await shot(page, "versions")
    await page.get_by_role("button", name="What was decided").click()
    line = page.locator(".record tbody tr").first
    await expect(line).to_contain_text(f"Mika changed which versions work From {__version__} on")

    # A newer one is out and required: what is open goes on, the next start does not.
    db.sql("update app_limits set oldest_version = '99.0'")
    await locked.post("/api/cloud/retry")
    told = page.get_by_text("This version works until you close it")
    await expect(told).to_be_visible()
    await expect(page.locator(".rail")).to_be_visible()
    await shot(page, "last_time")
    locked.studio.cloud._at_work = False  # what a new start begins with
    locked.studio.tell_cloud()
    update = page.get_by_role("link", name="Get the new version")
    await expect(update).to_have_attribute("href", support.NEWEST)
    await expect(page.get_by_text(f"You have version {__version__}. Version 99.0")).to_be_visible()
    assert await page.locator(".rail").count() == 0 or not await page.locator(".rail").is_visible()
    await shot(page, "update_first")

    db.sql("update app_limits set oldest_version = ''")
    await page.get_by_role("button", name="Look again").click()
    await expect(page.locator("#write")).to_be_visible()
