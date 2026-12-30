"""Creatures and props in studs."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, Field, model_validator

from forge_studio.models.common import ToolInput, Vec3
from forge_studio.models.creation import TURN, ClipInfo, Color, RigInfo
from forge_studio.models.objects import ObjectInfo

ReadyCreature = Literal[
    "teju_jagua", "boi_bumba", "root_beast", "eclipse_jaguar", "mapinguari", "boitata",
    "cowboy_outfit", "lily_dragon", "maned_wolf", "armadillo", "macaw", "golden_tamarin",
    "pink_dolphin", "anteater", "capybara", "cordel_hero", "island_caiman",
]  # fmt: skip
BlockProp = Literal[
    "umbrella_tree", "embauba_tree", "ipe_yellow", "ipe_pink", "ipe_purple", "mango_tree",
    "buriti_palm", "cactus", "araucaria", "kapok_tree", "giant_mushroom", "giant_mushroom_pink",
    "grass", "grass_dry", "grass_night", "flower_red", "flower_blue", "flower_pink",
    "flower_white", "flower_glow", "sunflower", "mushroom", "bush", "bush_dry", "bush_night",
    "lily_pad", "reeds", "rock", "rock_red", "stump", "fence", "striped_pole", "bunting", "gate",
    "gate_pink", "gate_green", "house_blue", "house_tiled", "stilt_house", "chapel", "windmill",
    "windmill_blades", "balloon", "well", "stall", "stall_blue", "hay", "canoe", "street_lamp",
    "trophy", "cloud", "cloud_large", "path", "floor_meadow", "bank_meadow", "high_bank_meadow",
    "peaks_meadow", "high_peaks_meadow", "river_meadow", "far_floor_meadow", "floor_ipe_grove",
    "bank_ipe_grove", "high_bank_ipe_grove", "peaks_ipe_grove", "high_peaks_ipe_grove",
    "river_ipe_grove", "far_floor_ipe_grove", "floor_dryland", "bank_dryland", "high_bank_dryland",
    "peaks_dryland", "high_peaks_dryland", "river_dryland", "far_floor_dryland", "floor_wetland",
    "bank_wetland", "high_bank_wetland", "peaks_wetland", "high_peaks_wetland", "river_wetland",
    "far_floor_wetland", "floor_mesa", "bank_mesa", "high_bank_mesa", "peaks_mesa",
    "high_peaks_mesa", "river_mesa", "far_floor_mesa", "floor_night", "bank_night",
    "high_bank_night", "peaks_night", "high_peaks_night", "river_night", "far_floor_night",
    "far_umbrella_tree", "far_embauba_tree", "far_ipe_yellow", "far_ipe_pink", "far_ipe_purple",
    "far_mango_tree", "far_buriti_palm", "far_araucaria", "far_giant_mushroom",
    "far_giant_mushroom_pink", "far_bush", "far_bush_night",
]  # fmt: skip


class Tint(ToolInput):
    hue: float = Field(0.0, ge=-180, le=180, description="Turns all colours, in degrees.")
    saturation: float = Field(1.0, ge=0, le=2, description="0 is grey.")
    brightness: float = Field(1.0, ge=0.3, le=2, description="1 leaves it as it is.")


Look = Annotated[
    Literal["smooth", "blocks"],
    Field(
        description="smooth: rounded bodies, the default. blocks: the look of little cubes (voxels, "
        "toy bricks, studs), only when the user asks for it."
    ),
]


class CreateCreatureInput(Tint):
    look: Look = "smooth"
    kind: ReadyCreature = Field(
        description="teju_jagua: lizard with seven dog heads. boi_bumba: festival bull. "
        "root_beast: stump on eight roots. eclipse_jaguar: gold guardian on two legs. mapinguari: "
        "leaf giant with a mouth in its belly. boitata: snake of bricks. lily_dragon: cute "
        "dragon. maned_wolf, armadillo, macaw, golden_tamarin (sits with a banana), pink_dolphin "
        "(floats, straw hat), anteater: pets made of blocks. capybara: pet with an orange. "
        "cordel_hero: hero drawn in flat tones. cowboy_outfit: six shells for an R6 body. "
        "island_caiman: a caiman that carries a village."
    )
    name: str = Field("Creature", min_length=1, max_length=50, description="Name of the mesh.")
    height: float | None = Field(
        None, ge=0.05, le=200, description="Height in metres. Default: its size in studs x 0.28."
    )
    location: Vec3 = Field(default_factory=lambda: [0.0, 0.0, 0.0], description="Where it stands.")
    rotation_deg: float = TURN


class CreateBlockPropInput(Tint):
    kind: BlockProp = Field(description="What to build. floor, bank, peaks and river tile.")
    name: str | None = Field(None, min_length=1, max_length=50, description="Name of the object.")
    height: float | None = Field(
        None, ge=0.05, le=500, description="Height in metres. Default: one block is one stud, "
        "0.28 m, so that the studs of all props have one size."
    )  # fmt: skip
    location: Vec3 = Field(default_factory=lambda: [0.0, 0.0, 0.0], description="Where it stands.")
    rotation_deg: float = Field(
        0.0, ge=-360, le=360, description="Turn around the vertical axis. Keep to steps of 90."
    )


class CreatureClip(ClipInfo):
    marks: list[tuple[str, float]] = Field(
        default_factory=list, description="Moments such as Windup and Hit, in seconds: tie "
        "effects, sounds and damage to them."
    )  # fmt: skip


class CreatureData(BaseModel):
    object: ObjectInfo
    rig: RigInfo
    clips: list[CreatureClip]


Colors = Annotated[list[Color], Field(min_length=1, max_length=8)]
Cell = Annotated[list[Annotated[float, Field(ge=-500, le=500)]], Field(min_length=3, max_length=3)]


class CreatureShape(ToolInput):
    """X is the creature's left (right in a front view), -Y its front, Z up."""

    shape: Literal[
        "blocks", "block_ball", "pillow", "box", "ball", "tube", "horn", "crystal", "leaf", "eye"
    ] = Field(
        description="blocks, block_ball and pillow (blocks with stepped edges) fill cells of a grid "
        "and count in cells, all others in metres. box and ball need at and size; tube, horn, crystal, leaf and eye need path and "
        "radii. An eye sits on the first point and looks towards the second."
    )
    at: Cell = Field(
        default_factory=lambda: [0.0, 0.0, 0.0],
        description="blocks, pillow: the lowest cell on each axis. Others: the middle.",
    )
    size: Cell = Field(
        default_factory=lambda: [1.0, 1.0, 1.0], description="Width, depth and height."
    )
    path: Annotated[list[Vec3], Field(max_length=16)] = Field(
        default_factory=list, description="From the base to the tip."
    )
    radii: Annotated[list[Annotated[float, Field(gt=0, le=100)]], Field(max_length=16)] = Field(
        default_factory=list, description="One for all points, or one per point."
    )
    colors: Colors = Field(
        description="blocks: one is drawn per cell, so give near tones. tube: the second is the "
        "belly. horn, crystal, leaf: the second is the tip. eye: the second is the bright spot."
    )
    surface: Literal["stud", "plain", "metal", "glow"] = Field(
        "stud", description="glow is neon. Keep it to one colour and few places."
    )
    square: float = Field(2.0, ge=2, le=8, description="block_ball: 2 is round, 4 is a pillow.")
    taper: float = Field(1.0, ge=0.05, le=3, description="box: how wide the upper side is.")
    cover: Literal["none", "leaves", "feathers", "scales"] = Field(
        "none", description="tube: overlapping rows along its upper side."
    )
    cover_colors: Annotated[list[Color], Field(max_length=8)] = Field(
        default_factory=list, description="Two or three near tones."
    )

    @model_validator(mode="after")
    def _has_its_shape(self) -> CreatureShape:
        if self.shape in {"tube", "horn", "crystal", "leaf", "eye"}:
            if len(self.path) < 2 or not self.radii:
                raise ValueError(f"a {self.shape} needs a path of 2 or more points, and radii")
            if len(self.radii) not in (1, len(self.path)):
                raise ValueError(f"a {self.shape} needs one radius, or one per point")
        elif min(self.size) <= 0:
            raise ValueError(f"the size of a {self.shape} has to be more than 0")
        return self


class CreaturePiece(ToolInput):
    name: str = Field(
        min_length=1, max_length=40, pattern=r"^[A-Za-z][A-Za-z0-9_]*$",
        description="Its bone gets the same name. The motions know Torso, Head, Jaw, Tail, Tail2, "
        "Tail3; quadruped: RightFrontLeg, RightBackLeg, RightWing; biped: RightUpperArm, "
        "RightLowerArm, RightHand, RightUpperLeg, RightLowerLeg; and the Left ones.",
    )  # fmt: skip
    pivot: Vec3 = Field(description="The joint it turns around, in metres.")
    parent: str | None = Field(None, max_length=40, description="Empty only for the Torso.")
    mirror: bool = Field(False, description="Also make the other side: Right becomes Left.")
    fuse: int = Field(
        0, ge=0, le=4000, description="More than 0 melts boxes, balls and tubes into one skin of "
        "about this many triangles: 400 for a body, 500 for a head. Leaves, horns, crystals and "
        "eyes stay sharp on it."
    )  # fmt: skip
    shapes: Annotated[list[CreatureShape], Field(min_length=1, max_length=60)]


class BuildCreatureInput(ToolInput):
    look: Look = "smooth"
    name: str = Field(min_length=1, max_length=50, description="Name of the mesh.")
    pieces: Annotated[list[CreaturePiece], Field(min_length=1, max_length=60)] = Field(
        description="Rigid pieces on joints, all placed where they are at rest, feet at Z = 0."
    )
    height: float = Field(
        1.7, ge=0.05, le=200, description="How tall your pieces are together, in metres. The "
        "motions are fitted to it; it does not scale the shapes."
    )  # fmt: skip
    skin: Literal["studs", "flat"] = Field(
        "studs", description="Of what is made of cells. studs: one on every cell. flat: large flat "
        "faces with a raised stud here and there and none on the face, as pets of today are made; "
        "use small cells, about height / 30."
    )  # fmt: skip
    motion: Literal["none", "quadruped", "biped"] = Field(
        "none", description="Ready clips. quadruped: Idle, Walk, Happy, Strike, and Fly with "
        "wings. biped: Idle, Walk, Slam, Roar, Hurt, Defeat."
    )  # fmt: skip
    weight: float = Field(1.0, ge=0.4, le=3, description="Above 1 moves slower and heavier.")
    cell: float = Field(0.08, ge=0.001, le=20, description="Side of a block in metres.")
    stud: float | None = Field(
        None, ge=0.001, le=20, description="Size of a stud on the skin. Default: height / 40, or "
        "the cell."
    )  # fmt: skip
    shade: bool = Field(True, description="Paints soft light from above into the colours.")
    seed: int = Field(1, ge=0, le=2**31 - 1, description="Another draw of the tones.")
    location: Vec3 = Field(default_factory=lambda: [0.0, 0.0, 0.0], description="Where it stands.")
    rotation_deg: float = TURN

    @model_validator(mode="after")
    def _names(self) -> BuildCreatureInput:
        names = [p.name for p in self.pieces]
        if len(set(names)) != len(names):
            raise ValueError("two pieces have the same name")
        for p in self.pieces:
            if p.mirror and "Right" not in p.name and "Left" not in p.name:
                raise ValueError(f"mirror needs Right or Left in the name: {p.name}")
        return self
