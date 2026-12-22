"""Shots of the scene and films put together from them."""

from __future__ import annotations

from forge_studio.context import AppContext
from forge_studio.models.common import ToolOutput
from forge_studio.models.video import EditVideoInput, RenderVideoInput, VideoData
from forge_studio.services.video_service import Answer
from forge_studio.tools.registry import ToolCallContext, ToolHints, forge_tool


def _output(answer: Answer, next_steps: list[str]) -> ToolOutput[VideoData]:
    data, record, artifacts, warnings = answer
    if data.file and data.video:
        v = data.video
        summary = f"Made the video '{data.file.name}': {v.seconds:g} s, {v.width}x{v.height}, {v.fps:g} frames a second."
        wrong = sum(f.level == "wrong" for f in data.findings)
        if data.findings:
            summary += f" {wrong} {'thing is' if wrong == 1 else 'things are'} wrong, {len(data.findings) - wrong} worth a look."
    else:
        summary = f"The job {record.id} is {record.state.value}; look again with forge_get_job_status."  # fmt: skip
        next_steps = ["forge_get_job_status", "forge_cancel_job"]
    return ToolOutput(
        summary=summary, data=data, artifacts=artifacts, warnings=warnings, job_id=record.id,
        next_steps=next_steps,
    )  # fmt: skip


@forge_tool(
    name="forge_render_video",
    title="Film a shot",
    group="media",
    what="Films the scene or some objects as an MP4: the camera goes around, closer, away, sideways, up, over a map, with a moving object, or shakes, while animation clips play. Eight kinds of light, wide, vertical or square. It is rendered frame by frame on the processor unless a graphics card is there, so it can take minutes; it says how long is left and can be cancelled.",
    when="For a turntable, a trailer or to judge an animation in motion. Start with quality 'draft' and rate 12, look at the pictures it returns, then film it well. Then forge_edit_video.",
    returns="The video with facts read back from the file, and a sheet of six moments of it to look at.",
    input_model=RenderVideoInput,
    data_model=VideoData,
    hints=ToolHints(),
    engine="procedural",
    requires_blender=True,
    example={
        "name": "hero_orbit", "move": "orbit", "seconds": 3, "look": "hero", "quality": "draft", "rate": 12,
        "clips": ["Hero_Run"],
    },
)  # fmt: skip
async def render_video(
    app: AppContext, params: RenderVideoInput, ctx: ToolCallContext
) -> ToolOutput[VideoData]:
    return _output(await app.video.shot(params, ctx.report), ["forge_edit_video"])


@forge_tool(
    name="forge_edit_video",
    title="Edit a video",
    group="media",
    what="Puts a film together from shots, renders, pictures and title cards of the project: cuts, fades, slow moves over pictures, captions that suit the shape of the film, music that fades out and sounds at the right second. It measures what loses people: captions too short to read or too small on a phone, a slow start, soft or cut off pictures, black moments, no sound.",
    when="For a trailer, a short or a devlog, when the shots, the pictures and the tune are there. Read the findings, look at the sheet and make it again.",
    returns="The video with facts read back from the file, when each scene starts and ends, the findings, and a sheet with a moment of every scene.",
    input_model=EditVideoInput,
    data_model=VideoData,
    hints=ToolHints(),
    engine="procedural",
    requires_blender=True,
    example={
        "name": "trailer", "shape": "wide",
        "scenes": [
            {"source": "hero_orbit", "seconds": 2, "caption": {"text": "Run!"}},
            {"source": "map_top", "transition": "fade", "caption": {"text": "Explore 5 islands"}},
            {"card": {"title": "Island Rush", "subtitle": "Play now"}, "transition": "dip"},
        ],
        "music": {"name": "adventure"},
    },
)  # fmt: skip
async def edit_video(
    app: AppContext, params: EditVideoInput, ctx: ToolCallContext
) -> ToolOutput[VideoData]:
    return _output(await app.video.edit(params, ctx.report), ["forge_edit_video"])
