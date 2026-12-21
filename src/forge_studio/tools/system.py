"""System tools: server info and Blender health."""

from __future__ import annotations

import importlib.metadata
import platform
import sys
import time

from forge_studio import __version__
from forge_studio.context import AppContext
from forge_studio.models.common import ToolOutput
from forge_studio.models.system import (
    CheckBlenderData,
    CheckBlenderInput,
    ServerInfoData,
    ServerInfoInput,
)
from forge_studio.profiles import tools_in
from forge_studio.tools.registry import ToolCallContext, ToolHints, forge_tool

CONVENTIONS = {
    "units": "metres (Blender unit scale 1.0)",
    "up_axis": "Z in Blender; exports convert to Y-up by default (y_up=true)",
    "angles": "degrees in every tool",
    "colors": "sRGB '#RRGGBB'/'#RRGGBBAA' or a basic colour name",
    "paths": "absolute paths inside FORGE_HOME; files are never overwritten unless overwrite=true",
}


@forge_tool(
    name="forge_server_info",
    title="Server info",
    group="system",
    what="Reports the Forge Studio MCP version, environment, active project and the conventions (units, axes) every tool uses.",
    when="Call first in a new session to learn the setup, or to confirm which project is active. Not needed before every call.",
    returns="Version, Python/platform, MCP SDK version, FORGE_HOME, uptime, active project, tool count and conventions.",
    input_model=ServerInfoInput,
    data_model=ServerInfoData,
    hints=ToolHints(read_only=True, idempotent=True),
)
async def server_info(
    app: AppContext, params: ServerInfoInput, ctx: ToolCallContext
) -> ToolOutput[ServerInfoData]:
    active = app.projects.active
    data = ServerInfoData(
        name="forge-studio-mcp",
        version=__version__,
        python=sys.version.split()[0],
        platform=platform.platform(),
        mcp_sdk=importlib.metadata.version("mcp"),
        forge_home=str(app.home),
        uptime_s=round(time.time() - app.started_at, 1),
        db_schema_version=app.db_version,
        tool_count=len(tools_in(app.settings.tools.profile)),
        active_project=active.slug if active else None,
        blender_worker_running=app.backend.info().running,
        conventions=CONVENTIONS,
    )
    return ToolOutput(
        summary=f"Forge Studio MCP {__version__}; {data.tool_count} tools; active project: {data.active_project or 'none'}.",
        data=data,
        next_steps=["forge_check_blender", "forge_create_project", "forge_list_projects"],
    )


@forge_tool(
    name="forge_check_blender",
    title="Check Blender",
    group="system",
    what="Finds Blender (executable or bpy module), starts the headless worker and runs a real command through it to prove the whole chain works.",
    when="Use when something Blender-related fails, or once after installation. Not needed before ordinary modelling calls (the worker starts on demand).",
    returns="Where Blender was found, its version, whether it is inside the tested range (4.2+), worker health and the number of runtime commands.",
    input_model=CheckBlenderInput,
    data_model=CheckBlenderData,
    hints=ToolHints(read_only=True, idempotent=True),
    requires_blender=True,
)
async def check_blender(
    app: AppContext, params: CheckBlenderInput, ctx: ToolCallContext
) -> ToolOutput[CheckBlenderData]:
    data = await app.blender.check(params.start_worker)
    if not data.found:
        return ToolOutput(
            summary="Blender was not found. " + (data.notes[-1] if data.notes else ""),
            data=data,
            warnings=data.notes,
        )
    summary = f"Blender {data.detected_version or '?'} ({data.mode}) found via {data.source}"
    summary += "; worker is healthy." if data.worker and data.worker.get("responsive") else "."
    return ToolOutput(
        summary=summary,
        data=data,
        warnings=list(data.notes),
        next_steps=["forge_create_project", "forge_create_3d_object"],
    )
