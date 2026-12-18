"""QC rules, engine, profiles, auto-fix planning and report rendering, on synthetic facts.

No Blender is involved: the rules are pure functions over measured facts, which is the point of
splitting measuring (runtime) from judging (server).
"""

from __future__ import annotations

from typing import Any

import pytest

from forge_studio.qc import (
    PROFILES,
    RULES,
    AssetFacts,
    QcOptions,
    Severity,
    Status,
    get_profile,
    render_markdown,
    run_qc,
)
from forge_studio.qc.autofix import plan_fixes
from forge_studio.qc.facts import (
    ExportFacts,
    MaterialFact,
    MeshHealth,
    ModifierFact,
    ObjectFacts,
    SlotFact,
    TextureFact,
    UvFacts,
    UvMapFact,
    UvMetrics,
)
from forge_studio.qc.profiles import QcProfile
from forge_studio.qc.report import INDEX_CAP, MAX_FINDINGS, Category, FixKind
from forge_studio.qc.scale import CLASS_RANGES, AssetClass, likely_unit_mistake
from forge_studio.tools.registry import discover_tools

GENERIC = get_profile("generic")


# --- builders ---------------------------------------------------------------------------------


def cube_health(**changes: Any) -> MeshHealth:
    base: dict[str, Any] = {
        "verts": 8, "edges": 12, "faces": 6, "quads": 6, "closed": True, "triangulated": 12,
    }  # fmt: skip
    return MeshHealth(**{**base, **changes})


def clean_uv(**changes: Any) -> UvFacts:
    metrics = UvMetrics(
        uv_map="UVMap",
        faces=6,
        islands=1,
        collapsed_faces={"count": 0, "indices": []},
        out_of_range={"faces": 0, "indices": [], "within_0_1": True},
        flipped_faces={"count": 0, "indices": []},
        overlap={"checked": True, "overlapping_faces": 0, "overlapping_island_pairs": 0},
        island_gap={"min_gap_px": None, "required_px": 8.0},
        border_gap_px=12.0,
        texel_density_px_per_m={"mean": 512.0, "cv": 0.05},
        stretch={"mean": 1.1, "p95": 1.2, "max": 1.3, "worst_faces": []},
    )
    base: dict[str, Any] = {
        "maps": [UvMapFact(name="UVMap", active=True)],
        "active_map": "UVMap",
        "texture_size": 1024,
        "metrics": metrics,
    }
    return UvFacts(**{**base, **changes})


def good_material(name: str = "Wood") -> MaterialFact:
    return MaterialFact(
        name=name,
        users=1,
        uses_nodes=True,
        shader_nodes=["ShaderNodeBsdfPrincipled"],
        principled={"base_color": [0.5, 0.4, 0.3, 1.0]},
        textures=[
            TextureFact(
                node="Base",
                slot="base_color",
                linked_to=["Base Color"],
                image=f"{name}_albedo.png",
                path=f"/proj/{name}_albedo.png",
                color_space="sRGB",
                size_px=[1024, 1024],
            ),
            TextureFact(
                node="Rough",
                slot="roughness",
                linked_to=["Roughness"],
                image=f"{name}_rough.png",
                color_space="Non-Color",
                size_px=[1024, 1024],
            ),
        ],
    )


def good_object(name: str = "Crate", **changes: Any) -> ObjectFacts:
    base: dict[str, Any] = {
        "name": name,
        "dimensions_m": [1.0, 1.0, 1.0],
        "bounds_min": [-0.5, -0.5, 0.0],
        "bounds_max": [0.5, 0.5, 1.0],
        "origin_offset_m": [0.0, 0.0, -0.5],
        "origin_above_bottom_m": 0.0,
        "health": cube_health(),
        "uv": clean_uv(),
        "slots": [SlotFact(index=0, material="Wood", faces=6)],
        "materials": [good_material()],
    }
    return ObjectFacts(**{**base, **changes})


def asset_of(*objects: ObjectFacts, **changes: Any) -> AssetFacts:
    facts: dict[str, Any] = {
        "objects": list(objects) or [good_object()],
        "scene_object_names": [o.name for o in objects] or ["Crate"],
    }
    return AssetFacts(**{**facts, **changes})


def findings(
    asset: AssetFacts,
    rule_id: str,
    profile: QcProfile = GENERIC,
    options: QcOptions | None = None,
) -> list[Any]:
    report = run_qc(asset, profile, options)
    return [f for f in report.findings if f.rule_id == rule_id]


# --- registry sanity --------------------------------------------------------------------------


def test_rule_ids_are_stable_and_namespaced() -> None:
    assert len(RULES) >= 35
    for rule_id, rule in RULES.items():
        assert rule_id == rule.id
        assert rule_id.split(".")[0] == rule.category.value, rule_id
        assert rule.description.endswith("."), rule_id


def test_every_suggested_fix_tool_exists() -> None:
    names = {t.name for t in discover_tools()}
    for rule in RULES.values():
        missing = [t for t in rule.fix_tools if t not in names]
        assert not missing, f"{rule.id} suggests tools that do not exist: {missing}"


def test_profiles_only_pin_rules_that_exist() -> None:
    for profile in PROFILES.values():
        unknown = set(profile.severity) - set(RULES)
        assert not unknown, f"profile {profile.id} pins unknown rules {unknown}"


def test_no_blender_is_imported_by_the_qc_package() -> None:
    import forge_studio.qc

    source_files = list((__import__("pathlib").Path(forge_studio.qc.__file__).parent).glob("*.py"))
    assert source_files
    for path in source_files:
        text = path.read_text()
        assert "import bpy" not in text and "import bmesh" not in text, path.name


@pytest.mark.parametrize("profile", list(PROFILES.values()), ids=lambda p: p.id)
def test_a_clean_asset_passes_every_profile(profile: QcProfile) -> None:
    report = run_qc(asset_of(good_object()), profile)
    assert report.status is Status.PASS, [f.model_dump() for f in report.findings]
    assert report.counts.total == 0
    assert report.rules_run + len(report.rules_skipped) == len(RULES)


def test_rules_do_not_crash_on_empty_default_facts() -> None:
    # Every optional block absent: rules must skip, not guess.
    report = run_qc(AssetFacts(objects=[ObjectFacts(name="Bare")]), GENERIC)
    assert not [f for f in report.findings if "crashed" in f.message]


def test_a_crashing_rule_is_reported_and_does_not_hide_the_others(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rule = RULES["geometry.loose"]

    def boom(asset: AssetFacts, ctx: Any) -> list[Any]:
        raise RuntimeError("synthetic failure")

    monkeypatch.setitem(RULES, "geometry.loose", type(rule)(**{**rule.__dict__, "check": boom}))
    asset = asset_of(good_object(health=cube_health(zero_area_faces=2)))
    report = run_qc(asset, GENERIC)
    crashed = [f for f in report.findings if f.rule_id == "geometry.loose"]
    assert len(crashed) == 1
    assert crashed[0].severity is Severity.error
    assert "crashed" in crashed[0].message and "RuntimeError" in crashed[0].message
    assert [f for f in report.findings if f.rule_id == "geometry.zero_area_faces"]
    assert report.status is Status.FAIL


# --- geometry ---------------------------------------------------------------------------------


def test_no_objects_is_a_blocker() -> None:
    report = run_qc(AssetFacts(), GENERIC)
    f = [x for x in report.findings if x.rule_id == "geometry.empty_mesh"]
    assert f and f[0].severity is Severity.blocker
    assert report.status is Status.FAIL


def test_empty_mesh_is_a_blocker() -> None:
    asset = asset_of(good_object(health=MeshHealth(verts=3, faces=0)))
    f = findings(asset, "geometry.empty_mesh")
    assert len(f) == 1 and f[0].severity is Severity.blocker and f[0].object == "Crate"


def test_non_manifold_edges_are_an_error_with_indices() -> None:
    health = cube_health(
        over_shared_edges=2, non_manifold_edges=2, non_manifold_verts=3,
        non_manifold_vert_indices=list(range(100, 140)), closed=False,
    )  # fmt: skip
    f = findings(asset_of(good_object(health=health)), "geometry.non_manifold")
    assert len(f) == 1 and f[0].severity is Severity.error
    assert f[0].indices["verts"] == list(range(100, 100 + INDEX_CAP))


def test_pinched_vertex_on_a_closed_mesh_is_non_manifold() -> None:
    health = cube_health(non_manifold_verts=1, non_manifold_vert_indices=[4])
    assert findings(asset_of(good_object(health=health)), "geometry.non_manifold")


def test_boundary_vertices_alone_are_not_non_manifold() -> None:
    # An open plane has non-manifold *vertices* on its border; that is an open-edges matter.
    health = cube_health(boundary_edges=4, non_manifold_verts=4, closed=False)
    asset = asset_of(good_object(health=health))
    assert not findings(asset, "geometry.non_manifold")
    assert findings(asset, "geometry.open_edges")


@pytest.mark.parametrize(
    ("profile_id", "severity"),
    [("generic", Severity.info), ("game_mobile", Severity.warning), ("print_3d", Severity.error)],
)
def test_open_edges_severity_follows_the_profile(profile_id: str, severity: Severity) -> None:
    health = cube_health(boundary_edges=4, boundary_edge_indices=[1, 2, 3, 4], closed=False)
    f = findings(
        asset_of(good_object(health=health)), "geometry.open_edges", get_profile(profile_id)
    )
    assert [x.severity for x in f] == [severity]


@pytest.mark.parametrize(
    ("rule_id", "changes", "fix"),
    [
        ("geometry.loose", {"loose_verts": 2, "loose_vert_indices": [1, 2]}, FixKind.delete_loose),
        ("geometry.loose", {"wire_edges": 3}, FixKind.delete_loose),
        ("geometry.zero_area_faces", {"zero_area_faces": 1}, FixKind.dissolve_degenerate),
        ("geometry.duplicate_vertices", {"duplicate_verts": 4}, FixKind.merge_duplicates),
        ("geometry.flipped_normals", {"inverted_volume": True}, FixKind.recalc_normals),
        ("geometry.flipped_normals", {"inconsistent_normal_faces": 2}, FixKind.recalc_normals),
    ],
)
def test_repairable_geometry_findings_name_their_autofix(
    rule_id: str, changes: dict[str, Any], fix: FixKind
) -> None:
    f = findings(asset_of(good_object(health=cube_health(**changes))), rule_id)
    assert (
        len(f) == 1 and f[0].autofix is fix and f[0].suggested_fix_tools == ["forge_cleanup_mesh"]
    )


def test_clean_geometry_has_no_geometry_findings() -> None:
    report = run_qc(asset_of(good_object()), GENERIC)
    assert not [f for f in report.findings if f.category is Category.geometry]


def test_ngons_follow_the_profile() -> None:
    health = cube_health(ngons=3, ngon_indices=[1, 2, 3])
    asset = asset_of(good_object(health=health))
    assert not findings(asset, "geometry.ngons", GENERIC)  # generic allows n-gons
    f = findings(asset, "geometry.ngons", get_profile("game_desktop"))
    assert len(f) == 1 and f[0].indices["faces"] == [1, 2, 3]


def test_triangle_budget_warns_then_fails() -> None:
    profile = get_profile("game_mobile")  # 10_000 triangles
    under = asset_of(good_object(health=cube_health(triangulated=10_000)))
    assert not findings(under, "geometry.triangle_budget", profile)
    over = asset_of(good_object(health=cube_health(triangulated=15_000)))
    assert findings(over, "geometry.triangle_budget", profile)[0].severity is Severity.warning
    way_over = asset_of(good_object(health=cube_health(triangulated=25_000)))
    f = findings(way_over, "geometry.triangle_budget", profile)
    assert f[0].severity is Severity.error and f[0].details["triangles"] == 25_000


def test_triangle_budget_counts_the_whole_asset() -> None:
    profile = get_profile("game_mobile")
    parts = [good_object(f"Part{i}", health=cube_health(triangulated=4_000)) for i in range(3)]
    f = findings(asset_of(*parts), "geometry.triangle_budget", profile)
    assert len(f) == 1 and f[0].object is None and f[0].details["triangles"] == 12_000


def test_no_budget_means_no_finding() -> None:
    huge = asset_of(good_object(health=cube_health(triangulated=5_000_000)))
    assert not findings(huge, "geometry.triangle_budget", GENERIC)


def test_self_intersection_is_a_heuristic_warning() -> None:
    health = cube_health(self_intersecting_face_pairs=2, self_intersection_samples=[[1, 5], [2, 5]])
    f = findings(asset_of(good_object(health=health)), "geometry.self_intersection")
    assert f[0].severity is Severity.warning and f[0].indices["faces"] == [1, 2, 5]
    assert "heuristic" in f[0].message
    assert (
        findings(
            asset_of(good_object(health=health)),
            "geometry.self_intersection",
            get_profile("print_3d"),
        )[0].severity
        is Severity.error
    )


def test_skipped_self_intersection_check_is_reported_as_info() -> None:
    health = cube_health(self_intersection_note="skipped: 90000 triangles exceed the cap")
    f = findings(asset_of(good_object(health=health)), "geometry.self_intersection")
    assert len(f) == 1 and f[0].severity is Severity.info


def test_modifiers_are_info_unless_hidden() -> None:
    shown = [ModifierFact(name="Bevel", type="BEVEL")]
    f = findings(asset_of(good_object(modifiers=shown)), "geometry.modifiers")
    assert f[0].severity is Severity.info
    hidden = [ModifierFact(name="Bevel", type="BEVEL", show_render=False)]
    f = findings(asset_of(good_object(modifiers=hidden)), "geometry.modifiers")
    assert f[0].severity is Severity.warning and f[0].details["hidden"] == ["Bevel"]


# --- scale and pivot --------------------------------------------------------------------------


def test_negative_scale_is_an_error_and_fixable() -> None:
    f = findings(asset_of(good_object(scale=[-1.0, 1.0, 1.0], mirrored=True)), "scale.negative")
    assert len(f) == 1 and f[0].severity is Severity.error
    assert f[0].autofix is FixKind.apply_transforms


def test_negative_scale_inherited_from_a_parent_is_not_auto_fixable() -> None:
    obj = good_object(world_scale=[-1.0, 1.0, 1.0], mirrored=True, parent="Rig")
    f = findings(asset_of(obj), "scale.negative")
    assert f[0].autofix is None and "parent" in (f[0].fix_blocked or "")


def test_unapplied_scale_warns_and_rotation_alone_is_info() -> None:
    f = findings(asset_of(good_object(scale=[2.0, 2.0, 2.0])), "scale.unapplied_transforms")
    assert f[0].severity is Severity.warning and f[0].autofix is FixKind.apply_transforms
    f = findings(asset_of(good_object(rotation_deg=[0.0, 0.0, 45.0])), "scale.unapplied_transforms")
    assert f[0].severity is Severity.info


def test_game_profiles_treat_unapplied_transforms_as_errors() -> None:
    f = findings(
        asset_of(good_object(scale=[2.0, 1.0, 1.0])),
        "scale.unapplied_transforms",
        get_profile("game_mobile"),
    )
    assert f[0].severity is Severity.error


def test_exact_unit_scale_and_zero_rotation_are_clean() -> None:
    report = run_qc(
        asset_of(good_object(scale=[1.0, 1.0, 1.0], rotation_deg=[0.0, 0.0, 0.0])), GENERIC
    )
    assert not [f for f in report.findings if f.category is Category.scale]


def test_float_drift_is_info_and_not_double_reported() -> None:
    drifted = good_object(scale=[1.0000002, 1.0, 1.0])
    assert findings(asset_of(drifted), "scale.float_drift")[0].severity is Severity.info
    assert not findings(asset_of(drifted), "scale.unapplied_transforms")
    real = good_object(scale=[1.2, 1.0, 1.0])
    assert not findings(asset_of(real), "scale.float_drift")


@pytest.mark.parametrize(
    "changes", [{"modifiers": [ModifierFact(name="M", type="MIRROR")]}, {"shape_keys": 2}]
)
def test_transform_fix_is_withheld_when_it_would_change_the_look(changes: dict[str, Any]) -> None:
    f = findings(
        asset_of(good_object(scale=[2.0, 2.0, 2.0], **changes)), "scale.unapplied_transforms"
    )
    assert f[0].autofix is None and f[0].fix_blocked


def test_dimensions_are_checked_for_the_asset_class() -> None:
    options = QcOptions(asset_class="prop_medium")
    ok = asset_of(good_object(dimensions_m=[1.0, 1.0, 1.0]))
    assert not findings(ok, "scale.dimensions", options=options)

    big = good_object(dimensions_m=[1.0, 1.0, 60.0], bounds_min=[0, 0, 0], bounds_max=[1, 1, 60])
    f = findings(asset_of(big), "scale.dimensions", options=options)
    assert len(f) == 1 and f[0].severity is Severity.error  # 60 m is >10x the 2.5 m limit
    assert f[0].details["asset_class"] == "prop_medium"


def test_a_centimetre_export_is_recognised() -> None:
    options = QcOptions(asset_class="prop_medium")
    crate = good_object(
        dimensions_m=[100, 100, 100], bounds_min=[0, 0, 0], bounds_max=[100, 100, 100]
    )
    f = findings(asset_of(crate), "scale.dimensions", options=options)
    assert "centimetres" in f[0].message and f[0].details["range_m"] == [0.3, 2.5]


def test_a_multi_object_asset_is_measured_as_a_whole() -> None:
    options = QcOptions(asset_class="character_humanoid")
    body = good_object(
        "Body", dimensions_m=[0.5, 0.3, 1.0], bounds_min=[0, 0, 0], bounds_max=[0.5, 0.3, 1.0]
    )
    head = good_object(
        "Head", dimensions_m=[0.3, 0.3, 0.3], bounds_min=[0, 0, 1.0], bounds_max=[0.3, 0.3, 1.3]
    )
    # Each part alone is too small for a character, together they are 1.3 m: fine.
    assert not findings(asset_of(body, head), "scale.dimensions", options=options)


def test_absolute_size_sanity_needs_no_asset_class() -> None:
    tiny = good_object(dimensions_m=[0.0001, 0.0001, 0.0001])
    f = findings(asset_of(tiny), "scale.dimensions")
    assert f and f[0].severity is Severity.error and f[0].object == "Crate"
    huge = good_object(dimensions_m=[50_000.0, 1.0, 1.0])
    assert findings(asset_of(huge), "scale.dimensions")


def test_unit_mistake_helper() -> None:
    assert likely_unit_mistake(150.0, 0.3, 2.5) == (
        0.01,
        "centimetres exported as if they were metres",
    )
    assert likely_unit_mistake(0.0015, 0.3, 2.5) is not None  # metres taken for millimetres
    assert likely_unit_mistake(30.0, 0.3, 2.5) is not None
    assert likely_unit_mistake(0.00001, 0.3, 2.5) is None


def test_every_asset_class_has_a_sane_range() -> None:
    assert set(CLASS_RANGES) == set(AssetClass)
    for rng in CLASS_RANGES.values():
        assert 0 < rng.min_m < rng.max_m


@pytest.mark.parametrize(
    ("expected", "offset", "above", "problem"),
    [
        ("bottom", [0.0, 0.0, -0.5], 0.0, False),
        ("bottom", [0.0, 0.0, 0.0], 0.5, True),  # origin at the centre, not the bottom
        ("bottom", [0.3, 0.0, -0.5], 0.0, True),  # off-centre in X
        ("center", [0.0, 0.0, 0.0], 0.5, False),
        ("center", [0.0, 0.0, -0.5], 0.0, True),
        ("top", [0.0, 0.0, 0.5], 1.0, False),
        ("top", [0.0, 0.0, -0.5], 0.0, True),
    ],
)
def test_pivot_expectations(
    expected: str, offset: list[float], above: float, problem: bool
) -> None:
    obj = good_object(origin_offset_m=offset, origin_above_bottom_m=above)
    f = findings(asset_of(obj), "scale.pivot", options=QcOptions(expected_pivot=expected))
    assert bool(f) is problem


def test_world_origin_pivot() -> None:
    options = QcOptions(expected_pivot="world_origin")
    at_origin = good_object(
        bounds_min=[-0.5, -0.5, -0.5], bounds_max=[0.5, 0.5, 0.5], origin_offset_m=[0, 0, 0]
    )
    assert not findings(asset_of(at_origin), "scale.pivot", options=options)
    elsewhere = good_object(
        bounds_min=[4.5, -0.5, -0.5], bounds_max=[5.5, 0.5, 0.5], origin_offset_m=[0, 0, 0]
    )
    assert findings(asset_of(elsewhere), "scale.pivot", options=options)


def test_pivot_is_only_checked_on_root_objects() -> None:
    child = good_object(
        "Wheel", parent="Car", origin_offset_m=[3.0, 0.0, 0.0], origin_above_bottom_m=2.0
    )
    car = good_object("Car")
    f = findings(asset_of(car, child), "scale.pivot", options=QcOptions(expected_pivot="bottom"))
    assert not f


def test_no_expected_pivot_means_no_pivot_finding() -> None:
    odd = good_object(origin_offset_m=[9.0, 9.0, 9.0], origin_above_bottom_m=9.0)
    assert not findings(asset_of(odd), "scale.pivot")


def test_origin_far_from_geometry() -> None:
    far = good_object(origin_offset_m=[40.0, 0.0, 0.0])
    f = findings(asset_of(far), "scale.origin_far")
    assert len(f) == 1 and f[0].details["distance_m"] == pytest.approx(40.0)
    near = good_object(origin_offset_m=[1.0, 0.0, 0.0])
    assert not findings(asset_of(near), "scale.origin_far")


def test_scene_unit_scale_other_than_one_is_reported_once() -> None:
    f = findings(asset_of(good_object("A"), good_object("B"), unit_scale=0.01), "scale.scene_units")
    assert len(f) == 1 and f[0].object is None and f[0].details["unit_scale"] == 0.01
    assert not findings(asset_of(good_object()), "scale.scene_units")
    assert not findings(asset_of(good_object(), unit_scale=1.0000001), "scale.scene_units")


# --- UV ---------------------------------------------------------------------------------------


def test_missing_uvs_are_fixable_by_generating_them() -> None:
    f = findings(asset_of(good_object(uv=UvFacts(maps=[]))), "uv.missing")
    assert f[0].autofix is FixKind.generate_uv and f[0].suggested_fix_tools == ["forge_generate_uv"]
    assert (
        findings(
            asset_of(good_object(uv=UvFacts(maps=[]))), "uv.missing", get_profile("game_mobile")
        )[0].severity
        is Severity.error
    )


def test_unmeasured_uv_blocks_nothing_it_is_not_a_missing_uv() -> None:
    obj = good_object(uv=clean_uv(metrics=None, error="no faces"))
    assert not findings(asset_of(obj), "uv.missing")
    assert findings(asset_of(obj), "uv.unmeasured")[0].severity is Severity.info


def test_objects_without_uv_facts_are_not_judged() -> None:
    assert not findings(asset_of(good_object(uv=None)), "uv.missing")


def test_uv_rules_ignore_the_print_profile() -> None:
    report = run_qc(asset_of(good_object(uv=UvFacts(maps=[]))), get_profile("print_3d"))
    assert not [f for f in report.findings if f.category is Category.uv]
    assert report.rules_skipped["uv.missing"].startswith("switched off")


def _uv(**metric_changes: Any) -> UvFacts:
    base = clean_uv()
    assert base.metrics is not None
    return base.model_copy(update={"metrics": base.metrics.model_copy(update=metric_changes)})


def test_uv_overlap() -> None:
    overlap = {
        "checked": True,
        "overlapping_faces": 4,
        "overlapping_island_pairs": 1,
        "face_indices": [1, 2],
    }
    f = findings(asset_of(good_object(uv=_uv(overlap=overlap))), "uv.overlap")
    assert f[0].severity is Severity.warning and f[0].indices["faces"] == [1, 2]
    skipped = {"checked": False, "reason": "more than 200000 triangles"}
    f = findings(asset_of(good_object(uv=_uv(overlap=skipped))), "uv.overlap")
    assert f[0].severity is Severity.info


def test_uv_out_of_range() -> None:
    oor = {"faces": 3, "indices": [0, 1, 2], "within_0_1": False}
    f = findings(asset_of(good_object(uv=_uv(out_of_range=oor))), "uv.out_of_range")
    assert f[0].details["faces"] == 3


def test_uv_stretch_uses_the_profile_limit() -> None:
    stretch = {"mean": 1.5, "p95": 2.4, "max": 4.0, "worst_faces": [7]}
    asset = asset_of(good_object(uv=_uv(stretch=stretch)))
    assert findings(asset, "uv.stretch")  # limit 2.0
    relaxed = GENERIC.model_copy(update={"max_uv_stretch": 3.0})
    assert not findings(asset, "uv.stretch", relaxed)


def test_texel_density_spread_inside_an_object_and_between_objects() -> None:
    spread = asset_of(good_object(uv=_uv(texel_density_px_per_m={"mean": 500.0, "cv": 0.9})))
    assert findings(spread, "uv.texel_density")
    a = good_object("A", uv=_uv(texel_density_px_per_m={"mean": 100.0, "cv": 0.1}))
    b = good_object("B", uv=_uv(texel_density_px_per_m={"mean": 500.0, "cv": 0.1}))
    f = findings(asset_of(a, b), "uv.texel_density")
    assert len(f) == 1 and f[0].object is None
    c = good_object("C", uv=_uv(texel_density_px_per_m={"mean": 150.0, "cv": 0.1}))
    assert not findings(asset_of(a, c), "uv.texel_density")


def test_uv_margin() -> None:
    tight = _uv(island_gap={"min_gap_px": 1.0, "required_px": 8.0})
    assert findings(asset_of(good_object(uv=tight)), "uv.margin")
    edge = _uv(border_gap_px=0.5)
    assert findings(asset_of(good_object(uv=edge)), "uv.margin")
    fine = _uv(island_gap={"min_gap_px": 9.0, "required_px": 8.0}, border_gap_px=9.0)
    assert not findings(asset_of(good_object(uv=fine)), "uv.margin")


def test_multiple_uv_sets_are_info_until_the_profile_limit() -> None:
    two = clean_uv(maps=[UvMapFact(name="A"), UvMapFact(name="B")])
    assert findings(asset_of(good_object(uv=two)), "uv.multiple_sets")[0].severity is Severity.info
    f = findings(asset_of(good_object(uv=two)), "uv.multiple_sets", get_profile("game_mobile"))
    assert f[0].severity is Severity.warning


def test_collapsed_and_identical_uvs() -> None:
    f = findings(
        asset_of(good_object(uv=_uv(collapsed_faces={"count": 2, "indices": [3, 4]}))),
        "uv.collapsed_faces",
    )
    assert f[0].indices["faces"] == [3, 4]
    f = findings(asset_of(good_object(uv=_uv(all_uvs_identical=True))), "uv.collapsed_faces")
    assert "never unwrapped" in f[0].message


def test_flipped_uv_faces_are_info() -> None:
    f = findings(
        asset_of(good_object(uv=_uv(flipped_faces={"count": 3, "indices": [1]}))),
        "uv.flipped_faces",
    )
    assert f[0].severity is Severity.info


# --- materials --------------------------------------------------------------------------------


def test_missing_material_and_empty_slots() -> None:
    bare = good_object(slots=[], materials=[])
    assert findings(asset_of(bare), "material.missing")
    assert findings(
        asset_of(good_object(slots=[SlotFact(index=0)], materials=[])), "material.missing"
    )
    mixed = good_object(
        slots=[SlotFact(index=0, material="Wood", faces=6), SlotFact(index=1, faces=0)]
    )
    f = findings(asset_of(mixed), "material.empty_slots")
    assert f[0].details["empty_slots"] == [1]
    assert not findings(asset_of(mixed), "material.missing")
    unused = good_object(
        slots=[
            SlotFact(index=0, material="Wood", faces=6),
            SlotFact(index=1, material="Lid", faces=0),
        ]
    )
    assert findings(asset_of(unused), "material.empty_slots")[0].details["unused_slots"] == [1]


def test_too_many_materials_counts_distinct_names_across_objects() -> None:
    profile = get_profile("game_mobile")  # 2 materials
    a = good_object("A", materials=[good_material("M1"), good_material("M2")])
    b = good_object("B", materials=[good_material("M2"), good_material("M3")])
    f = findings(asset_of(a, b), "material.too_many", profile)
    assert f[0].details["materials"] == ["M1", "M2", "M3"]
    assert not findings(asset_of(a), "material.too_many", profile)


def test_shared_material_is_reported_once() -> None:
    broken = good_material("Shared")
    broken.textures[0].file_exists = False
    a = good_object("A", materials=[broken])
    b = good_object("B", materials=[broken])
    f = findings(asset_of(a, b), "material.missing_files")
    assert len(f) == 1 and f[0].object is None and f[0].details["material"] == "Shared"


def test_image_nodes_without_image_or_connection() -> None:
    mat = good_material()
    mat.textures.append(TextureFact(node="Empty", has_image=False))
    mat.textures.append(TextureFact(node="Dangling", image="x.png", output_connected=False))
    f = findings(asset_of(good_object(materials=[mat])), "material.unlinked_textures")
    assert len(f) == 2


def test_missing_texture_files_unless_packed_or_generated() -> None:
    mat = good_material()
    mat.textures[0].file_exists = False
    mat.textures[1].file_exists = False
    mat.textures[1].packed = True
    f = findings(asset_of(good_object(materials=[mat])), "material.missing_files")
    assert len(f) == 1 and f[0].severity is Severity.error
    assert f[0].details["image"] == "Wood_albedo.png"


def test_power_of_two_only_when_the_profile_asks() -> None:
    mat = good_material()
    mat.textures[0].size_px = [1000, 1000]
    mat.textures[0].power_of_two = False
    asset = asset_of(good_object(materials=[mat]))
    assert not findings(asset, "material.non_power_of_two", GENERIC)
    assert findings(asset, "material.non_power_of_two", get_profile("web_gltf"))


def test_oversized_textures_warn_then_error() -> None:
    profile = get_profile("game_mobile")  # 1024
    mat = good_material()
    mat.textures[0].size_px = [2048, 2048]
    assert (
        findings(asset_of(good_object(materials=[mat])), "material.oversized_textures", profile)[
            0
        ].severity
        is Severity.warning
    )
    mat.textures[0].size_px = [4096, 4096]
    assert (
        findings(asset_of(good_object(materials=[mat])), "material.oversized_textures", profile)[
            0
        ].severity
        is Severity.error
    )


def test_colour_space_mistakes() -> None:
    mat = good_material()
    mat.textures[1].color_space = "sRGB"  # roughness read as colour
    f = findings(asset_of(good_object(materials=[mat])), "material.colour_space")
    assert len(f) == 1 and f[0].severity is Severity.error and "Roughness" in f[0].message

    mat = good_material()
    mat.textures[0].color_space = "Non-Color"  # base colour read as data
    f = findings(asset_of(good_object(materials=[mat])), "material.colour_space")
    assert len(f) == 1 and f[0].severity is Severity.warning

    mixed = good_material()
    mixed.textures[0].linked_to = ["Base Color", "Roughness"]  # ambiguous use: no verdict
    mixed.textures[0].color_space = "sRGB"
    assert not findings(asset_of(good_object(materials=[mixed])), "material.colour_space")


def test_alpha_in_an_srgb_texture_is_not_a_colour_space_error() -> None:
    mat = good_material()
    mat.textures[0].linked_to = ["Base Color", "Alpha"]
    assert not findings(asset_of(good_object(materials=[mat])), "material.colour_space")


def test_non_pbr_materials() -> None:
    no_nodes = MaterialFact(name="Flat", uses_nodes=False)
    f = findings(asset_of(good_object(materials=[no_nodes])), "material.non_pbr")
    assert f and "no shader nodes" in f[0].message
    diffuse = MaterialFact(
        name="Old", uses_nodes=True, shader_nodes=["ShaderNodeBsdfDiffuse"], principled=None
    )
    f = findings(asset_of(good_object(materials=[diffuse])), "material.non_pbr")
    assert "ShaderNodeBsdfDiffuse" in f[0].message
    assert not findings(
        asset_of(good_object(materials=[diffuse])), "material.non_pbr", get_profile("print_3d")
    )


# --- naming -----------------------------------------------------------------------------------


def test_duplicate_suffix_names_the_original() -> None:
    asset = asset_of(good_object("Crate.001"), scene_object_names=["Crate", "Crate.001"])
    f = findings(asset, "naming.duplicate_suffix")
    assert f[0].details == {"base_name": "Crate", "base_exists": True}
    assert not findings(asset_of(good_object("Crate")), "naming.duplicate_suffix")


@pytest.mark.parametrize(
    "name", ["bad/name", "tab\tname", " lead", "trail ", "colon:name", "x" * 70, 'q"uote']
)
def test_illegal_name_characters(name: str) -> None:
    assert findings(asset_of(good_object(name)), "naming.illegal_characters")


def test_plain_names_pass_and_non_ascii_depends_on_the_profile() -> None:
    assert not findings(asset_of(good_object("Crate_01-a.b")), "naming.illegal_characters")
    accented = asset_of(good_object("Caixa Forte"))
    assert not findings(accented, "naming.illegal_characters", GENERIC)
    assert findings(accented, "naming.illegal_characters", get_profile("game_mobile"))


def test_naming_pattern_from_the_profile() -> None:
    profile = GENERIC.model_copy(update={"name_pattern": r"SM_[A-Z][A-Za-z0-9]+"})
    assert findings(asset_of(good_object("Crate")), "naming.convention", profile)
    assert not findings(asset_of(good_object("SM_Crate")), "naming.convention", profile)
    assert not findings(asset_of(good_object("Crate")), "naming.convention", GENERIC)


# --- exports ----------------------------------------------------------------------------------


def _export(**changes: Any) -> ExportFacts:
    base: dict[str, Any] = {
        "id": "01EXPORT", "path": "/p/crate.glb", "format": "glb", "size_bytes": 5000,
        "sha256": "aa", "current_sha256": "aa",
        "roundtrip": {"verified": True, "ok": True, "checks": []},
    }  # fmt: skip
    return ExportFacts(**{**base, **changes})


def test_a_good_export_has_no_findings() -> None:
    report = run_qc(asset_of(good_object(), exports=[_export()]), GENERIC)
    assert not [f for f in report.findings if f.category is Category.export]


@pytest.mark.parametrize(
    ("rule_id", "changes"),
    [
        ("export.file_missing", {"exists": False}),
        ("export.file_size", {"size_bytes": 0}),
        ("export.file_size", {"size_bytes": 300 * 1024 * 1024}),
        ("export.file_changed", {"current_sha256": "bb"}),
        ("export.roundtrip", {"roundtrip": None}),
        ("export.roundtrip", {"roundtrip": {"verified": False, "note": "format not verifiable"}}),
        (
            "export.roundtrip",
            {
                "roundtrip": {
                    "verified": True,
                    "ok": False,
                    "checks": [{"name": "triangles", "ok": False}],
                }
            },
        ),
    ],
)
def test_export_rules(rule_id: str, changes: dict[str, Any]) -> None:
    f = findings(asset_of(good_object(), exports=[_export(**changes)]), rule_id)
    assert len(f) == 1


def test_failed_roundtrip_is_an_error_and_unverified_is_info() -> None:
    failed = _export(
        roundtrip={"verified": True, "ok": False, "checks": [{"name": "triangles", "ok": False}]}
    )
    f = findings(asset_of(good_object(), exports=[failed]), "export.roundtrip")
    assert f[0].severity is Severity.error and "triangles" in f[0].message
    f = findings(asset_of(good_object(), exports=[_export(roundtrip=None)]), "export.roundtrip")
    assert f[0].severity is Severity.info


# --- engine -----------------------------------------------------------------------------------


def test_status_mapping() -> None:
    assert (
        run_qc(asset_of(good_object(scale=[1.0000002, 1, 1])), GENERIC).status is Status.PASS
    )  # info only
    warn = run_qc(asset_of(good_object(uv=UvFacts(maps=[]))), GENERIC)
    assert warn.status is Status.WARN and warn.counts.warning == 1
    fail = run_qc(asset_of(good_object(health=cube_health(inverted_volume=True))), GENERIC)
    assert fail.status is Status.FAIL and fail.counts.error == 1


def test_profile_pins_and_switches_off_rules() -> None:
    asset = asset_of(good_object(uv=UvFacts(maps=[])))
    pinned = GENERIC.model_copy(update={"severity": {"uv.missing": Severity.blocker}})
    assert findings(asset, "uv.missing", pinned)[0].severity is Severity.blocker
    off = GENERIC.model_copy(update={"severity": {"uv.missing": "off"}})
    report = run_qc(asset, off)
    assert not [f for f in report.findings if f.rule_id == "uv.missing"]
    assert "uv.missing" in report.rules_skipped


def test_category_filter_runs_only_those_rules() -> None:
    asset = asset_of(good_object(uv=UvFacts(maps=[]), scale=[2, 2, 2]))
    report = run_qc(asset, GENERIC, categories={Category.scale})
    assert {f.category for f in report.findings} == {Category.scale}
    assert report.rules_run == len([r for r in RULES.values() if r.category is Category.scale])


def test_findings_are_sorted_most_serious_first_and_counts_are_exact() -> None:
    health = cube_health(inverted_volume=True, loose_verts=1)  # error + warning
    asset = asset_of(good_object(health=health, uv=UvFacts(maps=[]), scale=[1.0000002, 1, 1]))
    report = run_qc(asset, GENERIC)
    ranks = [f.severity.rank for f in report.findings]
    assert ranks == sorted(ranks, reverse=True)
    assert report.counts.total == len(report.findings)
    assert report.per_object["Crate"].status is Status.FAIL


def test_reports_are_deterministic_apart_from_id_and_time() -> None:
    asset = asset_of(good_object(health=cube_health(loose_verts=2, duplicate_verts=1)))
    one = run_qc(asset, GENERIC, report_id="A", created_at="t").model_dump()
    two = run_qc(asset, GENERIC, report_id="A", created_at="t").model_dump()
    assert one == two


def test_report_size_is_capped_but_counts_stay_exact() -> None:
    objects = [
        good_object(f"Part{i:04d}", health=cube_health(loose_verts=1, duplicate_verts=1))
        for i in range(300)
    ]
    report = run_qc(asset_of(*objects), GENERIC)
    assert report.counts.warning == 600
    assert len(report.findings) == MAX_FINDINGS and report.omitted_findings == 100


def test_stats() -> None:
    a = good_object("A", health=cube_health(verts=8, triangulated=12))
    b = good_object(
        "B", health=cube_health(verts=100, triangulated=196), materials=[good_material("Other")]
    )
    stats = run_qc(asset_of(a, b), GENERIC).stats
    assert (stats.objects, stats.verts, stats.triangles, stats.materials) == (2, 108, 208, 2)
    assert stats.textures == 4 and stats.uv_sets == 1


def test_get_profile_rejects_unknown_ids_with_the_valid_ones() -> None:
    with pytest.raises(KeyError, match="game_mobile"):
        get_profile("nope")


# --- auto-fix plan ----------------------------------------------------------------------------


def test_plan_groups_objects_by_the_cleanups_they_need() -> None:
    dirty = cube_health(loose_verts=1, duplicate_verts=2)
    a = good_object("A", health=dirty)
    b = good_object("B", health=dirty)
    c = good_object("C", health=cube_health(inverted_volume=True))
    d = good_object("D", scale=[2, 2, 2], uv=UvFacts(maps=[]))
    plan = plan_fixes(run_qc(asset_of(a, b, c, d), GENERIC))
    kinds = [(s.kind, s.objects, s.options) for s in plan.steps]
    assert kinds[0] == ("apply_transforms", ("D",), ())
    cleanups = {s.objects: set(s.options) for s in plan.steps if s.kind == "cleanup"}
    assert cleanups[("A", "B")] == {FixKind.merge_duplicates, FixKind.delete_loose}
    assert cleanups[("C",)] == {FixKind.recalc_normals}
    assert kinds[-1] == ("generate_uv", ("D",), ())
    assert not plan.skipped


def test_plan_lists_what_it_could_not_fix_and_why() -> None:
    obj = good_object("Rigged", scale=[3, 3, 3], shape_keys=1)
    plan = plan_fixes(run_qc(asset_of(obj), GENERIC))
    assert plan.empty
    assert (
        plan.skipped
        and plan.skipped[0]["object"] == "Rigged"
        and "shape keys" in plan.skipped[0]["reason"]
    )


def test_plan_is_empty_for_a_clean_asset() -> None:
    assert plan_fixes(run_qc(asset_of(good_object()), GENERIC)).empty


def test_only_additive_fixes_exist() -> None:
    assert {k.value for k in FixKind} == {
        "apply_transforms", "merge_duplicates", "dissolve_degenerate",
        "delete_loose", "recalc_normals", "generate_uv",
    }  # fmt: skip
    fixable = {r.id for r in RULES.values() if r.autofix is not None}
    assert fixable == {
        "geometry.loose", "geometry.zero_area_faces", "geometry.duplicate_vertices",
        "geometry.flipped_normals", "scale.negative", "scale.unapplied_transforms",
        "scale.float_drift", "uv.missing",
    }  # fmt: skip


# --- markdown ---------------------------------------------------------------------------------


def test_markdown_lists_status_counts_and_findings() -> None:
    asset = asset_of(good_object(health=cube_health(inverted_volume=True), uv=UvFacts(maps=[])))
    text = render_markdown(run_qc(asset, GENERIC, report_id="01REPORT"))
    assert "Status: FAIL" in text and "`01REPORT`" in text
    assert "| 0 | 1 | 1 | 0 |" in text
    assert "geometry.flipped_normals" in text and "Auto-fixable" in text
    assert "not a guarantee" in text


def test_markdown_for_a_clean_asset_says_so() -> None:
    text = render_markdown(run_qc(asset_of(good_object()), GENERIC))
    assert "Status: PASS" in text and "No findings" in text


def test_markdown_neutralises_hostile_object_names() -> None:
    nasty = "Evil`name|<script>alert(1)</script>\n# injected heading\r\n[x](http://evil)"
    obj = good_object(nasty, health=cube_health(loose_verts=1))
    text = render_markdown(run_qc(asset_of(obj), GENERIC))
    assert "<script>" not in text and "\n# injected heading" not in text
    assert "\r" not in text
    for line in text.splitlines():
        if "Evil" in line:
            # Inside one line, with balanced code spans, and no raw HTML or link syntax left.
            assert line.count("`") % 2 == 0, line
            assert "<" not in line and ">" not in line, line
