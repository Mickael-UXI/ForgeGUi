"""Run the QC rules over measured facts and assemble the report."""

from __future__ import annotations

from collections.abc import Iterable

from forge_studio.ids import new_ulid
from forge_studio.projects.store import now_iso
from forge_studio.qc.facts import AssetFacts
from forge_studio.qc.profiles import QcProfile, Severity
from forge_studio.qc.report import (
    MAX_FINDINGS,
    Category,
    Finding,
    ObjectSummary,
    QcReport,
    QcStats,
    SeverityCounts,
    status_for,
)
from forge_studio.qc.rules import RULES, QcOptions, Rule, RuleContext


def _stats(asset: AssetFacts) -> QcStats:
    materials = {m.name for o in asset.objects for m in o.materials}
    textures = {(m.name, t.node) for o in asset.objects for m in o.materials for t in m.textures}
    return QcStats(
        objects=len(asset.objects),
        verts=sum(o.health.verts for o in asset.objects if o.health),
        triangles=sum(
            (o.health.triangulated or o.health.tris + 2 * o.health.quads)
            for o in asset.objects
            if o.health
        ),
        materials=len(materials),
        textures=len(textures),
        uv_sets=max((len(o.uv.maps) for o in asset.objects if o.uv), default=0),
    )


def _sort_key(f: Finding) -> tuple[int, str, str, str]:
    return (-f.severity.rank, f.category.value, f.rule_id, f.object or "")


def _run_rule(
    rule: Rule, asset: AssetFacts, profile: QcProfile, options: QcOptions
) -> list[Finding]:
    ctx = RuleContext(rule=rule, profile=profile, options=options)
    try:
        findings = rule.check(asset, ctx)
    except Exception as exc:
        # A crashing rule is a bug in Forge Studio, so it is reported loudly, never dropped.
        return [
            Finding(
                rule_id=rule.id,
                severity=Severity.error,
                category=rule.category,
                message=f"The QC rule '{rule.id}' crashed ({type(exc).__name__}: {exc}); "
                "its checks did not run. This is a bug in Forge Studio, please report it.",
                details={"exception": type(exc).__name__},
            )
        ]
    override = profile.severity.get(rule.id)
    if override is not None and override != "off":
        return [f.model_copy(update={"severity": Severity(override)}) for f in findings]
    return findings


def run_qc(
    asset: AssetFacts,
    profile: QcProfile,
    options: QcOptions | None = None,
    *,
    categories: Iterable[Category] | None = None,
    report_id: str | None = None,
    created_at: str | None = None,
) -> QcReport:
    """Check ``asset`` against ``profile``. Pure: same facts and profile give the same findings."""
    opts = options or QcOptions()
    wanted = set(categories) if categories is not None else None
    skipped: dict[str, str] = {}
    findings: list[Finding] = []
    run = 0
    for rule in RULES.values():
        if wanted is not None and rule.category not in wanted:
            continue
        if profile.severity.get(rule.id) == "off":
            skipped[rule.id] = f"switched off by the '{profile.id}' profile"
            continue
        run += 1
        findings.extend(_run_rule(rule, asset, profile, opts))

    findings.sort(key=_sort_key)
    counts = SeverityCounts()
    per_object: dict[str, SeverityCounts] = {o.name: SeverityCounts() for o in asset.objects}
    for f in findings:
        counts.add(f.severity)
        if f.object in per_object:
            per_object[f.object].add(f.severity)
    omitted = max(len(findings) - MAX_FINDINGS, 0)
    return QcReport(
        id=report_id or new_ulid(),
        created_at=created_at or now_iso(),
        profile=profile.id,
        asset_class=opts.asset_class,
        asset_name=asset.asset_name,
        status=status_for(counts),
        counts=counts,
        objects=[o.name for o in asset.objects],
        stats=_stats(asset),
        rules_run=run,
        rules_skipped=skipped,
        per_object={
            name: ObjectSummary(status=status_for(c), counts=c) for name, c in per_object.items()
        },
        findings=findings[:MAX_FINDINGS],
        omitted_findings=omitted,
    )
