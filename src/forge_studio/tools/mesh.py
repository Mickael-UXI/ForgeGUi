"""Mesh editing, cleanup, shading, pivot and transform tools."""

from __future__ import annotations

from forge_studio.context import AppContext
from forge_studio.models.common import ToolOutput
from forge_studio.models.modeling import (
    ApplyTransformsData,
    ApplyTransformsInput,
    CleanupData,
    CleanupInput,
    EditMeshData,
    EditMeshInput,
    PivotData,
    PivotInput,
    ShadingData,
    ShadingInput,
)
from forge_studio.tools.registry import ToolCallContext, ToolHints, forge_tool


@forge_tool(
    name="forge_edit_mesh",
    title="Edit mesh faces",
    group="modeling",
    what=(
        "Direct geometry edits on chosen faces: extrude_faces, inset_faces, delete_faces, "
        "move_faces, flip_normals, and bisect_plane (cut along a plane, optionally discarding one "
        "side and capping it). Faces are chosen by exactly one rule: all, a world direction "
        "('normal', e.g. [0,0,1] = top faces), explicit indices, or a world-space box. Distances "
        "are metres. Not supported yet: loop cuts, bridge, freehand knife."
    ),
    when="To shape a base mesh: raise a panel, recess a window, cut a model in half. For rounded edges use forge_bevel_edges, for holes through solids use forge_boolean_operation.",
    returns="The object, how many faces were selected, triangle counts before and after, and the snapshot id.",
    input_model=EditMeshInput,
    data_model=EditMeshData,
    hints=ToolHints(destructive=True),
    engine="procedural",
    requires_blender=True,
    units=True,
    example={
        "object": "Body", "operation": "extrude_faces", "selector": {"normal": [0, 0, 1]},
        "distance": 0.2,
    },
)  # fmt: skip
async def edit_mesh(
    app: AppContext, params: EditMeshInput, ctx: ToolCallContext
) -> ToolOutput[EditMeshData]:
    data, warnings = await app.modeling.edit_mesh(params)
    selected = data.details.get("selected_faces")
    scope = f" on {selected} face(s)" if selected is not None else ""
    return ToolOutput(
        summary=f"{params.operation.value} done{scope} of '{data.object.name}'.",
        data=data, warnings=warnings,
        next_steps=["forge_cleanup_mesh", "forge_render_preview", "forge_undo"],
    )  # fmt: skip


@forge_tool(
    name="forge_cleanup_mesh",
    title="Clean up mesh",
    group="modeling",
    what=(
        "Repairs common mesh defects and reports before/after measurements: merges duplicate "
        "vertices, deletes loose vertices and edges, removes zero-area faces, optionally fills "
        "holes (making the mesh watertight) and recalculates normals outward. dry_run=true only "
        "measures."
    ),
    when="After imports, booleans or manual edits, and before export. Run with dry_run first to see what is wrong. It cannot fix self-intersections or bad topology flow.",
    returns="Per object: defect counts before and after (duplicates, loose parts, zero-area faces, open edges, flipped normals), the steps taken and the snapshot id.",
    input_model=CleanupInput,
    data_model=CleanupData,
    hints=ToolHints(destructive=True),
    engine="procedural",
    requires_blender=True,
    units=True,
    example={"objects": ["Body"], "fill_holes": True, "dry_run": True},
)
async def cleanup_mesh(
    app: AppContext, params: CleanupInput, ctx: ToolCallContext
) -> ToolOutput[CleanupData]:
    data, warnings = await app.modeling.cleanup(params)
    open_edges = sum((r.after or r.before).get("boundary_edges", 0) for r in data.reports)
    verb = "Measured" if data.dry_run else "Cleaned"
    return ToolOutput(
        summary=f"{verb} {len(data.reports)} object(s); {open_edges} open edge(s) remain.",
        data=data, warnings=warnings,
        next_steps=["forge_inspect_asset", "forge_render_preview", "forge_undo"],
    )  # fmt: skip


@forge_tool(
    name="forge_set_shading",
    title="Set shading",
    group="modeling",
    what="Sets smooth, flat or smooth-by-angle shading. smooth_by_angle (default) smooths curved areas and keeps hard edges wherever faces meet at more than the angle; it is stored as sharp edges, which glTF and FBX exporters carry along.",
    when="After beveling or subdividing, and before export. Shading never changes geometry or triangle counts.",
    returns="Per object: smooth face count and number of hard edges.",
    input_model=ShadingInput,
    data_model=ShadingData,
    hints=ToolHints(idempotent=True),
    engine="procedural",
    requires_blender=True,
    example={"objects": ["Body"], "mode": "smooth_by_angle", "angle_deg": 35},
)
async def set_shading(
    app: AppContext, params: ShadingInput, ctx: ToolCallContext
) -> ToolOutput[ShadingData]:
    data, warnings = await app.modeling.shading(params)
    return ToolOutput(
        summary=f"Set {data.mode} shading on {len(data.results)} object(s).",
        data=data, warnings=warnings, next_steps=["forge_render_preview", "forge_export_asset"],
    )  # fmt: skip


@forge_tool(
    name="forge_set_pivot",
    title="Set pivot (origin)",
    group="modeling",
    what="Moves an object's origin without moving its geometry: to the bottom-centre (default; ideal for props that stand on the ground), top-centre, centre of the bounds, the vertex centroid, the world origin or an explicit world location. Children keep their world position.",
    when="Before export so engines place and rotate the asset sensibly. Objects with shape keys are refused.",
    returns="The new world position of each origin and the updated objects.",
    input_model=PivotInput,
    data_model=PivotData,
    hints=ToolHints(destructive=True),
    engine="procedural",
    requires_blender=True,
    units=True,
    example={"objects": ["Body"], "mode": "bottom"},
)
async def set_pivot(
    app: AppContext, params: PivotInput, ctx: ToolCallContext
) -> ToolOutput[PivotData]:
    data, warnings = await app.modeling.set_pivot(params)
    return ToolOutput(
        summary=f"Moved the origin of {len(data.pivots)} object(s) to '{data.mode}'.",
        data=data, warnings=warnings, next_steps=["forge_inspect_asset", "forge_export_asset"],
    )  # fmt: skip


@forge_tool(
    name="forge_apply_transforms",
    title="Apply transforms",
    group="modeling",
    what="Bakes rotation and scale (and optionally location) into the mesh so the object's transform reads 0 / 0 / 1. Mirrored (negative-scale) objects are flipped so normals stay outward, and children keep their world position.",
    when="Before export, before modifiers with metric sizes (bevel width, solidify thickness) and before forge_edit_mesh on a scaled object. Unapplied scale is a common cause of wrong sizes in game engines.",
    returns="The updated objects (scale 1,1,1 after applying scale) and which components were baked.",
    input_model=ApplyTransformsInput,
    data_model=ApplyTransformsData,
    hints=ToolHints(destructive=True),
    engine="procedural",
    requires_blender=True,
    example={"objects": ["Body"]},
)
async def apply_transforms(
    app: AppContext, params: ApplyTransformsInput, ctx: ToolCallContext
) -> ToolOutput[ApplyTransformsData]:
    data, warnings = await app.modeling.apply_transforms(params)
    baked = ", ".join(k for k, v in data.applied.items() if v)
    return ToolOutput(
        summary=f"Applied {baked} on {len(data.objects)} object(s).",
        data=data, warnings=warnings, next_steps=["forge_inspect_asset", "forge_undo"],
    )  # fmt: skip
