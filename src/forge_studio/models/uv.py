"""Schemas for the UV tools (generate, inspect, manage maps)."""

from __future__ import annotations

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field, model_validator

from forge_studio.models.common import ToolInput
from forge_studio.models.modeling import ObjectList, SnapshotFlag
from forge_studio.models.objects import ObjectInfo

UVMapName = Field(
    "UVMap",
    min_length=1,
    max_length=63,
    description="Name of the UV map to create or measure. Game engines usually read the first or "
    "the active-for-render map.",
)


class UVMethod(StrEnum):
    smart_project = "smart_project"
    seams_unwrap = "seams_unwrap"
    box = "box"
    cylinder = "cylinder"
    sphere = "sphere"


class SeamMode(StrEnum):
    by_angle = "by_angle"
    keep = "keep"


class UnwrapAlgorithm(StrEnum):
    angle_based = "angle_based"
    conformal = "conformal"


class Axis(StrEnum):
    X = "X"
    Y = "Y"
    Z = "Z"


class GenerateUVInput(ToolInput):
    objects: ObjectList
    method: UVMethod = Field(
        UVMethod.smart_project,
        description="smart_project: automatic cuts by angle, good default for hard-surface props. "
        "seams_unwrap: cut along sharp edges (seam_angle_deg) or your own seams, then relax; "
        "best for organic or curved shapes with open boundaries. box: six planar projections. "
        "cylinder / sphere: wrap around an axis; suited to bottles, pipes and balls but they "
        "stretch the caps and poles.",
    )
    uv_map: str = UVMapName
    overwrite: bool = Field(
        False,
        description="Replace the coordinates of an existing UV map with this name. Without it, an "
        "existing map is an error so nothing is lost by accident.",
    )
    make_active: bool = Field(
        True, description="Make the generated map the active one (also used for render/export)."
    )
    angle_limit_deg: float = Field(
        66.0, ge=1, le=89, description="smart_project: faces bending more than this are cut apart."
    )
    seams: SeamMode = Field(
        SeamMode.by_angle,
        description="seams_unwrap: 'by_angle' replaces the seams by edges sharper than "
        "seam_angle_deg; 'keep' unwraps along the seams already on the mesh.",
    )
    seam_angle_deg: float = Field(
        60.0, ge=1, le=179, description="seams_unwrap with seams='by_angle': cut edges above this."
    )
    unwrap_algorithm: UnwrapAlgorithm = Field(
        UnwrapAlgorithm.angle_based,
        description="seams_unwrap: angle_based keeps angles (default), conformal keeps shapes.",
    )
    axis: Axis = Field(Axis.Z, description="cylinder / sphere: the axis the map wraps around.")
    pack: bool = Field(
        True, description="Pack the islands into the 0..1 square with the margin below."
    )
    rotate_islands: bool = Field(
        False,
        description="Let packing rotate islands for tighter fit (breaks directional textures).",
    )
    equalize_density: bool = Field(
        True, description="Scale islands so every island has the same texel density."
    )
    margin_px: float = Field(
        4.0,
        ge=0,
        le=512,
        description="Padding around every island in pixels of a texture_size map (islands end "
        "up 2x this apart). Use 4 for 1k, 8 for 2k, 16 for 4k to survive mipmapping.",
    )
    texture_size: int = Field(
        1024,
        ge=16,
        le=16384,
        description="Texture edge in pixels, used to convert margin_px and to report texel "
        "density (pixels per metre).",
    )
    target_texel_density: float | None = Field(
        None,
        gt=0,
        le=1_000_000,
        description="Optional goal in pixels per metre at texture_size. The result reports "
        "whether it is met and which texture size would meet it; UVs always fill the 0..1 square.",
    )
    snapshot: bool = SnapshotFlag


class UVBounds(BaseModel):
    min: list[float | None]
    max: list[float | None]


class UVFaceCount(BaseModel):
    count: int
    indices: list[int] = Field(default_factory=list, description="First offending face indices.")


class UVRange(BaseModel):
    faces: int
    indices: list[int] = Field(default_factory=list)
    within_0_1: bool


class UVOverlap(BaseModel):
    checked: bool
    reason: str | None = Field(None, description="Why the test was skipped.")
    overlapping_faces: int | None = None
    overlapping_island_pairs: int | None = None
    face_indices: list[int] = Field(default_factory=list)


class UVGap(BaseModel):
    checked: bool
    reason: str | None = None
    min_gap_uv: float | None = Field(None, description="Smallest distance between two islands.")
    min_gap_px: float | None = None
    required_px: float | None = None
    pairs_below_required: int = 0


class UVDensity(BaseModel):
    mean: float | None = Field(None, description="Area-weighted pixels per metre.")
    min: float | None = None
    max: float | None = None
    std: float | None = None
    cv: float | None = Field(None, description="Relative spread (std / mean); 0 = uniform.")
    texture_size_px: int


class UVStretch(BaseModel):
    mean: float | None = Field(None, description="Area-weighted anisotropy, 1 = no stretch.")
    min: float | None = None
    max: float | None = None
    cv: float | None = None
    p95: float | None = None
    worst_faces: list[int] = Field(default_factory=list)


class UVMetrics(BaseModel):
    uv_map: str
    faces: int
    islands: int
    uv_bounds: UVBounds
    uv_area: float | None = Field(None, description="Sum of UV triangle areas (0..1 = full map).")
    all_uvs_identical: bool
    collapsed_faces: UVFaceCount
    out_of_range: UVRange
    flipped_faces: UVFaceCount
    overlap: UVOverlap
    island_gap: UVGap
    padding_px: float
    border_gap_px: float | None = Field(
        None,
        description="Distance from the nearest UV to the map border; null when UVs leave 0..1.",
    )
    texel_density_px_per_m: UVDensity | None = None
    stretch: UVStretch | None = None


class UVMapInfo(BaseModel):
    name: str
    active: bool
    active_render: bool


class UVReport(BaseModel):
    object: str
    method: UVMethod
    seams: int | None = Field(None, description="Seam edges used (seams_unwrap).")
    texel_density_target: dict[str, Any] | None = None
    metrics: UVMetrics


class GenerateUVData(BaseModel):
    reports: list[UVReport]
    objects: list[ObjectInfo]
    snapshot_id: str | None = None


class InspectUVInput(ToolInput):
    objects: ObjectList
    uv_map: str | None = Field(
        None, min_length=1, max_length=63, description="Map to measure; default: the active map."
    )
    texture_size: int = Field(
        1024, ge=16, le=16384, description="Texture edge in pixels for density and margin figures."
    )
    margin_px: float = Field(
        4.0, ge=0, le=512, description="Padding per island (pixels) the gap test expects."
    )


class UVInspection(BaseModel):
    object: str
    has_uvs: bool
    multiple_maps: bool = False
    uv_maps: list[UVMapInfo]
    metrics: UVMetrics | None = None


class InspectUVData(BaseModel):
    results: list[UVInspection]


class UVAction(StrEnum):
    list = "list"
    add = "add"
    duplicate = "duplicate"
    rename = "rename"
    remove = "remove"
    set_active = "set_active"
    set_render = "set_render"


class ManageUVInput(ToolInput):
    object: str = Field(min_length=1, max_length=63, description="Mesh object name.")
    action: UVAction = Field(
        description="list: show maps. add: new empty map (new_name). duplicate: copy 'name' to "
        "'new_name'. rename: 'name' -> 'new_name'. remove: delete 'name'. set_active: edit/display "
        "target. set_render: map used by renderers and exporters."
    )
    name: str | None = Field(
        None, min_length=1, max_length=63, description="Existing UV map (most actions)."
    )
    new_name: str | None = Field(
        None, min_length=1, max_length=63, description="Name for add, duplicate and rename."
    )
    snapshot: bool = SnapshotFlag

    @model_validator(mode="after")
    def _needs(self) -> ManageUVInput:
        a = self.action
        if (
            a
            in (
                UVAction.duplicate,
                UVAction.rename,
                UVAction.remove,
                UVAction.set_active,
                UVAction.set_render,
            )
            and not self.name
        ):
            raise ValueError(f"action '{a.value}' needs 'name' (see action 'list' for the maps)")
        if a in (UVAction.add, UVAction.duplicate, UVAction.rename) and not self.new_name:
            raise ValueError(f"action '{a.value}' needs 'new_name'")
        return self


class ManageUVData(BaseModel):
    object: str
    action: UVAction
    uv_maps: list[UVMapInfo]
    snapshot_id: str | None = None
