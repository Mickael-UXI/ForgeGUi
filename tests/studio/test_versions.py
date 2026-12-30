"""Correcting a result: versions, what each kept, comparing and going back."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from forge_studio.studio.conversations import Conversation, Message, find_root, visible
from tests.studio.conftest import Window
from tests.studio.standins import Say, Vendor
from tests.studio.test_working import finished


def you(id_: str, fix_of: str | None = None) -> Message:
    return Message(id=id_, author="you", fix_of=fix_of)


def test_only_what_led_to_the_chosen_version_counts() -> None:
    said = [you("a"), Message(id="a1", author="claude"), you("b", "a"),
            Message(id="b1", author="claude"), you("c", "b"), Message(id="c1", author="claude"),
            you("d", "a"), Message(id="d1", author="claude"), you("e")]  # fmt: skip
    talk = Conversation(messages=said)

    def shown(chosen: dict[str, str]) -> str:
        talk.chosen = chosen
        return " ".join(m.id for m in visible(talk))

    assert shown({}) == "a a1 e"
    assert shown({"a": "c"}) == "a a1 b b1 c c1 e"
    assert shown({"a": "d"}) == "a a1 d d1 e"
    assert find_root(talk, "c") == "a"
    looped = Conversation(messages=[you("x", "y"), you("y", "x")])  # a damaged file ends too
    assert find_root(looped, "x") in "xy"
    assert visible(looped) == []


def box(name: str) -> tuple[str, dict[str, Any]]:
    return "forge_create_3d_object", {"primitive": "cube", "name": name}


async def objects(window: Window) -> set[str]:
    await window.studio.stage.refresh()
    return {o["name"] for o in window.studio.stage.state["objects"]}


async def test_a_corrected_file_can_be_brought_back(
    window: Window, vendor: Vendor, tmp_path: Path
) -> None:
    code = tmp_path / "code"
    code.mkdir()
    main, extra = code / "main.lua", code / "extra.lua"
    main.write_text("print(1)\n")
    await window.prefer(chatgpt={"via": "key", "model": "gpt-9"}, code={"path": str(code)})
    await window.send("PUT", "/api/accounts/chatgpt/key", key="sk-good")
    vendor.brain = lambda _i, _r, _n: Say("Done.")
    first = await window.talk("Make it", "chatgpt")
    talk, a = first["id"], first["messages"][0]["id"]
    path = f"/api/conversations/{talk}"

    seen: list[str] = []

    def brain(_i: str, request: str, done: int) -> Say:
        seen.append(request)
        edit = {"file": "main.lua", "old": "print(1)", "new": "print(2)"}
        add = {"file": "extra.lua", "text": "new\n"}
        return (
            Say("", [("code_edit_file", edit), ("code_add_file", add)])
            if not done
            else Say("Corrected.")
        )

    vendor.brain = brain
    window.studio.toolbox._must_ask = lambda *_: False  # type: ignore[method-assign]
    b = (await window.post(f"{path}/fix", message=a, reason="not_asked", text="Two!",
                           to="chatgpt"))["id"]  # fmt: skip
    await finished(window, talk)
    assert "it is not what was asked for" in seen[0]
    assert "Two!" in seen[0]
    assert (main.read_text(), extra.read_text()) == ("print(2)\n", "new\n")

    main.write_text("print(2) -- mine\n")  # the user goes on by hand
    found = await window.get(f"{path}/compare/{a}/{b}")
    assert [f["path"] for f in found["files"]] == ["extra.lua", "main.lua"]
    assert "+print(2) -- mine" in found["files"][1]["lines"]

    await window.post(f"{path}/versions/{a}")
    assert main.read_text() == "print(1)\n"
    assert not extra.exists()
    assert (await window.get(path))["chosen"] == {a: a}
    await window.post(f"{path}/versions/{b}")
    assert (main.read_text(), extra.read_text()) == ("print(2) -- mine\n", "new\n")

    await window.prefer(code={"path": None})  # another folder must not be written into
    refused = await window.send("POST", f"{path}/versions/{a}")
    assert "not open" in refused.json()["error"]["message"]

    kept = window.studio.app.home / "studio" / "versions" / talk
    assert kept.is_dir()
    vendor.brain = lambda _i, r, _n: seen.append(r) or Say("Yes.")  # type: ignore[func-returns-value]
    await window.talk("Next", "chatgpt", talk)
    assert not kept.exists()  # settled
    assert "Corrected." in seen[-1]
    late = await window.send("POST", f"{path}/fix", message=a, reason="error", to="chatgpt")
    assert "newest" in late.json()["error"]["message"]


@pytest.mark.blender
async def test_a_corrected_scene_can_be_brought_back(window: Window, vendor: Vendor) -> None:
    await window.prefer(chatgpt={"via": "key", "model": "gpt-9"})
    await window.send("PUT", "/api/accounts/chatgpt/key", key="sk-good")
    vendor.brain = lambda _i, _r, n: (
        Say("One.") if n else Say("", [("forge_create_project", {"name": "Hut"}), box("Old")])
    )
    first = await window.talk("A hut", "chatgpt")
    talk, a = first["id"], first["messages"][0]["id"]
    path = f"/api/conversations/{talk}"
    assert await objects(window) == {"Old"}

    vendor.brain = lambda _i, _r, n: Say("Two.") if n else Say("", [box("New")])
    b = (await window.post(f"{path}/fix", message=a, reason="looks", to="chatgpt"))["id"]
    await finished(window, talk)
    assert await objects(window) == {"Old", "New"}
    found = await window.get(f"{path}/compare/{a}/{b}")
    assert (found["left"], found["right"]) == (True, True)
    models = [(await window.http.get(f"{path}/versions/{v}/scene.glb")).content for v in (a, b)]
    names = [json.loads(m[20 : 20 + int.from_bytes(m[12:16], "little")])["nodes"] for m in models]
    assert [len(n) for n in names] == [1, 2]

    await window.post("/api/tools/forge_create_project", arguments={"name": "Other"})
    await window.post(f"{path}/versions/{a}")  # it also opens the right project again
    assert await objects(window) == {"Old"}
    assert window.studio.app.projects.active is not None
    assert window.studio.app.projects.active.name == "Hut"


@pytest.mark.blender
async def test_a_scene_is_kept_also_after_the_app_was_closed(
    window: Window, vendor: Vendor
) -> None:
    await window.prefer(chatgpt={"via": "key", "model": "gpt-9"})
    await window.send("PUT", "/api/accounts/chatgpt/key", key="sk-good")
    vendor.brain = lambda _i, _r, n: (
        Say("One.") if n else Say("", [("forge_create_project", {"name": "Hut"}), box("Old")])
    )
    first = await window.talk("A hut", "chatgpt")
    path, a = f"/api/conversations/{first['id']}", first["messages"][0]["id"]
    projects = window.studio.app.projects
    await projects.close()  # as after a new start: no project is open

    vendor.brain = lambda _i, _r, n: (
        Say("Two.") if n else Say("", [("forge_open_project", {"project": "hut"}), box("New")])
    )
    await window.post(f"{path}/fix", message=a, reason="looks", to="chatgpt")
    await finished(window, first["id"])
    assert await objects(window) == {"Old", "New"}
    await window.post(f"{path}/versions/{a}")
    assert await objects(window) == {"Old"}
