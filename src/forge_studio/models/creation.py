"""Schemas for characters, animations, props and maps."""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, Field, model_validator

from forge_studio.models.common import ToolInput, Vec3
from forge_studio.models.modeling import ObjectList, ObjectName, SnapshotFlag
from forge_studio.models.objects import ObjectInfo

Color = Annotated[str, Field(min_length=3, max_length=20)]
NAME = Field(None, min_length=1, max_length=50, description="Name of the new object.")
SEED = Field(1, ge=0, le=2**31 - 1, description="Another number gives another variation.")


class RigKind(StrEnum):
    humanoid = "humanoid"
    quadruped = "quadruped"


class RigInfo(BaseModel):
    name: str
    kind: str | None = Field(None, description="Empty for a skeleton that Forge did not make.")
    bones: list[str]
    meshes: list[str] = Field(description="Meshes that this skeleton moves.")


class ClipInfo(BaseModel):
    name: str
    target: str = Field(description="The skeleton or object that carries the clip.")
    frames: int
    seconds: float
    loop: bool = Field(description="Whether its end fits its start.")
    active: bool = Field(description="Whether the scene shows it now.")


# --- characters ----------------------------------------------------------------------------------


class CharacterColors(ToolInput):
    skin: Color | None = Field(None, description="Skin, or the muzzle of an animal.")
    top: Color | None = Field(None, description="Shirt, or the fur of an animal.")
    bottom: Color | None = Field(None, description="Trousers, or an animal's lower legs and ears.")
    shoes: Color | None = Field(None, description="Shoes, or paws.")
    hair: Color | None = Field(None, description="Hair, or horns.")


class CreateCharacterInput(ToolInput):
    kind: RigKind = Field(RigKind.humanoid, description="Two legs or four.")
    name: str = Field("Character", min_length=1, max_length=50, description="Name of the mesh.")
    style: Literal["rounded", "blocky"] = Field("rounded", description="Soft or angular parts.")
    height: float = Field(
        1.7, ge=0.1, le=50, description="Height in metres up to the top of the head."
    )
    build: float = Field(0.5, ge=0, le=1, description="0 is slim, 1 is broad.")
    head_scale: float = Field(
        1.25, ge=0.6, le=2.5, description="1 is lifelike, 2 is a cute, large head."
    )
    hair: Literal["none", "short", "long"] = Field("short", description="Humanoids only.")
    horns: bool = Field(False, description="Quadrupeds only.")
    colors: CharacterColors = Field(
        default_factory=CharacterColors, description="Hex or basic names; each has a default."
    )
    location: Vec3 = Field(
        default_factory=lambda: [0.0, 0.0, 0.0], description="Where the feet stand, metres."
    )


class CharacterData(BaseModel):
    object: ObjectInfo
    rig: RigInfo
    clips: list[str] = Field(description="Clips that forge_animate_character has for this kind.")
    weights: str | None = Field(
        None, description="How the mesh was tied to the bones: 'heat' or 'distance'."
    )
    snapshot_id: str | None = None


class AddRigInput(ToolInput):
    object: ObjectName = Field(description="A mesh that stands on its feet and faces -Y.")
    kind: RigKind = Field(description="Two legs or four.")
    arms: Literal["t_pose", "a_pose", "down"] = Field(
        "t_pose", description="How a humanoid mesh holds its arms."
    )
    snapshot: bool = SnapshotFlag


# --- animation -----------------------------------------------------------------------------------


class CharacterClip(StrEnum):
    idle = "idle"
    walk = "walk"
    run = "run"
    jump = "jump"
    attack = "attack"
    wave = "wave"
    dance = "dance"
    sit = "sit"
    fall = "fall"


class AnimateCharacterInput(ToolInput):
    target: ObjectName = Field(description="The character's mesh or its skeleton.")
    clips: Annotated[list[CharacterClip], Field(min_length=1, max_length=9)] = Field(
        description="Which clips to add. Quadrupeds have idle, walk, run, jump, attack and fall."
    )
    speed: float = Field(1.0, ge=0.1, le=5, description="2 is twice as fast.")
    strength: float = Field(1.0, ge=0.1, le=2, description="How large the movements are.")
    snapshot: bool = SnapshotFlag


class ObjectClip(StrEnum):
    spin = "spin"
    hover = "hover"
    swing = "swing"
    pulse = "pulse"
    bounce = "bounce"
    shake = "shake"
    open = "open"


class AnimateObjectInput(ToolInput):
    target: ObjectName = Field(description="An object without a skeleton.")
    clip: ObjectClip = Field(
        description="spin (coin), hover (pickup), swing (lamp), pulse (heart), bounce (ball), "
        "shake (hit), open (door or lid, around the origin; set it with forge_set_pivot)."
    )
    axis: Literal["x", "y", "z"] = Field(
        "z", description="Axis of the turning clips: spin, swing, shake and open."
    )
    amount: float | None = Field(
        None, ge=-3600, le=3600,
        description="Degrees for turning clips, metres for hover and bounce, share for pulse.",
    )  # fmt: skip
    seconds: float | None = Field(None, ge=0.05, le=60, description="Length of the clip.")
    name: str | None = Field(None, min_length=1, max_length=40, description="Name of the clip.")
    snapshot: bool = SnapshotFlag


class Keyframe(ToolInput):
    time: float = Field(ge=0, le=600, description="Seconds from the start.")
    bone: str | None = Field(
        None, max_length=63, description="Bone to move, for a target with a skeleton."
    )
    location: Vec3 | None = Field(
        None, description="Object: its place in the world. Bone: metres away from its rest place."
    )
    rotation_deg: Vec3 | None = Field(
        None,
        description="Object: its rotation. Bone: turn away from the rest pose around the "
        "character's axes (x to its left, y backwards, z up).",
    )
    scale: Vec3 | None = Field(None, description="Scale on each axis; 1 is unchanged.")

    @model_validator(mode="after")
    def _moves_something(self) -> Keyframe:
        if self.location is None and self.rotation_deg is None and self.scale is None:
            raise ValueError("a keyframe needs a location, a rotation_deg or a scale")
        return self


class SetKeyframesInput(ToolInput):
    target: ObjectName = Field(description="An object, a character's mesh or a skeleton.")
    name: str = Field(min_length=1, max_length=40, description="Name of the clip; same replaces.")
    keyframes: Annotated[list[Keyframe], Field(min_length=2, max_length=2000)] = Field(
        description="The poses, in any order. Repeat the first pose at the end to make a loop."
    )
    interpolation: Literal["smooth", "linear", "steps"] = Field(
        "smooth", description="How it moves between two keyframes."
    )
    loop: bool = Field(False, description="Note that the clip is meant to repeat.")
    snapshot: bool = SnapshotFlag


class ClipsData(BaseModel):
    clips: list[ClipInfo]
    rig: RigInfo | None = None
    snapshot_id: str | None = None


class ListAnimationsInput(ToolInput):
    target: str | None = Field(None, max_length=63, description="Only this object or skeleton.")
    keyframes_of: str | None = Field(
        None,
        max_length=63,
        description="Also return the keyframes of this clip, as forge_set_keyframes takes them.",
    )


class ClipKeys(BaseModel):
    clip: str
    target: str
    keyframes: list[Keyframe]
    interpolation: Literal["smooth", "linear", "steps"]
    loop: bool


class AnimationsData(BaseModel):
    fps: float
    rigs: list[RigInfo]
    clips: list[ClipInfo]
    keys: ClipKeys | None = None


class ManageAnimationInput(ToolInput):
    clip: str = Field(min_length=1, max_length=63, description="Name from forge_list_animations.")
    action: Literal["show", "rename", "delete"] = Field(
        description="show makes the scene and renders use it, at the given time."
    )
    time: float = Field(0.0, ge=0, le=600, description="For show: seconds from the start.")
    new_name: str | None = Field(None, min_length=1, max_length=63, description="For rename.")
    snapshot: bool = SnapshotFlag


# --- props and maps ------------------------------------------------------------------------------


class PropKind(StrEnum):
    tree = "tree"
    pine = "pine"
    palm = "palm"
    bush = "bush"
    rock = "rock"
    mushroom = "mushroom"
    crystal = "crystal"
    crate = "crate"
    barrel = "barrel"
    chest = "chest"
    fence = "fence"
    lamp = "lamp"
    house = "house"
    tower = "tower"
    bridge = "bridge"
    sword = "sword"
    shield = "shield"
    potion = "potion"
    coin = "coin"
    campfire = "campfire"
    table = "table"
    chair = "chair"


class CreatePropInput(ToolInput):
    kind: PropKind = Field(description="What to build.")
    name: str | None = NAME
    color: Color | None = Field(None, description="Main colour: leaves, roof, wood, blade grip.")
    height: float | None = Field(
        None, ge=0.01, le=500, description="Height in metres. Default: its usual size."
    )
    seed: int = SEED
    location: Vec3 = Field(
        default_factory=lambda: [0.0, 0.0, 0.0], description="Where it stands, metres."
    )
    rotation_deg: float = Field(0.0, ge=-360, le=360, description="Turn around the vertical axis.")


class PropData(BaseModel):
    object: ObjectInfo


class CreateTerrainInput(ToolInput):
    kind: Literal["hills", "mountains", "island", "canyon", "plains"] = Field(
        "hills", description="Shape of the land."
    )
    name: str = Field("Terrain", min_length=1, max_length=50, description="Name of the ground.")
    size: float = Field(60.0, ge=1, le=5000, description="Length of a side in metres.")
    height: float = Field(
        8.0, ge=0.01, le=1000, description="From the lowest to the highest place."
    )
    detail: int = Field(80, ge=4, le=400, description="Squares on a side; triangles = 2 x detail².")
    seed: int = SEED
    water: bool = Field(False, description="Add a flat water surface that fills the low places.")


class TerrainData(BaseModel):
    objects: list[ObjectInfo]


class ScatterInput(ToolInput):
    sources: ObjectList
    surface: ObjectName = Field(description="The mesh that they are placed on.")
    count: int = Field(50, ge=1, le=5000, description="How many copies; they share their mesh.")
    seed: int = SEED
    gap: float = Field(1.0, ge=0, le=1000, description="Smallest distance between two, in metres.")
    max_slope_deg: float = Field(35.0, ge=0, le=90, description="Leave steeper places empty.")
    scale_min: float = Field(0.8, ge=0.01, le=100, description="Smallest scale.")
    scale_max: float = Field(1.2, ge=0.01, le=100, description="Largest scale.")
    tilt: float = Field(0.0, ge=0, le=1, description="0 stands upright, 1 follows the slope.")
    lowest: float | None = Field(None, description="Nothing below this height (a water line).")
    highest: float | None = Field(None, description="Nothing above this height (a tree line).")
    snapshot: bool = SnapshotFlag

    @model_validator(mode="after")
    def _ordered(self) -> ScatterInput:
        if self.scale_min > self.scale_max:
            raise ValueError("scale_min is larger than scale_max")
        return self


class ScatterData(BaseModel):
    placed: int
    collection: str = Field(description="Collection that holds the copies.")
    names: list[str] = Field(description="The first 100 names.")
    snapshot_id: str | None = None


class CreateMapInput(ToolInput):
    kind: Literal["island", "forest", "village", "mountains", "canyon"] = Field(
        description="island (palms, beach, sea), forest, village (houses, square, paths), "
        "mountains (snow, pines) or canyon (river, crystals, tower)."
    )
    name: str = Field("Map", min_length=1, max_length=40, description="Prefix and collection.")
    size: float = Field(60.0, ge=20, le=400, description="Length of a side in metres.")
    density: float = Field(1.0, ge=0, le=3, description="How much grows and lies there.")
    seed: int = SEED
    snapshot: bool = SnapshotFlag


class MapData(BaseModel):
    collection: str
    ground: ObjectInfo
    counts: dict[str, int] = Field(description="What was placed, by kind.")
    objects: int
    tris: int
    snapshot_id: str | None = None
