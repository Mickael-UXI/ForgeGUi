"""Real-world size sanity ranges per asset class, in metres.

These are rough, public-knowledge ranges for the *largest extent* of the bounding box (a T-posed
character is as wide as it is tall; a sword is long, not tall). They exist to catch order-of-
magnitude mistakes such as a prop exported in centimetres, not to judge design choices, so they
are wide on purpose and everything outside is a warning, never a proof of an error.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class AssetClass(StrEnum):
    prop_small = "prop_small"
    prop_medium = "prop_medium"
    prop_large = "prop_large"
    furniture = "furniture"
    weapon_handheld = "weapon_handheld"
    character_humanoid = "character_humanoid"
    creature_small = "creature_small"
    creature_large = "creature_large"
    vehicle_car = "vehicle_car"
    vehicle_large = "vehicle_large"
    building = "building"
    tree = "tree"
    vegetation_small = "vegetation_small"
    rock = "rock"
    terrain_tile = "terrain_tile"


@dataclass(frozen=True)
class ClassRange:
    asset_class: AssetClass
    min_m: float
    max_m: float
    examples: str


CLASS_RANGES: dict[AssetClass, ClassRange] = {
    r.asset_class: r
    for r in (
        ClassRange(AssetClass.prop_small, 0.03, 0.6, "cup, bottle, key, potion, book"),
        ClassRange(AssetClass.prop_medium, 0.3, 2.5, "crate, barrel, chair, lantern, chest"),
        ClassRange(AssetClass.prop_large, 1.5, 8.0, "wagon, vending machine, statue, small boat"),
        ClassRange(AssetClass.furniture, 0.3, 3.5, "stool, table, sofa, wardrobe"),
        ClassRange(AssetClass.weapon_handheld, 0.15, 2.2, "dagger, sword, axe, spear, bow"),
        ClassRange(AssetClass.character_humanoid, 1.0, 2.5, "adult or child biped, arms included"),
        ClassRange(AssetClass.creature_small, 0.05, 1.0, "rat, cat, bird, insect"),
        ClassRange(AssetClass.creature_large, 1.0, 12.0, "horse, bear, dragon"),
        ClassRange(AssetClass.vehicle_car, 2.5, 7.0, "car, van, pickup"),
        ClassRange(AssetClass.vehicle_large, 6.0, 60.0, "bus, truck, boat, aircraft"),
        ClassRange(AssetClass.building, 3.0, 150.0, "hut, house, tower, warehouse"),
        ClassRange(AssetClass.tree, 2.0, 40.0, "sapling to full-grown tree"),
        ClassRange(AssetClass.vegetation_small, 0.05, 2.5, "grass tuft, flower, bush"),
        ClassRange(AssetClass.rock, 0.1, 10.0, "pebble to boulder"),
        ClassRange(AssetClass.terrain_tile, 10.0, 5000.0, "terrain chunk, ground tile"),
    )
}

# Anything outside this is suspicious whatever the class: below a millimetre or beyond 10 km.
ABSOLUTE_MIN_M = 1e-3
ABSOLUTE_MAX_M = 1e4

# Common unit mix-ups: (factor to multiply the measured size by, what probably happened).
UNIT_MISTAKES: tuple[tuple[float, str], ...] = (
    (0.01, "centimetres exported as if they were metres"),
    (0.001, "millimetres exported as if they were metres"),
    (0.0254, "inches exported as if they were metres"),
    (100.0, "metres exported as if they were centimetres"),
    (1000.0, "metres exported as if they were millimetres"),
)


def likely_unit_mistake(extent_m: float, low: float, high: float) -> tuple[float, str] | None:
    """The first common unit mix-up that would bring ``extent_m`` back into [low, high]."""
    for factor, reason in UNIT_MISTAKES:
        if low <= extent_m * factor <= high:
            return factor, reason
    return None


def class_range(asset_class: str) -> ClassRange:
    try:
        return CLASS_RANGES[AssetClass(asset_class)]
    except ValueError:
        valid = ", ".join(c.value for c in AssetClass)
        raise KeyError(f"unknown asset class '{asset_class}'; valid: {valid}") from None
