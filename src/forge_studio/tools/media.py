"""Sounds, music, sprites and effect sheets. These work without Blender."""

from __future__ import annotations

from forge_studio.context import AppContext
from forge_studio.models.common import ToolOutput
from forge_studio.models.media import (
    CreateMusicInput,
    CreateSoundInput,
    CreateSpriteInput,
    CreateVfxInput,
    ListMediaInput,
    MediaData,
    MediaList,
)
from forge_studio.tools.registry import ToolCallContext, ToolHints, forge_tool


@forge_tool(
    name="forge_create_sound",
    title="Create a sound effect",
    group="media",
    what="Synthesizes a game sound as a 16-bit WAV file from a preset (coin, jump, laser, explosion, hit, magic, footstep, rain and more), a seed that varies it, and optional fine settings. Same input, same sound.",
    when="For retro and stylised effects. It is a synthesizer: it makes no voices and no recordings of real things.",
    returns="The file, its length and the full recipe.",
    input_model=CreateSoundInput,
    data_model=MediaData,
    hints=ToolHints(),
    engine="procedural",
    example={"preset": "coin", "name": "pickup_coin", "seed": 3},
)
async def create_sound(
    app: AppContext, params: CreateSoundInput, ctx: ToolCallContext
) -> ToolOutput[MediaData]:
    file, artifacts, warnings = await app.media.sound(params)
    return ToolOutput(
        summary=f"Made the sound '{file.name}' ({file.info['seconds']:g} s{', loops' if file.info['loop'] else ''}).",
        data=MediaData(file=file), artifacts=artifacts, warnings=warnings,
        next_steps=["forge_list_media", "forge_create_vfx"],
    )  # fmt: skip


@forge_tool(
    name="forge_create_music",
    title="Create background music",
    group="media",
    what="Composes a short tune that loops without a gap, with chords, bass, melody and drums in a chiptune style, and writes it as a WAV file. Mood, key, tempo, length and seed can be chosen.",
    when="For the background of a level or a menu. Try two or three seeds and let the person choose.",
    returns="The file, its length and what it was composed from.",
    input_model=CreateMusicInput,
    data_model=MediaData,
    hints=ToolHints(),
    engine="procedural",
    example={"mood": "adventure", "name": "level_1", "seed": 5},
)
async def create_music(
    app: AppContext, params: CreateMusicInput, ctx: ToolCallContext
) -> ToolOutput[MediaData]:
    file, artifacts, warnings = await app.media.music(params)
    return ToolOutput(
        summary=f"Composed '{file.name}', a {params.mood} loop of {file.info['seconds']:g} s at {file.info['tempo']} beats per minute.",
        data=MediaData(file=file), artifacts=artifacts, warnings=warnings,
        next_steps=["forge_list_media"],
    )  # fmt: skip


@forge_tool(
    name="forge_create_sprite",
    title="Draw a pixel-art sprite",
    group="media",
    what="Turns rows of characters into a pixel-art PNG with a transparent background: each character is a pixel in the colour that the palette gives it. Several frames make an animation sheet. Can mirror the left half and add an outline.",
    when="For icons, items, characters and tiles in 2D. Sketch 12 to 32 pixels wide, look at the picture, then correct rows.",
    returns="The file, the size of a frame, the number of frames and columns.",
    input_model=CreateSpriteInput,
    data_model=MediaData,
    hints=ToolHints(),
    engine="procedural",
    example={
        "name": "heart", "palette": {"r": "#E23B4E", "w": "#FFD9DE"}, "mirror": True,
        "frames": [["..rr.", ".rwwr", "rwrrr", "rrrrr", ".rrrr", "..rrr", "...rr", "....r"]],
    },
)  # fmt: skip
async def create_sprite(
    app: AppContext, params: CreateSpriteInput, ctx: ToolCallContext
) -> ToolOutput[MediaData]:
    file, artifacts, warnings = await app.media.sprite(params)
    info = file.info
    return ToolOutput(
        summary=f"Drew '{file.name}' with {info['frames']} frame(s) of {info['frame_width']} x {info['frame_height']} pixels.",
        data=MediaData(file=file), artifacts=artifacts, warnings=warnings,
        next_steps=["forge_list_media"],
    )  # fmt: skip


@forge_tool(
    name="forge_create_vfx",
    title="Create an effect sheet",
    group="media",
    what="Draws an animated effect as a square PNG sheet of frames with a transparent background: explosion, fire, smoke, sparks, magic, heal, slash, portal, lightning, splash, shockwave or muzzle flash. Colours, frames and size can be chosen.",
    when="For particle systems and flipbooks in Unity, Unreal, Roblox and others. Use additive blending for the glowing ones.",
    returns="The file with rows, columns, frames per second and whether it repeats.",
    input_model=CreateVfxInput,
    data_model=MediaData,
    hints=ToolHints(),
    engine="procedural",
    example={"effect": "explosion", "frames": 16, "frame_px": 128, "color": "#FFB02E"},
)
async def create_vfx(
    app: AppContext, params: CreateVfxInput, ctx: ToolCallContext
) -> ToolOutput[MediaData]:
    file, artifacts, warnings = await app.media.vfx(params)
    info = file.info
    return ToolOutput(
        summary=f"Drew '{file.name}': {info['frames']} frames of {info['frame_width']} pixels at {info['fps']} frames per second.",
        data=MediaData(file=file), artifacts=artifacts, warnings=warnings,
        next_steps=["forge_create_sound", "forge_list_media"],
    )  # fmt: skip


@forge_tool(
    name="forge_list_media",
    title="List sounds and pictures",
    group="media",
    what="Lists the sounds, music, sprites and effect sheets of the open project, newest first, with their recipes.",
    when="To find a file again or to change an earlier one: repeat its recipe with other values.",
    returns="Files with name, kind, path and recipe.",
    input_model=ListMediaInput,
    data_model=MediaList,
    hints=ToolHints(read_only=True, idempotent=True),
    engine="procedural",
    example={"kind": "sound"},
)
async def list_media(
    app: AppContext, params: ListMediaInput, ctx: ToolCallContext
) -> ToolOutput[MediaList]:
    data = await app.media.list(params)
    return ToolOutput(
        summary=f"{len(data.files)} file(s).", data=data,
        next_steps=["forge_create_sound", "forge_create_sprite", "forge_create_vfx"],
    )  # fmt: skip
