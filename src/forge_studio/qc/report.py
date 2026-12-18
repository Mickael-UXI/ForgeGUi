"""Findings and the QC report: the machine-readable result and its Markdown rendering."""

from __future__ import annotations

import re
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field

from forge_studio.qc.profiles import Severity

REPORT_SCHEMA_VERSION = 1
INDEX_CAP = 25  # indices kept per finding: counts stay exact, lists stay small
MAX_FINDINGS = 500  # findings kept in a stored report; the rest are only counted


class Category(StrEnum):
    geometry = "geometry"
    uv = "uv"
    material = "material"
    naming = "naming"
    scale = "scale"
    export = "export"


class Status(StrEnum):
    PASS = "PASS"  # noqa: S105 - a QC verdict, not a password
    WARN = "WARN"
    FAIL = "FAIL"


class FixKind(StrEnum):
    """Safe, additive repairs ``forge_validate_asset(auto_fix=true)`` knows how to apply."""

    apply_transforms = "apply_transforms"
    merge_duplicates = "merge_duplicates"
    dissolve_degenerate = "dissolve_degenerate"
    delete_loose = "delete_loose"
    recalc_normals = "recalc_normals"
    generate_uv = "generate_uv"


class Finding(BaseModel):
    rule_id: str
    severity: Severity
    category: Category
    object: str | None = Field(None, description="Object the finding is about, if any.")
    message: str
    details: dict[str, Any] = Field(default_factory=dict, description="Measured values.")
    indices: dict[str, list[int]] = Field(
        default_factory=dict, description="Faces, edges or vertices involved (capped)."
    )
    suggested_fix_tools: list[str] = Field(default_factory=list)
    autofix: FixKind | None = Field(None, description="Set when auto_fix can repair this safely.")
    fix_blocked: str | None = Field(
        None, description="Why auto_fix cannot repair this although a fix exists."
    )


class SeverityCounts(BaseModel):
    blocker: int = 0
    error: int = 0
    warning: int = 0
    info: int = 0

    def add(self, severity: Severity) -> None:
        setattr(self, severity.value, getattr(self, severity.value) + 1)

    @property
    def total(self) -> int:
        return self.blocker + self.error + self.warning + self.info


class ObjectSummary(BaseModel):
    status: Status
    counts: SeverityCounts


class QcStats(BaseModel):
    objects: int = 0
    verts: int = 0
    triangles: int = Field(0, description="Triangles after triangulation, modifiers applied.")
    materials: int = 0
    textures: int = 0
    uv_sets: int = Field(0, description="Most UV maps found on a single object.")


class QcReport(BaseModel):
    schema_version: int = REPORT_SCHEMA_VERSION
    id: str
    created_at: str
    profile: str
    asset_class: str | None = None
    asset_name: str | None = None
    status: Status
    counts: SeverityCounts
    objects: list[str]
    stats: QcStats
    rules_run: int
    rules_skipped: dict[str, str] = Field(
        default_factory=dict, description="Rules that did not run, with the reason."
    )
    per_object: dict[str, ObjectSummary] = Field(default_factory=dict)
    findings: list[Finding]
    omitted_findings: int = Field(0, description="Findings counted but not listed (size cap).")


def status_for(counts: SeverityCounts) -> Status:
    """FAIL on any error or blocker, WARN on warnings, PASS otherwise (info never fails)."""
    if counts.blocker or counts.error:
        return Status.FAIL
    if counts.warning:
        return Status.WARN
    return Status.PASS


# --- Markdown --------------------------------------------------------------------------------

_CONTROL = re.compile(r"[\x00-\x1f\x7f]")


def _text(value: object, limit: int = 120) -> str:
    """Untrusted text (object names, messages) made safe for one line of Markdown."""
    clean = _CONTROL.sub(" ", str(value)).replace("`", "'").replace("|", "/")
    clean = clean.replace("<", "(").replace(">", ")")
    return clean if len(clean) <= limit else clean[: limit - 1] + "…"


def _code(value: object) -> str:
    return f"`{_text(value, 80)}`"


def _indices(indices: dict[str, list[int]]) -> str:
    parts = [
        f"{kind} {', '.join(str(i) for i in values)}" for kind, values in indices.items() if values
    ]
    return f" (first: {'; '.join(parts)})" if parts else ""


def render_markdown(report: QcReport) -> str:
    c = report.counts
    lines = [
        f"# QC report {_code(report.id)}",
        "",
        f"**Status: {report.status.value}**  ·  profile {_code(report.profile)}"
        + (f"  ·  asset class {_code(report.asset_class)}" if report.asset_class else "")
        + (f"  ·  asset {_code(report.asset_name)}" if report.asset_name else ""),
        "",
        f"Created {_text(report.created_at)}. Units are metres (Blender, Z-up).",
        "",
        "| Blockers | Errors | Warnings | Info |",
        "|---:|---:|---:|---:|",
        f"| {c.blocker} | {c.error} | {c.warning} | {c.info} |",
        "",
        "## Scope",
        "",
        f"- Objects ({report.stats.objects}): "
        + ", ".join(_code(n) for n in report.objects[:20])
        + (" …" if len(report.objects) > 20 else ""),
        f"- Triangles {report.stats.triangles}, vertices {report.stats.verts}, "
        f"materials {report.stats.materials}, textures {report.stats.textures}, "
        f"most UV sets on one object {report.stats.uv_sets}",
        f"- Rules run: {report.rules_run}; not run: {len(report.rules_skipped)}",
        "",
    ]
    if not report.findings:
        lines += ["## Findings", "", "No findings: every rule that ran passed.", ""]
    else:
        lines += ["## Findings", ""]
        for severity in (Severity.blocker, Severity.error, Severity.warning, Severity.info):
            group = [f for f in report.findings if f.severity is severity]
            if not group:
                continue
            lines += [f"### {severity.value.capitalize()} ({len(group)})", ""]
            for f in group:
                where = f" {_code(f.object)}:" if f.object else ""
                line = f"- {_code(f.rule_id)}{where} {_text(f.message, 300)}{_indices(f.indices)}"
                if f.suggested_fix_tools:
                    line += " Fix with: " + ", ".join(_code(t) for t in f.suggested_fix_tools) + "."
                if f.autofix is not None:
                    line += " Auto-fixable."
                elif f.fix_blocked:
                    line += f" Not auto-fixable: {_text(f.fix_blocked, 200)}"
                lines.append(line)
            lines.append("")
    if report.omitted_findings:
        lines += [f"{report.omitted_findings} further findings were counted but not listed.", ""]
    if report.rules_skipped:
        lines += ["## Rules that did not run", ""]
        lines += [f"- {_code(r)}: {_text(why, 200)}" for r, why in report.rules_skipped.items()]
        lines.append("")
    lines += [
        "---",
        "QC findings are measurements and heuristics, not a guarantee that any engine or "
        "importer will accept the asset.",
        "",
    ]
    return "\n".join(lines)
