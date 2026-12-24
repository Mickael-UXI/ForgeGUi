"""Agents get the tools for what was asked, and open others while they work."""

from __future__ import annotations

import json
from typing import Any

import pytest

from forge_studio.profiles import tools_in
from forge_studio.studio.kits import KITS
from forge_studio.studio.preferences import ProviderPreferences
from forge_studio.studio.toolbox import LOOKING, Toolbox
from tests.studio.conftest import Window
from tests.studio.standins import ClaudeProgram, Say, Vendor
from tests.studio.test_going_on import connect, text_of
from tests.studio.test_modes import begin
from tests.studio.test_working import actions, finished, wait_for

DRAGON_MAP = "mandei criar um mapa slop para roube um dragao"


def offered(body: dict[str, Any]) -> set[str]:
    """The names of the tools in a request, whatever the service."""
    names = set()
    for tool in body.get("tools", []):
        if tool.get("type") == "namespace":
            names |= {t["name"] for t in tool["tools"]}
        else:
            names.add(tool["function"]["name"] if "function" in tool else tool["name"])
    return names


def requests_of(vendor: Vendor) -> list[dict[str, Any]]:
    kinds = ("responses", "chat", "messages")
    return [body for kind, body, _ in vendor.requests if kind in kinds]


# --- what an agent gets ---------------------------------------------------------------------------


@pytest.mark.parametrize("who", ["chatgpt", "claude"])
async def test_a_map_brings_the_tools_for_maps(window: Window, vendor: Vendor, who: str) -> None:
    await connect(window, vendor, who)
    await window.talk(DRAGON_MAP, who)
    body = requests_of(vendor)[-1]
    assert {"forge_create_game_map", "forge_create_map", "forge_create_terrain", "forge_scatter_objects",
            "forge_render_preview", "forge_open_tools"} <= offered(body)  # fmt: skip
    assert "forge_create_sound" not in offered(body)
    assert len(offered(body)) <= 40
    assert len(json.dumps(body["tools"])) < 70_000  # all of them are more than 200,000


async def test_claude_code_gets_them_too(window: Window, program: ClaudeProgram) -> None:
    await window.talk(DRAGON_MAP, "claude")
    names = program.saw("tools")
    assert "forge_create_map" in names
    assert len(names) <= 40


async def test_an_answer_keeps_the_subject(window: Window, vendor: Vendor) -> None:
    await connect(window, vendor, "chatgpt")
    talk = await window.talk(DRAGON_MAP, "chatgpt")
    await window.talk("pode fazer", "chatgpt", talk["id"])
    assert "forge_create_map" in offered(requests_of(vendor)[-1])


async def test_the_criteria_of_a_goal_choose_too(window: Window, vendor: Vendor) -> None:
    await connect(window, vendor, "claude")
    vendor.brain = lambda i, _r, _n: Say("Done." if "is the builder" in i else "I see.")
    id_ = (await window.post("/api/conversations"))["id"]
    path = f"/api/conversations/{id_}"
    await window.post(f"{path}/messages", text="Me ajuda", to="claude", mode="goal")
    await wait_for(lambda: window.studio.runs.current is None)
    await window.post(f"{path}/goal", criteria=["O som da moeda toca"], max_rounds=1)
    await wait_for(lambda: window.studio.runs.current is None)
    builder = next(b for b in requests_of(vendor) if "is the builder" in json.dumps(b["system"]))
    assert "forge_create_sound" in offered(builder)


async def test_a_task_brings_its_own_tools(window: Window, vendor: Vendor) -> None:
    await connect(window, vendor, "claude")
    await window.prefer(team={"planner": "claude", "builder": "claude", "reviewer": None})
    task = {"id": "a", "title": "Música", "role": "builder", "agent": "Claude",
            "brief": "Compor a música de batalha"}  # fmt: skip
    plan = f"\n```json\n{json.dumps({'tasks': [task]})}\n```"
    vendor.brain = lambda i, _r, _n: Say(plan if "is the lead" in i else "Done.")
    await finished(window, await begin(window, "Um jogo", "ultra"))
    builder = next(b for b in requests_of(vendor) if "is the builder" in json.dumps(b["system"]))
    assert "forge_compose_song" in offered(builder)


def test_who_looks_gets_everything_that_only_looks(window: Window) -> None:
    box = window.studio.toolbox
    names = {t.name for t in box.tools_for("reviewer", "auto")}
    assert {*LOOKING, "forge_inspect_mesh", "forge_validate_scale", "forge_inspect_uv"} <= names
    assert not names & {"forge_open_tools", "forge_create_map", "forge_call_tool"}
    assert "forge_render_preview" not in {t.name for t in box.tools_for("lead", "auto")}


async def test_the_planner_knows_what_the_builder_can_open(window: Window, vendor: Vendor) -> None:
    await connect(window, vendor, "claude")
    await window.prefer(team={"planner": "claude", "builder": "claude", "reviewer": None})
    await window.talk("Um jogo", "team")
    planner, builder = [json.dumps(b["system"]) for b in requests_of(vendor)[-2:]]
    assert "What the builder can do" in planner
    assert KITS["characters"].about in planner
    assert "What the builder can do" not in builder  # it reads that in the tool itself


async def test_a_profile_from_the_settings_stays_as_it_is(window: Window) -> None:
    box = Toolbox(window.studio.app, "scene")
    shown = box.tools_for(None, "auto", [DRAGON_MAP])
    assert {t.name for t in shown} == {t.name for t in tools_in("scene")}


def test_an_older_choice_of_many_tools_means_those_that_fit() -> None:
    for before in ("core", "all"):
        assert ProviderPreferences.model_validate({"tools": before}).tools == "auto"
    assert ProviderPreferences().tools == "few"


# --- opening more ---------------------------------------------------------------------------------


SOUND_STEPS = [
    Say("", [("forge_open_tools", {"kits": ["sound"], "tools": ["forge_edit_video"]})]),
    Say("", [("forge_list_media", {})]),
    Say("Finished."),
]


@pytest.mark.parametrize("who", ["chatgpt", "own"])
async def test_opened_tools_are_in_the_next_request(
    window: Window, vendor: Vendor, who: str
) -> None:
    await connect(window, vendor, who)
    await window.prefer(
        providers={"own": {"address": f"{vendor.url}/chat/v1", "model": "big", "tools": "auto"}}
    )
    vendor.brain = lambda _i, _r, done: SOUND_STEPS[done]
    message = (await window.talk("Uma espada", who))["messages"][1]
    assert message["status"] == "done", message["problem"]
    first, second = requests_of(vendor)[-3:-1]
    assert "forge_create_sound" not in offered(first)
    assert offered(second) - offered(first) >= {
        "forge_create_sound", "forge_compose_song", "forge_edit_video"
    }  # fmt: skip
    opened = actions(message)[0]
    assert (opened["state"], opened["summary"]) == ("done", "sound, forge_edit_video")


async def test_claude_reads_how_to_call_what_it_opened(window: Window, vendor: Vendor) -> None:
    """Its tools must stay the same during an answer, so it calls these by their names."""
    await connect(window, vendor, "claude")
    heard: list[str] = []

    def brain(_i: str, request: str, done: int) -> Say:
        heard.append(request)
        carried = ("forge_call_tool", {"name": "forge_list_media", "arguments": {}})
        return [SOUND_STEPS[0], Say("", [carried]), Say("Finished.")][done]

    vendor.brain = brain
    message = (await window.talk("Uma espada", "claude"))["messages"][1]
    assert message["status"] == "done", message["problem"]
    first, second = requests_of(vendor)[-3:-1]
    assert first["tools"] == second["tools"]
    assert "forge_call_tool" in heard[1]
    assert "forge_compose_song" in heard[1]
    assert "swing" in heard[1]  # an argument of it
    assert [a["tool"] for a in actions(message)] == ["forge_open_tools", "forge_list_media"]


async def test_opening_what_does_not_exist_says_what_does(window: Window, vendor: Vendor) -> None:
    await connect(window, vendor, "chatgpt")
    heard: list[str] = []

    def brain(_i: str, request: str, done: int) -> Say:
        heard.append(request)
        steps = [("forge_open_tools", {"tools": ["forge_magic"]}), ("forge_open_tools", {})]
        return Say("", [steps[done]]) if done < 2 else Say("Finished.")

    vendor.brain = brain
    message = (await window.talk("Uma espada", "chatgpt"))["messages"][1]
    assert text_of(message) == "Finished."
    assert "There is no tool 'forge_magic'" in heard[1]
    assert "Name a kit or a tool" in heard[2]


# --- a tool that was not offered ------------------------------------------------------------------


async def test_a_tool_that_exists_works_without_being_offered(
    window: Window, program: ClaudeProgram
) -> None:
    program.steps({"calls": [("forge_list_media", {})]}, {"text": "Finished."})
    message = (await window.talk("Uma espada", "claude"))["messages"][1]
    assert "forge_list_media" not in program.saw("tools")
    assert [a["tool"] for a in actions(message)] == ["forge_list_media"]


async def test_but_never_beyond_the_role(window: Window, program: ClaudeProgram) -> None:
    await window.prefer(team={"planner": "claude", "builder": "claude", "reviewer": None})
    program.steps(
        {"calls": [("forge_create_sound", {}), ("forge_open_tools", {"kits": ["sound"]})]},
        {"text": "Finished."},
    )
    planner = (await window.talk("Um som", "team"))["messages"][1]
    assert planner["role"] == "planner"
    assert not actions(planner)
