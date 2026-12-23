"""Import tool."""

from __future__ import annotations

from forge_studio.context import AppContext
from forge_studio.models.common import ToolOutput
from forge_studio.models.importing import ImportModelData, ImportModelInput
from forge_studio.tools.registry import ToolCallContext, ToolHints, forge_tool


@forge_tool(
    name="forge_import_model",
    title="Import a model",
    group="modeling",
    what="Brings a glb, gltf, fbx, obj, stl, ply or blend file into the scene, with its materials, pictures, skeletons and clips. Cameras and lights stay out, scripts in the file never run, and the pictures are packed into the project.",
    when="When the user attached a model or names a file, to change it, check it, take it as a measure or export it in another format. Look at size_m first: many files are in centimetres; then import again with height.",
    returns="Meshes, skeletons, clips, triangles, materials and the size in metres.",
    input_model=ImportModelInput,
    data_model=ImportModelData,
    hints=ToolHints(),
    engine="procedural",
    requires_blender=True,
    units=True,
    example={"path": "/home/me/forge/imports/castle.glb", "name": "Castle", "height": 12},
)
async def import_model(
    app: AppContext, params: ImportModelInput, ctx: ToolCallContext
) -> ToolOutput[ImportModelData]:
    data, warnings = await app.creation.imported(params)
    size = " x ".join(f"{v:.3g}" for v in data.size_m)
    more = f", {len(data.clips)} clip(s)" if data.clips else ""
    return ToolOutput(
        summary=f"Imported {data.object_count} object(s) with {data.tris} triangles{more}, {size} m.",
        data=data, warnings=warnings,
        next_steps=["forge_render_preview", "forge_validate_asset", "forge_transform_object"],
    )  # fmt: skip
