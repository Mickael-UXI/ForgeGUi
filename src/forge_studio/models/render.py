"""Schemas for the preview-render tool."""

from __future__ import annotations

from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, Field

from forge_studio.models.common import ToolInput


class RenderEngine(StrEnum):
    cycles_cpu = "cycles_cpu"
    workbench = "workbench"
    eevee = "eevee"


class RenderView(StrEnum):
    iso = "iso"
    front = "front"
    back = "back"
    side = "side"
    top = "top"


Look = Literal["plain", "studio", "hero", "day", "sunset", "night", "horror", "neon", "scene"]


class RenderPreviewInput(ToolInput):
    name: str | None = Field(
        None,
        max_length=60,
        description="File name stem (default 'preview'). Versioned, never overwritten.",
    )
    width: int = Field(512, ge=16, le=4096, description="Pixels.")
    height: int = Field(512, ge=16, le=4096, description="Pixels.")
    engine: RenderEngine = Field(
        RenderEngine.cycles_cpu,
        description="'cycles_cpu' works everywhere (default). 'workbench' is fast but needs OpenGL "
        "(a display or Xvfb on headless Linux). 'eevee' needs OpenGL and is slow on software GL.",
    )
    samples: int = Field(
        16, ge=1, le=4096, description="Path-tracing samples (cycles_cpu only). 16 = quick preview."
    )
    view: RenderView = Field(RenderView.iso, description="Camera direction relative to the scene.")
    look: Look = Field(
        "plain",
        description="Light and background: plain (neutral, for checking), studio, hero (warm front, blue and pink edges; for "
        "covers), day, sunset, night, horror, neon, or scene (the project's own lights and world).",
    )
    turn: float | None = Field(
        None, ge=-360, le=360,
        description="Camera around the subject, in degrees, instead of view: 0 front, 90 its left side, 180 back. "
        "20 to 40 suits portraits.",
    )  # fmt: skip
    rise: float | None = Field(
        None, ge=-89, le=89,
        description="Camera height in degrees: 0 level, 15 usual, 35 for maps, -15 from below makes it look big.",
    )  # fmt: skip
    zoom: float = Field(1.0, ge=0.1, le=20, description="2 is half as far away.")
    lens: float = Field(50.0, ge=8, le=300, description="Focal length in mm. 24 exaggerates depth, 85 flattens it.")  # fmt: skip
    tilt: float = Field(0.0, ge=-90, le=90, description="Leans the horizon; 5 to 12 adds energy.")
    floor: bool = Field(False, description="Catch the shadow on an invisible floor (cycles_cpu).")
    objects: list[str] | None = Field(
        None, max_length=1000, description="Frame only these objects (default: everything)."
    )
    clip: str | None = Field(
        None, max_length=63,
        description="Show this animation clip first (names: forge_list_animations).",
    )  # fmt: skip
    clip_time: float = Field(
        0.0, ge=0, le=600, description="Second of the clip to render, with clip."
    )
    transparent: bool = Field(False, description="Transparent background (PNG alpha).")
    wait: bool = Field(True, description="Wait for the render. false returns a job_id immediately.")
    timeout_s: float = Field(120.0, gt=0, le=3600, description="How long to wait when wait=true.")


class RenderImageStats(BaseModel):
    width: int
    height: int
    mean_rgb: list[float] | None = None
    rgb_stddev: float | None = None
    nonblank: bool | None = Field(
        None, description="True when the image has visible variation (measured, not assumed)."
    )
    coverage: float | None = Field(
        None, description="Fraction of non-transparent pixels (transparent renders only)."
    )


class RenderPreviewData(BaseModel):
    path: str | None = None
    engine: str | None = None
    blender_engine: str | None = None
    view: str | None = None
    image: RenderImageStats | None = None
    framed_objects: list[str] = Field(default_factory=list)
    job_state: str
    extra: dict[str, Any] = Field(default_factory=dict)
