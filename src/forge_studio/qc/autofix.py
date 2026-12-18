"""Turn a report's auto-fixable findings into a small, ordered repair plan.

Only additive or semantics-preserving repairs exist here: baking transforms into the mesh,
merging vertices that sit on top of each other, removing loose and degenerate geometry,
recalculating normals, and unwrapping objects that have no UV map at all. Anything that would
change the look or the design (decimation, hole filling, renaming, re-unwrapping an existing
map) is suggested in the report and never applied automatically.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from forge_studio.qc.report import FixKind, QcReport

# The vertex distance the duplicate-vertex rule measures with (``_meshstats.DOUBLE_DISTANCE``):
# merging at exactly the detection distance fixes what was reported and nothing more.
MERGE_DISTANCE_M = 1e-5

# Order matters: baking a negative scale flips faces, UVs depend on the final scale.
ORDER = (
    FixKind.apply_transforms,
    FixKind.merge_duplicates,
    FixKind.dissolve_degenerate,
    FixKind.delete_loose,
    FixKind.recalc_normals,
    FixKind.generate_uv,
)
CLEANUP_KINDS = frozenset(
    {
        FixKind.merge_duplicates,
        FixKind.dissolve_degenerate,
        FixKind.delete_loose,
        FixKind.recalc_normals,
    }
)


@dataclass(frozen=True)
class FixStep:
    """One Blender operation applied to a group of objects."""

    kind: str  # "apply_transforms", "cleanup" or "generate_uv"
    objects: tuple[str, ...]
    options: tuple[FixKind, ...] = ()  # cleanup only: which of the four cleanups to run


@dataclass
class FixPlan:
    steps: list[FixStep] = field(default_factory=list)
    skipped: list[dict[str, str]] = field(default_factory=list)

    @property
    def empty(self) -> bool:
        return not self.steps


def plan_fixes(report: QcReport) -> FixPlan:
    """Group the fixable findings by operation. Findings that name a blocker are listed as skipped."""
    wanted: dict[str, set[FixKind]] = {}
    plan = FixPlan()
    seen_skips: set[tuple[str, str, str]] = set()
    for f in report.findings:
        if f.object is None:
            continue
        if f.autofix is not None:
            wanted.setdefault(f.object, set()).add(f.autofix)
        elif f.fix_blocked:
            key = (f.object, f.rule_id, f.fix_blocked)
            if key not in seen_skips:
                seen_skips.add(key)
                plan.skipped.append(
                    {"object": f.object, "rule": f.rule_id, "reason": f.fix_blocked}
                )

    def objects_with(kind: FixKind) -> list[str]:
        return [name for name in report.objects if kind in wanted.get(name, ())]

    transforms = objects_with(FixKind.apply_transforms)
    if transforms:
        plan.steps.append(FixStep("apply_transforms", tuple(transforms)))

    # Objects that need the same set of cleanups share one call.
    groups: dict[tuple[FixKind, ...], list[str]] = {}
    for name in report.objects:
        needed = tuple(k for k in ORDER if k in CLEANUP_KINDS and k in wanted.get(name, ()))
        if needed:
            groups.setdefault(needed, []).append(name)
    for needed, names in groups.items():
        plan.steps.append(FixStep("cleanup", tuple(names), needed))

    unwrap = objects_with(FixKind.generate_uv)
    if unwrap:
        plan.steps.append(FixStep("generate_uv", tuple(unwrap)))
    return plan
