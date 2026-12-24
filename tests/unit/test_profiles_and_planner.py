"""Tool profiles, the rule-based planner and the discovery tools (no Blender needed)."""

from __future__ import annotations

from collections.abc import AsyncIterator
from pathlib import Path
from typing import get_args

import pytest

from forge_studio.config import ToolsSettings
from forge_studio.context import AppContext
from forge_studio.planner import FORMATS, RULES, recommend
from forge_studio.profiles import DISPATCHER, META, PROFILES, profiles_with, tools_in
from forge_studio.tools.registry import ToolCallEvent, discover_tools
from tests.conftest import make_settings
from tests.helpers import call

NAMES = {t.name for t in discover_tools()}


@pytest.fixture
async def core_app(forge_home: Path) -> AsyncIterator[AppContext]:
    settings = make_settings(forge_home, tools={"profile": "core"}, blender={"path": "/no/blender"})
    context = AppContext(settings)
    yield context
    await context.aclose()


# ---- profiles ---------------------------------------------------------------------------


def test_the_setting_and_the_cli_offer_exactly_the_profiles_that_exist() -> None:
    from forge_studio.cli.commands.common import ToolProfile

    offered = get_args(ToolsSettings.model_fields["profile"].annotation)
    assert set(offered) == set(PROFILES) == {p.value for p in ToolProfile}


def test_profiles_only_name_real_tools_and_never_strand_the_client() -> None:
    for profile in PROFILES.values():
        if profile.tools is not None:
            assert profile.tools <= NAMES, profile.tools - NAMES
            assert set(META) <= profile.tools, "a short list must lead to the other tools"
    assert {t.name for t in tools_in("full")} == NAMES - {DISPATCHER}


def test_every_profile_can_finish_a_job() -> None:
    needed = {"forge_create_project", "forge_create_3d_object", "forge_render_preview",
              "forge_validate_asset", "forge_export_asset", "forge_get_job_status"}  # fmt: skip
    for name in PROFILES:
        assert needed <= {t.name for t in tools_in(name)}, name


def test_core_is_short() -> None:
    assert len(tools_in("core")) <= 25
    assert profiles_with("forge_inspect_uv") == ["game", "full"]


# ---- planner ----------------------------------------------------------------------------


def test_the_planner_only_recommends_real_tools() -> None:
    assert {rule.step.tool for rule in RULES} <= NAMES
    for note in FORMATS.values():
        assert "format=" in note


@pytest.mark.parametrize(
    ("goal", "expected", "absent"),
    [
        ("a red cube", ["forge_create_pbr_material", "forge_apply_material"],
         ["forge_boolean_operation", "forge_generate_uv"]),
        ("a wooden crate with rounded edges for Unity",
         ["forge_bevel_edges", "forge_generate_uv", "forge_create_procedural_material",
          "forge_apply_material", "forge_bake_textures"], ["forge_boolean_operation"]),
        ("a wall with a window hole", ["forge_boolean_operation"], ["forge_bake_textures"]),
        ("a map for a game to steal dragons on Roblox", ["forge_create_game_map"],
         ["forge_create_map", "forge_create_terrain"]),
        ("a map with an island", ["forge_create_map"], ["forge_create_game_map"]),
    ],
)  # fmt: skip
def test_plans_follow_the_words_in_a_sensible_order(
    goal: str, expected: list[str], absent: list[str]
) -> None:
    tools = [step.tool for step in recommend(goal).steps]
    assert tools[0] == "forge_create_project" and tools[-1] == "forge_export_asset"
    assert [t for t in tools if t in expected] == expected
    assert not set(absent) & set(tools)
    assert recommend(goal) == recommend(goal)


def test_the_planner_says_what_forge_cannot_do() -> None:
    plan = recommend("a knight with a voice, sculpted from a photo, for 3D printing")
    text = " ".join(plan.notes)
    assert "voices" in text and "sculpting" in text and "image" in text and "stl" in text
    assert "general plan" in recommend("something nice").notes[0]


# ---- discovery tools --------------------------------------------------------------------


async def test_search_finds_hidden_tools_and_says_they_are_hidden(core_app: AppContext) -> None:
    found = (await call(core_app, "forge_search_tools", query="cut a hole")).data.matches
    assert found[0].name == "forge_boolean_operation" and not found[0].listed
    assert DISPATCHER not in {m.name for m in found}
    assert not (await call(core_app, "forge_search_tools", query="zzz qqq")).data.matches


async def test_explain_gives_what_a_hidden_tool_needs(core_app: AppContext) -> None:
    told = await call(core_app, "forge_explain_tool", name="bevel-edges")
    assert told.data.name == "forge_bevel_edges"
    assert told.data.risk == "destructive" and told.data.example
    assert told.next_steps == ["forge_call_tool"]
    wrong = await call(core_app, "forge_explain_tool", name="forge_bevel_edge")
    assert wrong.error.code == "TOOL_NOT_FOUND"
    assert "forge_bevel_edges" in wrong.error.details["similar"]


async def test_capabilities_are_honest_without_blender(core_app: AppContext) -> None:
    told = await call(core_app, "forge_describe_capabilities")
    assert not told.data.blender_found and told.warnings
    assert not any(f.available for f in told.data.export_formats)
    assert told.data.tool_profile == "core"
    assert told.data.tools_listed < told.data.tools_total == len(NAMES)
    assert told.data.ai_providers == []


async def test_workspace_state_does_not_start_blender(core_app: AppContext) -> None:
    state = (await call(core_app, "forge_get_workspace_state")).data
    assert not state.blender_running and state.objects is None and state.active_project is None


async def test_call_tool_checks_what_a_direct_call_checks(core_app: AppContext) -> None:
    seen: list[ToolCallEvent] = []
    core_app.on_tool_call = seen.append
    listed = await call(core_app, DISPATCHER, name="forge_list_jobs")
    assert (
        listed.ok and listed.data.tool == "forge_list_jobs" and listed.data.result == {"jobs": []}
    )
    assert [e.tool for e in seen] == ["forge_list_jobs", DISPATCHER], "both are audited"

    async def code(name: str, arguments: dict[str, object], **more: bool) -> str:
        result = await call(core_app, DISPATCHER, name=name, arguments=arguments, **more)
        return str(result.error.code)

    assert await code("forge_list_jobs", {"bogus": 1}) == "VALIDATION_ERROR"
    assert await code(DISPATCHER, {"name": "forge_list_jobs"}) == "VALIDATION_ERROR"
    assert await code("forge_nothing", {}) == "TOOL_NOT_FOUND"
    gone = {"job_id": "01ARZ3NDEKTSV4RRFFQ69G5FAV"}
    assert await code("forge_cancel_job", gone) == "CONFIRMATION_REQUIRED"
    assert await code("forge_cancel_job", gone, confirm=True) == "JOB_NOT_FOUND"
