"""Records persisted in SQLite and returned by project/asset tools."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class ProjectRecord(BaseModel):
    id: str
    slug: str
    name: str
    description: str = ""
    rel_path: str = Field(description="Path relative to FORGE_HOME.")
    current_blend: str | None = Field(None, description="Relative to the project directory.")
    archived: bool = False
    created_at: str
    updated_at: str


class ExportRecord(BaseModel):
    id: str
    asset_id: str
    project_id: str
    path: str
    format: str
    profile: str = "none"
    size_bytes: int
    sha256: str
    qc_report_id: str | None = None
    roundtrip: dict[str, Any] | None = None
    created_at: str


class AssetRecord(BaseModel):
    id: str
    project_id: str
    name: str
    type: str = "model"
    tags: list[str] = Field(default_factory=list)
    source: str = "procedural"
    params: dict[str, Any] = Field(default_factory=dict)
    verts: int = 0
    tris: int = 0
    bbox_m: list[float] = Field(default_factory=lambda: [0.0, 0.0, 0.0])
    qc_status: str = "unchecked"
    parent_id: str | None = None
    deleted: bool = False
    created_at: str
    modified_at: str
    exports: list[ExportRecord] = Field(default_factory=list)


class QcReportRecord(BaseModel):
    """A stored QC report; ``report`` holds the full JSON of ``forge_studio.qc.QcReport``."""

    id: str
    project_id: str
    asset_id: str | None = None
    profile: str
    status: str
    objects: list[str] = Field(default_factory=list)
    counts: dict[str, int] = Field(default_factory=dict)
    report: dict[str, Any]
    created_at: str
