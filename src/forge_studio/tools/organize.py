"""Duplicate, join and separate objects."""

from __future__ import annotations

from forge_studio.context import AppContext
from forge_studio.models.common import ToolOutput
from forge_studio.models.modeling import (
    DuplicateData,
    DuplicateInput,
    JoinData,
    JoinInput,
    SeparateData,
    SeparateInput,
)
from forge_studio.tools.registry import ToolCallContext, ToolHints, forge_tool


@forge_tool(
    name="forge_duplicate_object",
    title="Duplicate objects",
    group="modeling",
    what="Copies mesh objects, optionally several times with a world offset between copies (rows of bolts, fence posts). Copies get their own mesh data unless linked=true, and the final names are returned.",
    when="To repeat a part. For a regular line of copies a modifier (forge_apply_modifier, type array) is cheaper. Children are not copied.",
    returns="The final names of the new objects and their details.",
    input_model=DuplicateInput,
    data_model=DuplicateData,
    hints=ToolHints(),
    engine="procedural",
    requires_blender=True,
    units=True,
    example={"names": ["Bolt"], "count": 3, "offset": [0.2, 0, 0]},
)
async def duplicate_object(
    app: AppContext, params: DuplicateInput, ctx: ToolCallContext
) -> ToolOutput[DuplicateData]:
    data, warnings = await app.modeling.duplicate(params)
    return ToolOutput(
        summary=f"Created {len(data.created)} copy(ies): {', '.join(data.created[:5])}.",
        data=data, warnings=warnings, next_steps=["forge_transform_object", "forge_join_objects"],
    )  # fmt: skip


@forge_tool(
    name="forge_join_objects",
    title="Join objects",
    group="modeling",
    what="Merges several mesh objects into one (materials and UV maps are combined). The target keeps its name and origin; the others disappear.",
    when="To make one exportable mesh from parts, or before a boolean that needs a single cutter. Joining does not weld overlapping parts: use forge_boolean_operation with union for that.",
    returns="The merged object, which objects were joined and the snapshot id.",
    input_model=JoinInput,
    data_model=JoinData,
    hints=ToolHints(destructive=True),
    engine="procedural",
    requires_blender=True,
    example={"names": ["Body", "Handle"], "target": "Body", "name": "Mug"},
)
async def join_objects(
    app: AppContext, params: JoinInput, ctx: ToolCallContext
) -> ToolOutput[JoinData]:
    data, warnings = await app.modeling.join(params)
    return ToolOutput(
        summary=f"Joined {len(data.joined) + 1} objects into '{data.object.name}' ({data.object.tris} triangles).",
        data=data, warnings=warnings,
        next_steps=["forge_cleanup_mesh", "forge_set_pivot", "forge_undo"],
    )  # fmt: skip


@forge_tool(
    name="forge_separate_objects",
    title="Separate objects",
    group="modeling",
    what="Splits one mesh into several objects, one per disconnected piece (loose parts) or one per material slot. The biggest part keeps the original name; others are named '<name>.partNNN'. At most 64 parts per call.",
    when="To pull apart an imported or joined mesh, or to export parts individually. Run forge_cleanup_mesh first when stray fragments would create hundreds of parts.",
    returns="The resulting object names and details, and the snapshot id.",
    input_model=SeparateInput,
    data_model=SeparateData,
    hints=ToolHints(destructive=True),
    engine="procedural",
    requires_blender=True,
    example={"object": "Joined", "by": "loose"},
)
async def separate_objects(
    app: AppContext, params: SeparateInput, ctx: ToolCallContext
) -> ToolOutput[SeparateData]:
    data, warnings = await app.modeling.separate(params)
    return ToolOutput(
        summary=f"Separated into {len(data.names)} object(s) by {data.by}.",
        data=data, warnings=warnings, next_steps=["forge_inspect_scene", "forge_undo"],
    )  # fmt: skip
