"""Schemas for shots of the scene and for films put together from them."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field, model_validator

from forge_studio.models.common import ToolInput
from forge_studio.models.media import MediaFile
from forge_studio.models.picture import BackKind, PosterFinding
from forge_studio.models.render import Look, RenderEngine
from forge_studio.models.ui import Rgb

Shape = Literal["wide", "vertical", "square"]
Quality = Literal["draft", "normal", "high", "full"]
# The shorter side in pixels. All of them divide evenly, which the film format asks for.
SHORT_SIDE: dict[str, int] = {"draft": 180, "normal": 360, "high": 720, "full": 1080}
Move = Literal[
    "still", "orbit", "push_in", "pull_out", "slide", "rise", "flyover", "follow", "shake"
]
Name = Annotated[str, Field(min_length=1, max_length=80)]


def size_of(shape: Shape, quality: Quality) -> tuple[int, int]:
    short = SHORT_SIDE[quality]
    long = short * 16 // 9
    return {"wide": (long, short), "vertical": (short, long), "square": (short, short)}[shape]


class RenderVideoInput(ToolInput):
    name: str = Field(min_length=1, max_length=60, description="Name of the shot, such as 'hero_orbit'.")  # fmt: skip
    move: Move = Field(
        "orbit",
        description="What the camera does. orbit: around it (loops when amount is 360). push_in: closer, for tension. pull_out: "
        "reveals. slide: sideways, for depth. rise: up. flyover: over a map. follow: stays with a moving object. shake: a hit "
        "that dies away. still.",
    )
    amount: float | None = Field(
        None, ge=-720, le=720,
        description="Degrees for orbit (360), rise (55) and follow (0); times closer for push_in and pull_out (1.7); part of the "
        "distance for slide (0.5), of the size for flyover (1.1), of shaking (0.012).",
    )  # fmt: skip
    ease: bool = Field(False, description="Soft start and end for orbit and flyover. The others have it.")  # fmt: skip
    seconds: float = Field(3.0, ge=0.2, le=60, description="2 to 4 is a usual shot of a trailer.")
    shape: Shape = Field("wide", description="wide 16:9, vertical 9:16 or square.")
    quality: Quality = Field(
        "normal",
        description="Shorter side: draft 180, normal 360, high 720, full 1080 pixels. A frame takes about 0.7 s, 3 s, 10 s and "
        "20 s on four processor cores. Look at a draft first.",
    )
    rate: Literal[8, 12, 15, 24, 30, 60] = Field(24, description="Frames in a second. 24 for films, 12 for a draft.")  # fmt: skip
    look: Look = Field("studio", description="Light and background, as in forge_render_preview.")
    turn: float = Field(30.0, ge=-360, le=360, description="Where the camera starts: 0 front, 90 its left side.")  # fmt: skip
    rise: float = Field(12.0, ge=-89, le=89, description="Height of the camera in degrees; -10 makes it look big.")  # fmt: skip
    zoom: float = Field(1.0, ge=0.1, le=20, description="Above 1 is closer.")
    lens: float = Field(50.0, ge=8, le=300, description="24 is dramatic, 85 is calm.")
    tilt: float = Field(0.0, ge=-90, le=90, description="Leans the camera to a side, in degrees.")
    floor: bool = Field(True, description="A shadow on the ground. Leave out for maps.")
    objects: list[str] | None = Field(None, max_length=1000, description="Frame only these.")
    follow: str | None = Field(None, max_length=63, description="The object for the move 'follow'.")
    clips: list[Annotated[str, Field(max_length=63)]] = Field(
        default_factory=list, max_length=50,
        description="Animation clips that play, one for each object (names: forge_list_animations). Loops repeat until the end.",
    )  # fmt: skip
    engine: RenderEngine = Field(
        RenderEngine.cycles_cpu,
        description="'eevee' is many times faster but needs a graphics card or a display.",
    )
    samples: int = Field(6, ge=1, le=1024, description="6 with noise removal is enough for most shots.")  # fmt: skip
    wait: bool = Field(True, description="false returns a job_id immediately; better for long shots.")  # fmt: skip
    timeout_s: float = Field(600.0, gt=0, le=3600, description="How long to wait when wait=true.")
    max_minutes: float = Field(30.0, gt=0, le=720, description="It gives up after three frames if it would take longer.")  # fmt: skip

    @model_validator(mode="after")
    def _who(self) -> RenderVideoInput:
        if self.move == "follow" and not self.follow:
            raise ValueError("the move 'follow' needs the name of an object in follow")
        return self


class Caption(ToolInput):
    text: str = Field(min_length=1, max_length=120, description="Up to 6 words are read at a glance.")  # fmt: skip
    style: Literal["bold", "box", "plain"] = Field("bold", description="bold: large with an outline. box: on a dark label. plain: small and quiet.")  # fmt: skip
    place: Literal["top", "middle", "bottom"] = "bottom"
    size: float | None = Field(None, ge=0.02, le=0.5, description="Height of the letters as part of the shorter side.")  # fmt: skip
    color: Rgb = "#FFFFFF"


class TimedCaption(Caption):
    start: float = Field(ge=0, le=600, description="Second of the film.")
    end: float = Field(gt=0, le=600)


class TitleCard(ToolInput):
    title: str = Field(min_length=1, max_length=60)
    subtitle: str | None = Field(None, max_length=80)
    color: Rgb = "#1B2350"
    second_color: Rgb = "#070A1C"
    background: BackKind = "gradient"
    text_color: Rgb = "#FFFFFF"


class FilmScene(ToolInput):
    """A shot, a picture or a title card."""

    source: Name | None = Field(None, description="Name of a video, render or picture of the project.")  # fmt: skip
    kind: Literal["video", "picture"] | None = Field(None, description="Only if both have the name.")  # fmt: skip
    card: TitleCard | None = Field(None, description="Words on a background instead of a source.")
    seconds: float | None = Field(None, ge=0.2, le=120, description="Left out: all of a video, 3 for a picture, 2.5 for a card.")  # fmt: skip
    skip: float = Field(0.0, ge=0, le=600, description="Leave out this much at the start of a video.")  # fmt: skip
    move: Literal["none", "zoom_in", "zoom_out", "left", "right", "up", "down"] | None = Field(None, description="Slow move over a picture (zoom_in unless you say so) or a video (none).")  # fmt: skip
    fit: Literal["cover", "contain"] = Field("cover", description="cover cuts the edges, contain adds black.")  # fmt: skip
    transition: Literal["cut", "fade", "dip"] = Field("cut", description="From the scene before: fade mixes both, dip goes through black.")  # fmt: skip
    transition_s: float = Field(0.4, ge=0.05, le=3)
    caption: Caption | None = Field(None, description="Shown while the scene lasts.")
    sound: Name | None = Field(None, description="A sound of the project, at the start of the scene.")  # fmt: skip

    @model_validator(mode="after")
    def _one(self) -> FilmScene:
        if (self.source is None) == (self.card is None):
            raise ValueError("a scene has either a source or a card")
        return self


class FilmSound(ToolInput):
    name: Name
    start: float = Field(0.0, ge=0, le=600)
    skip: float = Field(0.0, ge=0, le=600)
    volume: float = Field(1.0, ge=0, le=2)
    fade_in: float = Field(0.0, ge=0, le=30)
    fade_out: float = Field(0.0, ge=0, le=30)


class EditVideoInput(ToolInput):
    name: str = Field(min_length=1, max_length=60, description="Name of the film.")
    shape: Shape = Field("wide", description="wide for YouTube and game pages, vertical for Shorts, Reels and TikTok, square.")  # fmt: skip
    quality: Quality = Field("high", description="Shorter side: draft 180, normal 360, high 720, full 1080 pixels.")  # fmt: skip
    rate: Literal[24, 30, 60] = Field(30, description="Frames in a second.")
    scenes: list[FilmScene] = Field(
        min_length=1, max_length=40, description="In order. The best moment first, the title last."
    )
    captions: list[TimedCaption] = Field(default_factory=list, max_length=60, description="At times of your own, over the scenes.")  # fmt: skip
    music: FilmSound | None = Field(None, description="A tune of the project. It fades out at the end by itself.")  # fmt: skip
    sounds: list[FilmSound] = Field(
        default_factory=list, max_length=20, description="Sounds at seconds of your own."
    )
    wait: bool = Field(True, description="false returns a job_id immediately.")
    timeout_s: float = Field(600.0, gt=0, le=3600, description="How long to wait when wait=true.")


class VideoFacts(BaseModel):
    width: int
    height: int
    frames: int
    fps: float
    seconds: float
    bytes: int


class VideoData(BaseModel):
    file: MediaFile | None = None
    video: VideoFacts | None = Field(None, description="Read back from the file.")
    findings: list[PosterFinding] = Field(default_factory=list)
    scenes: list[dict[str, Any]] = Field(default_factory=list, description="When each one starts and ends.")  # fmt: skip
    job_state: str
