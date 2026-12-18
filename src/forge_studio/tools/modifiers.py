"""Modifier, boolean, bevel and subdivision tools."""

from __future__ import annotations

from forge_studio.context import AppContext
from forge_studio.models.common import ToolOutput
from forge_studio.models.modeling import (
    ApplyModifierInput,
    BevelData,
    BevelInput,
    BooleanData,
    BooleanInput,
    ModifierAction,
    ModifierData,
    SubdivideInput,
)
from forge_studio.tools.registry import ToolCallContext, ToolHints, forge_tool


def _tri_delta(data: ModifierData) -> str:
    if data.before and data.after:
        return f" ({data.before.tris} -> {data.after.tris} triangles)"
    return ""


@forge_tool(
    name="forge_apply_modifier",
    title="Add, apply or manage a modifier",
    group="modeling",
    what=(
        "Manages an object's modifier stack with typed settings per modifier: bevel, subdivision, "
        "mirror, array, solidify, weld, decimate, triangulate and (voxel) remesh. 'add' creates a "
        "modifier and bakes it into the mesh by default (apply=false keeps it live and "
        "non-destructive); 'apply', 'remove', 'move', 'visibility' and 'list' manage existing ones. "
        "Triangle growth is checked against the configured limit before and after."
    ),
    when=(
        "For general modifier work. For the common cases prefer forge_bevel_edges, forge_subdivide "
        "and forge_boolean_operation. Not for displacement or shrinkwrap (not supported yet)."
    ),
    returns="The object, its modifier stack, which modifier was baked, triangle counts before and after, and the automatic snapshot id (forge_undo).",
    input_model=ApplyModifierInput,
    data_model=ModifierData,
    hints=ToolHints(destructive=True),
    engine="procedural",
    requires_blender=True,
    units=True,
    example={
        "object": "Body",
        "action": "add",
        "modifier": {"type": "solidify", "thickness": 0.05},
    },
)
async def apply_modifier(
    app: AppContext, params: ApplyModifierInput, ctx: ToolCallContext
) -> ToolOutput[ModifierData]:
    data, warnings = await app.modeling.apply_modifier(params)
    if params.action is ModifierAction.list:
        summary = f"'{data.object.name}' has {len(data.modifiers)} modifier(s)."
    elif data.applied:
        summary = f"Applied modifier '{data.applied}' to '{data.object.name}'{_tri_delta(data)}."
    else:
        summary = f"{params.action.value} done on '{data.object.name}'; stack has {len(data.modifiers)} modifier(s)."
    return ToolOutput(
        summary=summary, data=data, warnings=warnings,
        next_steps=["forge_inspect_asset", "forge_render_preview", "forge_undo"],
    )  # fmt: skip


@forge_tool(
    name="forge_boolean_operation",
    title="Boolean (cut, merge or intersect)",
    group="modeling",
    what=(
        "Combines a target mesh with one or more cutter meshes: difference cuts holes and slots, "
        "union merges, intersect keeps the shared volume. The exact solver is used by default and "
        "the result is checked for being empty and watertight. Cutters are deleted afterwards by "
        "default (or hidden/kept)."
    ),
    when=(
        "For cutouts, windows, vents, screw holes and merging solids. Both operands should be "
        "closed meshes; run forge_cleanup_mesh with fill_holes first if a warning says otherwise. "
        "The cutter's position in the scene decides where the cut happens."
    ),
    returns="The edited target, triangle counts before and after, whether the result is watertight, what happened to each cutter and the snapshot id.",
    input_model=BooleanInput,
    data_model=BooleanData,
    hints=ToolHints(destructive=True),
    engine="procedural",
    requires_blender=True,
    units=True,
    example={"target": "Body", "cutters": ["Hole"], "operation": "difference"},
)
async def boolean_operation(
    app: AppContext, params: BooleanInput, ctx: ToolCallContext
) -> ToolOutput[BooleanData]:
    data, warnings = await app.modeling.boolean(params)
    if data.applied and data.watertight is False:
        warnings = [
            *warnings,
            f"The result is not watertight ({data.non_manifold_edges} open edges). Run "
            "forge_cleanup_mesh with fill_holes=true, or retry with another solver.",
        ]
    before = data.before.tris if data.before else "?"
    after = data.after.tris if data.after else "?"
    return ToolOutput(
        summary=f"{data.operation.capitalize()} on '{data.object.name}' with {len(data.cutters)} cutter(s): {before} -> {after} triangles.",
        data=data, warnings=warnings,
        next_steps=["forge_cleanup_mesh", "forge_render_preview", "forge_undo"],
    )  # fmt: skip


@forge_tool(
    name="forge_bevel_edges",
    title="Bevel edges",
    group="modeling",
    what=(
        "Rounds or chamfers edges with a bevel modifier: edges sharper than an angle (default), "
        "every edge, or only weighted edges. Width is in metres; segments control roundness. "
        "Baked into the mesh by default."
    ),
    when="To remove razor-sharp CG edges from hard-surface props so they catch light. Run before boolean cutouts only if you want the cut edges left sharp; bevel after for rounded cut edges.",
    returns="Per object: triangle counts before and after, the modifier stack and the snapshot id.",
    input_model=BevelInput,
    data_model=BevelData,
    hints=ToolHints(destructive=True),
    engine="procedural",
    requires_blender=True,
    units=True,
    example={"objects": ["Body"], "width": 0.02, "segments": 3},
)
async def bevel_edges(
    app: AppContext, params: BevelInput, ctx: ToolCallContext
) -> ToolOutput[BevelData]:
    data, warnings = await app.modeling.bevel(params)
    names = ", ".join(item.object.name for item in data.objects[:5])
    return ToolOutput(
        summary=f"Beveled {len(data.objects)} object(s): {names} ({params.width:g} m, {params.segments} segments).",
        data=data, warnings=warnings,
        next_steps=["forge_set_shading", "forge_render_preview", "forge_undo"],
    )  # fmt: skip


@forge_tool(
    name="forge_subdivide",
    title="Subdivide",
    group="modeling",
    what="Adds geometry with a subdivision surface: 'smooth' (Catmull-Clark) rounds the shape, 'simple' only splits faces. 1-4 levels; each multiplies the faces by about 4, and the triangle limit is checked first.",
    when="To smooth organic shapes or to add resolution before displacement or detail work. Not for reducing detail (use forge_apply_modifier with a decimate modifier).",
    returns="Triangle counts before and after, the modifier stack and the snapshot id.",
    input_model=SubdivideInput,
    data_model=ModifierData,
    hints=ToolHints(destructive=True),
    engine="procedural",
    requires_blender=True,
    example={"object": "Body", "levels": 2},
)
async def subdivide(
    app: AppContext, params: SubdivideInput, ctx: ToolCallContext
) -> ToolOutput[ModifierData]:
    data, warnings = await app.modeling.subdivide(params)
    return ToolOutput(
        summary=f"Subdivided '{data.object.name}' x{params.levels}{_tri_delta(data)}.",
        data=data, warnings=warnings,
        next_steps=["forge_set_shading", "forge_render_preview", "forge_undo"],
    )  # fmt: skip
