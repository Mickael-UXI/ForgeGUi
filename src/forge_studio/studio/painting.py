"""Pictures that OpenAI's image models draw, paid with the user's own API key.

Only in the Studio, never in the MCP server. A call costs money, so an agent asks every time and
nothing is repeated on its own. Facts: https://developers.openai.com/api/docs/guides/image-generation
(read on 22 December 2026).
"""

from __future__ import annotations

import asyncio
import base64
import io
from typing import Literal

from PIL import Image
from pydantic import Field

from forge_studio.context import AppContext
from forge_studio.errors import AccountError, StudioError, ValidationFailed
from forge_studio.media import draw
from forge_studio.models.common import Artifact, ToolInput, ToolOutput
from forge_studio.models.media import MediaData, MediaFile
from forge_studio.studio.accounts.keys import ApiKey
from forge_studio.tools.registry import ToolCallContext, ToolDefinition, ToolHints

SIZES = {"square": "1024x1024", "wide": "1536x864", "tall": "864x1536"}
MODELS = {"fast": "gpt-image-2.6-flare", "precise": "gpt-image-2.6-sunburst"}
# Dollars for a million tokens.
OUT_PRICE, PICTURE_IN_PRICE, TEXT_IN_PRICE = 30.0, 8.0, 5.0
WAIT_S = 300.0  # OpenAI says up to two minutes for a complex picture


class PaintInput(ToolInput):
    name: str = Field(min_length=1, max_length=60, description="Name of the file.")
    prompt: str = Field(
        min_length=3, max_length=8000,
        description="What to draw: subject, pose and feeling, setting, light and colours, style, framing. Words that must stand "
        "in the picture go in quotation marks; large titles look better with forge_create_thumbnail.",
    )  # fmt: skip
    shape: Literal["square", "wide", "tall"] = "square"
    quality: Literal["low", "medium", "high"] = Field("medium", description="low for a try; higher costs several times more.")  # fmt: skip
    model: Literal["fast", "precise"] = Field("fast", description="precise is better at changing a picture while the rest stays as it is.")  # fmt: skip
    transparent: bool = Field(False, description="No background, for a subject of a thumbnail or an icon.")  # fmt: skip
    pictures: list[str] = Field(
        default_factory=list, max_length=4,
        description="Names of renders or pictures of the project to start from or to keep to, such as a render of the character.",
    )  # fmt: skip


async def paint(
    app: AppContext, key: ApiKey, params: PaintInput, base_url: str | None
) -> tuple[MediaFile, list[Artifact], list[str]]:
    secret = key.read()
    if not secret:
        raise AccountError(
            "Drawing with AI needs an OpenAI API key.",
            hint="Add one in Settings, Accounts. A ChatGPT plan does not cover it, and OpenAI bills each picture to the key.",
            action="connect",
        )
    import openai  # noqa: PLC0415 - slow

    from forge_studio.studio.engines.openai_responses import explain  # noqa: PLC0415 - slow

    files = [app.media.picture_file(name) for name in params.pictures]
    about = {
        "model": MODELS[params.model], "prompt": params.prompt, "size": SIZES[params.shape],
        "quality": params.quality, "background": "transparent" if params.transparent else "auto",
        "output_format": "png", "n": 1,
    }  # fmt: skip
    async with openai.AsyncOpenAI(api_key=secret, base_url=base_url, max_retries=0, timeout=WAIT_S) as client:  # fmt: skip
        try:
            if files:
                sent = [(p.name, await asyncio.to_thread(p.read_bytes), "image/png") for p in files]
                answer = await client.images.edit(image=sent, **about)  # type: ignore[call-overload]
            else:
                answer = await client.images.generate(**about)  # type: ignore[call-overload]
        except openai.BadRequestError as exc:
            body = exc.body if isinstance(exc.body, dict) else {}
            raise ValidationFailed(
                f"OpenAI did not draw this: {body.get('message') or 'the request was refused'}"[
                    :400
                ],
                hint="Nothing was made. Change the description.",
            ) from exc
        except openai.OpenAIError as exc:
            raise explain(exc, plan=False) from exc
    if not answer.data or not answer.data[0].b64_json:
        raise StudioError("OpenAI sent no picture.", hint="Try again.")
    data = base64.b64decode(answer.data[0].b64_json)
    pixels = await asyncio.to_thread(_checked, data)
    info = {
        "prompt": params.prompt, "model": answer.model or MODELS[params.model], "quality": params.quality,
        "pictures": params.pictures, "ai": True, "width": pixels.shape[1], "height": pixels.shape[0],
    }  # fmt: skip
    if answer.usage:
        used = answer.usage
        of = used.input_tokens_details
        cost = used.output_tokens * OUT_PRICE + of.image_tokens * PICTURE_IN_PRICE + of.text_tokens * TEXT_IN_PRICE  # fmt: skip
        info["about_dollars"] = round(cost / 1e6, 4)
    # Written again by this program, so that nothing but the picture gets into the project.
    return await app.media.keep("picture", params.name, draw.png(pixels), info)


def _checked(data: bytes) -> draw.Pixels:
    try:
        with Image.open(io.BytesIO(data), formats=("PNG",)) as image:
            if image.width * image.height > 40_000_000:
                raise StudioError("OpenAI sent a picture that is too large.")
            return draw.pixels_of(image)
    except OSError as exc:
        raise StudioError("OpenAI's picture could not be read.", hint="Try again.") from exc


def paint_tool(key: ApiKey, base_url: str | None) -> ToolDefinition:
    async def handler(app: AppContext, params: PaintInput, _: ToolCallContext) -> ToolOutput[MediaData]:  # fmt: skip
        file, artifacts, warnings = await paint(app, key, params, base_url)
        cost = file.info.get("about_dollars")
        price = f" It cost about ${cost:.3f}." if cost is not None else ""
        return ToolOutput(
            summary=f"Drew '{file.name}' with {file.info['model']}.{price}",
            data=MediaData(file=file), artifacts=artifacts, warnings=warnings,
            next_steps=["forge_create_thumbnail"],
        )  # fmt: skip

    return ToolDefinition(
        name="picture_draw_with_ai", title="Draw with AI", group="media",
        description="Draws a picture with OpenAI's image model, or changes and combines pictures of the project. It costs the "
        "user money for each picture, so they are asked every time. Use it for concept art, backdrops and painted covers; use "
        "forge_render_preview and forge_create_thumbnail for what they already have in 3D, which is free.",
        input_model=PaintInput, data_model=MediaData, handler=handler, hints=ToolHints(open_world=True),
        engine="ai",
    )  # fmt: skip
