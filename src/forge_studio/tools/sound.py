"""Sound effects, ambiences and music. These work without Blender."""

from __future__ import annotations

from forge_studio.context import AppContext
from forge_studio.models.audio import (
    ComposeSongInput,
    CreateAmbienceInput,
    CreateMusicInput,
    CreateSoundInput,
)
from forge_studio.models.common import ToolOutput
from forge_studio.models.media import MediaData, MediaFile
from forge_studio.tools.registry import ToolCallContext, ToolHints, forge_tool


@forge_tool(
    name="forge_create_sound",
    title="Create a sound effect",
    group="media",
    what="Synthesizes a game sound as a 16-bit WAV file from one of 65 presets for interfaces, rewards, movement, fighting, magic, the world, creatures and machines. A seed varies it, fine settings change it, more layers go on top, a room can be put around it, and several takes that differ a little can be made at once.",
    when="For stylised effects. It is a synthesizer: it makes no speech and no recordings of real things. Use forge_create_ambience for rain, forests and other backgrounds.",
    returns="The file, its length, measured loudness and peak, and the recipe.",
    input_model=CreateSoundInput,
    data_model=MediaData,
    hints=ToolHints(),
    engine="procedural",
    example={"preset": "footstep_grass", "name": "step_grass", "takes": 4},
)
async def create_sound(
    app: AppContext, params: CreateSoundInput, ctx: ToolCallContext
) -> ToolOutput[MediaData]:
    file, artifacts, warnings = await app.media.sound(params)
    info = file.info
    many = f" in {params.takes} takes" if params.takes > 1 else ""
    return ToolOutput(
        summary=f"Made the sound '{file.name}'{many} ({info['seconds']:g} s, {info['loudness_lufs']:g} LUFS{', loops' if info['loop'] else ''}).",
        data=MediaData(file=file), artifacts=artifacts, warnings=warnings,
        next_steps=["forge_list_media", "forge_create_vfx"],
    )  # fmt: skip


@forge_tool(
    name="forge_create_ambience",
    title="Create a background sound",
    group="media",
    what="Makes the sound of a place as a stereo WAV file that repeats without a gap: forest, jungle, night, storm, beach, river, cave, dungeon, campfire, spaceship, city, desert or swamp, or a mixture of your own from wind, leaves, rain, thunder, sea, river, fire, birds, crickets, drips, a deep hum, machines and traffic.",
    when="For what is heard under a level the whole time. Keep it quieter than music and effects.",
    returns="The file, its length and what is mixed in it.",
    input_model=CreateAmbienceInput,
    data_model=MediaData,
    hints=ToolHints(),
    engine="procedural",
    example={"place": "forest", "elements": {"river": 0.3}, "name": "forest_day"},
)
async def create_ambience(
    app: AppContext, params: CreateAmbienceInput, ctx: ToolCallContext
) -> ToolOutput[MediaData]:
    file, artifacts, warnings = await app.media.ambience(params)
    return ToolOutput(
        summary=f"Made '{file.name}', a loop of {file.info['seconds']:g} s with {', '.join(file.info['elements'])}.",
        data=MediaData(file=file), artifacts=artifacts, warnings=warnings,
        next_steps=["forge_create_music", "forge_create_sound"],
    )  # fmt: skip


def _heard(file: MediaFile, what: str) -> str:
    info = file.info
    return (
        f"{what} '{file.name}': {info['bars']} bars, {info['seconds']:g} s at {info['tempo']} beats per minute"
        f"{', repeats without a gap' if info['loop'] else ', with an end'}. {len(info['files'])} file(s) beside it."
    )


@forge_tool(
    name="forge_create_music",
    title="Create background music",
    group="media",
    what="Composes and plays a tune by rules, with chords, bass, melody and drums, and writes it as a stereo WAV file with its MIDI score. 15 moods (adventure, battle, boss, shop, horror, victory and more) meet 13 styles (chiptune, orchestral, lofi, synthwave, ambient, rock, folk, forro, samba, phonk, house, piano, music box). As a loop or a whole piece; stems on request.",
    when="For the background of a level or a menu, quickly. Try two or three seeds and let the person choose. For a melody of your own use forge_compose_song.",
    returns="The file, its sections with their seconds, instruments, loudness, the MIDI file and the stems.",
    input_model=CreateMusicInput,
    data_model=MediaData,
    hints=ToolHints(),
    engine="procedural",
    example={"mood": "battle", "style": "orchestral", "bars": 16, "name": "boss_fight", "stems": True},
)  # fmt: skip
async def create_music(
    app: AppContext, params: CreateMusicInput, ctx: ToolCallContext
) -> ToolOutput[MediaData]:
    file, artifacts, warnings = await app.media.music(params)
    return ToolOutput(
        summary=_heard(file, "Composed"), data=MediaData(file=file), artifacts=artifacts,
        warnings=warnings, next_steps=["forge_list_media", "forge_compose_song"],
    )  # fmt: skip


@forge_tool(
    name="forge_compose_song",
    title="Compose a song from notes",
    group="media",
    what="Plays a score that you write: up to 12 tracks with 31 instruments, sections with notes, chord symbols and drum steps, and the order they come in. Writes a stereo WAV file with its MIDI score, and stems on request.",
    when="When the music needs its own theme: a hero's melody, a jingle, a boss with two phases. Write the melody first, then bass and chords, then drums.",
    returns="The file, its sections with their seconds, loudness, the MIDI file and the stems.",
    input_model=ComposeSongInput,
    data_model=MediaData,
    hints=ToolHints(),
    engine="procedural",
    example={
        "name": "village_theme", "tempo": 96, "space": "hall",
        "tracks": [
            {"name": "melody", "instrument": "flute"},
            {"name": "chords", "instrument": "harp", "stem": "chords", "volume": 0.7},
            {"name": "bass", "instrument": "bass", "stem": "bass"},
        ],
        "sections": [{
            "name": "a", "bars": 4,
            "parts": {
                "melody": "G4:1 C5 D5 E5 | G5:1.5 E5:.5 C5:2 | A5:1 G5 E5 D5 | C5:3 R:1",
                "chords": "(C):4 (C/E) (F) (G7)",
                "bass": "C2:2 G2 E2 G2 F2 A2 G2 G2",
            },
            "drums": {"shaker": "x.o.x.o.", "conga": "x.....x...x....."},
        }],
    },
)  # fmt: skip
async def compose_song(
    app: AppContext, params: ComposeSongInput, ctx: ToolCallContext
) -> ToolOutput[MediaData]:
    file, artifacts, warnings = await app.media.song(params)
    return ToolOutput(
        summary=_heard(file, "Played"), data=MediaData(file=file), artifacts=artifacts,
        warnings=warnings, next_steps=["forge_list_media"],
    )  # fmt: skip
