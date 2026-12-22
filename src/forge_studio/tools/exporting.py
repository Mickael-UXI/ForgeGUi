"""Export tools."""

from __future__ import annotations

from forge_studio.context import AppContext
from forge_studio.models.common import ToolOutput
from forge_studio.models.exporting import ExportAssetData, ExportAssetInput
from forge_studio.tools.registry import ToolCallContext, ToolHints, forge_tool


@forge_tool(
    name="forge_export_asset",
    title="Export asset",
    group="export",
    what=(
        "Exports objects from the live scene to GLB, glTF, FBX, OBJ, STL or .blend, registers them as a project asset, "
        "and (by default) re-imports the file into Blender to prove triangle count, dimensions and material count match. "
        "Files are written into the project's assets/<id>/exports/ folder; an existing name gets a _v002 suffix instead of being overwritten."
    ),
    when="Skeletons and animation clips are written to glb, gltf and fbx (animations=false leaves the clips out). When the model is ready to hand to a game engine or another tool. GLB is the safest default. Engine-specific export profiles (Roblox/Unity/Unreal) and QC gates arrive in later phases; this tool applies no engine rules.",
    returns="Exported file paths with size and sha256, source geometry stats, the roundtrip verification report and the registered asset record.",
    input_model=ExportAssetInput,
    data_model=ExportAssetData,
    hints=ToolHints(),
    engine="procedural",
    requires_blender=True,
    units=True,
    example={"format": "glb", "name": "red_cube_and_sphere"},
)
async def export_asset(
    app: AppContext, params: ExportAssetInput, ctx: ToolCallContext
) -> ToolOutput[ExportAssetData]:
    data, record, artifacts, warnings = await app.exports.export(params, ctx.report)
    if data.asset is not None and data.files:
        rt = data.roundtrip
        verdict = (
            "verified by re-import"
            if rt and rt.verified and rt.ok
            else ("re-import MISMATCH" if rt and rt.verified else "not re-import verified")
        )
        summary = f"Exported {len(data.files)} file(s) as {data.format} for asset '{data.asset.name}' ({data.exported.get('tris')} tris; {verdict})."
    else:
        summary = (
            f"Export job {record.id} is {record.state.value}; poll it with forge_get_job_status."
        )
    return ToolOutput(
        summary=summary, data=data, warnings=warnings, artifacts=artifacts, job_id=record.id,
        next_steps=["forge_list_assets", "forge_get_asset"] if data.asset else ["forge_get_job_status", "forge_cancel_job"],
    )  # fmt: skip
