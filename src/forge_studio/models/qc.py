"""Schemas for the inspection and quality-control tools."""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated, Any

from pydantic import BaseModel, Field

from forge_studio.models.common import ToolInput
from forge_studio.models.modeling import ObjectName, SnapshotFlag
from forge_studio.qc.facts import MeshHealth
from forge_studio.qc.report import Finding, ObjectSummary, QcReport, QcStats, SeverityCounts, Status
from forge_studio.qc.scale import AssetClass

MAX_QC_OBJECTS = 200

QcObjects = Annotated[
    list[ObjectName],
    Field(min_length=1, max_length=MAX_QC_OBJECTS, description="Exact object names."),
]
OptionalQcObjects = Annotated[
    list[ObjectName] | None,
    Field(
        min_length=1,
        max_length=MAX_QC_OBJECTS,
        description="Exact mesh object names (see forge_inspect_scene). Default: every mesh "
        f"object in the scene, up to {MAX_QC_OBJECTS}.",
    ),
]


class QcProfileId(StrEnum):
    generic = "generic"
    game_mobile = "game_mobile"
    game_desktop = "game_desktop"
    web_gltf = "web_gltf"
    print_3d = "print_3d"


class PivotExpectation(StrEnum):
    # UPPER_CASE member: a member named `center` would shadow str.center on this StrEnum.
    CENTER = "center"
    bottom = "bottom"
    top = "top"
    world_origin = "world_origin"


class ReportFormat(StrEnum):
    json = "json"
    markdown = "markdown"
    both = "both"


# --- forge_inspect_mesh ----------------------------------------------------------------------


class InspectMeshInput(ToolInput):
    objects: QcObjects
    evaluated: bool = Field(
        True,
        description="Measure the result of the modifier stack (what an exporter writes). "
        "false measures the raw mesh data underneath.",
    )
    check_self_intersections: bool = Field(
        True,
        description="Look for faces that pass through other faces. A heuristic that is skipped "
        "on very heavy meshes; turn off for a faster measurement.",
    )


class MeshInspection(BaseModel):
    object: str
    evaluated: bool
    modifiers: int = Field(description="Modifiers on the object.")
    dimensions_m: list[float]
    bounds_world: dict[str, list[float]]
    health: MeshHealth


class InspectMeshData(BaseModel):
    results: list[MeshInspection]


# --- forge_validate_asset --------------------------------------------------------------------


class ValidateAssetInput(ToolInput):
    objects: OptionalQcObjects = None
    asset: str | None = Field(
        None,
        min_length=1,
        max_length=100,
        description="Name of the project asset to store the verdict with (created if it does not "
        "exist, like forge_export_asset does). Its qc_status becomes PASS, WARN or FAIL, its "
        "recorded exports are checked too, and a later forge_export_asset of the same name and "
        "objects records this report in its history. Omit to store the report on the project only.",
    )
    profile: QcProfileId = Field(
        QcProfileId.generic,
        description="Thresholds and policy: generic, game_mobile (tight budgets), game_desktop, "
        "web_gltf, or print_3d (watertight solids; UVs and materials ignored).",
    )
    asset_class: AssetClass | None = Field(
        None,
        description="What the asset is, so its real-world size can be sanity-checked in metres "
        "(for example prop_medium or character_humanoid). Omit to skip the class check.",
    )
    expected_pivot: PivotExpectation | None = Field(
        None,
        description="Where the origin should be on root objects: bottom (bottom centre), center, "
        "top or world_origin. Omit to skip the pivot check.",
    )
    auto_fix: bool = Field(
        False,
        description="Apply the safe repairs (bake scale/rotation, merge duplicate vertices, "
        "delete loose and zero-area geometry, recalculate normals, unwrap objects that have no "
        "UVs), then validate again. Never decimates, fills holes, renames or re-unwraps.",
    )
    dry_run: bool = Field(
        False,
        description="Measure and plan only: nothing is changed or stored (no report id, no "
        "asset status), and auto_fix only lists what it would do.",
    )
    snapshot: bool = SnapshotFlag
    texture_size: int = Field(
        1024,
        ge=16,
        le=8192,
        description="Texture edge in pixels the UV padding and density are measured at.",
    )
    check_self_intersections: bool = Field(
        True, description="Include the (heuristic, slower) self-intersection check."
    )
    max_findings: int = Field(
        50,
        ge=1,
        le=500,
        description="Findings listed in the response, most serious first. Counts are always "
        "complete and forge_qc_report returns everything.",
    )
    timeout_s: float = Field(300.0, gt=0, le=3600, description="Seconds allowed per measurement.")


class FixApplied(BaseModel):
    step: str = Field(description="apply_transforms, cleanup or generate_uv.")
    objects: list[str]
    options: list[str] = Field(default_factory=list)
    detail: dict[str, Any] = Field(default_factory=dict)


class FixSkipped(BaseModel):
    object: str
    rule: str
    reason: str


class FixFailed(BaseModel):
    step: str
    objects: list[str]
    error: str


class AutoFixResult(BaseModel):
    requested: bool = True
    dry_run: bool = False
    before_status: Status
    before_counts: SeverityCounts
    applied: list[FixApplied] = Field(default_factory=list)
    planned: list[FixApplied] = Field(
        default_factory=list, description="What would be applied (dry_run only)."
    )
    skipped: list[FixSkipped] = Field(default_factory=list)
    failed: list[FixFailed] = Field(default_factory=list)
    snapshot_id: str | None = Field(None, description="forge_undo reverts all applied repairs.")
    changed: bool = False


class ValidateAssetData(BaseModel):
    report_id: str | None = Field(None, description="None on a dry run (nothing is stored).")
    status: Status
    profile: str
    asset_class: str | None = None
    asset_id: str | None = None
    asset_name: str | None = None
    counts: SeverityCounts
    stats: QcStats
    rules_run: int
    rules_skipped: dict[str, str] = Field(default_factory=dict)
    per_object: dict[str, ObjectSummary] = Field(default_factory=dict)
    findings: list[Finding] = Field(description="Most serious first, capped by max_findings.")
    findings_total: int = Field(description="Findings in the report.")
    omitted_findings: int = Field(0, description="Findings not listed here.")
    fixes: AutoFixResult | None = None
    stored: bool = False


# --- forge_qc_report -------------------------------------------------------------------------


class QcReportInput(ToolInput):
    report_id: str | None = Field(
        None,
        min_length=10,
        max_length=40,
        description="Id from forge_validate_asset. Omit to use the latest report (of `asset` "
        "when given, else of the project).",
    )
    asset: str | None = Field(
        None, min_length=1, max_length=100, description="Asset whose latest report to return."
    )
    format: ReportFormat = Field(
        ReportFormat.both, description="json (machine), markdown (human) or both."
    )
    save: bool = Field(
        True,
        description="Write the full report to <project>/reports/qc_<id>.json / .md and return "
        "them as artifacts. An existing identical file is reused, never rewritten.",
    )
    overwrite: bool = Field(
        False,
        description="Replace report files that exist but differ. Without it a differing file "
        "is kept and the new one gets a numbered name.",
    )
    max_findings: int = Field(
        100, ge=1, le=500, description="Findings included in the response (files hold all)."
    )


class QcReportData(BaseModel):
    report_id: str
    status: Status
    created_at: str
    profile: str
    counts: SeverityCounts
    findings_total: int
    findings_inline: int
    report: QcReport | None = Field(None, description="JSON report (findings capped inline).")
    markdown: str | None = None
    files: list[str] = Field(default_factory=list)


# --- forge_validate_scale --------------------------------------------------------------------


class ValidateScaleInput(ToolInput):
    objects: OptionalQcObjects = None
    asset_class: AssetClass = Field(
        description="What the asset is: its largest extent in metres is compared with the usual "
        "range for the class (a wide sanity range that catches unit mistakes)."
    )
    expected_pivot: PivotExpectation | None = Field(
        None, description="Also check where the origin sits on root objects."
    )


class ScaleObject(BaseModel):
    object: str
    dimensions_m: list[float]
    scale: list[float]
    rotation_deg: list[float]
    origin_offset_m: list[float] | None = None


class ValidateScaleData(BaseModel):
    asset_class: str
    expected_range_m: list[float] = Field(description="[min, max] metres for the largest extent.")
    largest_extent_m: float | None = None
    size_m: list[float] | None = Field(None, description="Combined [x, y, z] size, metres.")
    within_range: bool | None = None
    status: Status
    counts: SeverityCounts
    objects: list[ScaleObject]
    findings: list[Finding]
