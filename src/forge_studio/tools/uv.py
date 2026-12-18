"""UV tools: generate, inspect and manage UV maps."""

from __future__ import annotations

from forge_studio.context import AppContext
from forge_studio.models.common import ToolOutput
from forge_studio.models.uv import (
    GenerateUVData,
    GenerateUVInput,
    InspectUVData,
    InspectUVInput,
    ManageUVData,
    ManageUVInput,
    UVAction,
)
from forge_studio.tools.registry import ToolCallContext, ToolHints, forge_tool


@forge_tool(
    name="forge_generate_uv",
    title="Generate UV maps",
    group="uv",
    what=(
        "Creates or replaces a UV map with smart_project (automatic cuts by angle), seams_unwrap "
        "(cut along sharp edges or your own seams, then relax), or box / cylinder / sphere "
        "projection, then optionally equalises texel density and packs islands into the 0..1 "
        "square with a pixel margin. Seams are edges where the surface is cut open for flattening. "
        "The answer includes measured quality: overlap, stretch, texel density, island gaps. "
        "Procedural algorithms, no AI."
    ),
    when="Before applying textures or exporting to a game engine, and after geometry changes that invalidate UVs (booleans, extrudes). An existing map is only replaced with overwrite=true.",
    returns="Per object: the UV map name, island count, texel density in pixels per metre at texture_size, stretch, overlap, out-of-range and margin figures, plus warnings in plain language; and the snapshot id.",
    input_model=GenerateUVInput,
    data_model=GenerateUVData,
    hints=ToolHints(destructive=True),
    engine="procedural",
    requires_blender=True,
    units=True,
    example={"objects": ["Body"], "method": "smart_project", "texture_size": 2048, "margin_px": 8},
)  # fmt: skip
async def generate_uv(
    app: AppContext, params: GenerateUVInput, ctx: ToolCallContext
) -> ToolOutput[GenerateUVData]:
    data, warnings = await app.uv.generate(params)
    total = sum(r.metrics.islands for r in data.reports)
    names = ", ".join(r.object for r in data.reports[:5])
    return ToolOutput(
        summary=f"Generated UV map '{params.uv_map}' with {params.method.value} for {names}: {total} island(s).",
        data=data, warnings=warnings,
        next_steps=["forge_inspect_uv", "forge_bake_textures", "forge_render_preview", "forge_undo"],
    )  # fmt: skip


@forge_tool(
    name="forge_inspect_uv",
    title="Inspect UV maps",
    group="uv",
    what=(
        "Measures a UV map without changing anything: islands, UVs outside 0..1, collapsed or "
        "mirrored faces, island overlap, smallest gap between islands and distance to the border, "
        "texel density (pixels per metre of surface, area-weighted, with spread) and stretch "
        "(1 = undistorted). Lists every UV map on the object. Computed on the base mesh, not the "
        "modifier result."
    ),
    when="After forge_generate_uv, before baking or export, or to diagnose blurry or stretched textures on an imported model.",
    returns="Per object: all UV maps (active and render-active flagged) and numeric metrics for the chosen map, with capped lists of the worst face indices.",
    input_model=InspectUVInput,
    data_model=InspectUVData,
    hints=ToolHints(read_only=True, idempotent=True),
    engine="procedural",
    requires_blender=True,
    units=True,
    example={"objects": ["Body"], "texture_size": 2048, "margin_px": 8},
)  # fmt: skip
async def inspect_uv(
    app: AppContext, params: InspectUVInput, ctx: ToolCallContext
) -> ToolOutput[InspectUVData]:
    data, warnings = await app.uv.inspect(params)
    with_uv = [r for r in data.results if r.metrics is not None]
    problems = [
        r.object
        for r in with_uv
        if r.metrics is not None
        and (
            r.metrics.collapsed_faces.count
            or not r.metrics.out_of_range.within_0_1
            or (r.metrics.overlap.overlapping_faces or 0)
        )
    ]
    summary = f"Measured UVs of {len(with_uv)} of {len(data.results)} object(s)"
    summary += (
        f"; problems found on {', '.join(problems[:5])}."
        if problems
        else "; no overlaps, collapsed faces or out-of-range UVs."
    )
    return ToolOutput(
        summary=summary, data=data, warnings=warnings,
        next_steps=["forge_generate_uv", "forge_manage_uv_textures"],
    )  # fmt: skip


@forge_tool(
    name="forge_manage_uv_textures",
    title="Manage UV maps",
    group="uv",
    what=(
        "Lists, adds, duplicates, renames, removes and activates the UV maps (older Blender "
        "versions called them UV textures) of one mesh object. A mesh holds at most 8 maps. "
        "set_active chooses what is edited and shown; set_render chooses the map renderers and "
        "exporters use."
    ),
    when="To keep a second UV set (for example a lightmap), clean up extra maps before export (game profiles expect one), or switch which map is used.",
    returns="The object's UV maps after the change, with active and render-active flags, and the snapshot id for rename and remove.",
    input_model=ManageUVInput,
    data_model=ManageUVData,
    hints=ToolHints(destructive=True),
    engine="procedural",
    requires_blender=True,
    example={"object": "Body", "action": "duplicate", "name": "UVMap", "new_name": "Lightmap"},
)  # fmt: skip
async def manage_uv_textures(
    app: AppContext, params: ManageUVInput, ctx: ToolCallContext
) -> ToolOutput[ManageUVData]:
    data, warnings = await app.uv.manage(params)
    names = ", ".join(m.name for m in data.uv_maps) or "none"
    verb = "has" if params.action is UVAction.list else "now has"
    return ToolOutput(
        summary=f"'{data.object}' {verb} UV map(s): {names}.",
        data=data, warnings=warnings,
        next_steps=["forge_generate_uv", "forge_inspect_uv", "forge_undo"],
    )  # fmt: skip
