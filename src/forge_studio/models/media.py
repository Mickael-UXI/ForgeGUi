"""Schemas for sounds, music, sprites and effect sheets."""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field, model_validator

from forge_studio.models.common import Hex, ToolInput


class SoundPreset(StrEnum):
    coin = "coin"
    jump = "jump"
    laser = "laser"
    explosion = "explosion"
    hit = "hit"
    hurt = "hurt"
    powerup = "powerup"
    click = "click"
    blip = "blip"
    whoosh = "whoosh"
    sword = "sword"
    footstep = "footstep"
    door = "door"
    magic = "magic"
    heal = "heal"
    drop = "drop"
    alarm = "alarm"
    win = "win"
    lose = "lose"
    engine = "engine"
    rain = "rain"
    wind = "wind"


class SoundNote(ToolInput):
    at: float = Field(ge=0, le=20, description="Second at which the pitch jumps.")
    semitones: float = Field(ge=-48, le=48, description="Jump away from the first pitch.")


class SoundSettings(ToolInput):
    """Changes to the preset. What is left out stays as it is."""

    wave: Literal["sine", "triangle", "square", "sawtooth", "noise"] | None = Field(
        None, description="Basic sound."
    )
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
    lowpass: float | None = Field(None, ge=40, le=20_000, description="Hertz; lower is duller.")
    lowpass_end: float | None = Field(None, ge=40, le=20_000, description="Lowpass at the end.")
    highpass: float | None = Field(None, ge=20, le=12_000, description="Hertz; higher is thinner.")
    drive: float | None = Field(None, ge=0, le=1, description="Distortion.")
    crush: int | None = Field(None, ge=0, le=12, description="Old-computer roughness; 0 is off.")
    echo: float | None = Field(None, ge=0, le=0.9, description="Volume of each repeat.")
    echo_time: float | None = Field(None, ge=0.01, le=1, description="Seconds between repeats.")
    volume: float | None = Field(None, ge=0, le=1, description="Loudest point, 1 is full scale.")
    loop: bool | None = Field(None, description="Make the end run into the start.")


class CreateSoundInput(ToolInput):
    preset: SoundPreset = Field(description="The kind of sound to start from.")
    name: str | None = Field(None, min_length=1, max_length=60, description="Name of the file.")
    seed: int = Field(1, ge=1, le=2**31 - 1, description="1 is the preset; others vary it.")
    settings: SoundSettings = Field(
        default_factory=SoundSettings, description="Fine changes to the preset."
    )


class MediaFile(BaseModel):
    """A sound, tune, sprite or effect sheet of the project."""

    name: str
    kind: Literal["sound", "music", "sprite", "vfx"]
    path: str
    info: dict[str, Any] = Field(description="Its recipe and facts, also in the .json next to it.")


class MediaData(BaseModel):
    file: MediaFile


class CreateMusicInput(ToolInput):
    mood: Literal["adventure", "happy", "calm", "battle", "mystery", "sad"] = Field(
        description="Sets scale, tempo, chords and instruments."
    )
    name: str | None = Field(None, min_length=1, max_length=60, description="Name of the file.")
    key: Literal["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"] = Field(
        "C", description="Key note."
    )
    tempo: int | None = Field(None, ge=50, le=220, description="Beats per minute.")
    bars: Literal[4, 8, 16] = Field(8, description="Length of the loop in bars.")
    drums: bool = Field(True, description="With drums.")
    seed: int = Field(1, ge=1, le=2**31 - 1, description="Another number, another tune.")


Row = Annotated[str, Field(min_length=1, max_length=128)]
Frame = Annotated[list[Row], Field(min_length=1, max_length=128)]


class CreateSpriteInput(ToolInput):
    name: str = Field(min_length=1, max_length=60, description="Name of the file.")
    palette: dict[Annotated[str, Field(min_length=1, max_length=1)], Hex] = Field(
        min_length=1, max_length=64,
        description="One character for each colour, such as {'r': '#E23B3B'}. '.' and space stay "
        "transparent.",
    )  # fmt: skip
    frames: Annotated[list[Frame], Field(min_length=1, max_length=32)] = Field(
        description="Frames of an animation, or one picture. A frame is a list of rows of equal "
        "length, each character a pixel."
    )
    scale: int = Field(8, ge=1, le=32, description="Size of a drawn pixel in the file.")
    mirror: bool = Field(
        False, description="Draw only the left half; the right half is its mirror image."
    )
    outline: Hex | None = Field(None, description="Draw a line of this colour around the shape.")
    columns: int | None = Field(None, ge=1, le=32, description="Frames in a row of the sheet.")
    fps: int = Field(8, ge=1, le=60, description="Speed that is noted for the animation.")

    @model_validator(mode="after")
    def _even(self) -> CreateSpriteInput:
        width, height = len(self.frames[0][0]), len(self.frames[0])
        for number, frame in enumerate(self.frames):
            if len(frame) != height or any(len(row) != width for row in frame):
                raise ValueError(
                    f"frame {number} is not {width} x {height} like the first one; "
                    "every row needs the same length"
                )
            unknown = set("".join(frame)) - set(self.palette) - {".", " "}
            if unknown:
                raise ValueError(f"frame {number} uses {sorted(unknown)}, not in the palette")
        return self


class CreateVfxInput(ToolInput):
    effect: Literal[
        "explosion", "fire", "smoke", "sparks", "magic", "heal", "slash", "portal", "lightning",
        "splash", "shockwave", "muzzle_flash",
    ] = Field(description="Fire, smoke and portal repeat without a seam; the others play once.")  # fmt: skip
    name: str | None = Field(None, min_length=1, max_length=60, description="Name of the file.")
    color: Hex | None = Field(None, description="Main colour. Each effect has its own.")
    second_color: Hex | None = Field(None, description="Colour of the edges and the end.")
    frames: Literal[4, 9, 16, 25, 36, 64] = Field(16, description="Frames in the square sheet.")
    frame_px: Literal[32, 64, 128, 256] = Field(128, description="Side of a frame in pixels.")
    seed: int = Field(1, ge=0, le=2**31 - 1, description="Another number, another variation.")

    @model_validator(mode="after")
    def _small_enough(self) -> CreateVfxInput:
        if self.frames * self.frame_px**2 > 36 * 256**2:
            raise ValueError("this sheet is too large; use fewer frames or a smaller frame_px")
        return self


class ListMediaInput(ToolInput):
    kind: Literal["sound", "music", "sprite", "vfx"] | None = Field(
        None, description="Only this kind."
    )


class MediaList(BaseModel):
    files: list[MediaFile]
