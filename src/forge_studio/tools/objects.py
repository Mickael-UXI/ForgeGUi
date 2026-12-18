"""Object creation, transform and deletion tools."""

from __future__ import annotations

from forge_studio.context import AppContext
from forge_studio.models.common import ToolOutput
from forge_studio.models.objects import (
    CreateObjectData,
    CreateObjectInput,
    DeleteData,
    DeleteInput,
    TransformData,
    TransformInput,
)
from forge_studio.tools.registry import ToolCallContext, ToolHints, forge_tool


@forge_tool(
    name="forge_create_3d_object",
    title="Create 3D object",
    group="modeling",
    what=(
        "Creates one primitive in the live Blender scene: cube, uv_sphere, ico_sphere, cylinder, cone, "
        "torus, plane, capsule, text, curve_ring or curve_helix. Size is the final bounding box in metres; "
        "an optional colour creates a simple PBR material. Geometry is deterministic and scale is baked in "
        "(the object's transform stays 1,1,1)."
    ),
    when=(
        "Use for basic shapes and as building blocks. Not for complex assets (buildings, characters): "
        "those need the domain generators planned for later phases. Call once per object."
    ),
    returns="The final object name (Blender renames collisions), dimensions, triangle/vertex counts, materials, UV presence and a manifest that reproduces the object.",
    input_model=CreateObjectInput,
    data_model=CreateObjectData,
    hints=ToolHints(),
    engine="procedural",
    requires_blender=True,
    units=True,
    example={"primitive": "cube", "name": "RedCube", "dimensions": [1, 1, 1], "color": "red"},
)
async def create_3d_object(
    app: AppContext, params: CreateObjectInput, ctx: ToolCallContext
) -> ToolOutput[CreateObjectData]:
    data, warnings = await app.scene.create_object(params)
    obj = data.object
    return ToolOutput(
        summary=(
            f"Created {params.primitive.value} '{obj.name}' "
            f"({obj.tris} tris, {obj.dimensions_m[0]:g} x {obj.dimensions_m[1]:g} x {obj.dimensions_m[2]:g} m)."
        ),
        data=data,
        warnings=warnings,
        next_steps=[
            "forge_create_3d_object",
            "forge_transform_object",
            "forge_render_preview",
            "forge_export_asset",
        ],
    )


@forge_tool(
    name="forge_transform_object",
    title="Transform objects",
    group="modeling",
    what="Moves, rotates and/or scales existing objects, either to absolute values or relative to their current transform.",
    when="To position objects after creating them. Use exact names as returned by forge_create_3d_object. Not for editing geometry.",
    returns="The updated transform, dimensions and world bounds of every affected object.",
    input_model=TransformInput,
    data_model=TransformData,
    hints=ToolHints(),
    engine="procedural",
    requires_blender=True,
    units=True,
    example={"names": ["RedCube"], "location": [0, 0, 1]},
)
async def transform_object(
    app: AppContext, params: TransformInput, ctx: ToolCallContext
) -> ToolOutput[TransformData]:
    data = await app.scene.transform(params)
    names = ", ".join(o.name for o in data.objects[:5])
    return ToolOutput(
        summary=f"Transformed {len(data.objects)} object(s): {names}.",
        data=data,
        next_steps=["forge_render_preview", "forge_inspect_scene"],
    )


@forge_tool(
    name="forge_delete_object",
    title="Delete objects",
    group="modeling",
    what="Deletes objects (and mesh data nobody else uses) from the scene. A backup of the whole live scene is written to the project's backups/ folder first, and the action is audit-logged.",
    when="When an object is wrong or no longer needed. Use dry_run=true to preview. All names must exist or nothing is deleted.",
    returns="The deleted names, the backup path and how many orphan meshes were cleaned up.",
    input_model=DeleteInput,
    data_model=DeleteData,
    hints=ToolHints(destructive=True),
    engine="procedural",
    requires_blender=True,
    example={"names": ["RedCube"], "dry_run": True},
)
async def delete_object(
    app: AppContext, params: DeleteInput, ctx: ToolCallContext
) -> ToolOutput[DeleteData]:
    data = await app.scene.delete(params)
    verb = "Would delete" if data.dry_run else "Deleted"
    return ToolOutput(
        summary=f"{verb} {len(data.deleted)} object(s): {', '.join(data.deleted[:5])}.",
        data=data,
        next_steps=["forge_inspect_scene"],
    )
