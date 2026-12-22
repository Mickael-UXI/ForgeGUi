"""Schemas for sounds, places that sound, and music."""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated, Literal, TypeAlias, get_args

from pydantic import Field, model_validator

from forge_studio.media.ambience import ELEMENTS, PLACES
from forge_studio.media.audio import SPACES
from forge_studio.media.instruments import DRUMS, INSTRUMENTS
from forge_studio.media.music import FORMS, KEYS, MOODS, STYLES
from forge_studio.media.score import BadScore, read_part, read_steps
from forge_studio.media.sounds import SOUNDS
from forge_studio.media.synth import WAVES
from forge_studio.models.common import ToolInput

# The names come from the engine, so that the two cannot drift apart.
if TYPE_CHECKING:
    Preset: TypeAlias = str
    Place: TypeAlias = str
    Element: TypeAlias = str
    MoodName: TypeAlias = str
    StyleName: TypeAlias = str
    Player: TypeAlias = str
    DrumName: TypeAlias = str
else:
    Preset, Place, Element = (Literal[tuple(names)] for names in (SOUNDS, PLACES, ELEMENTS))
    MoodName, StyleName = (Literal[tuple(names)] for names in (MOODS, STYLES))
    Player, DrumName = (Literal[tuple(names)] for names in (INSTRUMENTS, DRUMS))

Name = Annotated[str, Field(min_length=1, max_length=60)]
Seed = Annotated[int, Field(ge=1, le=2**31 - 1)]
Wave = Literal[
    "sine", "triangle", "square", "sawtooth", "noise", "pink", "brown", "fm", "pluck", "metal", "throat",
]  # fmt: skip
Space = Literal["dry", "room", "studio", "hall", "cathedral", "cave", "outside"]
assert set(WAVES) == set(get_args(Wave)) and {"dry", *SPACES} == set(get_args(Space))


class SoundNote(ToolInput):
    at: float = Field(ge=0, le=20, description="Second at which the pitch jumps.")
    semitones: float = Field(ge=-48, le=48, description="Jump away from the first pitch.")


class SoundSettings(ToolInput):
    """Changes to the preset. What is left out stays as it is."""

    wave: Wave | None = Field(None, description="Basic sound.")
    pitch: float | None = Field(None, ge=20, le=12_000, description="Hertz at the start.")
    slide: float | None = Field(None, ge=-72, le=72, description="Semitones until the end.")
    notes: Annotated[list[SoundNote], Field(max_length=32)] | None = Field(
        None, description="Pitch jumps, for a little tune."
    )
    attack: float | None = Field(None, ge=0, le=5, description="Seconds to full volume.")
    hold: float | None = Field(None, ge=0, le=10, description="Seconds at full volume.")
    release: float | None = Field(None, ge=0, le=5, description="Seconds of fading out.")
    punch: float | None = Field(None, ge=0, le=1, description="Extra volume at the start.")
    duty: float | None = Field(None, ge=0.05, le=0.95, description="Width of the square wave.")
    duty_slide: float | None = Field(None, ge=-1, le=1, description="Change of the width.")
    vibrato: float | None = Field(None, ge=0, le=12, description="Pitch wobble in semitones.")
    vibrato_speed: float | None = Field(None, ge=0, le=60, description="Wobbles per second.")
    tremolo: float | None = Field(None, ge=0, le=1, description="Volume wobble.")
    tremolo_speed: float | None = Field(None, ge=0, le=60, description="Wobbles per second.")
    noise: float | None = Field(None, ge=0, le=1, description="Share of noise mixed in.")
    sub: float | None = Field(None, ge=0, le=1, description="Share of a tone an octave lower.")
    unison: int | None = Field(None, ge=1, le=7, description="Voices side by side; wider.")
    detune: float | None = Field(None, ge=0, le=2, description="Semitones between the voices.")
    fm_ratio: float | None = Field(None, ge=0.25, le=12, description="Of the wave fm: 1 warm, 1.41 metallic, 3.5 bell.")  # fmt: skip
    fm_depth: float | None = Field(None, ge=0, le=12, description="Of the wave fm: brightness.")
    lowpass: float | None = Field(None, ge=40, le=20_000, description="Hertz; lower is duller.")
    lowpass_end: float | None = Field(None, ge=40, le=20_000, description="Lowpass at the end.")
    resonance: float | None = Field(None, ge=0, le=1, description="A whistle at the lowpass.")
    highpass: float | None = Field(None, ge=20, le=12_000, description="Hertz; higher is thinner.")
    drive: float | None = Field(None, ge=0, le=1, description="Distortion.")
    crush: int | None = Field(None, ge=0, le=12, description="Old-computer roughness; 0 is off.")
    echo: float | None = Field(None, ge=0, le=0.9, description="Volume of each repeat.")
    echo_time: float | None = Field(None, ge=0.01, le=1, description="Seconds between repeats.")
    volume: float | None = Field(None, ge=0, le=1, description="Loudest point, 1 is full scale.")
    loop: bool | None = Field(None, description="Make the end run into the start.")


class SoundLayer(SoundSettings):
    """One more sound on top. Begins as a plain tone."""

    at: float = Field(0, ge=0, le=10, description="Seconds after the start.")
    level: float = Field(0.7, ge=0, le=2, description="Loudness beside the other layers.")
    pan: float = Field(0, ge=-1, le=1, description="-1 left, 1 right.")


class CreateSoundInput(ToolInput):
    preset: Preset = Field(description="The kind of sound to start from.")
    name: Name | None = Field(None, description="Name of the file.")
    seed: Seed = Field(1, description="1 is the preset; others vary it.")
    settings: SoundSettings = Field(
        default_factory=SoundSettings,
        description="Fine changes to the preset's main voice. pitch moves all of its voices.",
    )
    layers: Annotated[list[SoundLayer], Field(max_length=8)] = Field(
        default_factory=list, description="More sounds on top, such as a low boom or a sparkle."
    )
    space: Space | None = Field(None, description="The room it is heard in; dry is none.")
    space_amount: float | None = Field(None, ge=0, le=1, description="How much of the room.")
    stereo: bool = Field(
        False, description="Two channels. Leave it off for sounds that a game places in 3D."
    )
    takes: int = Field(
        1, ge=1, le=8, description="Files that differ a little, so that steps and hits do not repeat exactly."
    )  # fmt: skip


class CreateAmbienceInput(ToolInput):
    place: Place | None = Field(None, description="A mixture that is ready.")
    elements: dict[Element, Annotated[float, Field(ge=0, le=1)]] = Field(
        default_factory=dict,
        description="Changes to the place, or a mixture of its own: "
        + ", ".join(ELEMENTS) + ", each with its loudness from 0 to 1.",
    )  # fmt: skip
    name: Name | None = Field(None, description="Name of the file.")
    seconds: int = Field(24, ge=6, le=60, description="Length of the loop.")
    seed: Seed = Field(1, description="Another number, other birds and drops.")

    @model_validator(mode="after")
    def _something(self) -> CreateAmbienceInput:
        if not self.place and not any(self.elements.values()):
            raise ValueError("give a place, or elements with a loudness above 0")
        return self


class CreateMusicInput(ToolInput):
    mood: MoodName = Field(description="Sets scale, chords, tempo and how much happens.")
    style: StyleName | None = Field(
        None, description="Sets instruments, groove and room. Without it, one that suits the mood."
    )
    name: Name | None = Field(None, description="Name of the file.")
    key: Literal["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"] = Field(
        "C", description="Key note."
    )
    tempo: int | None = Field(None, ge=50, le=220, description="Beats per minute.")
    form: Literal["loop", "full"] = Field(
        "loop", description="loop repeats without a gap; full has a beginning and an end."
    )
    bars: Literal[4, 8, 16, 24, 32, 48] = Field(
        8, description="Length in bars. 4 only as a loop, 48 only as a full piece."
    )
    drums: bool = Field(True, description="With drums.")
    seed: Seed = Field(1, description="Another number, another tune.")
    stems: bool = Field(
        False, description="Also a file each for melody, chords, bass and drums, to fade them in the game."
    )  # fmt: skip

    @model_validator(mode="after")
    def _known_form(self) -> CreateMusicInput:
        if self.bars not in FORMS[self.form]:
            raise ValueError(
                f"{self.bars} bars do not work as '{self.form}'; use one of {sorted(FORMS[self.form])}"
            )
        return self


assert get_args(CreateMusicInput.model_fields["key"].annotation) == KEYS
Part = Annotated[str, Field(min_length=1, max_length=4000)]
PartName = Annotated[str, Field(min_length=1, max_length=24, pattern=r"^[\w -]+$")]


class SongTrack(ToolInput):
    name: PartName = Field(description="What the sections call it, such as melody.")
    instrument: Player = Field(description="Who plays it.")
    volume: float = Field(1.0, ge=0, le=2, description="1 is as loud as the others.")
    pan: float = Field(0, ge=-1, le=1, description="-1 left, 1 right.")
    octave: int = Field(0, ge=-3, le=3, description="Moves the whole part.")
    stem: Literal["melody", "chords", "bass", "extra"] = Field(
        "melody", description="The file it goes to when stems are wanted."
    )


class SongSection(ToolInput):
    name: PartName = Field(description="Such as verse.")
    bars: int = Field(4, ge=1, le=32, description="Its length.")
    parts: dict[PartName, Part] = Field(
        default_factory=dict,
        description="Track and notes: 'C4:1 E4:.5 R:.5 [C4 E4]:2 (Am7):4'. A length in beats stays in "
        "force until another one. R is a rest, [..] notes together, (..) a chord symbol. ! after a "
        "note is louder, ? softer, ~ short. A part shorter than the section repeats.",
    )  # fmt: skip
    drums: dict[DrumName, Part] = Field(
        default_factory=dict,
        description="Drum and its sixteenths: 'x...o...x...o...'. x hit, X hard, o soft, . nothing. "
        "Repeats until the section ends.",
    )


class ComposeSongInput(ToolInput):
    name: Name = Field(description="Name of the file.")
    tempo: int = Field(ge=40, le=240, description="Beats per minute.")
    beats: Literal[2, 3, 4, 5, 6, 7] = Field(4, description="Beats in a bar.")
    tracks: Annotated[list[SongTrack], Field(min_length=1, max_length=12)] = Field(
        description="The players, without the drums."
    )
    sections: Annotated[list[SongSection], Field(min_length=1, max_length=16)] = Field(
        description="The parts of the song, each written once."
    )
    order: Annotated[list[PartName], Field(max_length=48)] = Field(
        default_factory=list, description="Section names as they are played; without it, once each."
    )
    loop: bool = Field(True, description="Repeats without a gap; off lets the end ring out.")
    space: Space = Field("studio", description="The room.")
    space_amount: float = Field(0.2, ge=0, le=1, description="How much of the room.")
    swing: float = Field(0, ge=0, le=1, description="0 straight, 1 like triplets.")
    human: float = Field(0.5, ge=0, le=4, description="Small faults in time, in 1/100 beat.")
    drums_volume: float = Field(1.0, ge=0, le=2, description="Loudness of the drums.")
    stems: bool = Field(False, description="Also a file for each stem.")
    seed: Seed = Field(1, description="Changes the small faults only.")

    @model_validator(mode="after")
    def _readable(self) -> ComposeSongInput:
        tracks = [t.name for t in self.tracks]
        sections = [s.name for s in self.sections]
        for names, what in ((tracks, "tracks"), (sections, "sections")):
            if len(set(names)) < len(names):
                raise ValueError(f"two {what} have the same name")
        if unknown := [o for o in self.order if o not in sections]:
            raise ValueError(f"order names {unknown[0]!r}; the sections are {sections}")
        for section in self.sections:
            beats = section.bars * self.beats
            for track, text in section.parts.items():
                if track not in tracks:
                    raise ValueError(
                        f"'{section.name}' has a part for {track!r}; the tracks are {tracks}"
                    )
                try:
                    _, long = read_part(text)
                except BadScore as error:
                    raise ValueError(f"'{section.name}', {track}: {error}") from None
                if long <= 0 or long > beats + 0.01:
                    raise ValueError(
                        f"'{section.name}', {track}: the notes take {long:g} beats, "
                        f"but the section has {beats}"
                    )
                if abs(beats / long - round(beats / long)) > 0.01:
                    raise ValueError(
                        f"'{section.name}', {track}: {long:g} beats do not fill {beats} evenly; "
                        "add rests (R) or repeat the part yourself"
                    )
            for drum, text in section.drums.items():
                try:
                    read_steps(drum, text, beats)
                except BadScore as error:
                    raise ValueError(f"'{section.name}': {error}") from None
        by_name = {s.name: s.bars for s in self.sections}
        bars = sum(by_name[o] for o in self.order or sections)
        if bars * self.beats * 60 / self.tempo > 300:
            raise ValueError("this song is longer than five minutes")
        if not any(s.parts or s.drums for s in self.sections):
            raise ValueError("no section has notes or drums")
        return self
