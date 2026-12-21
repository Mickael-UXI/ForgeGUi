"""Read-only inspection tools."""

from __future__ import annotations

from forge_studio.context import AppContext
from forge_studio.errors import AssetNotFound
from forge_studio.models.common import ToolOutput
from forge_studio.models.objects import InspectAssetInput, InspectData, InspectSceneInput
from forge_studio.tools.registry import ToolCallContext, ToolHints, forge_tool


@forge_tool(
    name="forge_inspect_scene",
    title="Inspect scene",
    group="inspection",
    what="Lists every object in the live Blender scene with type, transform, dimensions, triangle counts, materials and UV layers, plus scene totals, collections and overall world bounds.",
    when="To see what exists before editing, to get exact object names, or to check budgets (triangles) before exporting. Pages through very large scenes with limit/offset.",
    returns="Object summaries, totals (objects, meshes, verts, faces, tris), collections, materials and the scene's bounding box.",
    input_model=InspectSceneInput,
    data_model=InspectData,
    hints=ToolHints(read_only=True, idempotent=True),
    requires_blender=True,
    units=True,
)
async def inspect_scene(
    app: AppContext, params: InspectSceneInput, ctx: ToolCallContext
) -> ToolOutput[InspectData]:
    data = await app.scene.inspect_scene(params.limit, params.offset)
    t = data.totals
    return ToolOutput(
        summary=f"Scene has {t.objects} object(s), {t.tris} triangles, {t.verts} vertices.",
        data=data,
        warnings=[f"Result is paged: call again with offset={data.next_offset} for the rest."]
        if data.truncated
        else [],
        next_steps=["forge_create_3d_object", "forge_render_preview", "forge_export_asset"],
    )


@forge_tool(
    name="forge_inspect_asset",
    title="Inspect asset or objects",
    group="inspection",
    what="Detailed inspection of specific objects (by name) or of a registered asset (by id): world bounds, modifiers, vertex groups, UV layers and counts, plus the asset's export history.",
    when="To examine particular objects in depth, or to review an exported asset. For a whole-scene overview use forge_inspect_scene.",
    returns="Detailed object info and totals; for an asset also its record with exports and whichever of its objects still exist in the scene.",
    input_model=InspectAssetInput,
    data_model=InspectData,
    hints=ToolHints(read_only=True, idempotent=True),
    requires_blender=True,
    units=True,
    example={"names": ["Crate"]},
)
async def inspect_asset(
    app: AppContext, params: InspectAssetInput, ctx: ToolCallContext
) -> ToolOutput[InspectData]:
    if params.names is not None:
        data = await app.scene.inspect_objects(params.names)
        return ToolOutput(
            summary=f"Inspected {len(data.objects)} object(s), {data.totals.tris} triangles.",
            data=data,
        )
    assert params.asset_id is not None  # guaranteed by the model validator
    asset = app.store.get_asset(params.asset_id)
    if asset is None:
        raise AssetNotFound(
            f"No asset with id {params.asset_id}.", details={"asset_id": params.asset_id}
        )
    live = await app.scene.inspect_scene(2000, 0)
    wanted = set(asset.params.get("objects", []))
    objects = [o for o in live.objects if o.name in wanted]
    data = InspectData(
        objects=objects, asset=asset, totals=live.totals.model_copy(update={"objects": len(objects)}),
        bounds_world=live.bounds_world, project=live.project,
    )  # fmt: skip
    warnings = (
        []
        if objects
        else [
            "The asset's objects are no longer in the live scene; showing the stored record only."
        ]
    )
    return ToolOutput(
        summary=f"Asset '{asset.name}': {asset.tris} triangles at export, {len(asset.exports)} export(s).",
        data=data, warnings=warnings, next_steps=["forge_export_asset"],
    )  # fmt: skip
