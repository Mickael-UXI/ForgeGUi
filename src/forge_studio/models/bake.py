"""Schemas for the texture-bake tool."""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated, Any

from pydantic import BaseModel, Field

from forge_studio.models.common import ToolInput
from forge_studio.models.materials import NormalConvention
from forge_studio.models.modeling import ObjectName


class BakeMap(StrEnum):
    diffuse = "diffuse"
    normal = "normal"
    ao = "ao"
    roughness = "roughness"
    metallic = "metallic"
    emission = "emission"
    curvature = "curvature"


class BakeFormat(StrEnum):
    png = "png"
    exr = "exr"
    tga = "tga"


class BakeTexturesInput(ToolInput):
    object: ObjectName = Field(
        description="Mesh object that receives the maps. It needs a UV map (forge_generate_uv)."
    )
    maps: Annotated[list[BakeMap], Field(min_length=1, max_length=len(BakeMap))] = Field(
        description=(
            "Which maps to bake, each written as its own file. diffuse = base colour without "
            "lighting; normal = tangent-space normal map; ao = ambient occlusion (1 open, 0 "
            "occluded); roughness, metallic = the Principled values as grey; emission = emitted "
            "light; curvature = convexity (0.5 flat, brighter convex, darker concave)."
        )
    )
    sources: Annotated[list[ObjectName], Field(max_length=50)] | None = Field(
        None,
        description=(
            "High-poly mesh objects to bake FROM onto 'object' (the usual way to get a normal "
            "map). Their materials, shapes and curvature are projected onto the low-poly UVs. "
            "Omit to bake the object's own surface."
        ),
    )
    name: str | None = Field(
        None,
        max_length=60,
        description="File name prefix and folder name (default: the object's name).",
    )
    resolution: int = Field(
        1024, ge=128, le=8192, description="Pixels per side; every map is square."
    )
    margin_px: int = Field(
        8,
        ge=0,
        le=64,
        description="Pixels each island is extended by, to hide seams when filtered.",
    )
    samples: int = Field(
        16, ge=1, le=1024, description="Path-tracing samples for ao. The other maps need only one."
    )
    format: BakeFormat = Field(
        BakeFormat.png,
        description="png (8-bit), tga (8-bit) or exr (float, linear light, no 8-bit rounding).",
    )
    normal_convention: NormalConvention = Field(
        NormalConvention.opengl,
        description="opengl = +Y up (Blender, glTF, Unity); directx = flipped green (Unreal).",
    )
    uv_map: str | None = Field(
        None, max_length=63, description="UV map to bake onto (default: the active one)."
    )
    curvature_gain: float = Field(
        4.0,
        ge=0.1,
        le=100.0,
        description="Contrast of the curvature map around 0.5. 1 is the raw value, which rarely "
        "leaves 0.44-0.57.",
    )
    cage_extrusion: float | None = Field(
        None,
        ge=0.0,
        le=1000.0,
        description="Metres a ray starts above the low-poly surface when sources are used "
        "(default: 2% of the object's size). Raise it if the sources poke out of the cage.",
    )
    max_ray_distance: float = Field(
        0.0,
        ge=0.0,
        le=1000.0,
        description="Metres a ray may travel to find a source (0 = no limit).",
    )
    dry_run: bool = Field(
        False,
        description="Check the object, UVs and sources and return the plan and warnings "
        "without baking or writing anything.",
    )
    wait: bool = Field(True, description="Wait for the bake. false returns a job_id.")
    timeout_s: float = Field(300.0, gt=0, le=7200, description="How long to wait when wait=true.")


class BakedMap(BaseModel):
    map: str
    path: str
    format: str | None = None
    bake_type: str
    uses_emission_trick: bool = Field(
        description="True when the map was read from a material input through a temporary "
        "Emission shader instead of one of Blender's own passes."
    )
    color_space: str | None = None
    width: int | None = None
    height: int | None = None
    samples: int | None = None
    size_bytes: int | None = None
    sha256: str | None = None
    stats: dict[str, Any] | None = Field(
        None,
        description="Measured from the written file over the pixels inside UV islands: "
        "mean/std/min/max per channel, covered_fraction, uniform.",
    )


class BakeTexturesData(BaseModel):
    object: str | None = None
    uv_map: str | None = None
    sources: list[str] = Field(default_factory=list)
    resolution: int | None = None
    format: str | None = None
    directory: str | None = None
    margin_px: int | None = None
    normal_convention: str | None = None
    curvature_gain: float | None = None
    cage_extrusion_m: float | None = None
    max_ray_distance_m: float | None = None
    uv_checks: dict[str, Any] = Field(default_factory=dict)
    maps: list[BakedMap] = Field(default_factory=list)
    blender_version: str | None = None
    dry_run: bool = False
    job_state: str
