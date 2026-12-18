"""The QC rules: pure functions from measured facts to findings.

Each rule has an ``id``, a default ``severity``, a ``description`` and a ``check(asset, ctx)``
that returns findings; some name an ``autofix`` that ``forge_validate_asset(auto_fix=true)`` can
apply. A profile can pin a rule's severity or switch it off. Nothing here touches Blender.

Rule ids are stable: they appear in reports, profiles and the docs.
"""

from __future__ import annotations

import math
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel, ConfigDict

from forge_studio.qc.facts import (
    AssetFacts,
    MaterialFact,
    ObjectFacts,
    TextureFact,
)
from forge_studio.qc.profiles import QcProfile, Severity
from forge_studio.qc.report import INDEX_CAP, Category, Finding, FixKind
from forge_studio.qc.scale import (
    ABSOLUTE_MAX_M,
    ABSOLUTE_MIN_M,
    ClassRange,
    class_range,
    likely_unit_mistake,
)

# --- thresholds that are about measurement noise, not policy (policy lives in profiles) -------

SCALE_UNAPPLIED_TOL = 1e-3  # |scale - 1| above this is a real, unapplied scale
SCALE_DRIFT_TOL = 1e-7  # below this a scale is exactly 1 for float32 purposes
ROTATION_TOL_DEG = 0.01
PIVOT_ABS_TOL_M = 0.005
PIVOT_REL_TOL = 0.02
ORIGIN_FAR_MIN_M = 5.0
ORIGIN_FAR_FACTOR = 3.0
OUT_OF_CLASS_ERROR_FACTOR = 10.0  # this far outside the class range is an error, not a warning
BUDGET_ERROR_FACTOR = 2.0
OVERSIZE_ERROR_FACTOR = 2.0
MAX_NAME_LENGTH = 63  # Blender's own limit for datablock names

EXPECTED_PIVOTS = ("bottom", "center", "top", "world_origin")


class QcOptions(BaseModel):
    """What the caller knows about the asset that the profile cannot."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    asset_class: str | None = None
    expected_pivot: str | None = None


@dataclass(frozen=True)
class Rule:
    id: str
    category: Category
    severity: Severity
    description: str
    check: Callable[[AssetFacts, RuleContext], list[Finding]]
    fix_tools: tuple[str, ...] = ()
    autofix: FixKind | None = None


@dataclass
class RuleContext:
    rule: Rule
    profile: QcProfile
    options: QcOptions
    found: list[Finding] = field(default_factory=list)

    def emit(
        self,
        message: str,
        *,
        obj: str | None = None,
        severity: Severity | None = None,
        details: dict[str, Any] | None = None,
        indices: dict[str, list[int]] | None = None,
        fix: bool | str = True,
    ) -> None:
        """Record a finding. ``fix=False`` withholds the rule's autofix; a string also says why."""
        fixable = self.rule.autofix is not None and fix is True
        self.found.append(
            Finding(
                rule_id=self.rule.id,
                severity=severity or self.rule.severity,
                category=self.rule.category,
                object=obj,
                message=message,
                details=details or {},
                indices={k: v[:INDEX_CAP] for k, v in (indices or {}).items() if v},
                suggested_fix_tools=list(self.rule.fix_tools),
                autofix=self.rule.autofix if fixable else None,
                fix_blocked=fix if isinstance(fix, str) else None,
            )
        )


RULES: dict[str, Rule] = {}


def rule(
    rule_id: str,
    category: Category,
    severity: Severity,
    description: str,
    *,
    fix_tools: tuple[str, ...] = (),
    autofix: FixKind | None = None,
) -> Callable[
    [Callable[[AssetFacts, RuleContext], None]], Callable[[AssetFacts, RuleContext], None]
]:
    """Register a rule. The decorated function reports through ``ctx.emit``."""

    def register(
        fn: Callable[[AssetFacts, RuleContext], None],
    ) -> Callable[[AssetFacts, RuleContext], None]:
        if rule_id in RULES:
            raise ValueError(f"duplicate QC rule id {rule_id}")

        def check(asset: AssetFacts, ctx: RuleContext) -> list[Finding]:
            fn(asset, ctx)
            return ctx.found

        RULES[rule_id] = Rule(
            id=rule_id,
            category=category,
            severity=severity,
            description=description,
            check=check,
            fix_tools=fix_tools,
            autofix=autofix,
        )
        return fn

    return register


G, U, M, N, S, E = (
    Category.geometry,
    Category.uv,
    Category.material,
    Category.naming,
    Category.scale,
    Category.export,
)
INFO, WARN, ERR, BLOCK = Severity.info, Severity.warning, Severity.error, Severity.blocker


def _fmt(value: float) -> str:
    return f"{value:.4g}"


def _transform_fix_blocker(obj: ObjectFacts) -> str | None:
    """Why baking this object's transforms would change its look (so auto_fix leaves it)."""
    if obj.modifiers:
        return (
            "it has modifiers whose results depend on the object's scale; apply them first "
            "with forge_apply_modifier"
        )
    if obj.shape_keys:
        return "it has shape keys, which cannot be baked into a transform"
    return None


# =============================== geometry ======================================================


@rule("geometry.empty_mesh", G, BLOCK, "An object has no faces, or nothing was selected.",
      fix_tools=("forge_create_3d_object", "forge_inspect_scene"))  # fmt: skip
def _empty_mesh(asset: AssetFacts, ctx: RuleContext) -> None:
    if not asset.objects:
        ctx.emit("No mesh objects were validated, so there is nothing to check or export.")
    for o in asset.objects:
        if o.health is not None and o.health.faces == 0:
            ctx.emit(
                f"'{o.name}' has no faces (only {o.health.verts} vertices), so there is "
                "nothing to render or export.",
                obj=o.name,
                details={"verts": o.health.verts, "edges": o.health.edges},
            )


@rule("geometry.non_manifold", G, ERR,
      "Edges shared by three or more faces, or pinched vertices on a closed surface.",
      fix_tools=("forge_cleanup_mesh", "forge_edit_mesh"))  # fmt: skip
def _non_manifold(asset: AssetFacts, ctx: RuleContext) -> None:
    for o in asset.objects:
        h = o.health
        if h is None:
            continue
        pinched = h.non_manifold_verts if h.boundary_edges == 0 else 0
        if h.over_shared_edges == 0 and pinched == 0:
            continue
        ctx.emit(
            f"'{o.name}' has {h.over_shared_edges} edge(s) shared by 3+ faces and {pinched} "
            "pinched vertex(es). Booleans, 3D printing and some importers fail on this; "
            "merging doubles and removing internal faces usually fixes it.",
            obj=o.name,
            details={"over_shared_edges": h.over_shared_edges, "pinched_vertices": pinched},
            indices={"verts": h.non_manifold_vert_indices},
            fix=False,
        )


@rule("geometry.open_edges", G, WARN,
      "Edges used by only one face: the surface is not watertight.",
      fix_tools=("forge_cleanup_mesh",))  # fmt: skip
def _open_edges(asset: AssetFacts, ctx: RuleContext) -> None:
    for o in asset.objects:
        h = o.health
        if h is None or h.boundary_edges == 0 or h.faces == 0:
            continue
        ctx.emit(
            f"'{o.name}' has {h.boundary_edges} open edge(s), so it is not watertight. Planes, "
            "cards and open shells are fine for rendering; solids for printing or booleans "
            "need them closed (forge_cleanup_mesh fill_holes).",
            obj=o.name,
            details={"open_edges": h.boundary_edges},
            indices={"edges": h.boundary_edge_indices},
            fix=False,
        )


@rule("geometry.loose", G, WARN, "Vertices or edges that belong to no face.",
      fix_tools=("forge_cleanup_mesh",), autofix=FixKind.delete_loose)  # fmt: skip
def _loose(asset: AssetFacts, ctx: RuleContext) -> None:
    for o in asset.objects:
        h = o.health
        if h is None or h.faces == 0 or (h.loose_verts == 0 and h.wire_edges == 0):
            continue
        ctx.emit(
            f"'{o.name}' has {h.loose_verts} loose vertex(es) and {h.wire_edges} edge(s) with no "
            "face. They export as stray points or lines and inflate the bounding box.",
            obj=o.name,
            details={"loose_verts": h.loose_verts, "wire_edges": h.wire_edges},
            indices={"verts": h.loose_vert_indices},
        )


@rule("geometry.zero_area_faces", G, WARN, "Faces with (almost) no area.",
      fix_tools=("forge_cleanup_mesh",), autofix=FixKind.dissolve_degenerate)  # fmt: skip
def _zero_area(asset: AssetFacts, ctx: RuleContext) -> None:
    for o in asset.objects:
        h = o.health
        if h is None or h.zero_area_faces == 0:
            continue
        ctx.emit(
            f"'{o.name}' has {h.zero_area_faces} face(s) with no area; they break normals, "
            "UV unwrapping and baking.",
            obj=o.name,
            details={"zero_area_faces": h.zero_area_faces},
            indices={"faces": h.zero_area_face_indices},
        )


@rule("geometry.duplicate_vertices", G, WARN, "Vertices at the same position.",
      fix_tools=("forge_cleanup_mesh",), autofix=FixKind.merge_duplicates)  # fmt: skip
def _duplicates(asset: AssetFacts, ctx: RuleContext) -> None:
    for o in asset.objects:
        h = o.health
        if h is None or h.duplicate_verts == 0:
            continue
        ctx.emit(
            f"'{o.name}' has {h.duplicate_verts} vertex(es) sitting on top of another, which "
            "splits the surface and shows up as seams in smooth shading.",
            obj=o.name,
            details={"duplicate_verts": h.duplicate_verts},
        )


@rule("geometry.flipped_normals", G, ERR, "Faces that point the wrong way.",
      fix_tools=("forge_cleanup_mesh",), autofix=FixKind.recalc_normals)  # fmt: skip
def _flipped(asset: AssetFacts, ctx: RuleContext) -> None:
    for o in asset.objects:
        h = o.health
        if h is None:
            continue
        if h.inverted_volume:
            ctx.emit(
                f"'{o.name}' is a closed mesh whose faces all point inward: it renders inside "
                "out and back-face culling hides it.",
                obj=o.name,
                details={"inverted_volume": True},
            )
        elif h.inconsistent_normal_faces:
            ctx.emit(
                f"'{o.name}' has {h.inconsistent_normal_faces} face(s) whose orientation "
                "disagrees with their neighbours, which causes dark patches and broken lighting.",
                obj=o.name,
                details={"inconsistent_faces": h.inconsistent_normal_faces},
            )


@rule("geometry.ngons", G, WARN, "Faces with more than four corners, when the profile forbids them.",
      fix_tools=("forge_apply_modifier", "forge_edit_mesh"))  # fmt: skip
def _ngons(asset: AssetFacts, ctx: RuleContext) -> None:
    if ctx.profile.allow_ngons:
        return
    for o in asset.objects:
        h = o.health
        if h is None or h.ngons == 0:
            continue
        ctx.emit(
            f"'{o.name}' has {h.ngons} n-gon face(s). The '{ctx.profile.id}' profile wants quads "
            "and triangles; a triangulate modifier gives predictable shading.",
            obj=o.name,
            details={"ngons": h.ngons},
            indices={"faces": h.ngon_indices},
        )


def _triangles(o: ObjectFacts) -> int:
    h = o.health
    if h is None:
        return 0
    return h.triangulated or (h.tris + 2 * h.quads)


@rule("geometry.triangle_budget", G, WARN, "The asset has more triangles than the profile allows.",
      fix_tools=("forge_apply_modifier",))  # fmt: skip
def _budget(asset: AssetFacts, ctx: RuleContext) -> None:
    limit = ctx.profile.max_tris
    if limit is None:
        return
    per_object = {o.name: _triangles(o) for o in asset.objects}
    total = sum(per_object.values())
    if total <= limit:
        return
    biggest = sorted(per_object.items(), key=lambda kv: -kv[1])[:5]
    ctx.emit(
        f"The asset has {total} triangles, {total / limit:.1f}x the {limit} the "
        f"'{ctx.profile.id}' profile allows. Reduce with a decimate modifier "
        "(forge_apply_modifier), starting with the heaviest objects.",
        severity=ERR if total > BUDGET_ERROR_FACTOR * limit else WARN,
        details={"triangles": total, "budget": limit, "heaviest": dict(biggest)},
    )


@rule("geometry.self_intersection", G, WARN,
      "Faces that pass through other faces of the same mesh (a heuristic).",
      fix_tools=("forge_boolean_operation", "forge_edit_mesh"))  # fmt: skip
def _self_intersection(asset: AssetFacts, ctx: RuleContext) -> None:
    for o in asset.objects:
        h = o.health
        if h is None:
            continue
        if h.self_intersection_note:
            ctx.emit(
                f"Self-intersection check on '{o.name}' was {h.self_intersection_note}.",
                obj=o.name,
                severity=INFO,
                details={"note": h.self_intersection_note},
                fix=False,
            )
            continue
        if h.self_intersecting_face_pairs == 0:
            continue
        faces = sorted({f for pair in h.self_intersection_samples for f in pair})
        ctx.emit(
            f"'{o.name}' has {h.self_intersecting_face_pairs} pair(s) of faces that overlap "
            "without sharing a vertex. Overlapping parts are normal for kit-bashed props and "
            "wrong for solids that will be printed or used in booleans (heuristic check).",
            obj=o.name,
            details={"face_pairs": h.self_intersecting_face_pairs},
            indices={"faces": faces},
        )


@rule("geometry.modifiers", G, INFO, "Modifiers that an exporter may or may not apply.",
      fix_tools=("forge_apply_modifier",))  # fmt: skip
def _modifiers(asset: AssetFacts, ctx: RuleContext) -> None:
    for o in asset.objects:
        if not o.modifiers:
            continue
        hidden = [m.name for m in o.modifiers if not (m.show_viewport and m.show_render)]
        names = ", ".join(f"{m.name} ({m.type})" for m in o.modifiers)
        if hidden:
            ctx.emit(
                f"'{o.name}' has modifier(s) switched off in the viewport or render "
                f"({', '.join(hidden)}); viewport, render and export can disagree about the shape.",
                obj=o.name,
                severity=WARN,
                details={"hidden": hidden},
            )
        else:
            ctx.emit(
                f"'{o.name}' still has {len(o.modifiers)} modifier(s): {names}. Measurements here "
                "use the evaluated result; applying them makes the mesh independent of the stack.",
                obj=o.name,
                details={"modifiers": [m.name for m in o.modifiers]},
            )


# =============================== scale and pivot ===============================================


def _scale_issue(o: ObjectFacts) -> tuple[bool, bool, bool]:
    """(scale unapplied, rotation unapplied, only float drift)."""
    deviation = max((abs(s - 1.0) for s in o.scale), default=0.0)
    rotated = any(abs(a) > ROTATION_TOL_DEG for a in o.rotation_deg)
    unapplied = deviation > SCALE_UNAPPLIED_TOL
    drift = SCALE_DRIFT_TOL < deviation <= SCALE_UNAPPLIED_TOL
    return unapplied, rotated, drift


@rule("scale.negative", S, ERR, "A negative (mirroring) scale.",
      fix_tools=("forge_apply_transforms",), autofix=FixKind.apply_transforms)  # fmt: skip
def _negative(asset: AssetFacts, ctx: RuleContext) -> None:
    for o in asset.objects:
        local = any(s < 0 for s in o.scale)
        if not (local or o.mirrored or any(s < 0 for s in o.world_scale)):
            continue
        blocker = None if local else "the mirroring comes from a parent object's scale"
        blocker = blocker or _transform_fix_blocker(o)
        ctx.emit(
            f"'{o.name}' is mirrored by a negative scale ({', '.join(_fmt(s) for s in o.scale)}). "
            "Normals, culling and exporters treat mirrored objects inconsistently; applying the "
            "scale bakes the mirror into the mesh.",
            obj=o.name,
            details={"scale": o.scale, "world_scale": o.world_scale},
            fix=blocker or True,
        )


@rule("scale.unapplied_transforms", S, WARN, "Scale or rotation that is not baked into the mesh.",
      fix_tools=("forge_apply_transforms",), autofix=FixKind.apply_transforms)  # fmt: skip
def _unapplied(asset: AssetFacts, ctx: RuleContext) -> None:
    for o in asset.objects:
        scaled, rotated, _ = _scale_issue(o)
        if not (scaled or rotated) or any(s < 0 for s in o.scale):
            continue  # a negative scale has its own, stronger finding
        parts = []
        if scaled:
            parts.append(f"scale ({', '.join(_fmt(s) for s in o.scale)})")
        if rotated:
            parts.append(f"rotation ({', '.join(_fmt(a) for a in o.rotation_deg)} degrees)")
        blocker = _transform_fix_blocker(o)
        ctx.emit(
            f"'{o.name}' has unapplied {' and '.join(parts)}. Engines and exporters then see a "
            "different size or orientation than the mesh data, and non-uniform scale distorts "
            "bevels, UVs and normals.",
            obj=o.name,
            severity=WARN if scaled else INFO,
            details={"scale": o.scale, "rotation_deg": o.rotation_deg},
            fix=blocker or True,
        )


@rule("scale.float_drift", S, INFO, "A scale that is almost, but not exactly, 1.",
      fix_tools=("forge_apply_transforms",), autofix=FixKind.apply_transforms)  # fmt: skip
def _drift(asset: AssetFacts, ctx: RuleContext) -> None:
    for o in asset.objects:
        scaled, _, drift = _scale_issue(o)
        if scaled or not drift:
            continue
        blocker = _transform_fix_blocker(o)
        ctx.emit(
            f"'{o.name}' has a scale of ({', '.join(f'{s:.7g}' for s in o.scale)}): off from 1 "
            "by float noise, which makes every export a hair too large or small.",
            obj=o.name,
            details={"scale": o.scale},
            fix=blocker or True,
        )


def union_extent(objects: list[ObjectFacts]) -> tuple[float, list[float]] | None:
    boxes = [(o.bounds_min, o.bounds_max) for o in objects if o.bounds_min and o.bounds_max]
    if boxes:
        lo = [min(b[0][i] for b in boxes if b[0]) for i in range(3)]
        hi = [max(b[1][i] for b in boxes if b[1]) for i in range(3)]
        size = [h - lo_ for h, lo_ in zip(hi, lo, strict=True)]
        return max(size), size
    if len(objects) == 1:
        return max(objects[0].dimensions_m), list(objects[0].dimensions_m)
    return None


def _class_message(extent: float, rng: ClassRange) -> str:
    hint = likely_unit_mistake(extent, rng.min_m, rng.max_m)
    base = (
        f"The asset's largest extent is {_fmt(extent)} m; a '{rng.asset_class.value}' "
        f"({rng.examples}) is usually {_fmt(rng.min_m)} to {_fmt(rng.max_m)} m."
    )
    if hint:
        base += f" It looks like {hint[1]}: scaling by {_fmt(hint[0])} would fit."
    return base


@rule("scale.dimensions", S, WARN, "Sizes that are unrealistic in metres, for the asset class.",
      fix_tools=("forge_transform_object", "forge_apply_transforms"))  # fmt: skip
def _dimensions(asset: AssetFacts, ctx: RuleContext) -> None:
    for o in asset.objects:
        if o.health is not None and o.health.faces == 0:
            continue
        largest = max(o.dimensions_m, default=0.0)
        if largest < ABSOLUTE_MIN_M or largest > ABSOLUTE_MAX_M:
            ctx.emit(
                f"'{o.name}' measures {_fmt(largest)} m at its largest. Nothing real is below a "
                f"millimetre or beyond {_fmt(ABSOLUTE_MAX_M)} m; check the units of the source.",
                obj=o.name,
                severity=ERR,
                details={"largest_extent_m": largest, "dimensions_m": o.dimensions_m},
            )
    if ctx.options.asset_class is None:
        return
    rng = class_range(ctx.options.asset_class)
    union = union_extent(asset.objects)
    if union is None:
        return
    extent, size = union
    if rng.min_m <= extent <= rng.max_m:
        return
    far = extent < rng.min_m / OUT_OF_CLASS_ERROR_FACTOR or extent > (
        rng.max_m * OUT_OF_CLASS_ERROR_FACTOR
    )
    ctx.emit(
        _class_message(extent, rng),
        severity=ERR if far else WARN,
        details={
            "asset_class": rng.asset_class.value,
            "largest_extent_m": extent,
            "size_m": size,
            "range_m": [rng.min_m, rng.max_m],
        },
    )


def _pivot_tolerance(o: ObjectFacts) -> float:
    return max(PIVOT_ABS_TOL_M, PIVOT_REL_TOL * max(o.dimensions_m, default=0.0))


def _pivot_errors(o: ObjectFacts, expected: str) -> list[str]:
    """What is off about the origin of ``o`` for the expected pivot; empty when it is right."""
    if o.origin_offset_m is None or o.origin_above_bottom_m is None:
        return []
    tol = _pivot_tolerance(o)
    off = o.origin_offset_m
    if expected == "world_origin":
        if o.bounds_min is None or o.bounds_max is None:
            return []
        centre = [(a + b) / 2 for a, b in zip(o.bounds_min, o.bounds_max, strict=True)]
        origin = [c + d for c, d in zip(centre, off, strict=True)]
        dist = math.sqrt(sum(v * v for v in origin))
        return [f"origin is {_fmt(dist)} m from the world origin"] if dist > tol else []
    problems: list[str] = []
    if expected in ("bottom", "top", "center"):
        problems += [
            f"origin is {_fmt(abs(off[i]))} m off-centre along {axis}"
            for i, axis in ((0, "X"), (1, "Y"))
            if abs(off[i]) > tol
        ]
    height = max(o.dimensions_m[2], 0.0) if len(o.dimensions_m) == 3 else 0.0
    if expected == "center" and abs(off[2]) > tol:
        problems.append(f"origin is {_fmt(abs(off[2]))} m from mid-height")
    if expected == "bottom" and abs(o.origin_above_bottom_m) > tol:
        problems.append(f"origin is {_fmt(o.origin_above_bottom_m)} m above the lowest point")
    if expected == "top" and abs(height - o.origin_above_bottom_m) > tol:
        problems.append("origin is not at the top of the geometry")
    return problems


@rule("scale.pivot", S, WARN, "The origin is not where the expected pivot says it should be.",
      fix_tools=("forge_set_pivot",))  # fmt: skip
def _pivot(asset: AssetFacts, ctx: RuleContext) -> None:
    expected = ctx.options.expected_pivot
    if expected is None:
        return
    names = {o.name for o in asset.objects}
    for o in asset.objects:
        if o.parent in names:
            continue  # a child follows its parent; the pivot that matters is the root's
        problems = _pivot_errors(o, expected)
        if problems:
            ctx.emit(
                f"'{o.name}': expected the origin at '{expected}' but {'; '.join(problems)}.",
                obj=o.name,
                details={
                    "expected_pivot": expected,
                    "origin_offset_m": o.origin_offset_m,
                    "origin_above_bottom_m": o.origin_above_bottom_m,
                    "tolerance_m": _pivot_tolerance(o),
                },
            )


@rule("scale.origin_far", S, WARN, "The origin is far away from the geometry.",
      fix_tools=("forge_set_pivot",))  # fmt: skip
def _origin_far(asset: AssetFacts, ctx: RuleContext) -> None:
    for o in asset.objects:
        if o.origin_offset_m is None:
            continue
        distance = math.sqrt(sum(v * v for v in o.origin_offset_m))
        limit = max(ORIGIN_FAR_MIN_M, ORIGIN_FAR_FACTOR * max(o.dimensions_m, default=0.0))
        if distance > limit:
            ctx.emit(
                f"The origin of '{o.name}' is {_fmt(distance)} m from its geometry. Rotating, "
                "scaling and placing it will behave unexpectedly.",
                obj=o.name,
                details={"distance_m": distance, "limit_m": limit},
            )


@rule("scale.scene_units", S, WARN, "The scene's unit scale is not 1, so a Blender unit is not a metre.",
      fix_tools=("forge_inspect_scene",))  # fmt: skip
def _scene_units(asset: AssetFacts, ctx: RuleContext) -> None:
    if math.isclose(asset.unit_scale, 1.0, rel_tol=1e-6):
        return
    ctx.emit(
        f"The scene's unit scale is {_fmt(asset.unit_scale)}, so one Blender unit is "
        f"{_fmt(asset.unit_scale)} m. Sizes in this report are Blender units and equal metres only "
        "at a unit scale of 1; exporters and engines may or may not apply the scale.",
        details={"unit_scale": asset.unit_scale, "unit_system": asset.unit_system},
        fix=False,
    )


# =============================== UV ============================================================


def _uv_metrics(asset: AssetFacts) -> list[tuple[ObjectFacts, Any]]:
    return [(o, o.uv.metrics) for o in asset.objects if o.uv is not None and o.uv.metrics]


@rule("uv.missing", U, WARN, "An object has no UV map.",
      fix_tools=("forge_generate_uv",), autofix=FixKind.generate_uv)  # fmt: skip
def _uv_missing(asset: AssetFacts, ctx: RuleContext) -> None:
    for o in asset.objects:
        if o.uv is None or o.uv.maps or (o.health is not None and o.health.faces == 0):
            continue
        ctx.emit(
            f"'{o.name}' has no UV map, so no texture can be applied or baked.",
            obj=o.name,
        )


@rule("uv.unmeasured", U, INFO, "A UV map could not be measured.",
      fix_tools=("forge_inspect_uv",))  # fmt: skip
def _uv_unmeasured(asset: AssetFacts, ctx: RuleContext) -> None:
    for o in asset.objects:
        if o.uv is not None and o.uv.error:
            ctx.emit(
                f"The UVs of '{o.name}' could not be measured: {o.uv.error}",
                obj=o.name,
                details={"error": o.uv.error},
            )


@rule("uv.overlap", U, WARN, "Islands that cover the same part of the texture.",
      fix_tools=("forge_generate_uv", "forge_inspect_uv"))  # fmt: skip
def _uv_overlap(asset: AssetFacts, ctx: RuleContext) -> None:
    for o, m in _uv_metrics(asset):
        ov = m.overlap
        if not ov:
            continue
        if not ov.get("checked", False):
            ctx.emit(
                f"UV overlap on '{o.name}' was not checked: {ov.get('reason', 'unknown reason')}.",
                obj=o.name,
                severity=INFO,
                details=ov,
                fix=False,
            )
        elif ov.get("overlapping_faces", 0) > 0:
            ctx.emit(
                f"'{o.name}' has {ov['overlapping_faces']} face(s) in "
                f"{ov.get('overlapping_island_pairs', 0)} island pair(s) sharing texture space. "
                "Mirrored halves may overlap on purpose; anything else will bake and paint wrongly.",
                obj=o.name,
                details={k: ov.get(k) for k in ("overlapping_faces", "area_ratio")},
                indices={"faces": list(ov.get("face_indices", []))},
                fix=False,
            )


@rule("uv.out_of_range", U, WARN, "UV coordinates outside the 0-1 square.",
      fix_tools=("forge_generate_uv",))  # fmt: skip
def _uv_range(asset: AssetFacts, ctx: RuleContext) -> None:
    for o, m in _uv_metrics(asset):
        oor = m.out_of_range
        if oor and not oor.get("within_0_1", True):
            ctx.emit(
                f"{oor.get('faces', 0)} face(s) of '{o.name}' reach outside the 0-1 UV square. "
                "That is right for tiling textures or UDIM and wrong for baked or atlas textures.",
                obj=o.name,
                details={"faces": oor.get("faces", 0)},
                indices={"faces": list(oor.get("indices", []))},
                fix=False,
            )


@rule("uv.stretch", U, WARN, "UVs that distort the texture.",
      fix_tools=("forge_generate_uv", "forge_inspect_uv"))  # fmt: skip
def _uv_stretch(asset: AssetFacts, ctx: RuleContext) -> None:
    for o, m in _uv_metrics(asset):
        st = m.stretch
        p95 = st.get("p95") if st else None
        if p95 is not None and p95 > ctx.profile.max_uv_stretch:
            ctx.emit(
                f"The worst 5% of faces of '{o.name}' are stretched at least {_fmt(p95)}:1 "
                f"(profile limit {_fmt(ctx.profile.max_uv_stretch)}:1); textures will smear.",
                obj=o.name,
                details={k: st.get(k) for k in ("mean", "p95", "max")} if st else {},
                indices={"faces": list(st.get("worst_faces", [])) if st else []},
                fix=False,
            )


@rule("uv.texel_density", U, WARN, "Uneven texture resolution across the surface.",
      fix_tools=("forge_generate_uv", "forge_inspect_uv"))  # fmt: skip
def _uv_density(asset: AssetFacts, ctx: RuleContext) -> None:
    means: dict[str, float] = {}
    for o, m in _uv_metrics(asset):
        td = m.texel_density_px_per_m
        if not td:
            continue
        mean = td.get("mean")
        if mean:
            means[o.name] = float(mean)
        cv = td.get("cv")
        if cv is not None and cv > ctx.profile.max_texel_density_cv:
            ctx.emit(
                f"Texel density on '{o.name}' varies a lot (spread {_fmt(cv)} of the mean, "
                f"limit {_fmt(ctx.profile.max_texel_density_cv)}): some parts get a sharp "
                "texture and others a blurry one.",
                obj=o.name,
                details={"cv": cv, "mean_px_per_m": mean},
                fix=False,
            )
    if len(means) > 1:
        low, high = min(means.values()), max(means.values())
        if low > 0 and high / low > ctx.profile.max_texel_density_ratio:
            ctx.emit(
                f"Objects differ by {high / low:.1f}x in texel density "
                f"(limit {_fmt(ctx.profile.max_texel_density_ratio)}x), so the parts of this "
                "asset will not look equally sharp.",
                details={"px_per_m": means},
                fix=False,
            )


@rule("uv.margin", U, WARN, "Islands too close to each other or to the border of the map.",
      fix_tools=("forge_generate_uv",))  # fmt: skip
def _uv_margin(asset: AssetFacts, ctx: RuleContext) -> None:
    wanted = ctx.profile.uv_margin_px
    for o, m in _uv_metrics(asset):
        gap = m.island_gap.get("min_gap_px") if m.island_gap else None
        border = m.border_gap_px
        tight = gap is not None and gap < wanted
        edge = border is not None and border < wanted / 2
        if tight or edge:
            ctx.emit(
                f"'{o.name}': islands are "
                + (f"{_fmt(gap)} px apart" if tight and gap is not None else "")
                + (" and " if tight and edge else "")
                + (f"{_fmt(border)} px from the border" if edge and border is not None else "")
                + f" at {o.uv.texture_size if o.uv else '?'} px (wanted {_fmt(wanted)} px). "
                "Colour will bleed between islands when mipmaps shrink the texture.",
                obj=o.name,
                details={"min_gap_px": gap, "border_gap_px": border, "wanted_px": wanted},
                fix=False,
            )


@rule("uv.multiple_sets", U, INFO, "More than one UV map on an object.",
      fix_tools=("forge_manage_uv_textures",))  # fmt: skip
def _uv_sets(asset: AssetFacts, ctx: RuleContext) -> None:
    for o in asset.objects:
        count = len(o.uv.maps) if o.uv else 0
        if count <= 1:
            continue
        over = count > ctx.profile.max_uv_sets
        ctx.emit(
            f"'{o.name}' has {count} UV maps ({', '.join(m.name for m in o.uv.maps) if o.uv else ''})"
            + (
                f"; the '{ctx.profile.id}' profile allows {ctx.profile.max_uv_sets}."
                if over
                else "."
            ),
            obj=o.name,
            severity=WARN if over else INFO,
            details={"uv_sets": count, "allowed": ctx.profile.max_uv_sets},
        )


@rule("uv.collapsed_faces", U, WARN, "Faces with no usable UV area.",
      fix_tools=("forge_generate_uv",))  # fmt: skip
def _uv_collapsed(asset: AssetFacts, ctx: RuleContext) -> None:
    for o, m in _uv_metrics(asset):
        count = (m.collapsed_faces or {}).get("count", 0)
        if m.all_uvs_identical:
            ctx.emit(
                f"Every UV coordinate of '{o.name}' is identical: the map was never unwrapped.",
                obj=o.name,
                details={"all_uvs_identical": True},
                fix=False,
            )
        elif count:
            ctx.emit(
                f"{count} face(s) of '{o.name}' have almost no UV area and will show a single "
                "texel stretched over the surface.",
                obj=o.name,
                details={"collapsed_faces": count},
                indices={"faces": list(m.collapsed_faces.get("indices", []))},
                fix=False,
            )


@rule("uv.flipped_faces", U, INFO, "Faces whose UVs are mirrored.",
      fix_tools=("forge_inspect_uv",))  # fmt: skip
def _uv_flipped(asset: AssetFacts, ctx: RuleContext) -> None:
    for o, m in _uv_metrics(asset):
        count = (m.flipped_faces or {}).get("count", 0)
        if count:
            ctx.emit(
                f"{count} face(s) of '{o.name}' have reversed UV winding. Mirrored islands are a "
                "common space-saving trick, but they flip normal-map lighting on those faces.",
                obj=o.name,
                details={"flipped_faces": count},
                indices={"faces": list(m.flipped_faces.get("indices", []))},
                fix=False,
            )


# =============================== materials and textures ========================================

COLOUR_SOCKETS = frozenset({"Base Color", "Emission", "Emission Color", "Subsurface Color"})
DATA_SOCKETS = frozenset(
    {
        "Roughness", "Metallic", "Normal", "Displacement", "Specular", "Specular IOR Level",
        "Transmission", "Transmission Weight", "Coat Weight", "Sheen Weight", "Anisotropic",
    }
)  # fmt: skip
SRGB_NAMES = ("srgb",)
DATA_SPACES = frozenset({"non-color", "raw"})


def _materials_in_use(asset: AssetFacts) -> dict[str, tuple[MaterialFact, list[str]]]:
    found: dict[str, tuple[MaterialFact, list[str]]] = {}
    for o in asset.objects:
        for m in o.materials:
            fact, users = found.setdefault(m.name, (m, []))
            if o.name not in users:
                users.append(o.name)
            del fact
    return found


def _textures(asset: AssetFacts) -> list[tuple[MaterialFact, list[str], TextureFact]]:
    return [(m, objs, t) for m, objs in _materials_in_use(asset).values() for t in m.textures]


@rule("material.missing", M, WARN, "An object has no material at all.",
      fix_tools=("forge_create_pbr_material", "forge_apply_material"))  # fmt: skip
def _mat_missing(asset: AssetFacts, ctx: RuleContext) -> None:
    for o in asset.objects:
        if o.health is not None and o.health.faces == 0:
            continue
        if not any(s.material for s in o.slots):
            ctx.emit(
                f"'{o.name}' has no material; it will render and export as a default grey.",
                obj=o.name,
            )


@rule("material.empty_slots", M, WARN, "Material slots that are empty or hold no faces.",
      fix_tools=("forge_apply_material",))  # fmt: skip
def _mat_empty(asset: AssetFacts, ctx: RuleContext) -> None:
    for o in asset.objects:
        if not any(s.material for s in o.slots):
            continue  # reported by material.missing
        empty = [s.index for s in o.slots if s.material is None]
        unused = [s.index for s in o.slots if s.material is not None and s.faces == 0]
        if empty or unused:
            parts = []
            if empty:
                parts.append(f"slot(s) {empty} have no material")
            if unused:
                parts.append(f"slot(s) {unused} are not used by any face")
            ctx.emit(
                f"'{o.name}': {' and '.join(parts)}. Exporters create an extra, empty material "
                "or draw call for each.",
                obj=o.name,
                details={"empty_slots": empty, "unused_slots": unused},
                fix=False,
            )


@rule("material.too_many", M, WARN, "More materials than the profile allows.",
      fix_tools=("forge_apply_material", "forge_join_objects"))  # fmt: skip
def _mat_count(asset: AssetFacts, ctx: RuleContext) -> None:
    limit = ctx.profile.max_materials
    if limit is None:
        return
    names = sorted(_materials_in_use(asset))
    if len(names) > limit:
        ctx.emit(
            f"The asset uses {len(names)} materials; the '{ctx.profile.id}' profile allows "
            f"{limit}. Each extra material is another draw call.",
            details={"materials": names, "allowed": limit},
            fix=False,
        )


@rule("material.unlinked_textures", M, WARN, "Image nodes with no image, or not connected.",
      fix_tools=("forge_assign_texture", "forge_inspect_material"))  # fmt: skip
def _tex_unlinked(asset: AssetFacts, ctx: RuleContext) -> None:
    for mat, users, tex in _textures(asset):
        if not tex.has_image:
            why = f"image node '{tex.node}' has no image"
        elif not tex.output_connected:
            why = f"texture '{tex.image}' is loaded by node '{tex.node}' but not connected"
        else:
            continue
        ctx.emit(
            f"Material '{mat.name}': {why}.",
            obj=users[0] if len(users) == 1 else None,
            details={"material": mat.name, "node": tex.node, "objects": users},
            fix=False,
        )


@rule("material.missing_files", M, ERR, "Textures whose file is not on disk.",
      fix_tools=("forge_assign_texture", "forge_inspect_material"))  # fmt: skip
def _tex_missing(asset: AssetFacts, ctx: RuleContext) -> None:
    for mat, users, tex in _textures(asset):
        if tex.has_image and not (tex.file_exists or tex.packed or tex.generated):
            ctx.emit(
                f"Material '{mat.name}': texture '{tex.image}' points to a file that does not "
                "exist; it will export as a blank image.",
                obj=users[0] if len(users) == 1 else None,
                details={"material": mat.name, "image": tex.image, "path": tex.path},
                fix=False,
            )


@rule("material.non_power_of_two", M, WARN, "Texture sizes that are not powers of two.",
      fix_tools=("forge_set_texture_resolution",))  # fmt: skip
def _tex_pot(asset: AssetFacts, ctx: RuleContext) -> None:
    if not ctx.profile.power_of_two_textures:
        return
    for mat, users, tex in _textures(asset):
        if tex.has_image and tex.size_px and not tex.power_of_two:
            ctx.emit(
                f"Texture '{tex.image}' of '{mat.name}' is {tex.size_px[0]}x{tex.size_px[1]}; "
                f"the '{ctx.profile.id}' profile wants power-of-two sizes for mipmaps.",
                obj=users[0] if len(users) == 1 else None,
                details={"material": mat.name, "image": tex.image, "size_px": tex.size_px},
                fix=False,
            )


@rule("material.oversized_textures", M, WARN, "Textures larger than the profile allows.",
      fix_tools=("forge_set_texture_resolution",))  # fmt: skip
def _tex_size(asset: AssetFacts, ctx: RuleContext) -> None:
    limit = ctx.profile.max_texture_px
    for mat, users, tex in _textures(asset):
        if not (tex.has_image and tex.size_px):
            continue
        largest = max(tex.size_px)
        if largest > limit:
            ctx.emit(
                f"Texture '{tex.image}' of '{mat.name}' is {tex.size_px[0]}x{tex.size_px[1]}; "
                f"the '{ctx.profile.id}' profile allows {limit} px on a side.",
                obj=users[0] if len(users) == 1 else None,
                severity=ERR if largest > OVERSIZE_ERROR_FACTOR * limit else WARN,
                details={"material": mat.name, "image": tex.image, "size_px": tex.size_px},
                fix=False,
            )


@rule("material.colour_space", M, ERR, "Textures read in the wrong colour space.",
      fix_tools=("forge_assign_texture", "forge_inspect_material"))  # fmt: skip
def _tex_space(asset: AssetFacts, ctx: RuleContext) -> None:
    for mat, users, tex in _textures(asset):
        if not (tex.has_image and tex.color_space and tex.linked_to):
            continue
        sockets = set(tex.linked_to)
        space = tex.color_space.lower()
        if sockets <= DATA_SOCKETS and space.startswith(SRGB_NAMES):
            ctx.emit(
                f"Texture '{tex.image}' feeds {', '.join(sorted(sockets))} of '{mat.name}' but "
                f"is read as {tex.color_space}: its values are bent by a colour curve. Data maps "
                "must be Non-Color.",
                obj=users[0] if len(users) == 1 else None,
                details={"material": mat.name, "image": tex.image, "color_space": tex.color_space},
                fix=False,
            )
        elif sockets <= COLOUR_SOCKETS and space in DATA_SPACES:
            ctx.emit(
                f"Texture '{tex.image}' feeds {', '.join(sorted(sockets))} of '{mat.name}' but "
                f"is read as {tex.color_space}: colours will look washed out. Colour maps must "
                "be sRGB.",
                obj=users[0] if len(users) == 1 else None,
                severity=WARN,
                details={"material": mat.name, "image": tex.image, "color_space": tex.color_space},
                fix=False,
            )


@rule("material.non_pbr", M, WARN, "Materials a PBR exporter cannot translate.",
      fix_tools=("forge_create_pbr_material", "forge_apply_material"))  # fmt: skip
def _mat_pbr(asset: AssetFacts, ctx: RuleContext) -> None:
    if not ctx.profile.require_pbr:
        return
    for mat, users in _materials_in_use(asset).values():
        if not mat.uses_nodes:
            why = "it has no shader nodes, so exporters only see a viewport colour"
        elif mat.principled is None:
            kinds = ", ".join(mat.shader_nodes) or "no shader"
            why = f"it has no Principled BSDF (found: {kinds}), which glTF and FBX exporters need"
        else:
            continue
        ctx.emit(
            f"Material '{mat.name}': {why}.",
            obj=users[0] if len(users) == 1 else None,
            details={"material": mat.name, "objects": users},
            fix=False,
        )


# =============================== naming ========================================================

_DUPLICATE_SUFFIX = re.compile(r"\.\d{3,}$")
_UNSAFE_CHARS = re.compile(r'[\x00-\x1f\x7f/\\:*?"<>|]')
_PLAIN_NAME = re.compile(r"[A-Za-z0-9_.\-]+")


@rule("naming.duplicate_suffix", N, WARN, "Names ending in Blender's .001 duplicate suffix.",
      fix_tools=("forge_transform_object",))  # fmt: skip
def _dup_suffix(asset: AssetFacts, ctx: RuleContext) -> None:
    existing = set(asset.scene_object_names)
    for o in asset.objects:
        if not _DUPLICATE_SUFFIX.search(o.name):
            continue
        base = _DUPLICATE_SUFFIX.sub("", o.name)
        ctx.emit(
            f"'{o.name}' carries a duplicate suffix"
            + (f" ('{base}' also exists)" if base in existing else "")
            + ". It usually marks an accidental copy and makes exported node names unpredictable.",
            obj=o.name,
            details={"base_name": base, "base_exists": base in existing},
            fix=False,
        )


@rule("naming.illegal_characters", N, WARN, "Characters that break exporters or file systems.",
      fix_tools=("forge_transform_object",))  # fmt: skip
def _illegal(asset: AssetFacts, ctx: RuleContext) -> None:
    for o in asset.objects:
        problems: list[str] = []
        bad = sorted(set(_UNSAFE_CHARS.findall(o.name)))
        if bad:
            problems.append("contains " + ", ".join(repr(c) for c in bad))
        if o.name != o.name.strip():
            problems.append("starts or ends with a space")
        if len(o.name.encode("utf-8")) > MAX_NAME_LENGTH:
            problems.append(f"is longer than {MAX_NAME_LENGTH} bytes")
        if ctx.profile.ascii_names and not _PLAIN_NAME.fullmatch(o.name) and not bad:
            problems.append("uses characters outside letters, digits, '_', '-' and '.'")
        if problems:
            ctx.emit(
                f"The name of '{o.name}' {'; '.join(problems)}.",
                obj=o.name,
                details={"problems": problems},
                fix=False,
            )


@rule("naming.convention", N, WARN, "Names that do not follow the profile's naming pattern.",
      fix_tools=("forge_transform_object",))  # fmt: skip
def _convention(asset: AssetFacts, ctx: RuleContext) -> None:
    pattern = ctx.profile.name_pattern
    if pattern is None:
        return
    compiled = re.compile(pattern)
    for o in asset.objects:
        if not compiled.fullmatch(o.name):
            ctx.emit(
                f"'{o.name}' does not match the '{ctx.profile.id}' naming pattern {pattern}.",
                obj=o.name,
                details={"pattern": pattern},
                fix=False,
            )


# =============================== exports =======================================================


@rule("export.file_missing", E, ERR, "A recorded export is no longer on disk.",
      fix_tools=("forge_export_asset",))  # fmt: skip
def _export_missing(asset: AssetFacts, ctx: RuleContext) -> None:
    for x in asset.exports:
        if not x.exists:
            ctx.emit(
                f"Export {x.id} ({x.format}) is missing from disk: {x.path}",
                details={"export_id": x.id, "path": x.path},
                fix=False,
            )


@rule("export.file_size", E, ERR, "An export that is empty or suspiciously large.",
      fix_tools=("forge_export_asset",))  # fmt: skip
def _export_size(asset: AssetFacts, ctx: RuleContext) -> None:
    for x in asset.exports:
        if not x.exists:
            continue
        if x.size_bytes <= 0:
            ctx.emit(
                f"Export {x.id} ({x.format}) is an empty file.",
                details={"export_id": x.id},
                fix=False,
            )
        elif x.size_bytes > ctx.profile.max_export_mb * 1024 * 1024:
            ctx.emit(
                f"Export {x.id} ({x.format}) is {x.size_bytes / 1048576:.1f} MB; the "
                f"'{ctx.profile.id}' profile expects at most {_fmt(ctx.profile.max_export_mb)} MB.",
                severity=WARN,
                details={"export_id": x.id, "size_bytes": x.size_bytes},
                fix=False,
            )


@rule("export.file_changed", E, WARN, "An export file was modified after it was written.",
      fix_tools=("forge_export_asset",))  # fmt: skip
def _export_changed(asset: AssetFacts, ctx: RuleContext) -> None:
    for x in asset.exports:
        if x.exists and x.current_sha256 and x.sha256 and x.current_sha256 != x.sha256:
            ctx.emit(
                f"Export {x.id} ({x.format}) no longer matches the checksum recorded when it was "
                "written; something modified or replaced the file.",
                details={"export_id": x.id, "path": x.path},
                fix=False,
            )


@rule("export.roundtrip", E, ERR, "The re-import check of an export failed or never ran.",
      fix_tools=("forge_export_asset",))  # fmt: skip
def _export_roundtrip(asset: AssetFacts, ctx: RuleContext) -> None:
    for x in asset.exports:
        rt = x.roundtrip
        if not rt or not rt.get("verified", False):
            ctx.emit(
                f"Export {x.id} ({x.format}) was not verified by re-importing it"
                + (f": {rt.get('note')}" if rt and rt.get("note") else "."),
                severity=INFO,
                details={"export_id": x.id},
                fix=False,
            )
        elif not rt.get("ok", False):
            failed = [c.get("name") for c in rt.get("checks", []) if not c.get("ok", True)]
            ctx.emit(
                f"Export {x.id} ({x.format}) re-imported differently from what was exported "
                f"({', '.join(str(f) for f in failed) or 'see checks'}).",
                details={"export_id": x.id, "failed_checks": failed},
                fix=False,
            )
