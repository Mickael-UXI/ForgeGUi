"""Schemas for system, project, asset and job tools."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from forge_studio.models.common import ToolInput
from forge_studio.models.jobs import JobRecord, JobState
from forge_studio.models.project import AssetRecord, ProjectRecord


class ServerInfoInput(ToolInput):
    pass


class ServerInfoData(BaseModel):
    name: str
    version: str
    python: str
    platform: str
    mcp_sdk: str
    forge_home: str
    uptime_s: float
    db_schema_version: int
    tool_count: int = Field(description="Tools listed for this client.")
    active_project: str | None
    blender_worker_running: bool
    conventions: dict[str, str] = Field(description="Units and axes every tool uses.")


class CheckBlenderInput(ToolInput):
    start_worker: bool = Field(
        True, description="Start the Blender worker if needed, to prove the whole chain works."
    )


class CheckBlenderData(BaseModel):
    found: bool
    mode: str | None = Field(None, description="'blender_binary' or 'bpy_module'.")
    executable: str | None = None
    source: str | None = Field(None, description="Where the executable was discovered.")
    detected_version: str | None = None
    within_tested_range: bool | None = None
    notes: list[str] = Field(default_factory=list)
    worker: dict[str, Any] | None = None
    scene_info: dict[str, Any] | None = None
    available_commands: int | None = None


class CreateProjectInput(ToolInput):
    name: str = Field(
        min_length=1, max_length=60, description="Human name; the folder slug is derived from it."
    )
    description: str = Field("", max_length=500, description="Optional note about the project.")
    activate: bool = Field(True, description="Make it the active project (starts an empty scene).")


class OpenProjectInput(ToolInput):
    project: str = Field(
        min_length=1, max_length=80, description="Project id or slug (see forge_list_projects)."
    )


class SaveProjectInput(ToolInput):
    name: str | None = Field(
        None, max_length=60, description="Blend file name stem (default 'main')."
    )
    overwrite: bool = Field(
        False,
        description="false (default) writes a new versioned file (main_v002.blend). true replaces "
        "the file after taking an automatic backup.",
    )


class ListProjectsInput(ToolInput):
    include_archived: bool = Field(False, description="Also list archived projects.")


class ProjectData(BaseModel):
    project: ProjectRecord
    directory: str
    active: bool = True
    blend_file: str | None = None
    objects_in_scene: int | None = None
    size_bytes: int | None = None
    sha256: str | None = None
    backup: str | None = None
    note: str | None = None


class ProjectListData(BaseModel):
    projects: list[ProjectRecord]
    active_project: str | None


class ListAssetsInput(ToolInput):
    project: str | None = Field(
        None, description="Project id or slug (default: the active project)."
    )
    include_deleted: bool = Field(False, description="Also list soft-deleted assets.")


class AssetListData(BaseModel):
    project: str
    assets: list[AssetRecord]


class GetAssetInput(ToolInput):
    asset_id: str = Field(
        min_length=1,
        max_length=40,
        description="Asset id from forge_list_assets or forge_export_asset.",
    )


class GetJobInput(ToolInput):
    job_id: str = Field(
        min_length=1, max_length=40, description="Job id returned by a tool that started a job."
    )


class ListJobsInput(ToolInput):
    state: JobState | None = Field(None, description="Only jobs in this state.")
    limit: int = Field(
        20, ge=1, le=200, description="Maximum number of jobs to return, newest first."
    )


class JobData(BaseModel):
    job: JobRecord


class JobListData(BaseModel):
    jobs: list[JobRecord]
