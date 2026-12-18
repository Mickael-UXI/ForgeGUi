"""Schemas for the material tools: PBR, procedural, assign, inspect, previews and the library."""

from __future__ import annotations

import re
from enum import StrEnum
from typing import Annotated, Any

from pydantic import BaseModel, BeforeValidator, Field, WithJsonSchema, model_validator

from forge_studio.models.common import ToolInput
from forge_studio.models.modeling import FaceSelector, ObjectList, SnapshotFlag
from forge_studio.models.render import RenderEngine, RenderImageStats

MaterialName = Annotated[str, Field(min_length=1, max_length=63, pattern=r"^[^\x00-\x1f\x7f]+$")]
LibraryName = Annotated[
    str, Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
]
_HEX = re.compile(r"^#?([0-9a-fA-F]{6})([0-9a-fA-F]{2})?$")


def _srgb_from_hex(value: Any) -> Any:
    """Accept '#RRGGBB' (or RRGGBBAA) as well as [r, g, b(, a)] floats."""
    if isinstance(value, str):
        match = _HEX.match(value.strip())
        if match is None:
            raise ValueError("colour text must look like #RRGGBB or #RRGGBBAA")
        digits = match.group(1) + (match.group(2) or "")
        return [int(digits[i : i + 2], 16) / 255.0 for i in range(0, len(digits), 2)]
    return value


def _colour_schema(channels: tuple[int, int], hex_pattern: str) -> dict[str, Any]:
    """JSON Schema that matches what `_srgb_from_hex` really accepts.

    MCP clients validate arguments against the published schema before the server sees them, so
    a schema that only listed the array form would reject the '#RRGGBB' form the validator
    accepts.
    """
    low, high = channels
    return {
        "anyOf": [
            {
                "type": "array",
                "items": {"type": "number", "minimum": 0.0, "maximum": 1.0},
                "minItems": low,
                "maxItems": high,
            },
            {"type": "string", "pattern": hex_pattern},
        ],
    }


Colour = Annotated[
    list[Annotated[float, Field(ge=0.0, le=1.0)]],
    Field(min_length=3, max_length=4),
    BeforeValidator(_srgb_from_hex),
    WithJsonSchema(
        _colour_schema((3, 4), r"^#?[0-9a-fA-F]{6}([0-9a-fA-F]{2})?$"),
        mode="validation",
    ),
]
Colour3 = Annotated[
    list[Annotated[float, Field(ge=0.0, le=1.0)]],
    Field(min_length=3, max_length=3),
    BeforeValidator(_srgb_from_hex),
    WithJsonSchema(
        _colour_schema((3, 3), r"^#?[0-9a-fA-F]{6}$"),
        mode="validation",
    ),
]
TexturePath = Annotated[str, Field(min_length=1, max_length=1024)]


class AlphaMode(StrEnum):
    opaque = "opaque"
    clip = "clip"
    hashed = "hashed"
    blend = "blend"


class NormalConvention(StrEnum):
    opengl = "opengl"
    directx = "directx"


class HeightMode(StrEnum):
    bump = "bump"
    displacement = "displacement"


class TextureSlot(StrEnum):
    base_color = "base_color"
    roughness = "roughness"
    metallic = "metallic"
    normal = "normal"
    height = "height"
    ao = "ao"
    emission = "emission"
    alpha = "alpha"
    orm = "orm"


class ColorSpaceChoice(StrEnum):
    auto = "auto"
    srgb = "srgb"
    non_color = "non_color"


class ProceduralPreset(StrEnum):
    metal = "metal"
    brushed_metal = "brushed_metal"
    painted_metal = "painted_metal"
    wood = "wood"
    concrete = "concrete"
    brick = "brick"
    stone = "stone"
    fabric = "fabric"
    leather = "leather"
    glass = "glass"
    plastic = "plastic"
    rust = "rust"
    scifi_panel = "scifi_panel"


class Coordinates(StrEnum):
    object = "object"
    uv = "uv"
    generated = "generated"


class ApplyMode(StrEnum):
    replace_all = "replace_all"
    slot = "slot"
    append = "append"
    faces = "faces"


class PreviewShape(StrEnum):
    sphere = "sphere"
    cube = "cube"
    plane = "plane"


# --- facts about a material --------------------------------------------------------------------


class TextureInfo(BaseModel):
    node: str
    slot: str | None = Field(None, description="Slot name when created by a Forge tool.")
    linked_to: list[str] = Field(
        default_factory=list, description="Shader inputs this texture ends up driving."
    )
    has_image: bool
    output_connected: bool
    image: str | None = None
    path: str | None = Field(None, description="Absolute file path, None for packed/generated.")
    file_exists: bool | None = None
    packed: bool | None = None
    generated: bool | None = None
    color_space: str | None = None
    size_px: list[int] | None = None
    power_of_two: bool | None = None
    format: str | None = None


class MaterialInfo(BaseModel):
    name: str
    users: int
    uses_nodes: bool
    shader_nodes: list[str] = Field(default_factory=list)
    principled: dict[str, Any] | None = Field(
        None, description="Principled BSDF values (linear colours) and which sockets are linked."
    )
    textures: list[TextureInfo] = Field(default_factory=list)
    blend_method: str | None = None
    fingerprint: str | None = Field(
        None, description="Hash of the node graph; equal fingerprints mean equal graphs."
    )


class SlotInfo(BaseModel):
    index: int
    material: str | None
    faces: int


class ObjectSlots(BaseModel):
    object: str
    slots: list[SlotInfo]
    uv_maps: list[str] = Field(default_factory=list)
    faces_assigned: int | None = None


class WiredTexture(BaseModel):
    slot: str
    image: str
    path: str
    color_space: str
    size_px: list[int]
    node: str


# --- create PBR --------------------------------------------------------------------------------


class CreatePBRMaterialInput(ToolInput):
    name: MaterialName = Field(description="Name of the new material.")
    overwrite: bool = Field(
        False,
        description="Rebuild an existing material with this name from scratch (objects using it "
        "keep it). Without it, an existing name is an error.",
    )
    base_color: Colour = Field(
        default_factory=lambda: [0.8, 0.8, 0.8],
        description="sRGB colour [r, g, b] or [r, g, b, a], each 0..1, or '#RRGGBB'.",
    )
    metallic: float = Field(0.0, ge=0.0, le=1.0, description="0 = dielectric, 1 = metal.")
    roughness: float = Field(0.5, ge=0.0, le=1.0, description="0 = mirror, 1 = fully diffuse.")
    ior: float = Field(1.5, ge=1.0, le=3.0, description="Index of refraction (glass 1.45-1.52).")
    alpha: float = Field(1.0, ge=0.0, le=1.0, description="Opacity, 1 = opaque.")
    alpha_mode: AlphaMode = Field(
        AlphaMode.opaque,
        description="How alpha is used: opaque ignores it, clip is a cut-out at 0.5, hashed is "
        "stochastic transparency, blend is smooth transparency. Exporters read this.",
    )
    emission_color: Colour = Field(
        default_factory=lambda: [0.0, 0.0, 0.0], description="sRGB glow colour."
    )
    emission_strength: float = Field(
        0.0, ge=0.0, le=1000.0, description="Glow strength (Blender emission units)."
    )
    subsurface: float = Field(
        0.0, ge=0.0, le=1.0, description="Subsurface scattering weight (skin, wax, marble)."
    )
    textures: dict[TextureSlot, TexturePath] | None = Field(
        None,
        description="Image files to connect, keyed by slot: base_color, roughness, metallic, "
        "normal, height, ao, emission, alpha, orm (R=AO, G=roughness, B=metallic). Colour spaces "
        "are set for you: sRGB for base_color and emission, Non-Color for everything else.",
    )
    normal_convention: NormalConvention = Field(
        NormalConvention.opengl,
        description="Green-channel direction of the normal map: opengl (Blender, glTF, Unity) or "
        "directx (Unreal, 3ds Max); directx flips green.",
    )
    normal_strength: float = Field(1.0, ge=0.0, le=10.0, description="Normal map strength.")
    height_mode: HeightMode = Field(
        HeightMode.bump,
        description="bump fakes relief in shading; displacement moves the surface (Cycles only).",
    )
    height_strength: float = Field(
        0.5,
        ge=0.0,
        le=10.0,
        description="Bump strength (0..1 used) or displacement scale in metres.",
    )
    tiling: Annotated[list[float], Field(min_length=2, max_length=2)] = Field(
        default_factory=lambda: [1.0, 1.0], description="Texture repeats [u, v]."
    )
    uv_map: str | None = Field(
        None, max_length=63, description="UV map the textures read (default: the active one)."
    )
    snapshot: bool = SnapshotFlag

    @model_validator(mode="after")
    def _check(self) -> CreatePBRMaterialInput:
        if any(v <= 0 for v in self.tiling):
            raise ValueError("tiling values must be greater than 0")
        return self


class CreateMaterialData(BaseModel):
    material: MaterialInfo
    replaced: bool = Field(description="True when an existing material was rebuilt.")
    wired: list[WiredTexture] = Field(default_factory=list)
    snapshot_id: str | None = None


# --- procedural --------------------------------------------------------------------------------


class CreateProceduralMaterialInput(ToolInput):
    name: MaterialName = Field(description="Name of the new material.")
    preset: ProceduralPreset = Field(
        description="metal, brushed_metal, painted_metal, wood, concrete, brick, stone, fabric, "
        "leather, glass, plastic, rust or scifi_panel. All are built from Blender's procedural "
        "texture nodes (no image files, no AI), so they are resolution independent."
    )
    overwrite: bool = Field(False, description="Rebuild an existing material with this name.")
    color: Colour3 | None = Field(
        None, description="Main colour (sRGB, 0..1 or '#RRGGBB'). Default depends on the preset."
    )
    color2: Colour3 | None = Field(
        None,
        description="Second colour: wood dark rings, bare metal under paint or rust, brick "
        "variation, emissive strips on scifi_panel.",
    )
    scale: float | None = Field(
        None, gt=0.0, le=1000.0, description="Pattern frequency (bigger = smaller features)."
    )
    roughness: float | None = Field(None, ge=0.0, le=1.0, description="Base roughness.")
    bump: float | None = Field(None, ge=0.0, le=1.0, description="Surface relief strength.")
    wear: float | None = Field(
        None, ge=0.0, le=1.0, description="Dirt, chipping or rust coverage, 0 = pristine."
    )
    emission_strength: float | None = Field(
        None, ge=0.0, le=1000.0, description="Glow of the emissive parts (scifi_panel)."
    )
    seed: int = Field(
        0,
        ge=0,
        le=2_147_483_647,
        description="Same seed + same settings builds the identical node graph; change it for a "
        "different variation of the pattern.",
    )
    coordinates: Coordinates = Field(
        Coordinates.object,
        description="Where the pattern is anchored: 'object' (3D, no UVs needed, seamless), 'uv' "
        "(follows the UV map, needed to bake) or 'generated' (bounding-box based).",
    )
    snapshot: bool = SnapshotFlag


class CreateProceduralData(BaseModel):
    material: MaterialInfo
    preset: str
    parameters: dict[str, Any] = Field(description="The values actually used, defaults included.")
    note: str = Field(description="What this preset looks like.")
    replaced: bool
    snapshot_id: str | None = None


# --- apply -------------------------------------------------------------------------------------


class ApplyMaterialInput(ToolInput):
    objects: ObjectList
    material: MaterialName = Field(description="Existing material to assign.")
    mode: ApplyMode = Field(
        ApplyMode.replace_all,
        description="replace_all: this becomes the object's only material. append: add a new slot. "
        "slot: put it in slot_index. faces: give the selected faces this material, in a slot "
        "that is created if needed.",
    )
    slot_index: int = Field(0, ge=0, le=1023, description="Slot to fill when mode is 'slot'.")
    selector: FaceSelector | None = Field(
        None, description="Faces to cover when mode is 'faces' (exactly one rule)."
    )
    snapshot: bool = SnapshotFlag

    @model_validator(mode="after")
    def _check(self) -> ApplyMaterialInput:
        if self.mode is ApplyMode.faces and self.selector is None:
            raise ValueError("mode 'faces' needs a 'selector'")
        if self.mode is not ApplyMode.faces and self.selector is not None:
            raise ValueError("'selector' is only used with mode 'faces'")
        return self


class ApplyMaterialData(BaseModel):
    material: str
    mode: str
    results: list[ObjectSlots]
    snapshot_id: str | None = None


# --- assign texture ----------------------------------------------------------------------------


class AssignTextureInput(ToolInput):
    material: MaterialName = Field(description="Material to change (must use a Principled BSDF).")
    slot: TextureSlot = Field(description="Which input the image drives.")
    path: TexturePath = Field(
        description="Absolute path of an image file inside FORGE_HOME or an import directory."
    )
    color_space: ColorSpaceChoice = Field(
        ColorSpaceChoice.auto,
        description="auto picks sRGB for base_color and emission and Non-Color for data maps "
        "(roughness, metallic, normal, height, ao, alpha, orm). Overriding warns.",
    )
    normal_convention: NormalConvention = Field(
        NormalConvention.opengl, description="Normal slot only: opengl or directx (flips green)."
    )
    strength: float = Field(
        1.0, ge=0.0, le=10.0, description="Normal strength, bump strength or displacement scale."
    )
    tiling: Annotated[list[float], Field(min_length=2, max_length=2)] = Field(
        default_factory=lambda: [1.0, 1.0], description="Texture repeats [u, v]."
    )
    uv_map: str | None = Field(None, max_length=63, description="UV map to read.")
    height_mode: HeightMode = Field(HeightMode.bump, description="Height slot only.")
    invert: bool = Field(
        False, description="Invert roughness, metallic or alpha (for glossiness maps)."
    )
    snapshot: bool = SnapshotFlag

    @model_validator(mode="after")
    def _check(self) -> AssignTextureInput:
        if any(v <= 0 for v in self.tiling):
            raise ValueError("tiling values must be greater than 0")
        return self


class AssignTextureData(BaseModel):
    wired: WiredTexture
    material: MaterialInfo
    snapshot_id: str | None = None


# --- inspect -----------------------------------------------------------------------------------


class InspectMaterialInput(ToolInput):
    materials: list[MaterialName] | None = Field(
        None, max_length=1000, description="Material names to report on."
    )
    objects: list[str] | None = Field(
        None,
        max_length=1000,
        description="Mesh objects: reports their materials and how faces map to slots.",
    )
    all_materials: bool = Field(False, description="Report every material in the scene.")

    @model_validator(mode="after")
    def _check(self) -> InspectMaterialInput:
        if not (self.materials or self.objects or self.all_materials):
            raise ValueError("give materials, objects or all_materials=true")
        return self


class InspectMaterialData(BaseModel):
    materials: list[MaterialInfo]
    objects: list[ObjectSlots]


# --- resolution --------------------------------------------------------------------------------


class SetTextureResolutionInput(ToolInput):
    materials: list[MaterialName] | None = Field(
        None, max_length=1000, description="Materials whose textures to resize."
    )
    objects: list[str] | None = Field(
        None, max_length=1000, description="Or the materials used by these mesh objects."
    )
    max_size: int = Field(
        ge=16, le=16384, description="Longest side allowed, pixels. Smaller images are untouched."
    )
    power_of_two: bool = Field(
        True,
        description="Round each side down to a power of two (game engines prefer 512, 1024, 2048).",
    )
    directory: str | None = Field(
        None,
        description="Where resized copies are written (default: the project's textures/resized). "
        "Originals are never overwritten; materials are re-pointed to the new files.",
    )
    dry_run: bool = Field(False, description="Report the plan without resizing anything.")
    snapshot: bool = SnapshotFlag

    @model_validator(mode="after")
    def _check(self) -> SetTextureResolutionInput:
        if not (self.materials or self.objects):
            raise ValueError("give materials or objects")
        return self


class ResizedImage(BaseModel):
    image: str
    before_px: list[int]
    after_px: list[int]
    changed: bool
    color_space: str
    path: str | None = Field(None, description="New file, when one was written.")


class SetTextureResolutionData(BaseModel):
    images: list[ResizedImage]
    dry_run: bool
    snapshot_id: str | None = None


# --- preview -----------------------------------------------------------------------------------


class RenderMaterialPreviewInput(ToolInput):
    material: MaterialName = Field(description="Material to show.")
    shape: PreviewShape = Field(
        PreviewShape.sphere,
        description="sphere (shading), cube (planar patterns, hard edges) or plane (flat tiling).",
    )
    name: str | None = Field(
        None, max_length=60, description="File name stem. Versioned, never overwritten."
    )
    width: int = Field(512, ge=16, le=4096, description="Pixels.")
    height: int = Field(512, ge=16, le=4096, description="Pixels.")
    engine: RenderEngine = Field(
        RenderEngine.cycles_cpu, description="cycles_cpu works everywhere; others need OpenGL."
    )
    samples: int = Field(24, ge=1, le=4096, description="Path-tracing samples (cycles_cpu).")
    wait: bool = Field(True, description="Wait for the render. false returns a job_id.")
    timeout_s: float = Field(120.0, gt=0, le=3600, description="How long to wait when wait=true.")


class RenderMaterialPreviewData(BaseModel):
    path: str | None = None
    material: str | None = None
    shape: str | None = None
    engine: str | None = None
    samples: int | None = None
    image: RenderImageStats | None = None
    job_state: str


# --- library -----------------------------------------------------------------------------------


class LibrarySaveInput(ToolInput):
    material: MaterialName = Field(description="Scene material to store.")
    library_name: LibraryName | None = Field(
        None,
        description="Name in the library (letters, digits, - and _). Default: the material name "
        "made safe.",
    )
    description: str = Field("", max_length=500, description="Free text shown in the list.")
    tags: Annotated[
        list[Annotated[str, Field(min_length=1, max_length=32)]], Field(max_length=10)
    ] = Field(default_factory=list, description="Search tags, for example ['metal', 'worn'].")
    overwrite: bool = Field(False, description="Replace an existing library entry of this name.")


class LibrarySaveData(BaseModel):
    library_name: str
    path: str
    texture_count: int
    node_count: int
    size_bytes: int
    fingerprint: str
    replaced: bool


class LibraryListInput(ToolInput):
    query: str | None = Field(
        None,
        max_length=64,
        description="Keep entries whose name, description or tags contain this.",
    )
    limit: int = Field(100, ge=1, le=500, description="Most entries to return.")


class LibraryEntry(BaseModel):
    library_name: str
    description: str = ""
    tags: list[str] = Field(default_factory=list)
    created_at: str | None = None
    blender_version: str | None = None
    texture_count: int = 0
    size_bytes: int = 0
    valid: bool = Field(description="False when the entry's files are missing or unreadable.")
    problem: str | None = None


class LibraryListData(BaseModel):
    entries: list[LibraryEntry]
    total: int
    library_path: str


class LibraryLoadInput(ToolInput):
    library_name: LibraryName = Field(
        description="Entry to load (see forge_material_library_list)."
    )
    name: MaterialName | None = Field(
        None, description="Material name to create in the scene (default: the library name)."
    )
    overwrite: bool = Field(False, description="Rebuild an existing material with this name.")
    snapshot: bool = SnapshotFlag


class LibraryLoadData(BaseModel):
    material: MaterialInfo
    replaced: bool
    textures_dir: str | None = Field(
        None, description="Project folder the entry's textures were copied to."
    )
    textures_copied: int
    integrity_verified: bool = Field(
        description="True when every texture's sha256 matched the library record."
    )
    snapshot_id: str | None = None
