"""Schemas for the discovery tools."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

from forge_studio.models.common import ToolInput
from forge_studio.models.jobs import JobRecord

Risk = Literal["read", "write", "destructive", "network", "costly"]
ToolName = Field(
    min_length=1, max_length=80, description="Tool name, for example forge_bevel_edges."
)


class DescribeCapabilitiesInput(ToolInput):
    pass


class FormatSupport(BaseModel):
    format: str
    available: bool | None = Field(description="null: it cannot be known before Blender runs.")
    note: str | None = None


class ProfileInfo(BaseModel):
    name: str
    summary: str
    tools: int


class CapabilitiesData(BaseModel):
    version: str
    blender_found: bool
    blender_mode: str | None
    blender_version: str | None
    blender_notes: list[str]
    export_formats: list[FormatSupport]
    qc_profiles: list[str]
    tool_profile: str = Field(description="The profile this connection uses.")
    tool_profiles: list[ProfileInfo]
    tools_listed: int = Field(description="Tools shown to this client.")
    tools_total: int = Field(description="Every tool, including those behind forge_call_tool.")
    ai_providers: list[str] = Field(description="Always empty today: all geometry is procedural.")
    not_available: list[str] = Field(description="Things people ask for that Forge cannot do yet.")


class SearchToolsInput(ToolInput):
    query: str = Field(
        min_length=1, max_length=200, description="What you want to do, in a few English words."
    )
    limit: int = Field(8, ge=1, le=30, description="Most results to return.")


class ToolMatch(BaseModel):
    name: str
    title: str
    category: str
    summary: str
    risk: Risk
    needs_blender: bool
    listed: bool = Field(
        description="false: not in your tool list, so run it with forge_call_tool."
    )
    score: int


class SearchToolsData(BaseModel):
    query: str
    matches: list[ToolMatch]


class ExplainToolInput(ToolInput):
    name: str = ToolName


class ExplainToolData(BaseModel):
    name: str
    title: str
    category: str
    description: str
    risk: Risk
    needs_blender: bool
    listed: bool
    profiles: list[str] = Field(description="Tool profiles that show this tool.")
    input_schema: dict[str, Any]
    example: dict[str, Any]


class RecommendPipelineInput(ToolInput):
    goal: str = Field(
        min_length=3,
        max_length=1000,
        description="What should exist at the end, for example 'a wooden crate for a mobile game'.",
    )


class PipelineStep(BaseModel):
    order: int
    tool: str
    why: str
    optional: bool
    listed: bool


class RecommendPipelineData(BaseModel):
    goal: str
    steps: list[PipelineStep]
    matched_words: list[str] = Field(description="The words of the goal that chose the steps.")
    notes: list[str]


class WorkspaceStateInput(ToolInput):
    pass


class WorkspaceStateData(BaseModel):
    active_project: str | None
    project_id: str | None
    unsaved_changes: bool
    blender_running: bool
    objects: int | None = Field(description="null when Blender is not running.")
    triangles: int | None
    object_names: list[str] = Field(description="The first 20.")
    assets: list[str] = Field(description="Names of exported assets, up to 20.")
    unfinished_jobs: list[JobRecord]
    last_qc_status: str | None = Field(description="Status of the newest quality report.")
    snapshots: int


class CallToolInput(ToolInput):
    name: str = ToolName
    arguments: dict[str, Any] = Field(
        default_factory=dict,
        description="The tool's own arguments; forge_explain_tool shows their schema.",
    )
    confirm: bool = Field(
        False,
        description="Must be true for a tool whose risk is destructive: it can overwrite or delete "
        "something. Ask the user first when that was not clearly requested.",
    )


class CallToolData(BaseModel):
    tool: str
    result: dict[str, Any] | None = Field(description="The 'data' of that tool.")
