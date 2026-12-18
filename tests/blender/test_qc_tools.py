"""The QC tools against a real Blender over the worker protocol (both launchers).

Rule logic is covered on synthetic facts in tests/unit/test_qc_rules.py and the measurements in
test_qc_inprocess.py; this file covers what the tool layer adds: that real defects built with the
public tools are found, that auto_fix repairs them inside one undoable snapshot, that dry runs
store and change nothing, report files, project isolation, caps, and the export link.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from forge_studio.context import AppContext
from tests.helpers import call

pytestmark = pytest.mark.blender


async def make(app: AppContext, name: str, primitive: str = "cube", **kw: Any) -> None:
    kw.setdefault("dimensions", [0.6, 0.6, 0.6])
    made = await call(app, "forge_create_3d_object", primitive=primitive, name=name, **kw)
    assert made.ok, made.summary


async def finished_prop(app: AppContext, name: str = "Crate") -> None:
    """A cube with a padded UV map and a PBR material: nothing for the generic profile to flag."""
    await make(app, name)
    unwrapped = await call(
        app, "forge_generate_uv", objects=[name], overwrite=True, texture_size=1024, margin_px=4
    )
    assert unwrapped.ok, unwrapped.summary
    paint = await call(
        app, "forge_create_pbr_material", name=f"{name}Paint", base_color="#CC3319", metallic=0.2,
        roughness=0.5,
    )  # fmt: skip
    assert paint.ok, paint.summary
    assert (await call(app, "forge_apply_material", objects=[name], material=f"{name}Paint")).ok


async def validate(app: AppContext, **kw: Any) -> Any:
    result = await call(app, "forge_validate_asset", **kw)
    assert result.ok, result.summary
    return result


def rules(result: Any) -> set[tuple[str, str | None]]:
    return {(f.rule_id, f.object) for f in result.data.findings}


async def scale_of(app: AppContext, name: str) -> list[float]:
    scene = await call(app, "forge_inspect_scene")
    return next(o.scale for o in scene.data.objects if o.name == name)


# --- verdicts ---------------------------------------------------------------------------------


async def test_a_finished_prop_passes_and_the_verdict_is_stored(app: AppContext) -> None:
    await call(app, "forge_create_project", name="QcPass")
    await finished_prop(app)
    result = await validate(app, objects=["Crate"], asset="Crate", asset_class="prop_medium")
    d = result.data
    assert d.status.value == "PASS" and d.counts.error == d.counts.blocker == 0, result.summary
    assert d.stored and d.report_id and d.asset_id and d.stats.triangles == 12
    assert d.stats.objects == 1 and d.stats.materials == 1 and d.stats.uv_sets == 1
    assert d.rules_run > 30 and d.fixes is None
    assert "QC PASS" in result.summary

    record = app.store.get_qc_report(d.report_id)
    assert record is not None and record.status == "PASS" and record.objects == ["Crate"]
    asset = app.store.get_asset(d.asset_id)
    assert asset is not None and asset.qc_status == "PASS" and asset.name == "Crate"
    assert asset.tris == 12 and asset.bbox_m == pytest.approx([0.6, 0.6, 0.6], abs=1e-4)


async def test_real_defects_are_found_on_the_right_objects(app: AppContext) -> None:
    await call(app, "forge_create_project", name="QcDefects")
    await finished_prop(app, "Good")
    await make(app, "Floor", "plane", dimensions=[2, 2, 0])
    await make(app, "Squashed")
    assert (await call(app, "forge_transform_object", names=["Squashed"], scale=[2, 1, 1])).ok
    await make(app, "Bare")
    removed = await call(
        app, "forge_manage_uv_textures", object="Bare", action="remove", name="UVMap"
    )
    assert removed.ok, removed.summary

    result = await validate(app, asset_class="prop_medium")
    found = rules(result)
    assert ("geometry.open_edges", "Floor") in found
    assert ("scale.unapplied_transforms", "Squashed") in found
    assert ("uv.missing", "Bare") in found
    assert ("material.missing", "Bare") in found
    assert not {r for r, o in found if o == "Good"}, "the clean prop must not be flagged"
    d = result.data
    assert d.status.value in ("WARN", "FAIL")
    assert d.per_object["Good"].status.value == "PASS"
    assert d.per_object["Bare"].status.value != "PASS"
    assert d.counts.total == d.findings_total == len(d.findings)
    severities = [f.severity.rank for f in d.findings]
    assert severities == sorted(severities, reverse=True), "most serious first"
    by_rule = {f.rule_id: f for f in d.findings}
    assert by_rule["uv.missing"].autofix and by_rule["uv.missing"].suggested_fix_tools
    assert "forge_apply_transforms" in by_rule["scale.unapplied_transforms"].suggested_fix_tools


async def test_profile_changes_the_verdict_not_the_measurement(app: AppContext) -> None:
    await finished_prop(app)
    assert (await call(app, "forge_create_3d_object", primitive="uv_sphere", name="Ball",
                       segments=128, rings=64, dimensions=[1, 1, 1])).ok  # fmt: skip
    assert (
        await call(
            app,
            "forge_generate_uv",
            objects=["Ball"],
            texture_size=1024,
            margin_px=4,
            overwrite=True,
        )
    ).ok
    generic = await validate(app, objects=["Ball"], profile="generic", dry_run=True)
    mobile = await validate(app, objects=["Ball"], profile="game_mobile", dry_run=True)
    assert generic.data.stats.triangles == mobile.data.stats.triangles > 10000
    assert "geometry.triangle_budget" not in {f.rule_id for f in generic.data.findings}
    budget = [f for f in mobile.data.findings if f.rule_id == "geometry.triangle_budget"]
    assert budget and budget[0].severity.value in ("error", "warning")


async def test_validation_leaves_scene_and_undo_history_alone(app: AppContext) -> None:
    await call(app, "forge_create_project", name="QcReadOnly")
    await finished_prop(app)
    before = (await call(app, "forge_list_snapshots")).data
    scene_before = (await call(app, "forge_inspect_scene")).data
    await validate(app)
    await validate(app, auto_fix=True)  # nothing to repair on a finished prop
    after = (await call(app, "forge_list_snapshots")).data
    assert len(after.snapshots) == len(before.snapshots), (
        "no snapshot for a run that changed nothing"
    )
    assert (await call(app, "forge_inspect_scene")).data == scene_before


# --- automatic repairs ------------------------------------------------------------------------


async def test_auto_fix_bakes_the_scale_inside_one_snapshot_and_undo_reverts_it(
    app: AppContext,
) -> None:
    await call(app, "forge_create_project", name="QcFix")
    await finished_prop(app)
    assert (await call(app, "forge_transform_object", names=["Crate"], scale=[2, 1, 1])).ok
    before = await validate(app, objects=["Crate"], dry_run=True)
    assert ("scale.unapplied_transforms", "Crate") in rules(before)

    fixed = await validate(app, objects=["Crate"], asset="Crate", auto_fix=True)
    fx = fixed.data.fixes
    assert fx is not None and fx.changed and not fx.failed and not fx.dry_run
    assert [a.step for a in fx.applied] == ["apply_transforms"]
    assert fx.snapshot_id and fx.before_counts.warning >= 1
    assert ("scale.unapplied_transforms", "Crate") not in rules(fixed)
    assert await scale_of(app, "Crate") == pytest.approx([1, 1, 1])
    assert fixed.data.stored and "Auto-fix applied 1 step" in fixed.summary
    assert "forge_undo" in fixed.next_steps

    undone = await call(app, "forge_undo")
    assert undone.ok and undone.data.undone == "forge_validate_asset"
    assert await scale_of(app, "Crate") == pytest.approx([2, 1, 1])
    again = await validate(app, objects=["Crate"], dry_run=True)
    assert ("scale.unapplied_transforms", "Crate") in rules(again)


async def test_auto_fix_unwraps_an_object_that_has_no_uv_map(app: AppContext) -> None:
    await call(app, "forge_create_project", name="QcUnwrap")
    await make(app, "Bare")
    assert (
        await call(app, "forge_manage_uv_textures", object="Bare", action="remove", name="UVMap")
    ).ok
    assert ("uv.missing", "Bare") in rules(await validate(app, dry_run=True))

    fixed = await validate(app, auto_fix=True)
    steps = [a.step for a in fixed.data.fixes.applied]  # type: ignore[union-attr]
    assert steps == ["generate_uv"]
    assert ("uv.missing", "Bare") not in rules(fixed)
    maps = await call(app, "forge_manage_uv_textures", object="Bare", action="list")
    assert len(maps.data.uv_maps) == 1


async def test_auto_fix_cleans_geometry_in_a_single_call(app: AppContext) -> None:
    """Duplicate vertices, loose geometry and flipped normals are repaired by one cleanup step."""
    await call(app, "forge_create_project", name="QcClean")
    await finished_prop(app)
    flipped = await call(
        app, "forge_edit_mesh", object="Crate", operation="flip_normals",
        selector={"all": True},
    )  # fmt: skip
    assert flipped.ok, flipped.summary
    before = await validate(app, objects=["Crate"], dry_run=True)
    assert any(f.rule_id == "geometry.flipped_normals" for f in before.data.findings)

    fixed = await validate(app, objects=["Crate"], auto_fix=True)
    assert [a.step for a in fixed.data.fixes.applied] == ["cleanup"]  # type: ignore[union-attr]
    assert fixed.data.fixes.applied[0].options == ["recalc_normals"]  # type: ignore[union-attr]
    assert not any(f.rule_id == "geometry.flipped_normals" for f in fixed.data.findings)
    assert fixed.data.status.value == "PASS"


async def test_a_repair_that_would_be_unsafe_is_reported_as_skipped(app: AppContext) -> None:
    await call(app, "forge_create_project", name="QcSkip")
    await finished_prop(app)
    live = await call(
        app, "forge_apply_modifier", object="Crate", name="Soften", apply=False,
        modifier={"type": "bevel", "width": 0.02},
    )  # fmt: skip
    assert live.ok, live.summary
    assert (await call(app, "forge_transform_object", names=["Crate"], scale=[2, 1, 1])).ok

    result = await validate(app, objects=["Crate"], auto_fix=True)
    fx = result.data.fixes
    assert fx is not None and not fx.changed and not fx.applied
    assert fx.snapshot_id is None, "nothing changed, so there is nothing to undo"
    assert [(s.object, s.rule) for s in fx.skipped] == [("Crate", "scale.unapplied_transforms")]
    assert "modifier" in fx.skipped[0].reason
    assert await scale_of(app, "Crate") == pytest.approx([2, 1, 1])


async def test_dry_run_stores_and_changes_nothing_even_without_a_project(app: AppContext) -> None:
    await make(app, "Squashed")
    assert (await call(app, "forge_transform_object", names=["Squashed"], scale=[2, 1, 1])).ok
    app.projects.active = None  # the scene keeps its objects but no project is open
    projects_before = len(app.store.list_projects())

    result = await validate(app, asset="Squashed", auto_fix=True, dry_run=True)
    d = result.data
    assert d.report_id is None and d.stored is False and d.asset_id is None
    assert d.fixes is not None and d.fixes.dry_run and not d.fixes.applied and not d.fixes.changed
    assert [p.step for p in d.fixes.planned] == ["apply_transforms"]
    assert app.projects.active is None, "a dry run must not create a project"
    assert len(app.store.list_projects()) == projects_before
    assert await scale_of(app, "Squashed") == pytest.approx([2, 1, 1])
    assert any("Dry run" in w for w in result.warnings)
    assert "would run 1 step" in result.summary

    await call(app, "forge_create_project", name="QcDry")  # a new project starts empty
    await make(app, "Squashed")
    again = await validate(app, asset="Squashed", dry_run=True)
    assert again.data.report_id is None
    project = app.projects.require_active()
    assert app.store.latest_qc_report(project.id) is None
    assert app.store.find_asset(project.id, "Squashed") is None


# --- reports ----------------------------------------------------------------------------------


async def test_report_files_are_written_reused_and_never_clobbered(app: AppContext) -> None:
    project = await call(app, "forge_create_project", name="QcFiles")
    await finished_prop(app)
    made = await validate(app, asset="Crate")
    rid = made.data.report_id
    folder = Path(project.data.directory) / "reports"

    first = await call(app, "forge_qc_report", report_id=rid)
    assert first.ok, first.summary
    names = sorted(Path(f).name for f in first.data.files)
    assert names == [f"qc_{rid}.json", f"qc_{rid}.md"]
    assert {a.kind for a in first.artifacts} == {"qc_report_json", "qc_report_markdown"}
    for artifact in first.artifacts:
        assert hashlib.sha256(Path(artifact.path).read_bytes()).hexdigest() == artifact.sha256
        assert Path(artifact.path).parent == folder
    assert first.data.report is not None and first.data.markdown is not None
    assert first.data.report.id == rid and f"`{rid}`" in first.data.markdown

    stamp = {p.name: p.stat().st_mtime_ns for p in folder.iterdir()}
    second = await call(app, "forge_qc_report", report_id=rid)
    assert second.warnings == [] and second.data.files == first.data.files
    assert {p.name: p.stat().st_mtime_ns for p in folder.iterdir()} == stamp, (
        "reused, not rewritten"
    )

    md = folder / f"qc_{rid}.md"
    md.write_text("my own notes\n")
    kept = await call(app, "forge_qc_report", report_id=rid, format="markdown")
    assert md.read_text() == "my own notes\n", "a differing file survives without overwrite"
    assert Path(kept.data.files[0]).name == f"qc_{rid}_v002.md"
    assert any("already exists" in w for w in kept.warnings)

    replaced = await call(app, "forge_qc_report", report_id=rid, format="markdown", overwrite=True)
    assert Path(replaced.data.files[0]) == md and md.read_text().startswith("# QC report")

    only_json = await call(app, "forge_qc_report", report_id=rid, format="json", save=False)
    assert (
        only_json.data.markdown is None and only_json.data.files == [] and not only_json.artifacts
    )
    assert only_json.data.report is not None
    assert not (folder / f"qc_{rid}_v002.json").exists()


async def test_report_lookup_by_asset_latest_and_unknown(app: AppContext) -> None:
    await call(app, "forge_create_project", name="QcLookup")
    none_yet = await call(app, "forge_qc_report")
    assert not none_yet.ok and none_yet.error.code == "QC_REPORT_NOT_FOUND"

    await finished_prop(app)
    a = await validate(app, asset="Crate")
    await make(app, "Bare")
    b = await validate(app, objects=["Bare"], asset="Bare")
    assert (await call(app, "forge_qc_report", save=False)).data.report_id == b.data.report_id
    by_asset = await call(app, "forge_qc_report", asset="Crate", save=False)
    assert by_asset.data.report_id == a.data.report_id
    missing = await call(app, "forge_qc_report", asset="Nothing", save=False)
    assert not missing.ok and missing.error.code == "QC_REPORT_NOT_FOUND"
    unknown = await call(app, "forge_qc_report", report_id="01AAAAAAAAAAAAAAAAAAAAAAAA")
    assert not unknown.ok and unknown.error.code == "QC_REPORT_NOT_FOUND"


async def test_a_report_of_another_project_is_not_readable(app: AppContext) -> None:
    await call(app, "forge_create_project", name="QcOne")
    await finished_prop(app)
    secret = (await validate(app, asset="Crate")).data.report_id
    await call(app, "forge_create_project", name="QcTwo")
    leaked = await call(app, "forge_qc_report", report_id=secret)
    assert not leaked.ok and leaked.error.code == "QC_REPORT_NOT_FOUND"
    assert secret not in leaked.error.message or "project" in leaked.error.message
    assert app.store.get_qc_report(secret) is not None, "it still exists for its own project"


async def test_the_listing_is_capped_but_the_counts_are_complete(app: AppContext) -> None:
    await call(app, "forge_create_project", name="QcCap")
    for n in range(6):
        await make(app, f"Bare{n}")
    full = await validate(app, max_findings=500, dry_run=True)
    capped = await validate(app, max_findings=3)
    d = capped.data
    assert len(d.findings) == 3 and d.omitted_findings == d.findings_total - 3 > 0
    assert d.findings_total == full.data.findings_total == d.counts.total
    stored = await call(app, "forge_qc_report", report_id=d.report_id, max_findings=2, save=False)
    assert stored.data.findings_inline == 2 and stored.data.findings_total == d.findings_total
    assert stored.data.report is not None and len(stored.data.report.findings) == 2
    assert stored.data.report.omitted_findings == d.findings_total - 2


# --- errors and input validation ---------------------------------------------------------------


async def test_errors_name_the_problem(app: AppContext) -> None:
    await call(app, "forge_create_project", name="QcErrors")
    empty = await call(app, "forge_validate_asset")
    assert not empty.ok and empty.error.code == "VALIDATION_ERROR"
    assert "no mesh objects" in empty.error.message and empty.error.hint
    await make(app, "Crate")
    ghost = await call(app, "forge_validate_asset", objects=["Crate", "Ghost"])
    assert (
        not ghost.ok and ghost.error.code == "OBJECT_NOT_FOUND" and "Ghost" in ghost.error.message
    )
    scale = await call(app, "forge_validate_scale", objects=["Ghost"], asset_class="prop_small")
    assert not scale.ok and scale.error.code == "OBJECT_NOT_FOUND"
    mesh = await call(app, "forge_inspect_mesh", objects=["Ghost"])
    assert not mesh.ok and mesh.error.code == "OBJECT_NOT_FOUND"


@pytest.mark.parametrize(
    ("tool", "args"),
    [
        ("forge_validate_asset", {"profile": "unity"}),
        ("forge_validate_asset", {"asset_class": "spaceship"}),
        ("forge_validate_asset", {"expected_pivot": "left"}),
        ("forge_validate_asset", {"objects": []}),
        ("forge_validate_asset", {"objects": ["x"] * 201}),
        ("forge_validate_asset", {"max_findings": 0}),
        ("forge_validate_asset", {"texture_size": 8}),
        ("forge_validate_asset", {"script": "print(1)"}),
        ("forge_qc_report", {"format": "html"}),
        ("forge_qc_report", {"report_id": "x"}),
        ("forge_validate_scale", {}),
        ("forge_inspect_mesh", {"objects": []}),
    ],
)  # fmt: skip
async def test_bad_arguments_are_rejected_before_anything_runs(
    app: AppContext, tool: str, args: dict[str, Any]
) -> None:
    with pytest.raises(ValidationError):
        await call(app, tool, **args)


# --- scale and mesh inspection ------------------------------------------------------------------


async def test_validate_scale_catches_a_unit_mistake_and_stores_nothing(app: AppContext) -> None:
    await make(app, "Huge", dimensions=[150, 150, 150])  # 1.5 m crate exported in centimetres
    app.projects.active = None
    projects_before = len(app.store.list_projects())
    result = await call(app, "forge_validate_scale", objects=["Huge"], asset_class="prop_medium")
    assert result.ok, result.summary
    d = result.data
    assert d.within_range is False and d.largest_extent_m == pytest.approx(150, abs=1e-3)
    assert d.size_m == pytest.approx([150] * 3, abs=1e-3)
    assert d.expected_range_m[0] < d.expected_range_m[1]
    assert d.status.value == "FAIL" and "outside" in result.summary, "100x off is an error"
    assert any(f.severity.value == "error" for f in d.findings)
    assert [f.rule_id for f in d.findings if f.rule_id == "scale.dimensions"]
    assert "centimetres" in " ".join(f.message for f in d.findings)
    assert d.objects[0].object == "Huge" and d.objects[0].scale == pytest.approx([1, 1, 1])
    assert app.projects.active is None, "a read-only check creates no project"
    assert len(app.store.list_projects()) == projects_before
    row = app.store.db.query_one("SELECT COUNT(*) AS n FROM qc_reports")
    assert row is not None and row["n"] == 0, "nothing is stored"

    await make(app, "Big", dimensions=[4, 4, 4])
    mild = await call(app, "forge_validate_scale", objects=["Big"], asset_class="prop_medium")
    assert mild.data.within_range is False and mild.data.status.value == "WARN"
    assert mild.data.counts.error == 0, "only a little outside the range is a warning"

    await make(app, "Right", dimensions=[0.6, 0.6, 0.6])
    fine = await call(app, "forge_validate_scale", objects=["Right"], asset_class="prop_medium")
    assert fine.data.within_range is True and fine.data.status.value == "PASS"


async def test_validate_scale_checks_the_pivot_and_sees_unapplied_scale(app: AppContext) -> None:
    await make(app, "Crate")
    assert (await call(app, "forge_transform_object", names=["Crate"], scale=[1, 1, 2],
                       location=[0, 0, 1])).ok  # fmt: skip
    result = await call(
        app, "forge_validate_scale", objects=["Crate"], asset_class="prop_medium",
        expected_pivot="bottom",
    )  # fmt: skip
    found = {f.rule_id for f in result.data.findings}
    assert "scale.unapplied_transforms" in found
    assert result.data.objects[0].scale == pytest.approx([1, 1, 2])


async def test_inspect_mesh_reports_health_and_the_modifier_result(app: AppContext) -> None:
    await make(app, "Plane", "plane", dimensions=[2, 2, 0])
    await make(app, "Block")
    live = await call(
        app, "forge_apply_modifier", object="Block", name="Soften", apply=False,
        modifier={"type": "bevel", "width": 0.05, "segments": 2},
    )  # fmt: skip
    assert live.ok, live.summary

    result = await call(app, "forge_inspect_mesh", objects=["Plane", "Block"])
    assert result.ok, result.summary
    plane, block = result.data.results
    assert plane.health.boundary_edges == 4 and plane.health.closed is False
    assert plane.health.faces == 1 and plane.modifiers == 0
    assert plane.dimensions_m == pytest.approx([2, 2, 0], abs=1e-4)
    assert "Plane" in result.summary and "open or non-manifold" in result.summary
    assert block.modifiers == 1 and block.health.closed is True

    raw = await call(app, "forge_inspect_mesh", objects=["Block"], evaluated=False)
    assert raw.data.results[0].health.faces == 6 and block.health.faces > 6
    assert raw.data.results[0].health.triangulated == 12 < block.health.triangulated


# --- export history -----------------------------------------------------------------------------


async def test_an_export_records_the_matching_report_and_flags_a_stale_one(app: AppContext) -> None:
    await call(app, "forge_create_project", name="QcExport")
    await finished_prop(app)
    report = (await validate(app, objects=["Crate"], asset="Crate")).data.report_id

    exported = await call(app, "forge_export_asset", format="glb", name="Crate", objects=["Crate"])
    assert exported.ok, exported.summary
    assert exported.data.roundtrip.ok is True
    record = app.store.list_exports(exported.data.asset.id)[-1]
    assert record.qc_report_id == report
    assert not [w for w in exported.warnings if "QC report" in w]

    bevel = await call(app, "forge_bevel_edges", objects=["Crate"], width=0.03, segments=2)
    assert bevel.ok, bevel.summary
    stale = await call(
        app, "forge_export_asset", format="glb", name="Crate", objects=["Crate"], overwrite=False
    )
    assert stale.ok, stale.summary
    assert app.store.list_exports(stale.data.asset.id)[-1].qc_report_id is None
    assert any("different triangle count" in w for w in stale.warnings), stale.warnings

    revalidated = await validate(app, objects=["Crate"], asset="Crate")
    assert not [f for f in revalidated.data.findings if f.rule_id.startswith("export.")
                and f.severity.value in ("error", "blocker")]  # fmt: skip
    for path in (Path(a.path) for a in stale.artifacts):
        path.unlink()
    gone = await validate(app, objects=["Crate"], asset="Crate")
    assert any(f.rule_id == "export.file_missing" for f in gone.data.findings)
    assert gone.data.status.value == "FAIL"
    stored = app.store.get_asset(gone.data.asset_id)
    assert stored is not None and stored.qc_status == "FAIL"
