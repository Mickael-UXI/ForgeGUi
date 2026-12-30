"""Schemas of maps for games."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from forge_studio.models.common import ToolInput
from forge_studio.models.creation import SEED
from forge_studio.models.modeling import SnapshotFlag

MapTheme = Literal[
    "dragon", "meadow", "jungle", "candy", "snow", "desert", "haunted", "neon", "blossom", "jade",
    "canyon",
]  # fmt: skip


class CreateGameMapInput(ToolInput):
    game: Literal["steal", "simulator", "tycoon", "obby", "arena", "lane"] = Field(
        description="steal: creatures come along a belt, everybody has a base with pedestals, and "
        "others break in ('Steal a ...'). simulator: a start with shops, and zones behind gates "
        "that open one after the other, each with eggs and things to break. tycoon: everybody "
        "builds a factory with droppers, a belt and pads to buy at, around a square. obby: stages "
        "of jumps over the sky, each with another kind of obstacle and a checkpoint before it, "
        "from a start up to the finish. arena: two castles, three lanes with cover and zones to "
        "capture between them, stands with a crowd, and a lobby behind glass for those who wait. "
        "lane: a long stud-block corridor through one land after another, between two steps of "
        "cliffs, with a lobby of shops in front and a trophy at the end, as speed, race, escape and "
        "'+1 per step' games have."
    )
    theme: MapTheme = Field(description="Decides the colours, the plants, the landmarks and the light.")  # fmt: skip
    title: str = Field(
        "", max_length=28,
        description="On the large sign, such as 'Steal a Dragon'. Empty: the usual one.",
    )  # fmt: skip
    language: Literal["en", "pt"] = Field("en", description="Of the signs: shop, sell and so on.")
    places: int | None = Field(
        None, ge=2, le=12,
        description="steal: bases for players (8). simulator: zones (5). tycoon: plots (6). "
        "obby: stages (10). arena: zones to capture (3). lane: lands along the way (6).",
    )  # fmt: skip
    studs: bool | None = Field(
        None,
        description="The bumps of toy bricks on every block, as speed and escape games have them. "
        "Empty: only a lane has them.",
    )  # fmt: skip
    zones: list[MapTheme] = Field(
        default_factory=list, max_length=12,
        description="simulator and lane: the theme of each zone or land in order. Empty: the others "
        "in turn.",
    )  # fmt: skip
    slots: int = Field(
        8, ge=4, le=12,
        description="steal: pedestals in each base. simulator: things to break in each zone. "
        "tycoon: things to buy on each plot. obby: jumps in each stage. "
        "arena: things to hide behind, for each team. lane: places along each land.",
    )  # fmt: skip
    size: Literal["compact", "normal", "large"] = Field(
        "normal", description="How much room is between the things."
    )
    density: float = Field(1.0, ge=0, le=1.5, description="How much grows there.")
    seed: int = SEED
    name: str = Field(
        "Map", min_length=1, max_length=40, description="Of the collection and of the files."
    )
    replace: bool = Field(
        False, description="Take the place of the map of this name that was built before."
    )
    snapshot: bool = SnapshotFlag


class GameMapData(BaseModel):
    collection: str
    game: str
    theme: str
    look: str = Field(description="The look of forge_render_preview that fits the theme.")
    size_studs: list[float] = Field(description="Width and depth of the land. 1 stud is 0.28 m.")
    objects: int
    tris: int
    places: dict[str, list[float]] = Field(
        description="Where things belong: x, y, z in metres for location, and rotation_deg, for a "
        "creature or character that looks the right way there."
    )
    roblox_model: str = Field(description=".rbxmx, to be dragged into a game in Roblox Studio.")
    roblox_place: str = Field(description=".rbxlx: a place with the map and its light, to try it.")
    roblox_parts: int
    snapshot_id: str | None = None
