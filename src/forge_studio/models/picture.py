"""Schemas for thumbnails, covers and icons."""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated, Any, Literal, TypeAlias, get_args

from pydantic import BaseModel, Field, model_validator

from forge_studio.media import poster
from forge_studio.media.draw import FontName
from forge_studio.media.icons import ICONS
from forge_studio.models.common import ToolInput
from forge_studio.models.media import MediaFile
from forge_studio.models.ui import Rgb

if TYPE_CHECKING:
    MarkKind: TypeAlias = str
else:
    MarkKind = Literal[tuple(poster.MARKS) + tuple(ICONS)]

Format = Literal["roblox", "roblox_icon", "youtube", "square", "vertical", "banner"]
Template = Literal["hero", "versus", "update", "before_after", "reward", "scene", "horror", "icon"]
BackKind = Literal["rays", "gradient", "split", "bokeh", "halftone", "speed"]
Effect = Literal["sparkles", "embers", "snow", "confetti"]
assert set(get_args(Format)) == set(poster.FORMATS)
assert set(get_args(Template)) == set(poster.TEMPLATES)
assert set(get_args(BackKind)) == set(poster.BACKS) and set(get_args(Effect)) == set(poster.EFFECTS)

At = Annotated[float, Field(ge=-0.5, le=1.5)]
NoneOr = Literal["none"]


class PosterSubject(ToolInput):
    """What is left out comes from the template's place for it."""

    picture: str = Field(max_length=80, description="Name of a render, sprite or picture of the project. Render it with transparent=true, look 'hero' and at least 900 pixels high.")  # fmt: skip
    x: At | None = Field(None, description="Its middle, from 0 (left) to 1 (right).")
    y: At | None = Field(None, description="Its middle, from 0 (top) to 1 (bottom).")
    height: float | None = Field(None, gt=0.02, le=3, description="Part of the picture's height. More than 1 cuts it on purpose, such as only a face.")  # fmt: skip
    flip: bool | None = Field(None, description="Mirror it, so that it looks into the picture.")
    tilt: float | None = Field(None, ge=-180, le=180, description="Degrees to the left.")
    outline: Rgb | NoneOr | None = Field(
        None, description="Line around it. White is usual; 'none' for no line."
    )
    glow: Rgb | NoneOr | None = Field(None, description="Light behind it.")
    front: bool = Field(False, description="In front of the words.")
    opacity: float = Field(1.0, ge=0, le=1)


class PosterText(ToolInput):
    text: str = Field(min_length=1, max_length=80, description="1 to 4 words. A line break is kept.")  # fmt: skip
    role: Literal["title", "label", "vs"] | None = Field(None, description="Which place of the template it takes. Left out: the next one.")  # fmt: skip
    x: At | None = Field(None, description="Its middle, from 0 to 1.")
    y: At | None = Field(None, description="Its middle, from 0 to 1.")
    size: float | None = Field(None, ge=0.02, le=1, description="Height of its letters as part of the picture's height; 0.15 to 0.25 for the main word.")  # fmt: skip
    color: Rgb | None = None
    low_color: Rgb | NoneOr | None = Field(None, description="The colour runs into this one at the bottom.")  # fmt: skip
    outline: Rgb | NoneOr | None = None
    box: Rgb | NoneOr | None = Field(None, description="A filled label behind it.")
    font: FontName | None = Field(
        None,
        description="LilitaOne and Bungee are loud, RussoOne technical, Cinzel old, Creepster scary.",
    )
    tilt: float | None = Field(None, ge=-90, le=90)
    width: float | None = Field(None, gt=0.05, le=1, description="Part of the picture's width that it may use; it breaks into lines or gets smaller.")  # fmt: skip


class PosterMark(ToolInput):
    kind: MarkKind = Field(description="arrow (from x, y to to_x, to_y), circle, burst, or an icon by its name.")  # fmt: skip
    x: At
    y: At
    to_x: At = 0.5
    to_y: At = 0.5
    size: float = Field(0.2, gt=0.01, le=2, description="Part of the picture's height.")
    color: Rgb = "#FFD91F"


class PosterBack(ToolInput):
    kind: BackKind | None = Field(None, description="rays, gradient (light in the middle), split (two halves), bokeh, halftone or speed.")  # fmt: skip
    color: Rgb | None = Field(None, description="At the top, in the middle, or the left half.")
    second_color: Rgb | None = Field(None, description="At the bottom, outside, or the right half.")
    picture: str | None = Field(None, max_length=80, description="A render or picture of the project that fills everything instead.")  # fmt: skip
    blur: float = Field(0.0, ge=0, le=0.1, description="For a picture; 0.01 keeps eyes on the subject.")  # fmt: skip
    dark: float = Field(0.0, ge=0, le=1, description="Darker, so that words stand out.")


class CreateThumbnailInput(ToolInput):
    name: str = Field(min_length=1, max_length=60, description="Name of the file.")
    format: Format = Field(
        "roblox",
        description="roblox 1920x1080 (game page), roblox_icon 512x512, youtube 1280x720, square 1080, vertical 1080x1920, "
        "banner 1500x500.",
    )
    template: Template = Field(
        "hero",
        description="hero: one subject, big words. versus: two halves and VS. update: subject beside NEW. before_after: small and "
        "grey to large and bright with an arrow. reward: gold and confetti. scene: a picture of the map behind it. horror. icon: "
        "one face, no words.",
    )
    title: str | None = Field(None, min_length=1, max_length=60, description="The large words, 1 to 4 of them.")  # fmt: skip
    subtitle: str | None = Field(None, min_length=1, max_length=60, description="A small label, such as UPDATE 2.")  # fmt: skip
    subjects: Annotated[list[PosterSubject], Field(max_length=8)] = Field(
        default_factory=list, description="Who is in it: names of renders with a transparent background. The first is the largest."
    )  # fmt: skip
    texts: Annotated[list[PosterText], Field(max_length=8)] = Field(
        default_factory=list,
        description="More words, or the title and the label with other settings: they take the template's places in order.",
    )
    marks: Annotated[list[PosterMark], Field(max_length=12)] | None = Field(None, description="Instead of the template's.")  # fmt: skip
    background: PosterBack = Field(
        default_factory=PosterBack, description="Left out: the template's."
    )
    effects: Annotated[list[Effect], Field(max_length=4)] | None = Field(None, description="Instead of the template's; [] for none.")  # fmt: skip
    vignette: float | None = Field(None, ge=0, le=1, description="Dark corners.")
    seed: int = Field(1, ge=0, le=2**31 - 1, description="Another number, other sparkles.")

    @model_validator(mode="after")
    def _one_way(self) -> CreateThumbnailInput:
        if self.texts and (self.title or self.subtitle):
            raise ValueError("give title and subtitle, or texts, not both")
        return self


class PosterFinding(BaseModel):
    level: Literal["wrong", "look"] = Field(description="wrong: change it. look: worth a look.")
    part: str
    rule: str
    says: str


class ThumbnailData(BaseModel):
    file: MediaFile
    findings: list[PosterFinding] = Field(description="Measured at the size of a list.")
    placed: list[dict[str, Any]] = Field(description="Where every part is, from 0 to 1.")
