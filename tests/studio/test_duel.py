"""A duel: several AIs do the same request, each alone and from the same start."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from forge_studio.studio.conversations import Conversation, Message, find_root, visible
from tests.studio.conftest import Window
from tests.studio.standins import Brain, Say, Vendor
from tests.studio.test_versions import box, objects
from tests.studio.test_working import finished


async def both_ready(window: Window) -> None:
    await window.prefer(claude={"via": "key"}, chatgpt={"via": "key", "model": "gpt-9"})
    for agent, key in (("claude", "sk-ant-good"), ("chatgpt", "sk-good")):
        await window.send("PUT", f"/api/accounts/{agent}/key", key=key)


def rivals(claude: list[Say], chatgpt: list[Say], seen: dict[str, str]) -> Brain:
    """Each has its own answers, one for each step."""

    def brain(instructions: str, request: str, done: int) -> Say:
        who = "claude" if "You are Claude" in instructions else "chatgpt"
        seen[who] = instructions + request
        turns = claude if who == "claude" else chatgpt
        return turns[min(done, len(turns) - 1)]

    return brain


def heads(found: dict[str, Any]) -> list[dict[str, Any]]:
    return [m for m in found["messages"] if m["author"] == "you"]


def test_a_rival_does_not_count_for_the_other() -> None:
    talk = Conversation(messages=[
        Message(id="a", author="you", to="duel"), Message(id="a1", author="claude"),
        Message(id="b", author="you", duel_of="a"), Message(id="b1", author="chatgpt"),
        Message(id="c", author="you", fix_of="b"), Message(id="c1", author="chatgpt"),
        Message(id="d", author="you"),
    ])  # fmt: skip

    def shown(chosen: dict[str, str]) -> str:
        talk.chosen = chosen
        return " ".join(m.id for m in visible(talk))

    assert shown({}) == "a a1 d"
    assert shown({"a": "b"}) == "b b1 d"
    assert shown({"a": "c"}) == "b b1 c c1 d"
    assert [find_root(talk, m) for m in "abcd"] == ["a", "a", "a", "d"]


async def test_each_starts_from_the_same_files_and_the_user_picks(
    window: Window, vendor: Vendor, tmp_path: Path
) -> None:
    code = tmp_path / "code"
    code.mkdir()
    main, extra = code / "main.lua", code / "extra.lua"
    main.write_text("print(1)\n")
    await both_ready(window)
    await window.prefer(code={"path": str(code)})
    window.studio.toolbox._must_ask = lambda *_: False  # type: ignore[method-assign]
    seen: dict[str, str] = {}

    def edit(new: str) -> tuple[str, dict[str, Any]]:
        return "code_edit_file", {"file": "main.lua", "old": "print(1)", "new": new}

    vendor.brain = rivals(
        [Say("", [edit("print(2)"), ("code_add_file", {"file": "extra.lua", "text": "new\n"})]),
         Say("Two, says Claude.")],
        [Say("", [edit("print(3)")]), Say("Three, says ChatGPT.")], seen,
    )  # fmt: skip
    found = await window.talk("Count on", "duel")
    path = f"/api/conversations/{found['id']}"
    a, b = heads(found)
    assert [m["status"] for m in found["messages"] if m["author"] != "you"] == ["done", "done"]
    assert (a["to"], b["to"], b["duel_of"]) == ("duel", "chatgpt", a["id"])
    assert b["parts"] == a["parts"]
    # Neither knows what the other one did, and both know that it is a duel.
    assert "Two, says Claude." not in seen["chatgpt"]
    assert "extra.lua" not in seen["chatgpt"]
    assert "another AI model, takes part" not in seen["claude"] + seen["chatgpt"]
    assert all("This is a duel" in told for told in seen.values())
    # The second one began where the first one did, and its result is the one that is there.
    assert (main.read_text(), extra.exists()) == ("print(3)\n", False)
    assert found["chosen"] == {a["id"]: b["id"]}

    compared = await window.get(f"{path}/compare/{a['id']}/{b['id']}")
    assert [f["path"] for f in compared["files"]] == ["extra.lua", "main.lua"]

    await window.post(f"{path}/duel/{a['id']}")
    assert (main.read_text(), extra.read_text()) == ("print(2)\n", "new\n")
    found = await window.get(path)
    assert (heads(found)[0]["winner"], found["chosen"]) == ("claude", {a["id"]: a["id"]})
    assert (await window.get("/api/journey"))["duels"] == {"claude": 1}

    await window.post(f"{path}/duel/{b['id']}")  # they looked again and changed their mind
    assert main.read_text() == "print(3)\n"
    assert (await window.get("/api/journey"))["duels"] == {"chatgpt": 1}

    vendor.brain = lambda _i, r, _n: seen.update(next=r) or Say("Yes.")  # type: ignore[func-returns-value]
    await window.talk("Next", "chatgpt", found["id"])
    assert "Three, says ChatGPT." in seen["next"]
    assert "Two, says Claude." not in seen["next"]


async def test_one_that_fails_does_not_end_the_duel(window: Window, vendor: Vendor) -> None:
    await both_ready(window)
    await window.prefer(limits={"run_tokens": 1000})

    def brain(instructions: str, _request: str, done: int) -> Say:
        if "You are Claude" in instructions:  # it runs in circles until its part is used up
            return Say("", [("forge_list_projects", {"limit": done + 1})])
        return Say("I am done.")

    vendor.brain = brain
    vendor.reads = lambda _request: (300, 0)
    found = await window.talk("A box", "duel")
    answers = [m for m in found["messages"] if m["author"] != "you"]
    assert [(m["author"], m["status"]) for m in answers] == [
        ("claude", "failed"), ("chatgpt", "done"),
    ]  # fmt: skip


async def test_a_duel_needs_two(window: Window) -> None:
    await both_ready(window)
    await window.prefer(duel={"rivals": ["claude"]})
    talk = (await window.post("/api/conversations"))["id"]
    path = f"/api/conversations/{talk}/messages"
    refused = await window.send("POST", path, text="A box", to="duel")
    assert "two" in refused.json()["error"]["message"]
    await window.prefer(duel={"rivals": ["claude", "chatgpt"]})
    refused = await window.send("POST", path, text="A box", to="duel", mode="ultra")
    assert "duel" in refused.json()["error"]["message"]
    assert window.studio.runs.current is None


async def test_what_waits_behind_a_duel_waits_for_the_choice(
    window: Window, vendor: Vendor
) -> None:
    await both_ready(window)
    vendor.pace = 0.05
    vendor.brain = lambda _i, _r, _n: Say("Here it is.")
    talk = (await window.post("/api/conversations"))["id"]
    path = f"/api/conversations/{talk}"
    await window.post(f"{path}/messages", text="A box", to="duel")
    assert (await window.post(f"{path}/messages", text="Now red", to="claude"))["waits"] == 1
    first, second = [m for m in await finished(window, talk) if m["author"] == "you"]
    line = (await window.get("/api/state"))["line"]
    assert line["held"] is True
    assert "answer" in line["why"]
    await window.post(f"{path}/duel/{second['id']}")
    assert (await window.get("/api/state"))["line"]["held"] is False
    said = [m["parts"][0]["text"] for m in await finished(window, talk) if m["author"] == "you"]
    assert said == ["A box", "A box", "Now red"]
    refused = await window.send("POST", f"{path}/duel/{first['id']}")
    assert refused.status_code == 409  # it is settled


async def test_how_hard_each_rival_thinks_can_be_asked(window: Window) -> None:
    await both_ready(window)
    found = await window.get("/api/thinking/duel")
    assert [a["agent"] for a in found["agents"]] == ["claude", "chatgpt"]


async def test_a_greeting_is_no_duel(window: Window, vendor: Vendor) -> None:
    await both_ready(window)
    vendor.brain = lambda _i, _r, _n: Say("Hi!")
    found = await window.talk("oi", "duel")
    assert [m["author"] for m in found["messages"]] == ["you", "claude"]


@pytest.mark.blender
@pytest.mark.parametrize("open_project", [True, False])
async def test_each_builds_in_a_scene_of_its_own(
    window: Window, vendor: Vendor, open_project: bool
) -> None:
    await both_ready(window)
    if open_project:
        await window.post("/api/tools/forge_create_project", arguments={"name": "Yard"})
        name, arguments = box("Tree")
        await window.post(f"/api/tools/{name}", arguments=arguments)

    def work(project: str, thing: str) -> list[Say]:
        new = [] if open_project else [("forge_create_project", {"name": project})]
        return [Say("", [*new, box(thing)]), Say("Built.")]

    vendor.brain = rivals(work("Red", "RedHut"), work("Blue", "BlueHut"), {})
    window.studio.toolbox._must_ask = lambda *_: False  # type: ignore[method-assign]
    found = await window.talk("A hut", "duel")
    path = f"/api/conversations/{found['id']}"
    a, b = (m["id"] for m in heads(found))
    before = {"Tree"} if open_project else set()
    assert await objects(window) == before | {"BlueHut"}
    compared = await window.get(f"{path}/compare/{a}/{b}")
    assert (compared["left"], compared["right"]) == (True, True)
    await window.post(f"{path}/duel/{a}")
    assert await objects(window) == before | {"RedHut"}
    active = window.studio.app.projects.active
    assert active is not None
    assert active.name == ("Yard" if open_project else "Red")
