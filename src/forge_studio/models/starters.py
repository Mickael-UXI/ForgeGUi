"""Schemas of ready games."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from forge_studio.models.common import ToolInput
from forge_studio.models.creation import SEED
from forge_studio.models.maps import MapTheme


class CreateGameStarterInput(ToolInput):
    game: Literal["tycoon", "obby"] = Field(
        description="tycoon: each player takes a factory, steps on pads to buy droppers, upgraders "
        "and vaults in turn, collects the money at the till and is reborn once it is complete. "
        "obby: ten stages of jumps with lava, moving platforms, glass and turning bars, "
        "checkpoints, coins, trails to buy, skipping a stage and boards of the best times."
    )
    theme: MapTheme = Field("candy", description="Colours, plants, landmarks and light of the map.")
    title: str = Field(
        "", max_length=28,
        description="The game's name, on the large sign of the map and on the folder. Empty: the "
        "usual one.",
    )  # fmt: skip
    language: Literal["pt", "en"] = Field(
        "pt", description="Of every word a player reads, and of the README."
    )
    seed: int = SEED


class GameStarterData(BaseModel):
    name: str = Field(description="The game's name.")
    folder: str = Field(description="The Rojo project: src/, map/ and default.project.json.")
    place_file: str = Field(description="The whole game in one file that Roblox Studio opens.")
    files: int = Field(description="How many files were written.")
