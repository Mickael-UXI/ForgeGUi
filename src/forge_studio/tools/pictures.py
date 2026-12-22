"""Thumbnails, covers and icons."""

from __future__ import annotations

from forge_studio.context import AppContext
from forge_studio.models.common import ToolOutput
from forge_studio.models.picture import CreateThumbnailInput, PosterFinding, ThumbnailData
from forge_studio.tools.registry import ToolCallContext, ToolHints, forge_tool


@forge_tool(
    name="forge_create_thumbnail",
    title="Create a thumbnail",
    group="media",
    what="Puts together a thumbnail, cover or icon from renders of the project: background with rays, light or a picture, subjects cut out with an outline and a glow, large outlined words, labels, arrows and sparkles. Eight templates give every part its place; change what you like. It measures the result at the size at which people see it in a list: words too small or hard to read, over a face, at the edge or cut off, too many words, a subject that is too small or soft.",
    when="For the page of a game, a video or a post. First render the subject with forge_render_preview (transparent=true, look 'hero', 900 pixels or more, turn 20 to 35, an expressive clip), then make this, read the findings and make it again.",
    returns="The picture, a second one that shows it small on a light and a dark page, the findings, and where every part is.",
    input_model=CreateThumbnailInput,
    data_model=ThumbnailData,
    hints=ToolHints(),
    engine="procedural",
    example={
        "name": "launch", "format": "roblox", "template": "hero", "title": "EGG HUNT", "subtitle": "NEW",
        "subjects": [{"picture": "hero_run"}], "background": {"color": "#5AD1FF", "second_color": "#1743D6"},
    },
)  # fmt: skip
async def create_thumbnail(
    app: AppContext, params: CreateThumbnailInput, ctx: ToolCallContext
) -> ToolOutput[ThumbnailData]:
    (file, artifacts, warnings), it = await app.media.thumbnail(params)
    wrong = sum(f.level == "wrong" for f in it.findings)
    state = (
        f"{wrong} {'thing is' if wrong == 1 else 'things are'} wrong"
        if wrong
        else "nothing is wrong"
    )
    if len(it.findings) > wrong:
        state += f", {len(it.findings) - wrong} worth a look"
    return ToolOutput(
        summary=f"Made the {params.format} thumbnail '{file.name}' ({file.info['width']}x{file.info['height']}); {state}.",
        data=ThumbnailData(file=file, findings=[PosterFinding(**vars(f)) for f in it.findings], placed=it.placed),
        artifacts=artifacts, warnings=warnings,
        next_steps=["forge_create_thumbnail", "forge_render_preview"],
    )  # fmt: skip
