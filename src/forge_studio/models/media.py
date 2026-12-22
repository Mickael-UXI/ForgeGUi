"""Schemas for the files of a project, for sprites and for effect sheets."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field, model_validator

from forge_studio.models.common import Hex, ToolInput

Kind = Literal["sound", "music", "sprite", "vfx", "ui", "picture", "video"]


class MediaFile(BaseModel):
    """A sound, tune, sprite, effect sheet, interface part, picture or video of the project."""

    name: str
    kind: Kind
    path: str
    info: dict[str, Any] = Field(description="Its recipe and facts, also in the .json next to it.")


class MediaData(BaseModel):
    file: MediaFile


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
    kind: Kind | None = Field(None, description="Only this kind.")


class MediaList(BaseModel):
    files: list[MediaFile]
