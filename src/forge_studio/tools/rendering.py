"""Rendering tools."""

from __future__ import annotations

from forge_studio.context import AppContext
from forge_studio.models.common import ToolOutput
from forge_studio.models.render import RenderPreviewData, RenderPreviewInput
from forge_studio.tools.registry import ToolCallContext, ToolHints, forge_tool


@forge_tool(
    name="forge_render_preview",
    title="Render preview",
    group="rendering",
    what=(
        "Renders a PNG preview of the scene (or chosen objects) with an automatic studio camera and lights. "
        "Runs as a job; the project's own camera, lights and render settings are left untouched. "
        "Default engine is Cycles on CPU, which works on any machine; Workbench/Eevee need OpenGL."
    ),
    when="To look at your work after creating or moving objects. Not a final-quality render (fast, low samples by default).",
    returns="The image path (versioned, never overwritten), engine used, and measured image statistics (size, mean colour, whether it is non-blank).",
    input_model=RenderPreviewInput,
    data_model=RenderPreviewData,
    hints=ToolHints(),
    engine="procedural",
    requires_blender=True,
    example={"width": 640, "height": 480, "view": "iso"},
)
async def render_preview(
    app: AppContext, params: RenderPreviewInput, ctx: ToolCallContext
) -> ToolOutput[RenderPreviewData]:
    data, record, artifacts, warnings = await app.render.preview(params, ctx.report)
    if data.path:
        summary = (
            f"Rendered preview {data.path} ({data.image.width}x{data.image.height}, {data.engine})."
            if data.image
            else f"Rendered preview {data.path}."
        )
        if data.image and data.image.nonblank is False:
            warnings = [
                *warnings,
                "The rendered image looks blank; check the scene has visible geometry.",
            ]
    else:
        summary = (
            f"Render job {record.id} is {record.state.value}; poll it with forge_get_job_status."
        )
    return ToolOutput(
        summary=summary, data=data, warnings=warnings, artifacts=artifacts, job_id=record.id,
        next_steps=["forge_export_asset", "forge_transform_object"] if data.path else ["forge_get_job_status", "forge_cancel_job"],
    )  # fmt: skip
