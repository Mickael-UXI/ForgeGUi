"""Schemas of maps for games."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from forge_studio.models.common import ToolInput
from forge_studio.models.creation import SEED
from forge_studio.models.modeling import SnapshotFlag


class CreateGameMapInput(ToolInput):
    game: Literal["steal"] = Field(
        description="steal: creatures come along a belt, everybody has a base with pedestals, and "
        "others break in ('Steal a ...')."
    )
    theme: Literal[
        "dragon", "meadow", "jungle", "candy", "snow", "desert", "haunted", "neon"
    ] = Field(description="Decides the colours, the plants, the landmarks and the light.")  # fmt: skip
    title: str = Field(
        "", max_length=28,
        description="On the large sign, such as 'Steal a Dragon'. Empty: the usual one.",
    )  # fmt: skip
    language: Literal["en", "pt"] = Field("en", description="Of the signs: shop, sell and so on.")
    places: int | None = Field(None, ge=2, le=12, description="Bases for players. Default: 8.")
    slots: int = Field(8, ge=4, le=12, description="Pedestals for creatures in each base.")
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
