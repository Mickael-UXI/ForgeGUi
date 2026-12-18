"""Schemas for the Phase 2 modeling tools (modifiers, booleans, mesh edits, cleanup, pivots)."""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from forge_studio.models.common import ToolInput, Vec3
from forge_studio.models.objects import ObjectInfo

ObjectName = Annotated[str, Field(min_length=1, max_length=63)]
ObjectList = Annotated[
    list[ObjectName],
    Field(
        min_length=1, max_length=1000, description="Exact object names (see forge_inspect_scene)."
    ),
]
SnapshotFlag = Field(
    True,
    description="Take an automatic snapshot first so forge_undo can revert this edit. "
    "Turn off only for throwaway work (it saves a copy of the scene).",
)


class MeshCounts(BaseModel):
    verts: int
    edges: int
    faces: int
    tris: int
    ngons: int = 0


class ObjectsResult(BaseModel):
    """Common result of tools that change one or more objects."""

    objects: list[ObjectInfo]
    snapshot_id: str | None = Field(
        None, description="Automatic pre-edit snapshot (forge_undo or forge_restore_snapshot)."
    )


# --- modifiers -------------------------------------------------------------------------------


class _Spec(BaseModel):
    model_config = ConfigDict(extra="forbid")


class BevelSpec(_Spec):
    type: Literal["bevel"] = Field(description="Rounds or chamfers edges.")
    width: float = Field(0.02, gt=0, le=100, description="Bevel size in metres (offset distance).")
    segments: int = Field(2, ge=1, le=16, description="Cuts across the bevel; more = rounder.")
    limit: Literal["none", "angle", "weight"] = Field(
        "angle",
        description="Which edges: 'angle' only edges sharper than angle_limit_deg, 'weight' "
        "edges with bevel weight, 'none' every edge.",
    )
    angle_limit_deg: float = Field(30.0, gt=0, le=180, description="Used when limit='angle'.")
    profile: float = Field(0.5, ge=0, le=1, description="0.5 = round, <0.5 flatter, >0.5 fuller.")
    harden_normals: bool = Field(False, description="Keep flat faces flat after bevelling.")
    affect: Literal["edges", "vertices"] = Field("edges", description="Bevel edges or corners.")
    clamp_overlap: bool = Field(True, description="Stop the bevel from overlapping itself.")


class SubdivisionSpec(_Spec):
    type: Literal["subdivision"] = Field(description="Subdivision surface (smooths or splits).")
    levels: int = Field(1, ge=1, le=6, description="Each level multiplies the faces by about 4.")
    mode: Literal["catmull_clark", "simple"] = Field(
        "catmull_clark", description="catmull_clark smooths the shape; simple only adds faces."
    )


class MirrorSpec(_Spec):
    type: Literal["mirror"] = Field(description="Mirrors geometry across the object origin.")
    axes: Annotated[list[bool], Field(min_length=3, max_length=3)] = Field(
        default_factory=lambda: [True, False, False], description="[x, y, z] axes to mirror over."
    )
    bisect: Annotated[list[bool], Field(min_length=3, max_length=3)] = Field(
        default_factory=lambda: [False, False, False],
        description="Cut away the half on the wrong side of the mirror plane, per axis.",
    )
    clip: bool = Field(True, description="Keep vertices on the mirror plane from crossing it.")
    merge: bool = Field(True, description="Weld vertices that meet at the mirror plane.")
    merge_distance: float = Field(0.001, ge=0, le=1, description="Weld distance in metres.")
    mirror_object: str | None = Field(
        None, max_length=63, description="Mirror around this object's origin instead of its own."
    )


class ArraySpec(_Spec):
    type: Literal["array"] = Field(description="Repeats the object in a line.")
    count: int = Field(2, ge=2, le=1000, description="Total copies including the original.")
    relative_offset: Vec3 = Field(
        default_factory=lambda: [1.0, 0.0, 0.0],
        description="Step between copies as a multiple of the object's size [x, y, z].",
    )
    constant_offset: Vec3 = Field(
        default_factory=lambda: [0.0, 0.0, 0.0], description="Extra step in metres [x, y, z]."
    )
    merge: bool = Field(False, description="Weld touching ends of neighbouring copies.")
    merge_distance: float = Field(0.001, ge=0, le=1, description="Weld distance in metres.")


class SolidifySpec(_Spec):
    type: Literal["solidify"] = Field(description="Gives surfaces thickness.")
    thickness: float = Field(0.02, ge=-10, le=10, description="Wall thickness in metres.")
    offset: float = Field(-1.0, ge=-1, le=1, description="-1 grows inward, 0 centred, 1 outward.")
    even: bool = Field(True, description="Keep thickness even on sharp corners.")


class WeldSpec(_Spec):
    type: Literal["weld"] = Field(description="Merges vertices closer than a distance.")
    distance: float = Field(0.0001, ge=1e-7, le=1, description="Merge distance in metres.")
    mode: Literal["all", "connected"] = Field(
        "all", description="'all' merges any close vertices, 'connected' only edge-connected ones."
    )


class DecimateSpec(_Spec):
    type: Literal["decimate"] = Field(description="Reduces triangle count.")
    mode: Literal["collapse", "planar"] = Field(
        "collapse", description="collapse: reduce to ratio. planar: dissolve nearly flat faces."
    )
    ratio: float = Field(0.5, ge=0.01, le=1, description="Fraction of faces kept (collapse).")
    angle_limit_deg: float = Field(5.0, gt=0, le=180, description="Planar mode angle tolerance.")
    triangulate: bool = Field(False, description="Triangulate the collapse result.")


class TriangulateSpec(_Spec):
    type: Literal["triangulate"] = Field(description="Converts quads and n-gons to triangles.")
    quad_method: Literal[
        "beauty", "fixed", "fixed_alternate", "shortest_diagonal", "longest_diagonal"
    ] = Field("beauty", description="How quads are split.")
    min_vertices: int = Field(
        4, ge=4, le=32, description="Only faces with at least this many sides."
    )


class RemeshSpec(_Spec):
    type: Literal["remesh"] = Field(
        description="Voxel remesh: rebuilds the surface as even geometry (drops UVs)."
    )
    voxel_size: float = Field(0.05, ge=0.001, le=10, description="Voxel edge length in metres.")


ModifierSpec = Annotated[
    BevelSpec
    | SubdivisionSpec
    | MirrorSpec
    | ArraySpec
    | SolidifySpec
    | WeldSpec
    | DecimateSpec
    | TriangulateSpec
    | RemeshSpec,
    Field(discriminator="type"),
]


class ModifierAction(StrEnum):
    add = "add"
    apply = "apply"
    remove = "remove"
    list = "list"
    move = "move"
    visibility = "visibility"


class ModifierInfo(BaseModel):
    name: str
    type: str
    show_viewport: bool
    show_render: bool


class ApplyModifierInput(ToolInput):
    object: ObjectName = Field(description="Mesh object whose modifier stack to work on.")
    action: ModifierAction = Field(
        ModifierAction.add,
        description="add: create a modifier from 'modifier' (applied immediately unless apply=false). "
        "apply: bake an existing modifier by name. remove, move, visibility: manage the stack. "
        "list: show the stack.",
    )
    modifier: ModifierSpec | None = Field(
        None, description="Typed settings of the modifier to create (action='add')."
    )
    name: str | None = Field(
        None, min_length=1, max_length=63,
        description="Name for a new modifier, or the existing modifier to act on.",
    )  # fmt: skip
    apply: bool = Field(
        True,
        description="action='add': bake the new modifier into the mesh now. false keeps it live "
        "and non-destructive (it is evaluated on render and export).",
    )
    index: int | None = Field(None, ge=0, le=255, description="Target position for action='move'.")
    show_viewport: bool | None = Field(None, description="action='visibility': viewport toggle.")
    show_render: bool | None = Field(None, description="action='visibility': render/export toggle.")
    snapshot: bool = SnapshotFlag

    @model_validator(mode="after")
    def _check(self) -> ApplyModifierInput:
        if self.action is ModifierAction.add and self.modifier is None:
            raise ValueError("action 'add' needs the 'modifier' settings")
        if (
            self.action
            in {
                ModifierAction.apply,
                ModifierAction.remove,
                ModifierAction.move,
                ModifierAction.visibility,
            }
            and not self.name
        ):
            raise ValueError(f"action '{self.action.value}' needs the modifier 'name'")
        if self.action is ModifierAction.move and self.index is None:
            raise ValueError("action 'move' needs 'index'")
        if (
            self.action is ModifierAction.visibility
            and self.show_viewport is None
            and self.show_render is None
        ):
            raise ValueError("action 'visibility' needs show_viewport and/or show_render")
        return self


class ModifierData(BaseModel):
    object: ObjectInfo
    modifiers: list[ModifierInfo] = Field(description="The stack after the call, top first.")
    applied: str | None = Field(None, description="Name of the modifier that was baked in.")
    before: MeshCounts | None = None
    after: MeshCounts | None = None
    snapshot_id: str | None = None


# --- boolean ---------------------------------------------------------------------------------


class BooleanOperation(StrEnum):
    union = "union"
    difference = "difference"
    intersect = "intersect"


class BooleanSolver(StrEnum):
    exact = "exact"
    fast = "fast"


class CutterAction(StrEnum):
    keep = "keep"
    hide = "hide"
    delete = "delete"


class BooleanInput(ToolInput):
    target: ObjectName = Field(description="Mesh object that is changed.")
    cutters: Annotated[list[ObjectName], Field(min_length=1, max_length=64)] = Field(
        description="Mesh objects combined with the target, one after another."
    )
    operation: BooleanOperation = Field(
        BooleanOperation.difference,
        description="difference cuts the cutters out of the target (holes, slots); union merges "
        "them in; intersect keeps only the shared volume.",
    )
    solver: BooleanSolver = Field(
        BooleanSolver.exact,
        description="'exact' is robust on closed meshes (slower); 'fast' is quick but can fail on "
        "coplanar or touching faces.",
    )
    cutter_action: CutterAction = Field(
        CutterAction.delete,
        description="What happens to the cutters afterwards: delete (default, clean scene), hide "
        "(kept but invisible and not exported) or keep.",
    )
    apply: bool = Field(
        True, description="Bake the result. false leaves live boolean modifiers on the target."
    )
    snapshot: bool = SnapshotFlag

    @model_validator(mode="after")
    def _check(self) -> BooleanInput:
        if self.target in self.cutters:
            raise ValueError("the target cannot also be a cutter")
        if not self.apply and self.cutter_action is CutterAction.delete:
            raise ValueError(
                "apply=false needs cutter_action 'keep' or 'hide' (the cutters stay live)"
            )
        return self


class BooleanData(BaseModel):
    object: ObjectInfo
    operation: str
    solver: str
    applied: bool
    cutters: dict[str, str] = Field(description="Cutter name -> what was done with it.")
    before: MeshCounts | None = None
    after: MeshCounts | None = None
    watertight: bool | None = Field(
        None, description="True when the result is a closed mesh (no open edges)."
    )
    non_manifold_edges: int | None = None
    snapshot_id: str | None = None


# --- bevel / subdivide -----------------------------------------------------------------------


class BevelEdges(StrEnum):
    sharp = "sharp"
    all = "all"
    weighted = "weighted"


class BevelInput(ToolInput):
    objects: ObjectList
    width: float = Field(0.02, gt=0, le=100, description="Bevel size in metres.")
    segments: int = Field(2, ge=1, le=16, description="Cuts across the bevel (1 = chamfer).")
    edges: BevelEdges = Field(
        BevelEdges.sharp,
        description="'sharp': edges sharper than angle_limit_deg; 'all': every edge; 'weighted': "
        "only edges with a bevel weight.",
    )
    angle_limit_deg: float = Field(30.0, gt=0, le=180, description="Used when edges='sharp'.")
    profile: float = Field(0.5, ge=0, le=1, description="0.5 = round bevel.")
    harden_normals: bool = Field(False, description="Keep flat faces flat after bevelling.")
    apply: bool = Field(True, description="Bake the bevel; false keeps a live modifier.")
    snapshot: bool = SnapshotFlag


class BevelData(BaseModel):
    objects: list[ModifierData]
    snapshot_id: str | None = None


class SubdivideMethod(StrEnum):
    smooth = "smooth"
    simple = "simple"


class SubdivideInput(ToolInput):
    object: ObjectName = Field(description="Mesh object to subdivide.")
    levels: int = Field(1, ge=1, le=4, description="Subdivision levels; faces grow about 4x each.")
    method: SubdivideMethod = Field(
        SubdivideMethod.smooth,
        description="'smooth' rounds the shape (Catmull-Clark); 'simple' only splits faces.",
    )
    apply: bool = Field(True, description="Bake the result; false keeps a live modifier.")
    snapshot: bool = SnapshotFlag


# --- edit mesh -------------------------------------------------------------------------------


class MeshOperation(StrEnum):
    extrude_faces = "extrude_faces"
    inset_faces = "inset_faces"
    delete_faces = "delete_faces"
    move_faces = "move_faces"
    flip_normals = "flip_normals"
    bisect_plane = "bisect_plane"


class FaceSelector(BaseModel):
    """Choose faces by exactly one rule."""

    model_config = ConfigDict(extra="forbid")

    all: bool | None = Field(None, description="true selects every face.")
    normal: Vec3 | None = Field(
        None, description="World direction; faces pointing this way (e.g. [0,0,1] = top faces)."
    )
    tolerance_deg: float = Field(10.0, gt=0, le=180, description="Angle tolerance for 'normal'.")
    indices: Annotated[list[int], Field(min_length=1, max_length=100_000)] | None = Field(
        None, description="Face indices (from forge_inspect_mesh findings)."
    )
    box_min: Vec3 | None = Field(
        None, description="With box_max: faces whose centre lies in this world-space box."
    )
    box_max: Vec3 | None = Field(None, description="Upper corner of the selection box.")

    @model_validator(mode="after")
    def _one_rule(self) -> FaceSelector:
        rules = [
            bool(self.all), self.normal is not None, self.indices is not None,
            self.box_min is not None or self.box_max is not None,
        ]  # fmt: skip
        if sum(rules) != 1:
            raise ValueError("choose exactly one of: all, normal, indices, box_min+box_max")
        if (self.box_min is None) != (self.box_max is None):
            raise ValueError("box_min and box_max must be given together")
        return self


class EditMeshInput(ToolInput):
    object: ObjectName = Field(description="Mesh object to edit.")
    operation: MeshOperation = Field(
        description="extrude_faces: push selected faces out by 'distance'. inset_faces: shrink "
        "selected faces by 'thickness' (and sink by 'depth'). delete_faces. move_faces by "
        "'offset'. flip_normals. bisect_plane: cut along a plane (optionally discarding one side "
        "and capping it)."
    )
    selector: FaceSelector | None = Field(
        None, description="Faces to act on (every operation except bisect_plane)."
    )
    distance: float = Field(
        0.1, ge=-1000, le=1000, description="Extrude distance, metres (negative = inward)."
    )
    thickness: float = Field(0.05, ge=0, le=1000, description="Inset width, metres.")
    depth: float = Field(
        0.0, ge=-1000, le=1000, description="Inset depth, metres (negative = sink)."
    )
    offset: Vec3 = Field(
        default_factory=lambda: [0.0, 0.0, 0.0],
        description="World-space move for move_faces, metres.",
    )
    plane_point: Vec3 = Field(
        default_factory=lambda: [0.0, 0.0, 0.0],
        description="bisect_plane: a world point on the plane.",
    )
    plane_normal: Vec3 = Field(
        default_factory=lambda: [0.0, 0.0, 1.0], description="bisect_plane: world plane normal."
    )
    clear: Literal["none", "above", "below"] = Field(
        "none", description="bisect_plane: delete geometry on this side of the plane."
    )
    cap: bool = Field(True, description="bisect_plane with clear: fill the cut with a face.")
    snapshot: bool = SnapshotFlag

    @model_validator(mode="after")
    def _check(self) -> EditMeshInput:
        if self.operation is not MeshOperation.bisect_plane and self.selector is None:
            raise ValueError(f"operation '{self.operation.value}' needs a 'selector'")
        return self


class EditMeshData(BaseModel):
    object: ObjectInfo
    operation: str
    details: dict[str, Any] = Field(default_factory=dict)
    before: MeshCounts | None = None
    after: MeshCounts | None = None
    snapshot_id: str | None = None


# --- cleanup ---------------------------------------------------------------------------------


class CleanupInput(ToolInput):
    objects: ObjectList
    merge_distance: float = Field(
        0.0001, ge=0, le=1, description="Merge vertices closer than this (metres). 0 disables."
    )
    delete_loose: bool = Field(True, description="Delete stray vertices and edges without faces.")
    dissolve_degenerate: bool = Field(
        True, description="Remove zero-area faces and zero-length edges."
    )
    fill_holes: bool = Field(
        False, description="Cap open boundaries so the mesh becomes watertight."
    )
    max_hole_sides: int = Field(
        0, ge=0, le=1000, description="Fill only holes with at most this many sides (0 = any)."
    )
    recalc_normals: bool = Field(True, description="Make normals consistent and pointing outward.")
    dry_run: bool = Field(False, description="Only measure the problems; change nothing.")
    snapshot: bool = SnapshotFlag


class CleanupReport(BaseModel):
    object: str
    before: dict[str, Any]
    after: dict[str, Any] | None = None
    applied: bool
    steps: dict[str, int] = Field(default_factory=dict)


class CleanupData(BaseModel):
    reports: list[CleanupReport]
    dry_run: bool
    objects: list[ObjectInfo]
    snapshot_id: str | None = None


# --- shading / pivot / transforms ------------------------------------------------------------


class ShadingMode(StrEnum):
    smooth = "smooth"
    flat = "flat"
    smooth_by_angle = "smooth_by_angle"


class ShadingInput(ToolInput):
    objects: ObjectList
    mode: ShadingMode = Field(
        ShadingMode.smooth_by_angle,
        description="smooth: all faces smooth. flat: faceted. smooth_by_angle: smooth, with hard "
        "edges wherever faces meet at more than angle_deg (best default for hard-surface props).",
    )
    angle_deg: float = Field(30.0, gt=0, le=180, description="Hard-edge angle for smooth_by_angle.")


class ShadingResult(BaseModel):
    object: str
    smooth_faces: int
    faces: int
    sharp_edges: int


class ShadingData(BaseModel):
    mode: str
    results: list[ShadingResult]
    objects: list[ObjectInfo]


class PivotMode(StrEnum):
    # UPPER_CASE member: a member named `center` would shadow str.center on this StrEnum.
    CENTER = "center"
    bottom = "bottom"
    top = "top"
    world_origin = "world_origin"
    center_of_mass = "center_of_mass"
    location = "location"


class PivotInput(ToolInput):
    objects: ObjectList
    mode: PivotMode = Field(
        PivotMode.bottom,
        description="Where the origin goes: center or bottom/top-centre of the world bounds, the "
        "world origin, the vertex centroid, or an explicit 'location'.",
    )
    location: Vec3 | None = Field(None, description="World point for mode='location', metres.")
    snapshot: bool = SnapshotFlag

    @model_validator(mode="after")
    def _check(self) -> PivotInput:
        if self.mode is PivotMode.location and self.location is None:
            raise ValueError("mode 'location' needs 'location'")
        return self


class PivotData(BaseModel):
    mode: str
    pivots: list[dict[str, Any]]
    objects: list[ObjectInfo]
    snapshot_id: str | None = None


class ApplyTransformsInput(ToolInput):
    objects: ObjectList
    location: bool = Field(
        False, description="Bake position into the mesh (origin moves to 0,0,0)."
    )
    rotation: bool = Field(True, description="Bake rotation into the mesh.")
    scale: bool = Field(True, description="Bake scale into the mesh (scale becomes 1,1,1).")
    snapshot: bool = SnapshotFlag

    @model_validator(mode="after")
    def _check(self) -> ApplyTransformsInput:
        if not (self.location or self.rotation or self.scale):
            raise ValueError("choose at least one of location, rotation, scale")
        return self


class ApplyTransformsData(ObjectsResult):
    applied: dict[str, bool]


# --- duplicate / join / separate -------------------------------------------------------------


class DuplicateInput(ToolInput):
    names: Annotated[list[ObjectName], Field(min_length=1, max_length=100)] = Field(
        description="Mesh objects to copy (exact names)."
    )
    count: int = Field(1, ge=1, le=100, description="Copies per object.")
    offset: Vec3 = Field(
        default_factory=lambda: [0.0, 0.0, 0.0],
        description="World offset of each next copy from the previous one, metres.",
    )
    linked: bool = Field(
        False, description="Share mesh data with the original (edits affect every copy)."
    )
    name: str | None = Field(
        None, min_length=1, max_length=60, description="Name for the copies (single source only)."
    )


class DuplicateData(BaseModel):
    created: list[str] = Field(description="Final names of the new objects.")
    linked: bool
    objects: list[ObjectInfo]


class JoinInput(ToolInput):
    names: Annotated[list[ObjectName], Field(min_length=2, max_length=500)] = Field(
        description="Mesh objects to merge into one."
    )
    target: ObjectName | None = Field(
        None, description="Object that survives (default: the first name)."
    )
    name: str | None = Field(None, min_length=1, max_length=60, description="Rename the result.")
    snapshot: bool = SnapshotFlag


class JoinData(BaseModel):
    object: ObjectInfo
    joined: list[str] = Field(description="Objects that were merged into the result.")
    snapshot_id: str | None = None


class SeparateBy(StrEnum):
    loose = "loose"
    material = "material"


class SeparateInput(ToolInput):
    object: ObjectName = Field(description="Mesh object to split.")
    by: SeparateBy = Field(
        SeparateBy.loose,
        description="loose: one object per disconnected piece; material: one per material slot.",
    )
    pivot: Literal["keep", "center", "bottom"] = Field(
        "center", description="Where each part's origin goes (keep leaves the original origin)."
    )
    snapshot: bool = SnapshotFlag


class SeparateData(BaseModel):
    by: str
    names: list[str] = Field(description="Resulting objects; the first keeps the original name.")
    objects: list[ObjectInfo]
    snapshot_id: str | None = None
