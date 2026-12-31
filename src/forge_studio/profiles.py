"""Tool profiles: which tools a client is shown.

Many AI clients get slower and choose worse when they are handed dozens of tools. A profile lists
the few that fit a kind of work; nothing is lost, because ``forge_search_tools`` finds every other
tool and ``forge_call_tool`` runs it. Names are the only thing stored here, so a tool is still
described once, in its registration.
"""

from __future__ import annotations

from dataclasses import dataclass

from forge_studio.tools.registry import ToolDefinition, discover_tools

DISPATCHER = "forge_call_tool"  # only useful when something is hidden

META = (
    "forge_describe_capabilities", "forge_search_tools", "forge_explain_tool",
    "forge_recommend_pipeline", "forge_get_workspace_state", DISPATCHER,
)  # fmt: skip
CORE = (
    *META,
    "forge_server_info", "forge_check_blender",
    "forge_create_project", "forge_open_project", "forge_list_projects", "forge_save_project",
    "forge_undo",
    "forge_create_3d_object", "forge_transform_object", "forge_duplicate_object",
    "forge_delete_object",
    "forge_create_pbr_material", "forge_apply_material",
    "forge_inspect_scene", "forge_render_preview", "forge_validate_asset", "forge_export_asset",
    "forge_get_job_status", "forge_cancel_job",
)  # fmt: skip
MODELING = (
    *CORE,
    "forge_build_model", "forge_import_model",
    "forge_apply_modifier", "forge_boolean_operation", "forge_bevel_edges", "forge_subdivide",
    "forge_edit_mesh", "forge_cleanup_mesh", "forge_set_shading", "forge_set_pivot",
    "forge_apply_transforms", "forge_join_objects", "forge_separate_objects",
    "forge_inspect_mesh", "forge_generate_uv",
    "forge_snapshot", "forge_list_snapshots", "forge_restore_snapshot",
)  # fmt: skip
GAME = (
    *MODELING,
    "forge_inspect_uv", "forge_manage_uv_textures",
    "forge_create_procedural_material", "forge_assign_texture", "forge_set_texture_resolution",
    "forge_inspect_material", "forge_bake_textures",
    "forge_validate_scale", "forge_qc_report",
    "forge_create_character", "forge_add_rig", "forge_animate_character", "forge_animate_object",
    "forge_export_roblox_clips",
    "forge_set_keyframes", "forge_list_animations", "forge_manage_animation",
    "forge_create_prop", "forge_create_creature", "forge_build_creature", "forge_create_block_prop",
    "forge_create_game_map", "forge_create_game_starter",
    "forge_create_sound", "forge_create_ambience", "forge_create_music", "forge_compose_song",
    "forge_create_sprite", "forge_create_vfx", "forge_create_ui_kit", "forge_create_ui_screen",
    "forge_create_thumbnail", "forge_render_video", "forge_edit_video", "forge_list_media",
)  # fmt: skip
SCENE = (
    *CORE,
    "forge_create_procedural_material", "forge_inspect_material", "forge_render_material_preview",
    "forge_material_library_list", "forge_material_library_load", "forge_material_library_save",
    "forge_set_pivot", "forge_join_objects", "forge_separate_objects",
    "forge_list_assets", "forge_inspect_asset", "forge_validate_scale",
    "forge_snapshot", "forge_list_snapshots", "forge_restore_snapshot",
    "forge_create_game_map", "forge_create_game_starter", "forge_create_map",
    "forge_create_terrain", "forge_scatter_objects",
    "forge_create_prop", "forge_create_block_prop", "forge_create_creature", "forge_import_model",
    "forge_create_character", "forge_animate_character", "forge_animate_object",
    "forge_list_animations", "forge_render_video",
)  # fmt: skip


@dataclass(frozen=True)
class Profile:
    name: str
    summary: str
    tools: frozenset[str] | None  # None: every tool except the dispatcher

    def allows(self, tool: str) -> bool:
        return tool != DISPATCHER if self.tools is None else tool in self.tools


PROFILES: dict[str, Profile] = {
    p.name: p
    for p in (
        Profile("core", "Create, place, colour, check and export simple objects.", frozenset(CORE)),
        Profile("modeling", "Core plus mesh editing, modifiers and booleans.", frozenset(MODELING)),
        Profile("game", "Modeling plus textures, characters, animation, sound, 2D, covers and videos.", frozenset(GAME)),
        Profile("scene", "Core plus materials, maps and tools to arrange many objects.",
                frozenset(SCENE)),
        Profile("full", "Every tool.", None),
    )
}  # fmt: skip


def tools_in(profile: str) -> list[ToolDefinition]:
    chosen = PROFILES[profile]
    return [tool for tool in discover_tools() if chosen.allows(tool.name)]


def profiles_with(tool: str) -> list[str]:
    return [p.name for p in PROFILES.values() if p.allows(tool)]
