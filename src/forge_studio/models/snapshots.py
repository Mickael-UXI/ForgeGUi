"""Schemas for the snapshot / restore / undo tools."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field

from forge_studio.models.common import ToolInput


class SnapshotKind(StrEnum):
    manual = "manual"
    auto = "auto"


class SnapshotRecord(BaseModel):
    id: str = Field(description="Snapshot id; pass it to forge_restore_snapshot.")
    name: str = Field(description="Unique name for manual snapshots, 'auto: <reason>' otherwise.")
    kind: SnapshotKind
    reason: str = Field(description="What created it: 'manual', a tool name, 'pre-restore', ...")
    note: str | None = None
    created_at: str
    objects: int
    verts: int
    tris: int
    size_bytes: int
    sha256: str = Field(description="Checked again before a restore so a damaged file is refused.")
    path: str = Field(description="Absolute path of the stored .blend copy.")
    consumed: bool = Field(False, description="True once forge_undo has already used it.")


class SnapshotInput(ToolInput):
    name: str | None = Field(
        None,
        min_length=1,
        max_length=60,
        description="Unique name, e.g. 'before-boolean'. Default: 'snapshot-<time>'.",
    )
    note: str | None = Field(None, max_length=300, description="Free text kept with the snapshot.")


class SnapshotData(BaseModel):
    snapshot: SnapshotRecord
    project: str


class ListSnapshotsInput(ToolInput):
    kind: SnapshotKind | None = Field(None, description="Only manual or only automatic ones.")
    limit: int = Field(50, ge=1, le=500, description="Maximum snapshots returned, newest first.")


class ListSnapshotsData(BaseModel):
    snapshots: list[SnapshotRecord]
    total: int
    project: str


class RestoreSnapshotInput(ToolInput):
    snapshot: str = Field(
        min_length=1,
        max_length=60,
        description="A snapshot id, or the exact name of a manual snapshot.",
    )
    keep_current: bool = Field(
        True,
        description="Save the current scene as an automatic snapshot first, so the restore itself "
        "can be reverted. Turn off only to avoid the extra file.",
    )


class RestoreData(BaseModel):
    restored: SnapshotRecord
    previous_snapshot: SnapshotRecord | None = Field(
        None, description="The current scene as it was before the restore (use it to redo)."
    )
    objects: int
    tris: int


class UndoInput(ToolInput):
    pass


class UndoData(RestoreData):
    undone: str = Field(description="The tool whose edit was reverted.")
