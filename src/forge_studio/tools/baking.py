"""Texture baking: diffuse, normal, AO, roughness, metallic, emission and curvature maps."""

from __future__ import annotations

from forge_studio.context import AppContext
from forge_studio.models.bake import BakeTexturesData, BakeTexturesInput
from forge_studio.models.common import ToolOutput
from forge_studio.tools.registry import ToolCallContext, ToolHints, forge_tool


@forge_tool(
    name="forge_bake_textures",
    title="Bake textures",
    group="materials",
    what=(
        "Bakes maps of one mesh object onto its UV map with Cycles on the CPU, one image file "
        "per map: diffuse (base colour, no lighting, correct for metals), normal (tangent "
        "space, OpenGL or DirectX), ao, roughness, metallic, emission and curvature. Give "
        "'sources' to bake a high-poly model's detail onto the low-poly object. Runs as a job, "
        "writes only new files into a fresh numbered folder under the project's textures/baked "
        "and leaves the scene exactly as it was. Every map is measured from the written file "
        "(per-channel mean, spread, coverage of the UV islands). Procedural ray tracing, no AI."
    ),
    when="After modeling and UV unwrapping, to turn materials or a high-poly model into texture files for export, or to get an AO or curvature map. Use dry_run first to check the UVs and sources.",
    returns="Per map: file path, format, colour space, size and measured statistics; the folder; UV checks (islands, overlaps, gaps) and warnings about problems that would spoil the bake.",
    input_model=BakeTexturesInput,
    data_model=BakeTexturesData,
    hints=ToolHints(),
    engine="procedural",
    requires_blender=True,
    units=True,
    example={"object": "Crate", "maps": ["diffuse", "normal", "ao"], "resolution": 1024},
)  # fmt: skip
async def bake_textures(
    app: AppContext, params: BakeTexturesInput, ctx: ToolCallContext
) -> ToolOutput[BakeTexturesData]:
    data, record, artifacts, warnings = await app.baking.bake(params, ctx.report)
    job_id = record.id if record is not None else None
    if data.dry_run:
        names = ", ".join(m.map for m in data.maps)
        summary = (
            f"Dry run: would bake {names} for '{data.object}' at {data.resolution}px "
            f"onto UV map '{data.uv_map}'; nothing was written."
        )
    elif data.maps:
        names = ", ".join(m.map for m in data.maps)
        summary = (
            f"Baked {len(data.maps)} map(s) ({names}) for '{data.object}' at "
            f"{data.resolution}px into {data.directory}."
        )
    else:
        state = record.state.value if record is not None else data.job_state
        summary = f"Bake job {job_id} is {state}; poll it with forge_get_job_status."
    follow = (
        ["forge_assign_texture", "forge_render_material_preview", "forge_inspect_material"]
        if data.maps and not data.dry_run
        else ["forge_bake_textures"]
        if data.dry_run
        else ["forge_get_job_status", "forge_cancel_job"]
    )
    return ToolOutput(
        summary=summary, data=data, warnings=warnings, artifacts=artifacts, job_id=job_id,
        next_steps=follow,
    )  # fmt: skip
