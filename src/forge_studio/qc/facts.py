"""Facts about an asset, as measured inside Blender, in the shape the QC rules read.

Why a separate layer: the runtime (inside Blender) only *measures*; every judgement lives in
``qc.rules`` as plain Python over these models. That keeps the rules unit-testable on synthetic
data without Blender, and lets a profile change a threshold without touching the measurement.

Every measured block is optional. ``None`` means "not measured" (for example a mesh with no UV
map has no UV metrics), and a rule that needs a block that is absent simply does not run. A
default of zero would silently pass checks that never happened.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field

Vec3List = list[float]


class _Facts(BaseModel):
    # The runtime may add measurements before the server learns about them; ignore, don't fail.
    model_config = ConfigDict(extra="ignore")


class MeshHealth(_Facts):
    """Topology and geometry problems of one evaluated mesh (``_meshstats.health``)."""

    verts: int = 0
    edges: int = 0
    faces: int = 0
    tris: int = Field(0, description="Faces that already are triangles.")
    quads: int = 0
    ngons: int = Field(0, description="Faces with more than four corners.")
    ngon_indices: list[int] = Field(default_factory=list)
    boundary_edges: int = Field(0, description="Edges used by exactly one face (open borders).")
    boundary_edge_indices: list[int] = Field(default_factory=list)
    wire_edges: int = Field(0, description="Edges used by no face.")
    over_shared_edges: int = Field(0, description="Edges used by three or more faces.")
    non_manifold_edges: int = 0
    non_manifold_verts: int = 0
    non_manifold_vert_indices: list[int] = Field(default_factory=list)
    loose_verts: int = 0
    loose_vert_indices: list[int] = Field(default_factory=list)
    zero_area_faces: int = 0
    zero_area_face_indices: list[int] = Field(default_factory=list)
    duplicate_verts: int = 0
    inconsistent_normal_faces: int = 0
    inverted_volume: bool = Field(False, description="A closed mesh whose faces all point inward.")
    closed: bool = False
    self_intersecting_face_pairs: int = 0
    self_intersection_samples: list[list[int]] = Field(default_factory=list)
    self_intersection_note: str | None = None
    triangulated: int = Field(
        0, description="Triangles the mesh becomes when triangulated (what an engine renders)."
    )


class ModifierFact(_Facts):
    name: str
    type: str
    show_viewport: bool = True
    show_render: bool = True


class SlotFact(_Facts):
    index: int
    material: str | None = None
    faces: int = 0


class TextureFact(_Facts):
    """One image-texture node of a material."""

    node: str
    slot: str | None = None
    linked_to: list[str] = Field(
        default_factory=list, description="Shader inputs this texture ends up driving."
    )
    has_image: bool = True
    output_connected: bool = True
    image: str | None = None
    path: str | None = None
    file_exists: bool = True
    packed: bool = False
    generated: bool = False
    color_space: str | None = None
    size_px: list[int] = Field(default_factory=list)
    power_of_two: bool = True
    format: str | None = None


class MaterialFact(_Facts):
    name: str
    users: int = 0
    uses_nodes: bool = True
    shader_nodes: list[str] = Field(default_factory=list)
    principled: dict[str, Any] | None = None
    textures: list[TextureFact] = Field(default_factory=list)


class UvMapFact(_Facts):
    name: str
    active: bool = False
    active_render: bool = False


class UvMetrics(_Facts):
    """The measured numbers of one UV map (``uv.analyze_layer``)."""

    uv_map: str = ""
    faces: int = 0
    islands: int = 0
    all_uvs_identical: bool = False
    collapsed_faces: dict[str, Any] = Field(default_factory=dict)
    out_of_range: dict[str, Any] = Field(default_factory=dict)
    flipped_faces: dict[str, Any] = Field(default_factory=dict)
    overlap: dict[str, Any] = Field(default_factory=dict)
    island_gap: dict[str, Any] = Field(default_factory=dict)
    padding_px: float | None = None
    border_gap_px: float | None = None
    texel_density_px_per_m: dict[str, Any] | None = None
    stretch: dict[str, Any] | None = None


class UvFacts(_Facts):
    maps: list[UvMapFact] = Field(default_factory=list)
    active_map: str | None = None
    texture_size: int = 1024
    margin_px: float = 4.0
    metrics: UvMetrics | None = None
    error: str | None = Field(None, description="Why the metrics could not be measured.")


class ObjectFacts(_Facts):
    name: str
    data_name: str | None = None
    parent: str | None = None
    collections: list[str] = Field(default_factory=list)
    location: Vec3List = Field(default_factory=lambda: [0.0, 0.0, 0.0])
    rotation_deg: Vec3List = Field(default_factory=lambda: [0.0, 0.0, 0.0])
    scale: Vec3List = Field(default_factory=lambda: [1.0, 1.0, 1.0])
    world_scale: Vec3List = Field(
        default_factory=lambda: [1.0, 1.0, 1.0],
        description="Scale of the world matrix: includes the parents' scale.",
    )
    mirrored: bool = Field(False, description="The world matrix has a negative determinant.")
    dimensions_m: Vec3List = Field(default_factory=lambda: [0.0, 0.0, 0.0])
    bounds_min: Vec3List | None = None
    bounds_max: Vec3List | None = None
    origin_offset_m: Vec3List | None = Field(
        None, description="Object origin minus the centre of its world bounds."
    )
    origin_above_bottom_m: float | None = Field(
        None, description="Height of the origin above the lowest point of the geometry."
    )
    modifiers: list[ModifierFact] = Field(default_factory=list)
    shape_keys: int = 0
    mesh_users: int = 1
    health: MeshHealth | None = None
    uv: UvFacts | None = None
    slots: list[SlotFact] = Field(default_factory=list)
    materials: list[MaterialFact] = Field(default_factory=list)


class ExportFacts(_Facts):
    """An export recorded in the project database, and what the disk says about it now."""

    id: str
    path: str
    format: str
    size_bytes: int = 0
    sha256: str = ""
    exists: bool = True
    current_sha256: str | None = None
    roundtrip: dict[str, Any] | None = None
    created_at: str = ""


class AssetFacts(_Facts):
    """Everything the rules may look at, for the objects chosen for validation."""

    objects: list[ObjectFacts] = Field(default_factory=list)
    scene_object_names: list[str] = Field(
        default_factory=list, description="Every object name in the scene, for duplicate checks."
    )
    unit_system: str = "METRIC"
    unit_scale: float = 1.0
    exports: list[ExportFacts] = Field(default_factory=list)
    asset_name: str | None = None
