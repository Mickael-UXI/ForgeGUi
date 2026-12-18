"""MCP resources and prompts. Everything here describes features that exist today."""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from mcp.server.mcpserver import MCPServer

from forge_studio.errors import AssetNotFound, ForgeError, ProjectNotFound
from forge_studio.tools.registry import discover_tools

if TYPE_CHECKING:
    from forge_studio.context import AppContext

AppGetter = Callable[[], "AppContext"]

TOOL_GUIDE_URI = "forge://docs/tool-guide"


def _dump(value: Any) -> str:
    return json.dumps(value, indent=2, default=str)


def _forge_error_text(exc: ForgeError) -> str:
    return _dump({"error": exc.code, "message": exc.message, "hint": exc.hint})


def tool_guide_text() -> str:
    """Generated from the registry so it can never drift from the real tool list."""
    lines = [
        "# Forge Studio MCP: tool guide",
        "",
        "Typical flow: forge_create_project -> forge_create_3d_object (repeat) -> forge_transform_object "
        "-> forge_render_preview -> forge_export_asset.",
        "Units are metres, Z-up, angles in degrees. Object names may be changed by Blender: always use "
        "the names a tool returns. Long operations return a job_id; poll with forge_get_job_status.",
        "All geometry here is procedural (no AI generation). Files are never overwritten: repeats get _v002 suffixes.",
        "",
    ]
    for tool in discover_tools():
        first_line = tool.description.splitlines()[0]
        lines.append(f"- `{tool.name}` ({tool.group}): {first_line}")
    return "\n".join(lines)


def register_resources(server: MCPServer[Any], get_app: AppGetter) -> None:
    @server.resource(
        "forge://projects",
        name="projects",
        mime_type="application/json",
        description="All non-archived Forge Studio projects.",
    )
    def projects() -> str:
        app = get_app()
        return _dump([p.model_dump(mode="json") for p in app.store.list_projects()])

    @server.resource(
        "forge://project/{project_id}/assets",
        name="project-assets",
        mime_type="application/json",
        description="Assets registered in one project.",
    )
    def project_assets(project_id: str) -> str:
        app = get_app()
        project = app.store.get_project(project_id)
        if project is None:
            return _forge_error_text(ProjectNotFound(f"No project {project_id!r}."))
        return _dump([a.model_dump(mode="json") for a in app.store.list_assets(project.id)])

    @server.resource(
        "forge://asset/{asset_id}",
        name="asset",
        mime_type="application/json",
        description="One asset record with its export history.",
    )
    def asset(asset_id: str) -> str:
        app = get_app()
        record = app.store.get_asset(asset_id)
        if record is None:
            return _forge_error_text(AssetNotFound(f"No asset {asset_id!r}."))
        return _dump(record.model_dump(mode="json"))

    @server.resource(
        TOOL_GUIDE_URI,
        name="tool-guide",
        mime_type="text/markdown",
        description="Short guide to the available tools and the usual workflow.",
    )
    def tool_guide() -> str:
        return tool_guide_text()


def register_prompts(server: MCPServer[Any]) -> None:
    @server.prompt(
        name="forge_build_simple_scene",
        title="Build a simple scene",
        description="Create a few primitives, preview them and export a GLB.",
    )
    def build_simple_scene(description: str) -> str:
        return (
            f"Build this scene with Forge Studio tools: {description}\n\n"
            "Steps: 1) forge_create_project. 2) forge_create_3d_object once per shape, with sizes in metres "
            "and colours. 3) forge_transform_object to place them. 4) forge_render_preview and check the "
            "image statistics say it is not blank. 5) forge_export_asset with format glb and report the "
            "triangle count and whether the re-import check passed. Use the exact object names the tools return."
        )

    @server.prompt(
        name="forge_review_scene",
        title="Review the current scene",
        description="Inspect the live scene and report counts and obvious problems.",
    )
    def review_scene() -> str:
        return (
            "Call forge_inspect_scene, then summarise: object names, total triangles, materials, which "
            "meshes lack UVs, and the overall size in metres. Only report what the tool returned."
        )
