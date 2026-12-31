"""Conventions every tool must follow (spec section 7). New tools are checked automatically."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from forge_studio.tools import registry
from forge_studio.tools.registry import ToolDefinition, discover_tools

TOOLS = discover_tools()
NAMES = {t.name for t in TOOLS}
TOOLS_DIR = Path(registry.__file__).parent

EXPECTED_PHASE1_TOOLS = {
    "forge_server_info", "forge_check_blender",
    "forge_create_project", "forge_open_project", "forge_save_project", "forge_list_projects",
    "forge_list_assets", "forge_get_asset",
    "forge_create_3d_object", "forge_transform_object", "forge_delete_object",
    "forge_inspect_scene", "forge_inspect_asset",
    "forge_render_preview", "forge_export_asset",
    "forge_get_job_status", "forge_list_jobs", "forge_cancel_job",
}  # fmt: skip


# The spec's tool catalog names these explicitly; every other tool is forge_<verb>_<noun>.
SPEC_SINGLE_WORD_NAMES = {"forge_snapshot", "forge_undo", "forge_subdivide"}

# Extended slice by slice during Phase 2; docs/SUPPORT_MATRIX.md lists the same tools.
EXPECTED_PHASE2_TOOLS = {
    "forge_snapshot", "forge_list_snapshots", "forge_restore_snapshot", "forge_undo",
    "forge_apply_modifier", "forge_boolean_operation", "forge_bevel_edges", "forge_subdivide",
    "forge_edit_mesh", "forge_cleanup_mesh", "forge_set_shading", "forge_set_pivot",
    "forge_apply_transforms", "forge_duplicate_object", "forge_join_objects",
    "forge_separate_objects", "forge_generate_uv", "forge_inspect_uv", "forge_manage_uv_textures",
    "forge_create_pbr_material", "forge_create_procedural_material", "forge_apply_material",
    "forge_assign_texture", "forge_inspect_material", "forge_set_texture_resolution",
    "forge_render_material_preview", "forge_material_library_save",
    "forge_material_library_list", "forge_material_library_load", "forge_bake_textures",
    "forge_inspect_mesh", "forge_validate_asset", "forge_qc_report", "forge_validate_scale",
}  # fmt: skip


EXPECTED_CREATION_TOOLS = {
    "forge_create_character", "forge_add_rig", "forge_animate_character", "forge_animate_object",
    "forge_set_keyframes", "forge_list_animations", "forge_manage_animation",
    "forge_create_prop", "forge_create_terrain", "forge_scatter_objects", "forge_create_map",
    "forge_create_game_map", "forge_create_game_starter",
    "forge_create_sound", "forge_create_ambience", "forge_create_music", "forge_compose_song",
    "forge_create_sprite", "forge_create_vfx", "forge_create_ui_kit", "forge_create_ui_screen",
    "forge_create_thumbnail", "forge_render_video", "forge_edit_video", "forge_list_media",
    "forge_build_model", "forge_export_roblox_clips",
    "forge_create_creature", "forge_build_creature", "forge_create_block_prop",
    "forge_import_model",
}  # fmt: skip
EXPECTED_META_TOOLS = {
    "forge_describe_capabilities", "forge_search_tools", "forge_explain_tool",
    "forge_recommend_pipeline", "forge_get_workspace_state", "forge_call_tool",
}  # fmt: skip


def test_tool_set_is_exactly_what_the_docs_promise() -> None:
    assert NAMES == (
        EXPECTED_PHASE1_TOOLS
        | EXPECTED_PHASE2_TOOLS
        | EXPECTED_META_TOOLS
        | EXPECTED_CREATION_TOOLS
    )


@pytest.mark.parametrize("tool", TOOLS, ids=lambda t: t.name)
def test_naming_and_description_convention(tool: ToolDefinition) -> None:
    if tool.name not in SPEC_SINGLE_WORD_NAMES:
        assert re.fullmatch(r"forge_[a-z]+(_[a-z0-9]+)+", tool.name), tool.name
    for marker in ("Engine:", "When to use:", "Returns:"):
        assert marker in tool.description, f"{tool.name}: description lacks '{marker}'"
    assert len(tool.description) > 120
    assert (
        "procedural" in tool.description.lower() or "no 3d generation" in tool.description.lower()
    )


@pytest.mark.parametrize("tool", TOOLS, ids=lambda t: t.name)
def test_input_models_forbid_unknown_fields(tool: ToolDefinition) -> None:
    schema = tool.input_model.model_json_schema()
    assert schema.get("additionalProperties") is False, f"{tool.name} must set extra='forbid'"
    for name, prop in schema.get("properties", {}).items():
        assert prop.get("description") or "$ref" in prop or "allOf" in prop, (
            f"{tool.name}.{name} undocumented"
        )


@pytest.mark.parametrize("tool", TOOLS, ids=lambda t: t.name)
def test_annotations_are_coherent(tool: ToolDefinition) -> None:
    hints = tool.hints
    if hints.read_only:
        assert not hints.destructive, "a read-only tool cannot be destructive"
    assert not hints.open_world, "the core makes no outbound network calls"


def test_read_only_set_is_the_inspection_surface() -> None:
    read_only = {t.name for t in TOOLS if t.hints.read_only}
    assert {
        "forge_server_info",
        "forge_inspect_scene",
        "forge_get_job_status",
        "forge_list_jobs",
    } <= read_only
    assert not {"forge_create_3d_object", "forge_export_asset", "forge_delete_object"} & read_only


def test_destructive_tools_are_flagged() -> None:
    destructive = {t.name for t in TOOLS if t.hints.destructive}
    assert {"forge_delete_object", "forge_cancel_job"} <= destructive


def test_every_tool_name_mentioned_in_source_exists() -> None:
    """`next_steps` and prose may only reference tools that are really registered."""
    pattern = re.compile(r"\bforge_[a-z][a-z0-9_]*\b")
    allowed_non_tools = {
        "forge_studio",
        "forge_tool",
        "forge_home",
        "forge_",
        "forge_worker",
        "forge_error",
    }
    for module in TOOLS_DIR.glob("*.py"):
        if module.name in {"registry.py", "runner.py", "__init__.py"}:
            continue
        for match in pattern.findall(module.read_text(encoding="utf-8")):
            if match in allowed_non_tools:
                continue
            assert match in NAMES, f"{module.name} mentions unknown tool {match!r}"


def test_no_tool_exposes_shell_exec_or_scripting() -> None:
    forbidden = re.compile(r"(shell|exec|eval|script|python|bpy|command|run_code)", re.I)
    for tool in TOOLS:
        assert not forbidden.search(tool.name), f"{tool.name} looks like an arbitrary-code tool"
        for field_name in tool.input_model.model_fields:
            assert not re.fullmatch(
                r"(code|script|command|cmd|shell|python|expression)", field_name
            ), f"{tool.name} has a code-like parameter {field_name!r}"


def test_examples_validate_against_the_input_model() -> None:
    for tool in TOOLS:  # no example means "call it with no arguments", which must work as well
        tool.input_model.model_validate(tool.example)


def test_examples_satisfy_the_published_json_schema() -> None:
    """MCP clients check arguments against the JSON Schema before the server sees them.

    A field that a validator accepts (for example '#RRGGBB' colours) but the schema forbids would
    work in tests and fail in every real client, so the examples are checked against the schema.
    """
    import jsonschema

    for tool in TOOLS:
        schema = tool.input_model.model_json_schema()
        try:
            jsonschema.validate(tool.example, schema)
        except jsonschema.ValidationError as exc:
            raise AssertionError(
                f"{tool.name}: example violates its own schema: {exc.message}"
            ) from exc


def test_duplicate_registration_is_rejected() -> None:
    from forge_studio.tools.registry import ToolHints, forge_tool

    existing = TOOLS[0]
    with pytest.raises(RuntimeError, match="duplicate"):
        forge_tool(
            name=existing.name, title="t", group="g", what="w", when="w", returns="r",
            input_model=existing.input_model, data_model=existing.data_model, hints=ToolHints(),
        )(existing.handler)  # fmt: skip


def test_names_must_use_the_forge_prefix() -> None:
    from forge_studio.tools.registry import ToolHints, forge_tool

    with pytest.raises(RuntimeError, match="forge_"):
        forge_tool(
            name="make_cube", title="t", group="g", what="w", when="w", returns="r",
            input_model=TOOLS[0].input_model, data_model=TOOLS[0].data_model, hints=ToolHints(),
        )(TOOLS[0].handler)  # fmt: skip
