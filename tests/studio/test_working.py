"""Tool calls, permission, pictures and the team, in a real Blender."""

from __future__ import annotations

import asyncio
import json
from typing import Any

import pytest

from tests.studio.conftest import Window
from tests.studio.standins import ClaudeProgram, Say, Vendor

pytestmark = pytest.mark.blender

CUBE = {"primitive": "cube", "name": "Box", "dimensions": [1, 1, 1]}
NEW_PROJECT = ("forge_create_project", {"name": "Test"})


async def wait_for(check: Any, seconds: float = 40) -> Any:
    async with asyncio.timeout(seconds):
        while not (found := check()):  # noqa: ASYNC110 - several objects are watched
            await asyncio.sleep(0.02)
    return found


def actions(message: dict[str, Any]) -> list[dict[str, Any]]:
    return [part for part in message["parts"] if part["kind"] == "action"]


async def start(window: Window, text: str, to: str) -> str:
    id_: str = (await window.post("/api/conversations"))["id"]
    await window.post(f"/api/conversations/{id_}/messages", text=text, to=to)
    return id_


async def finished(window: Window, id_: str) -> list[dict[str, Any]]:
    await wait_for(lambda: window.studio.runs.current is None)
    messages: list[dict[str, Any]] = (await window.get(f"/api/conversations/{id_}"))["messages"]
    return messages


async def test_claude_code_builds_and_the_stage_follows(
    window: Window, program: ClaudeProgram
) -> None:
    program.steps(
        {"text": "Building.", "calls": [NEW_PROJECT, ("forge_create_3d_object", CUBE)]},
        {"text": "Looking.", "calls": [("forge_render_preview", {})]},
        {"text": "There is a box now."},
    )
    message = (await window.talk("A box please", "claude"))["messages"][1]
    assert message["status"] == "done", message
    done = actions(message)
    assert [a["state"] for a in done] == ["done"] * 3, done
    assert done[2]["image"]
    picture = await window.http.get(f"/api/images/{done[2]['image']}")
    assert picture.content.startswith(b"\x89PNG")
    assert program.saw("results")[2]["kinds"] == ["text", "image"]
    await wait_for(lambda: window.studio.stage.state["has_model"])
    assert window.studio.stage.state["project"]["name"] == "Test"
    assert (await window.http.get("/api/stage.glb")).content.startswith(b"glTF")


@pytest.mark.parametrize("decision", ["allow", "refuse"])
async def test_an_edit_waits_for_the_user(window: Window, vendor: Vendor, decision: str) -> None:
    await window.sign_in_chatgpt()
    steps = [
        Say("", [NEW_PROJECT, ("forge_create_3d_object", CUBE)]),
        Say("", [("forge_delete_object", {"names": ["Box"]})]),
        Say("Finished."),
    ]
    vendor.brain = lambda _i, _r, done: steps[{0: 0, 2: 1, 3: 2}[done]]
    id_ = await start(window, "Delete it", "chatgpt")
    action = await wait_for(lambda: next(iter(window.studio.toolbox._waiting), None))
    waiting = actions((await window.get(f"/api/conversations/{id_}"))["messages"][1])[-1]
    assert (waiting["id"], waiting["state"]) == (action, "waiting")
    assert "Box" in waiting["arguments"]
    await window.post(f"/api/approvals/{action}", decision=decision)
    messages = await finished(window, id_)
    assert actions(messages[1])[-1]["state"] == ("done" if decision == "allow" else "refused")
    objects = await window.post("/api/tools/forge_inspect_scene")
    assert objects["data"]["totals"]["objects"] == (0 if decision == "allow" else 1)
    again = await window.send("POST", f"/api/approvals/{action}", decision="allow")
    assert again.status_code == 404


async def test_edits_can_be_allowed_for_the_whole_run(window: Window, vendor: Vendor) -> None:
    await window.sign_in_chatgpt()
    second = {**CUBE, "name": "Other"}
    steps = {
        0: Say("", [NEW_PROJECT, ("forge_create_3d_object", CUBE),
                    ("forge_create_3d_object", second)]),
        3: Say("", [("forge_delete_object", {"names": ["Box"]})]),
        4: Say("", [("forge_delete_object", {"names": ["Other"]})]),
        5: Say("Finished."),
    }  # fmt: skip
    vendor.brain = lambda _i, _r, done: steps[done]
    id_ = await start(window, "Delete both", "chatgpt")
    action = await wait_for(lambda: next(iter(window.studio.toolbox._waiting), None))
    await window.post(f"/api/approvals/{action}", decision="allow_edits")
    messages = await finished(window, id_)
    assert [a["state"] for a in actions(messages[1])] == ["done"] * 5


async def test_drawing_with_ai_is_asked_for_every_time(window: Window, vendor: Vendor) -> None:
    """It costs money, so an answer for one picture is no answer for the next."""
    await window.sign_in_chatgpt()
    await window.send("PUT", "/api/accounts/chatgpt/key", key="sk-good")
    draw = [("picture_draw_with_ai", {"name": n, "prompt": "a red castle"}) for n in ("A", "B")]
    steps = {0: Say("", [NEW_PROJECT, draw[0]]), 2: Say("", [draw[1]]), 3: Say("Finished.")}
    vendor.brain = lambda _i, _r, done: steps[done]
    id_ = await start(window, "Two castles", "chatgpt")
    for number, decision in enumerate(("allow_edits", "refuse")):
        action = await wait_for(lambda: next(iter(window.studio.toolbox._waiting), None))
        assert len(vendor.drawings) == number  # nothing is sent before the answer
        await window.post(f"/api/approvals/{action}", decision=decision)
        await wait_for(lambda now=action: now not in window.studio.toolbox._waiting)
    messages = await finished(window, id_)
    assert [a["state"] for a in actions(messages[1])] == ["done", "done", "refused"]
    assert len(vendor.drawings) == 1
    assert actions(messages[1])[1]["image"]  # the agent sees what was drawn


async def test_stop_while_a_question_is_open(window: Window, vendor: Vendor) -> None:
    await window.sign_in_chatgpt()
    vendor.brain = lambda _i, _r, _d: Say(
        "", [NEW_PROJECT, ("forge_delete_object", {"names": ["Box"]})]
    )
    id_ = await start(window, "Go", "chatgpt")
    await wait_for(lambda: window.studio.toolbox._waiting)
    await window.post("/api/run/stop")
    messages = await finished(window, id_)
    assert messages[1]["status"] == "stopped"
    assert actions(messages[1])[-1]["state"] == "refused"
    assert not window.studio.toolbox._waiting


async def test_a_team_plans_builds_reviews_and_fixes(
    window: Window, vendor: Vendor, program: ClaudeProgram
) -> None:
    """Claude reviews through its program, ChatGPT plans and builds with the plan."""
    await window.sign_in_chatgpt()
    await window.prefer(
        team={"planner": "chatgpt", "builder": "chatgpt", "reviewer": "claude", "rounds": 2}
    )

    def brain(instructions: str, request: str, done: int) -> Say:
        if "role in this team is the planner" in instructions:
            return Say("1. One box.") if done else Say("", [("forge_create_3d_object", CUBE)])
        if "[verdict: changes]" in request:
            program.steps({"text": "Good.\nVERDICT: APPROVED"})
            return Say("Fixed.")
        return Say("Built.") if done else Say("", [NEW_PROJECT, ("forge_create_3d_object", CUBE)])

    vendor.brain = brain
    program.steps(
        {"calls": [("forge_delete_object", {"names": ["Box"]}), ("forge_inspect_scene", {})]},
        {"text": "Box is too small.\nVERDICT: CHANGES"},
    )
    messages = (await window.talk("A box", "team"))["messages"]
    assert [(m["author"], m["role"], m["round"], m["verdict"]) for m in messages[1:]] == [
        ("chatgpt", "planner", None, None),
        ("chatgpt", "builder", 1, None),
        ("claude", "reviewer", 1, "changes"),
        ("chatgpt", "builder", 2, None),
        ("claude", "reviewer", 2, "approved"),
    ]
    assert actions(messages[1]) == []  # a planner cannot build
    assert "Box is too small." in json.dumps(messages[3])
    assert "VERDICT" not in json.dumps(messages)
    assert "forge_delete_object" not in program.saw("tools")
    objects = await window.post("/api/tools/forge_inspect_scene")
    assert objects["data"]["totals"]["objects"] == 1


async def test_a_reviewer_cannot_delete(
    window: Window, vendor: Vendor, program: ClaudeProgram
) -> None:
    await window.sign_in_chatgpt()
    await window.prefer(
        team={"planner": None, "builder": "chatgpt", "reviewer": "claude", "rounds": 1}
    )
    program.steps(
        {"calls": [("forge_delete_object", {"names": ["Box"]}),
                   ("forge_call_tool", {"name": "forge_delete_object",
                                        "arguments": {"names": ["Box"]}})]},
        {"text": "VERDICT: APPROVED"},
    )  # fmt: skip
    await window.talk("Check", "team")
    results = program.saw("results")
    assert [r["error"] for r in results] == [True, True]
    assert "not available in your role" in results[0]["text"]
