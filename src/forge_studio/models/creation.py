"""Schemas for characters, animations, props and maps."""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from forge_studio.models.common import ToolInput, Vec3
from forge_studio.models.modeling import ObjectList, ObjectName, SnapshotFlag
from forge_studio.models.objects import ObjectInfo

Color = Annotated[str, Field(min_length=3, max_length=20)]
NAME = Field(None, min_length=1, max_length=50, description="Name of the new object.")
SEED = Field(1, ge=0, le=2**31 - 1, description="Another number gives another variation.")
TURN = Field(
    0.0, ge=-360, le=360, description="Turns it around the vertical axis. At 0 it looks to -Y."
)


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
    skin: Color | None = Field(None, description="Skin, or the muzzle and belly of an animal.")
    top: Color | None = Field(None, description="Shirt, or the fur of an animal.")
    bottom: Color | None = Field(None, description="Trousers, or an animal's lower legs and ears.")
    shoes: Color | None = Field(None, description="Shoes, or paws.")
    hair: Color | None = Field(None, description="Hair, fur of ears and tail, or an animal's mane.")
    eyes: Color | None = Field(None, description="The iris, or the light of glowing eyes.")
    accent: Color | None = Field(
        None, description="Cape, belt, hat, jacket, trims, muzzle, gems and other small parts."
    )
    metal: Color | None = Field(None, description="Armour and blades.")
    horns: Color | None = Field(None, description="Horns.")


class Role(StrEnum):
    hero = "hero"
    knight = "knight"
    wizard = "wizard"
    archer = "archer"
    pirate = "pirate"
    ninja = "ninja"
    viking = "viking"
    villager = "villager"
    farmer = "farmer"
    miner = "miner"
    chef = "chef"
    princess = "princess"
    king = "king"
    astronaut = "astronaut"
    robot = "robot"
    office_worker = "office_worker"
    student = "student"
    gamer = "gamer"
    zombie = "zombie"
    vampire = "vampire"
    witch = "witch"
    demon = "demon"
    angel = "angel"
    elf = "elf"
    orc = "orc"
    alien = "alien"
    cat_person = "cat_person"
    fox_person = "fox_person"
    bunny_person = "bunny_person"
    lizard_person = "lizard_person"


Animal = Literal[
    "dog", "cat", "fox", "wolf", "bear", "lion", "horse", "cow", "pig", "rabbit", "deer", "dragon"
]
Item = Literal[
    "none", "sword", "katana", "greatsword", "pistol", "dagger", "axe", "hammer", "pickaxe", "spear", "staff", "wand",
    "torch", "lantern", "book", "shield",
]  # fmt: skip


class CreateCharacterInput(ToolInput):
    kind: RigKind = Field(RigKind.humanoid, description="Two legs or four.")
    name: str = Field("Character", min_length=1, max_length=50, description="Name of the mesh.")
    role: Role | None = Field(
        None,
        description="Humanoids: a ready-made look with face, clothes, gear and colours. Anything "
        "else you set replaces that part of it.",
    )
    animal: Animal = Field("dog", description="Quadrupeds: which animal, with its own colours.")
    style: Literal["rounded", "blocky", "brick"] = Field(
        "rounded", description="Soft parts, angular parts, or square ones like a toy figure."
    )
    height: float = Field(
        1.7, ge=0.1, le=50, description="Height in metres up to the top of the head."
    )
    build: float = Field(0.5, ge=0, le=1, description="0 is slim, 1 is broad.")
    head_scale: float = Field(
        1.25, ge=0.6, le=2.5, description="1 is lifelike, 2 is a cute, large head."
    )
    eyes: Literal["dots", "round", "anime", "sleepy", "happy", "glow", "visor", "none"] = Field(
        "dots", description="Humanoids only, like all parts below up to left_hand."
    )
    brows: Literal["none", "flat", "angry", "worried", "thick"] = Field(
        "none", description="They carry most of the mood."
    )
    nose: Literal["none", "small", "big", "snout"] = Field(
        "small", description="A snout has its own mouth."
    )
    mouth: Literal["none", "smile", "line", "frown", "grin", "open", "fangs"] = Field(
        "smile", description="Shape of the mouth."
    )
    marks: Annotated[
        list[Literal["blush", "freckles", "scar", "war_paint", "stitches"]], Field(max_length=5)
    ] = Field(default_factory=list, description="Small things on the face.")
    beard: Literal["none", "moustache", "goatee", "full", "long"] = Field(
        "none", description="In the colour of the hair."
    )
    hair: Literal[
        "none", "short", "spiky", "bob", "long", "ponytail", "twin_tails", "bun", "mohawk",
        "afro", "curly", "braids",
    ] = Field("short", description="Under most hats, hair that stands up is made short.")  # fmt: skip
    ears: Literal["human", "elf", "pointy", "round", "long", "floppy", "none"] = Field(
        "human", description="pointy, round, long and floppy are animal ears on top of the head."
    )
    horns: Literal["none", "small", "curved", "ram", "antlers", "unicorn"] = Field(
        "none", description="Humanoids and animals. Cow, deer and dragon have some by default."
    )
    headwear: Literal[
        "none", "cap", "beanie", "wizard", "witch", "crown", "straw", "cowboy", "top_hat", "chef",
        "pirate", "knight", "viking", "hood", "helmet", "hard_hat", "headband", "headphones", "halo",
    ] = Field("none", description="helmet is a closed one, for space.")  # fmt: skip
    outfit: Literal[
        "tshirt", "hoodie", "jacket", "suit", "overalls", "tunic", "dress", "robe", "armor",
        "jumpsuit", "bare",
    ] = Field("tshirt", description="bare is a bare chest with shorts.")  # fmt: skip
    boots: bool = Field(False, description="High boots in the colour of the shoes.")
    emblem: bool = Field(False, description="A sign on the chest of a tshirt, hoodie or tunic.")
    back: Literal["none", "cape", "backpack", "bat_wings", "feather_wings", "jetpack"] = Field(
        "none", description="What hangs on the back."
    )
    tail: Literal["none", "cat", "fox", "devil", "lizard", "bunny"] = Field(
        "none", description="Animals always have their own."
    )
    right_hand: Item = Field("none", description="What it holds. It moves with the hand.")
    left_hand: Item = Field("none", description="What it holds. A shield sits on the lower arm.")
    colors: CharacterColors = Field(
        default_factory=CharacterColors, description="Hex or basic names; each has a default."
    )
    location: Vec3 = Field(
        default_factory=lambda: [0.0, 0.0, 0.0], description="Where the feet stand, metres."
    )
    rotation_deg: float = TURN

    @field_validator("horns", mode="before")
    @classmethod
    def _yes_or_no(cls, value: object) -> object:
        return {True: "small", False: "none"}[value] if isinstance(value, bool) else value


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
    # Made for Roblox's R15 body; see forge_studio.roblox_clips.
    aparar = "aparar"
    atingido = "atingido"
    aura_flutuar = "aura_flutuar"
    bloquear = "bloquear"
    combo_1 = "combo_1"
    combo_2 = "combo_2"
    combo_3 = "combo_3"
    conjurar_circulo = "conjurar_circulo"
    correr_katana = "correr_katana"
    costas_guardar = "costas_guardar"
    costas_sacar = "costas_sacar"
    dash = "dash"
    espadao_golpe_1 = "espadao_golpe_1"
    espadao_golpe_2 = "espadao_golpe_2"
    espadao_idle = "espadao_idle"
    esquiva = "esquiva"
    florear = "florear"
    iai_corte = "iai_corte"
    katana_guardar = "katana_guardar"
    katana_idle = "katana_idle"
    katana_sacar = "katana_sacar"
    pistola_atirar = "pistola_atirar"
    pistola_guardar = "pistola_guardar"
    pistola_idle = "pistola_idle"
    pistola_recarregar = "pistola_recarregar"
    pistola_sacar = "pistola_sacar"
    pouso_heroico = "pouso_heroico"


class AnimateCharacterInput(ToolInput):
    target: ObjectName = Field(description="The character's mesh or its skeleton.")
    clips: Annotated[list[CharacterClip], Field(min_length=1, max_length=9)] = Field(
        description="Which clips to add. Quadrupeds have idle, walk, run, jump, attack and fall. "
        "Those with Portuguese names are for humanoids: drawing (sacar) and sheathing (guardar) a "
        "katana, a greatsword (costas, espadao) or a pistol, combos, block, parry, dodge, dash, "
        "a spell and a hero landing. They look right when right_hand holds that weapon."
    )
    speed: float = Field(1.0, ge=0.1, le=5, description="2 is twice as fast.")
    strength: float = Field(
        1.0, ge=0.1, le=2, description="How large the movements are; the R15 clips ignore it."
    )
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


RobloxClip = Literal[
    "aparar",
    "atingido",
    "aura_flutuar",
    "bloquear",
    "combo_1",
    "combo_2",
    "combo_3",
    "conjurar_circulo",
    "correr_katana",
    "costas_guardar",
    "costas_sacar",
    "dash",
    "espadao_golpe_1",
    "espadao_golpe_2",
    "espadao_idle",
    "esquiva",
    "florear",
    "iai_corte",
    "katana_guardar",
    "katana_idle",
    "katana_sacar",
    "pistola_atirar",
    "pistola_guardar",
    "pistola_idle",
    "pistola_recarregar",
    "pistola_sacar",
    "pouso_heroico",
]


class ExportRobloxClipsInput(ToolInput):
    clips: Annotated[list[RobloxClip], Field(min_length=1, max_length=30)] = Field(
        description="Which of the R15 clips to write."
    )
    kit: bool = Field(
        False,
        description="Also write the Luau player, the weapon rig, the server script that decides "
        "hits, all clips and a Rojo project, so that they play without being published.",
    )


class RobloxClipFile(BaseModel):
    clip: str
    path: str
    seconds: float
    loop: bool
    markers: list[str] = Field(description="Events in it, such as Hit at the moment of damage.")


class RobloxClipsData(BaseModel):
    folder: str
    files: list[RobloxClipFile]
    kit: list[str] = Field(description="Files of the kit, by their path in the folder.")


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
    look: Literal["smooth", "faceted"] = Field(
        "smooth",
        description="smooth: rounded corners and soft shading, the default. faceted: hard low-poly "
        "faces, only when the user asks for that style.",
    )


class PropData(BaseModel):
    object: ObjectInfo


Pair = Annotated[
    list[Annotated[float, Field(ge=-1000, le=1000)]], Field(min_length=2, max_length=2)
]
Points = Annotated[list[Vec3], Field(min_length=2, max_length=200)]


class ModelPart(ToolInput):
    """One shape. X is right, -Y is the front, Z is up; everything in metres."""

    name: str = Field(min_length=1, max_length=40, description="What it is, such as 'guard'.")
    shape: Literal["box", "ball", "lathe", "tube", "plate"] = Field(
        description="box and ball need size. lathe turns a profile around Z: bottles, wheels, "
        "handles, gems with few sides. tube follows a path: horns, cables, limbs, hoops. plate "
        "cuts an outline out of a sheet: blades, shields, signs, wings."
    )
    size: Vec3 | None = Field(None, description="box and ball: width, depth and height.")
    taper: float = Field(1.0, ge=0, le=3, description="box: how wide the upper side is.")
    detail: int = Field(3, ge=1, le=4, description="ball: 1 is a rough gem, 3 is round.")
    profile: Annotated[list[Pair], Field(min_length=2, max_length=100)] | None = Field(
        None,
        description="lathe: [radius, height] from the bottom to the top. Radius 0 makes a point; "
        "the same first and last pair make a ring.",
    )
    path: Points | None = Field(None, description="tube: the points of its middle line.")
    widths: Annotated[list[Pair], Field(min_length=1, max_length=200)] = Field(
        default_factory=lambda: [[0.05, 0.05]],
        description="tube: [width, depth] for all of it or for every point; [0, 0] is a point.",
    )
    smooth_steps: int = Field(1, ge=1, le=12, description="tube: more bends the path softly.")
    sides: int = Field(20, ge=3, le=64, description="lathe and tube: corners around; 4 is square.")
    outline: Annotated[list[Pair], Field(min_length=3, max_length=200)] | None = Field(
        None, description="plate: [x, z] corners in order; it faces the front."
    )
    thickness: float = Field(0.02, gt=0, le=100, description="plate: depth along Y.")
    edge: float = Field(
        0.0, ge=0, le=100, description="plate: how far from the border it gets thin, as a blade."
    )
    color: Color = Field("#9AA0A8", description="Hex or a basic name.")
    roughness: float = Field(0.6, ge=0, le=1, description="0 is a mirror, 1 is chalk.")
    metallic: float = Field(0.0, ge=0, le=1, description="1 for bare metal.")
    smooth: bool = Field(True, description="Soft shading; edges that bend sharply stay hard.")
    bevel: float | None = Field(
        None,
        ge=0,
        le=10,
        description="Width of the rounding along hard edges. Leave it out: the edges are then "
        "rounded to suit the part. 0 keeps sharp corners, only for a cube-like look on purpose.",
    )
    bevel_steps: int = Field(3, ge=1, le=4, description="1 is a flat cut, 3 is round.")
    at: Vec3 = Field(default_factory=lambda: [0.0, 0.0, 0.0], description="Where its middle is.")
    turn: Vec3 = Field(
        default_factory=lambda: [0.0, 0.0, 0.0], description="Degrees around X, then Y, then Z."
    )
    mirror: bool = Field(False, description="A second one on the other side of X = 0.")
    around: int = Field(1, ge=1, le=60, description="Copies in a circle around the Z axis.")
    repeat: int = Field(1, ge=1, le=60, description="Copies in a row, each moved by step.")
    step: Vec3 = Field(
        default_factory=lambda: [0.0, 0.0, 0.0], description="From one copy in the row to the next."
    )

    @model_validator(mode="after")
    def _has_its_shape(self) -> ModelPart:
        needs = {"box": "size", "ball": "size", "lathe": "profile", "tube": "path",
                 "plate": "outline"}[self.shape]  # fmt: skip
        if getattr(self, needs) is None:
            raise ValueError(f"{self.name}: a {self.shape} needs {needs}")
        if self.size is not None and min(self.size) <= 0:
            raise ValueError(f"{self.name}: the size has to be more than 0")
        if self.path is not None and len(self.widths) not in (1, len(self.path)):
            raise ValueError(f"{self.name}: give one pair of widths, or one for each point")
        if any(min(pair) < 0 for pair in self.widths):
            raise ValueError(f"{self.name}: widths cannot be negative")
        if self.profile is not None and min(radius for radius, _ in self.profile) < 0:
            raise ValueError(f"{self.name}: a radius cannot be negative")
        return self


class BuildModelInput(ToolInput):
    name: str = Field(min_length=1, max_length=50, description="Name of the object.")
    parts: Annotated[list[ModelPart], Field(min_length=1, max_length=200)] = Field(
        description="From the largest to the smallest. Let them reach into each other a little."
    )
    height: float | None = Field(
        None, ge=0.001, le=1000, description="Scale all of it to this height in metres."
    )
    on_ground: bool = Field(True, description="Its lowest point stands on its origin.")
    location: Vec3 | None = Field(None, description="Where it stands. Default: the middle.")
    replace: bool = Field(
        False, description="Take the place of the model of this name that was built before."
    )
    snapshot: bool = SnapshotFlag


class PartFacts(BaseModel):
    name: str
    pieces: int = Field(description="With its copies.")
    tris: int


class ModelData(BaseModel):
    object: ObjectInfo
    parts: list[PartFacts]
    findings: list[str] = Field(description="What usually looks wrong, with the parts' names.")
    snapshot_id: str | None = None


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
