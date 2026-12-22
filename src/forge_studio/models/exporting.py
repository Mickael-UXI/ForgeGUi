"""Schemas for the asset export tool."""

from __future__ import annotations

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field

from forge_studio.models.common import ToolInput
from forge_studio.models.project import AssetRecord


class ExportFormat(StrEnum):
    glb = "glb"
    gltf = "gltf"
    fbx = "fbx"
    obj = "obj"
    stl = "stl"
    blend = "blend"


class ExportAssetInput(ToolInput):
    format: ExportFormat = Field(
        ExportFormat.glb, description="Output format. 'glb' is the safest default for game engines."
    )
    objects: list[str] | None = Field(
        None, max_length=1000, description="Objects to export (default: every mesh in the scene)."
    )
    name: str | None = Field(
        None,
        max_length=60,
        description="Asset name (default: name of the first object). Reusing a name adds a new export to the same asset.",
    )
    apply_modifiers: bool = Field(True, description="Bake modifiers into the exported geometry.")
    y_up: bool = Field(
        True, description="Convert to Y-up (glTF/Unity/Roblox convention). Blender itself is Z-up."
    )
    animations: bool = Field(
        True, description="Include skeletons' and objects' clips (glb, gltf and fbx only)."
    )
    verify: bool = Field(
        True, description="Re-import the file and compare triangle count and size with the source."
    )
    overwrite: bool = Field(
        False,
        description="Replace an existing file with the same name. Default: write name_v002.ext.",
    )
    wait: bool = Field(True, description="Wait for the export. false returns a job_id immediately.")
    timeout_s: float = Field(
        300.0,
        gt=0,
        le=3600,
        description="How long to wait when wait=true (the job keeps running after).",
    )


class RoundtripCheck(BaseModel):
    name: str
    ok: bool
    expected: Any
    actual: Any


class RoundtripReport(BaseModel):
    verified: bool = Field(
        description="False when verification was skipped or unavailable for this format."
    )
    ok: bool | None = None
    checks: list[RoundtripCheck] = Field(default_factory=list)
    note: str | None = None


class ExportedFile(BaseModel):
    path: str
    size_bytes: int
    sha256: str
    kind: str


class ExportAssetData(BaseModel):
    asset: AssetRecord | None = None
    files: list[ExportedFile] = Field(default_factory=list)
    format: str | None = None
    exported: dict[str, Any] = Field(default_factory=dict)
    roundtrip: RoundtripReport | None = None
    job_state: str
    objects: list[str] = Field(default_factory=list)
    animations: list[str] = Field(default_factory=list, description="Clips in the file.")
