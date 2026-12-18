"""Schemas for object creation, transform, deletion and inspection tools."""

from __future__ import annotations

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field, model_validator

from forge_studio.models.common import ToolInput, Vec3
from forge_studio.models.project import AssetRecord


class PrimitiveKind(StrEnum):
    cube = "cube"
    uv_sphere = "uv_sphere"
    ico_sphere = "ico_sphere"
    cylinder = "cylinder"
    cone = "cone"
    torus = "torus"
    plane = "plane"
    capsule = "capsule"
    text = "text"
    curve_ring = "curve_ring"
    curve_helix = "curve_helix"


class Pivot(StrEnum):
    # UPPER_CASE members: a member named `center` would shadow str.center on this StrEnum.
    CENTER = "center"
    BOTTOM = "bottom"


DIMENSION_MIN, DIMENSION_MAX = 0.001, 10_000.0


class CreateObjectInput(ToolInput):
    primitive: PrimitiveKind = Field(description="Which primitive to build.")
    name: str | None = Field(
        None, min_length=1, max_length=60,
        description="Object name. Blender renames on collision; the final name is returned.",
    )  # fmt: skip
    dimensions: Vec3 | None = Field(
        None,
        description="Final bounding-box size [x, y, z] in metres. Omit for the primitive's natural "
        "size (1 m cube/sphere/cylinder/cone; capsule 0.5x0.5x1; torus 1x1x0.25). For 'text', x is "
        "a maximum width (0 = any), y the height of the text, both fitted without distorting the "
        "letters, and z the exact extrusion depth.",
    )
    location: Vec3 = Field(
        default_factory=lambda: [0.0, 0.0, 0.0], description="World position of the origin, metres."
    )
    rotation_deg: Vec3 = Field(
        default_factory=lambda: [0.0, 0.0, 0.0], description="XYZ Euler rotation in degrees."
    )
    segments: int | None = Field(
        None,
        ge=3,
        le=512,
        description="Segments around the axis (sphere/cylinder/cone/torus/capsule/curves).",
    )
    rings: int | None = Field(
        None,
        ge=1,
        le=512,
        description="Latitude rings (uv_sphere), tube segments (torus) or rings per hemisphere (capsule).",
    )
    subdivisions: int = Field(
        2, ge=1, le=6, description="Subdivision level for ico_sphere (2 -> 80 triangles)."
    )
    minor_ratio: float = Field(
        0.25,
        ge=0.01,
        le=1.0,
        description="Tube thickness relative to the ring radius (torus, curve_ring, curve_helix).",
    )
    turns: float = Field(3.0, ge=0.25, le=50.0, description="Number of turns for curve_helix.")
    text: str | None = Field(None, max_length=200, description="Required for primitive='text'.")
    pivot: Pivot = Field(
        Pivot.CENTER,
        description="'center' puts the origin at the bounding-box centre, 'bottom' at the base centre (good for props that stand on the ground).",
    )
    collection: str | None = Field(
        None, max_length=60, description="Collection to link into (created if missing)."
    )
    smooth: bool | None = Field(
        None,
        description="Smooth shading. Default: smooth for round shapes, flat for cube/plane/cylinder/cone.",
    )
    color: str | None = Field(
        None,
        description="Base colour as '#RRGGBB', '#RRGGBBAA' or a basic name (red, blue, ...). Creates a simple PBR material.",
    )
    roughness: float = Field(
        0.5, ge=0.0, le=1.0, description="Surface roughness 0 (mirror) to 1 (matte)."
    )
    metallic: float = Field(
        0.0, ge=0.0, le=1.0, description="0 for plastic/paint/wood, 1 for bare metal."
    )

    @model_validator(mode="after")
    def _check(self) -> CreateObjectInput:
        if self.primitive is PrimitiveKind.text and not self.text:
            raise ValueError("primitive 'text' requires the 'text' field")
        if self.dimensions is not None:
            for axis, value in zip("xyz", self.dimensions, strict=True):
                zero_ok = value == 0 and (
                    (self.primitive is PrimitiveKind.plane and axis == "z")
                    or (self.primitive is PrimitiveKind.text and axis == "x")
                )
                if not zero_ok and not DIMENSION_MIN <= value <= DIMENSION_MAX:
                    raise ValueError(
                        f"dimensions.{axis}={value} must be between {DIMENSION_MIN} and {DIMENSION_MAX} metres"
                    )
        return self


class ObjectInfo(BaseModel):
    name: str
    type: str
    location: list[float]
    rotation_deg: list[float]
    scale: list[float]
    dimensions_m: list[float]
    parent: str | None = None
    collections: list[str] = Field(default_factory=list)
    visible: bool = True
    verts: int | None = None
    edges: int | None = None
    faces: int | None = None
    tris: int | None = None
    ngons: int | None = None
    uv_layers: int | None = None
    materials: list[str] = Field(default_factory=list)
    bounds_world: dict[str, list[float]] | None = None
    modifiers: list[dict[str, str]] = Field(default_factory=list)
    vertex_groups: int | None = None
    has_uvs: bool | None = None


class CreateObjectData(BaseModel):
    object: ObjectInfo
    manifest: dict[str, Any] = Field(
        description="Resolved parameters; replay them to rebuild the same object."
    )
    project: str = Field(description="Slug of the project the scene belongs to.")


class TransformInput(ToolInput):
    names: list[str] = Field(
        min_length=1, max_length=1000, description="Objects to transform (exact names)."
    )
    location: Vec3 | None = Field(
        None, description="Metres. Absolute position, or an offset when mode='relative'."
    )
    rotation_deg: Vec3 | None = Field(
        None, description="Degrees. Absolute, or added when relative."
    )
    scale: Vec3 | None = Field(None, description="Absolute scale, or multiplied when relative.")
    mode: str = Field(
        "absolute",
        pattern="^(absolute|relative)$",
        description="absolute: set the given values. relative: add to location/rotation, multiply scale.",
    )

    @model_validator(mode="after")
    def _at_least_one(self) -> TransformInput:
        if self.location is None and self.rotation_deg is None and self.scale is None:
            raise ValueError("give at least one of location, rotation_deg or scale")
        return self


class TransformData(BaseModel):
    objects: list[ObjectInfo]


class DeleteInput(ToolInput):
    names: list[str] = Field(
        min_length=1, max_length=1000, description="Objects to delete (exact names)."
    )
    dry_run: bool = Field(False, description="Report what would be deleted without deleting.")


class DeleteData(BaseModel):
    deleted: list[str]
    dry_run: bool
    backup: str | None = Field(None, description="Path of the automatic pre-delete .blend backup.")
    orphan_meshes_removed: int = 0


class InspectSceneInput(ToolInput):
    limit: int = Field(
        200,
        ge=1,
        le=2000,
        description="Maximum objects listed (the totals always cover everything).",
    )
    offset: int = Field(
        0, ge=0, description="Skip this many objects, for paging through large scenes."
    )


class InspectAssetInput(ToolInput):
    asset_id: str | None = Field(
        None, max_length=40, description="A registered asset id (see forge_list_assets)."
    )
    names: list[str] | None = Field(
        None, min_length=1, max_length=1000, description="Or: exact object names in the live scene."
    )

    @model_validator(mode="after")
    def _exactly_one(self) -> InspectAssetInput:
        if (self.asset_id is None) == (self.names is None):
            raise ValueError("provide exactly one of asset_id or names")
        return self


class Totals(BaseModel):
    objects: int = 0
    meshes: int = 0
    verts: int = 0
    faces: int = 0
    tris: int = 0


class InspectData(BaseModel):
    objects: list[ObjectInfo]
    asset: AssetRecord | None = None
    totals: Totals
    bounds_world: dict[str, list[float]] | None = None
    scene: dict[str, Any] | None = None
    truncated: bool = Field(False, description="True when more objects exist after this page.")
    next_offset: int | None = Field(None, description="Pass as offset to get the next page.")
    total_object_count: int | None = None
    collections: list[str] = Field(default_factory=list)
    materials: list[str] = Field(default_factory=list)
    project: str | None = None
