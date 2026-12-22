"""Schemas for the parts of a game's interface and for whole screens."""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated, Any, Literal, TypeAlias, get_args

from pydantic import BaseModel, Field, model_validator

from forge_studio.media.icons import ICONS
from forge_studio.media.screen import DEVICES, KINDS, PLACES
from forge_studio.media.screens import TEMPLATES
from forge_studio.media.uikit import LOOKS
from forge_studio.models.common import ToolInput
from forge_studio.models.media import MediaFile

if TYPE_CHECKING:
    IconName: TypeAlias = str
else:
    IconName = Literal[tuple(ICONS)]

Style = Literal["cartoon", "fantasy", "scifi", "pixel", "minimal", "wood", "spooky"]
Template = Literal[
    "main_menu", "hud", "inventory", "shop", "settings", "quests", "leaderboard", "reward", "dialog", "loading",
]  # fmt: skip
Device = Literal["phone_landscape", "phone_portrait", "tablet", "desktop"]
PartKind = Literal[
    "stack", "row", "column", "grid", "window", "card", "text", "title", "button", "icon", "slot", "bar",
    "toggle", "check", "field", "tabs", "badge", "line", "space", "picture",
]  # fmt: skip
Place = Literal["top_left", "top", "top_right", "left", "center", "right", "bottom_left", "bottom", "bottom_right"]  # fmt: skip
assert set(get_args(Style)) == set(LOOKS) and set(get_args(Template)) == set(TEMPLATES)
assert set(get_args(Device)) == set(DEVICES) and set(get_args(PartKind)) == set(KINDS)
assert set(get_args(Place)) == set(PLACES)

Rgb = Annotated[str, Field(pattern=r"^#[0-9a-fA-F]{6}$")]
Role = Literal[
    "panel", "ink", "primary", "secondary", "accent", "outline", "good", "danger", "page"
]
PartId = Annotated[str, Field(pattern=r"^[A-Za-z][A-Za-z0-9_]{0,39}$")]
Size = Annotated[float, Field(ge=1, le=4000)] | Literal["fit", "fill"]
Words = Annotated[str, Field(max_length=400)]
Colors = Annotated[
    dict[Role, Rgb],
    Field(
        description="Own colours in place of the style's: panel (windows), ink (text on them), primary (the main button), "
        "secondary, accent (what is selected), outline, good, danger, page (behind it in previews)."
    ),
]


class CreateUiKitInput(ToolInput):
    name: str = Field(min_length=1, max_length=60, description="Name of the kit.")
    style: Style = Field("cartoon", description="How it looks.")
    colors: Colors = Field(default_factory=dict)
    scale: Literal[1, 2, 3, 4] = Field(
        2, description="Pixels for each unit; 2 is right for phones."
    )
    title: str = Field("Inventory", min_length=1, max_length=24, description="Title in the overview picture.")  # fmt: skip


class UiPart(ToolInput):
    """One part of a screen. Sizes are units of the device; 44 are as wide as a fingertip."""

    id: PartId = Field(description="Its name in the code, such as buy_button.")
    kind: PartKind = Field(
        description="stack puts parts on a corner, a side or the middle; row, column and grid put them after each other; "
        "window has a title and a close button; card is a plain box. The others hold nothing."
    )
    inside: PartId | None = Field(None, description="Id of the part that holds it. Empty: the screen, which is a stack.")  # fmt: skip
    text: Words = Field(
        "", description="Words on it, the title of a window, or the hint in a field."
    )
    icon: IconName | None = Field(None, description="Icon on a button, a slot or a picture.")
    color: Role | Rgb | None = Field(
        None, description="A colour of the style by its role, or your own."
    )
    width: Size = Field("fit", description="Units, 'fit' for as wide as needed, 'fill' for all or an equal share.")  # fmt: skip
    height: Size = Field("fit", description="The same for the height.")
    padding: float | None = Field(None, ge=0, le=200, description="Free space inside of it.")
    gap: float = Field(10, ge=0, le=200, description="Space between the parts in it.")
    align: Literal["start", "center", "end", "stretch"] | None = Field(
        None,
        description="Across the direction of a row or column; for text, where the lines stand.",
    )
    justify: Literal["start", "center", "end", "between"] = Field(
        "start", description="Along the direction of a row or column."
    )
    columns: int = Field(4, ge=1, le=12, description="For a grid.")
    place: Place = Field("center", description="Where it stands in a stack.")
    x: float = Field(0, ge=-2000, le=2000, description="Moves it right from that place.")
    y: float = Field(0, ge=-2000, le=2000, description="Moves it down from that place.")
    size: float | None = Field(
        None, ge=6, le=200, description="Size of its letters, or of an icon."
    )
    value: float = Field(0, ge=0, le=20, description="Bar from 0 to 1, switch 0 or 1, or the number of the open tab.")  # fmt: skip
    state: Literal["normal", "hover", "pressed", "disabled", "selected"] = Field("normal", description="How it is shown.")  # fmt: skip
    badge: str = Field("", max_length=8, description="Small mark on its corner, such as a count.")
    opacity: float = Field(1.0, ge=0, le=1, description="1 is solid.")
    scroll: bool = Field(False, description="A column or grid that people scroll.")
    items: Annotated[list[Annotated[str, Field(max_length=40)]], Field(max_length=8)] = Field(
        default_factory=list, description="Names of the tabs."
    )
    close: bool = Field(
        True, description="A window has a button that closes it, with the id 'close'."
    )
    picture: str | None = Field(
        None,
        max_length=80,
        description="A sprite, picture or effect of the project to show, by its name.",
    )


class CreateUiScreenInput(ToolInput):
    name: str = Field(min_length=1, max_length=60, description="Name of the screen.")
    template: Template | None = Field(None, description="A ready screen to start from. Leave it out to give your own parts.")  # fmt: skip
    parts: Annotated[list[UiPart], Field(max_length=200)] = Field(
        default_factory=list,
        description="The whole screen, or with a template only what is different: a part with an id of the template replaces "
        "that part, a new id is added.",
    )
    remove: Annotated[list[PartId], Field(max_length=100)] = Field(
        default_factory=list,
        description="Parts of the template to leave out, with everything in them.",
    )
    texts: dict[PartId, Words] = Field(default_factory=dict, description="Other words for parts of the template, by id.")  # fmt: skip
    style: Style = Field(
        "cartoon", description="How it looks; the same styles as forge_create_ui_kit."
    )
    colors: Colors = Field(default_factory=dict)
    device: Device = Field("phone_landscape", description="The screen it is designed for.")
    language: Literal["en", "pt"] = Field("en", description="Language of the template's words.")
    backdrop: str | None = Field(None, max_length=80, description="A picture of the project behind it in the preview.")  # fmt: skip

    @model_validator(mode="after")
    def _something(self) -> CreateUiScreenInput:
        if self.template is None and not self.parts:
            raise ValueError("give a template, parts, or both")
        if self.template is None and (self.remove or self.texts):
            raise ValueError(
                "remove and texts change a template; choose one, or change the parts themselves"
            )
        return self


class UiFinding(BaseModel):
    level: Literal["wrong", "look"] = Field(
        description="wrong: people will fail with it. look: worth a look."
    )
    part: str
    rule: str
    says: str


class UiKitData(BaseModel):
    file: MediaFile = Field(
        description="The overview. Its folder of files holds every part and kit.json."
    )
    contrast: dict[str, float] = Field(description="How well text can be read; 4.5 is the least for normal text.")  # fmt: skip


class UiScreenData(BaseModel):
    file: MediaFile = Field(description="The preview. Its folder holds the code and screen.json.")
    findings: list[UiFinding] = Field(description="What people would stumble over, measured.")
    parts: list[dict[str, Any]] = Field(
        description="Every part with its place and size on the device."
    )
