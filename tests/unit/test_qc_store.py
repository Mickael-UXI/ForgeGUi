"""QC persistence and the file helpers of the QC service (no Blender needed).

Covers migration 2 (an existing v1 database keeps its data), the stored-report queries,
pruning, and the report-file rules: identical files are reused, different ones are never
overwritten without ``overwrite=true``.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

import pytest

from forge_studio.errors import FileExists
from forge_studio.models.project import ExportRecord
from forge_studio.models.qc import PivotExpectation, QcProfileId
from forge_studio.projects.db import MIGRATIONS, Database
from forge_studio.projects.store import QC_REPORTS_KEPT, Store
from forge_studio.qc import PROFILES
from forge_studio.qc.rules import EXPECTED_PIVOTS
from forge_studio.qc.scale import CLASS_RANGES, AssetClass
from forge_studio.security.paths import PathPolicy, sha256_file
from forge_studio.services.qc_service import _export_facts, _write_report_file

NOW = "2026-01-01T00:00:00.000Z"


def stored(store: Store, project_id: str, report_id: str, **kw: Any) -> None:
    store.add_qc_report(
        report_id=report_id,
        project_id=project_id,
        asset_id=kw.get("asset_id"),
        profile="generic",
        status=kw.get("status", "PASS"),
        objects=kw.get("objects", ["Crate"]),
        counts={"blocker": 0, "error": 0, "warning": 0, "info": 0},
        report={"id": report_id, "stats": {"triangles": 12}},
        created_at=kw.get("created_at", NOW),
    )


@pytest.fixture
def db(tmp_path: Path) -> Database:
    database = Database(tmp_path / "forge.db")
    database.migrate()
    return database


# --- migration 2 -------------------------------------------------------------------------------


def test_v1_database_upgrades_and_keeps_its_data(tmp_path: Path) -> None:
    database = Database(tmp_path / "old.db")
    assert database.migrate(MIGRATIONS[:1]) == 1
    store = Store(database)
    project = store.insert_project("demo", "Demo", "d", "projects/demo")
    asset = store.upsert_asset(project.id, "crate", verts=8, tris=12, bbox_m=[1, 1, 1])
    store.add_export(
        asset_id=asset.id, project_id=project.id, path="/x/crate.glb", fmt="glb",
        size_bytes=10, sha256="ab", roundtrip=None,
    )  # fmt: skip
    tables = {r["name"] for r in database.query("SELECT name FROM sqlite_master")}
    assert "qc_reports" not in tables

    assert database.migrate() == len(MIGRATIONS) >= 2
    assert "qc_reports" in {r["name"] for r in database.query("SELECT name FROM sqlite_master")}
    kept = store.find_asset(project.id, "crate")
    assert kept is not None and kept.tris == 12 and kept.qc_status == "unchecked"
    assert [e.path for e in store.list_exports(asset.id)] == ["/x/crate.glb"]
    assert database.migrate() == len(MIGRATIONS), "running it again changes nothing"


def test_a_report_must_belong_to_an_existing_project(db: Database) -> None:
    store = Store(db)
    with pytest.raises(sqlite3.IntegrityError):
        stored(store, "no-such-project", "R1")


# --- stored reports ----------------------------------------------------------------------------


def test_add_get_and_latest(db: Database) -> None:
    store = Store(db)
    project = store.insert_project("demo", "Demo", "d", "projects/demo")
    other = store.insert_project("other", "Other", "d", "projects/other")
    assert store.latest_qc_report(project.id) is None
    stored(store, project.id, "R1", created_at="2026-01-01T00:00:01.000Z", status="WARN")
    stored(store, project.id, "R2", created_at="2026-01-01T00:00:02.000Z", status="FAIL")
    stored(store, other.id, "R3", created_at="2026-01-01T00:00:03.000Z")

    got = store.get_qc_report("R1")
    assert got is not None and got.status == "WARN" and got.objects == ["Crate"]
    assert got.report["stats"]["triangles"] == 12 and got.counts["error"] == 0
    latest = store.latest_qc_report(project.id)
    assert latest is not None and latest.id == "R2", "newest of this project, not of another one"
    assert [r.id for r in store.list_qc_reports(project.id)] == ["R2", "R1"]
    assert store.get_qc_report("missing") is None


def test_the_report_updates_the_assets_qc_status(db: Database) -> None:
    store = Store(db)
    project = store.insert_project("demo", "Demo", "d", "projects/demo")
    crate = store.upsert_asset(project.id, "crate", verts=8, tris=12, bbox_m=[1, 1, 1])
    barrel = store.upsert_asset(project.id, "barrel", verts=8, tris=12, bbox_m=[1, 1, 1])
    stored(store, project.id, "R1", asset_id=crate.id, status="FAIL")
    assert store.get_asset(crate.id).qc_status == "FAIL"  # type: ignore[union-attr]
    assert store.get_asset(barrel.id).qc_status == "unchecked"  # type: ignore[union-attr]
    stored(store, project.id, "R2", asset_id=crate.id, status="PASS", created_at="2027-01-01")
    assert store.get_asset(crate.id).qc_status == "PASS"  # type: ignore[union-attr]
    latest = store.latest_qc_report(project.id, asset_id=barrel.id)
    assert latest is None, "a report of another asset is not this asset's latest"
    mine = store.latest_qc_report(project.id, asset_id=crate.id)
    assert mine is not None and mine.id == "R2"


def test_old_reports_are_pruned_but_never_one_an_export_points_at(db: Database) -> None:
    store = Store(db)
    project = store.insert_project("demo", "Demo", "d", "projects/demo")
    asset = store.upsert_asset(project.id, "crate", verts=8, tris=12, bbox_m=[1, 1, 1])
    stored(store, project.id, "ID-OLDEST", created_at="2025-01-01T00:00:00.000Z")
    store.add_export(
        asset_id=asset.id, project_id=project.id, path="/x/c.glb", fmt="glb", size_bytes=1,
        sha256="ab", roundtrip=None, qc_report_id="ID-OLDEST",
    )  # fmt: skip
    for n in range(QC_REPORTS_KEPT + 4):
        stored(
            store, project.id, f"R{n:04d}", created_at=f"2026-01-01T00:{n // 60:02d}:{n % 60:02d}Z"
        )

    ids = {r.id for r in store.list_qc_reports(project.id, limit=1000)}
    assert "ID-OLDEST" in ids, "an export still references it"
    assert len(ids) == QC_REPORTS_KEPT + 1
    assert f"R{QC_REPORTS_KEPT + 3:04d}" in ids and "R0000" not in ids


# --- the enums and the registries stay in step -------------------------------------------------


def test_tool_enums_match_the_engine_registries() -> None:
    assert {p.value for p in QcProfileId} == set(PROFILES)
    assert {p.value for p in PivotExpectation} == set(EXPECTED_PIVOTS)
    assert set(AssetClass) == set(CLASS_RANGES)


# --- report files ------------------------------------------------------------------------------


def test_an_identical_file_is_reused_not_rewritten(tmp_path: Path) -> None:
    target = tmp_path / "reports" / "qc_R1.json"
    assert _write_report_file(target, "one\n", overwrite=False) == target
    stamp = target.stat().st_mtime_ns
    assert _write_report_file(target, "one\n", overwrite=False) == target
    assert target.stat().st_mtime_ns == stamp
    assert _write_report_file(target, "one\n", overwrite=True) == target


def test_a_different_file_is_kept_unless_overwrite(tmp_path: Path) -> None:
    target = tmp_path / "qc_R1.md"
    target.write_text("hand edited\n")
    second = _write_report_file(target, "generated\n", overwrite=False)
    assert second != target and second.read_text() == "generated\n"
    assert target.read_text() == "hand edited\n", "the original must survive"
    assert _write_report_file(target, "generated\n", overwrite=True) == target
    assert target.read_text() == "generated\n"


def test_overwrite_is_required_by_the_atomic_writer_itself(tmp_path: Path) -> None:
    from forge_studio.security.paths import atomic_write_text

    target = tmp_path / "x.md"
    target.write_text("a")
    with pytest.raises(FileExists):
        atomic_write_text(target, "b")


def record(path: Path, sha: str, **kw: Any) -> ExportRecord:
    return ExportRecord(
        id=kw.get("id", "E1"), asset_id="A", project_id="P", path=str(path), format="glb",
        size_bytes=kw.get("size", 4), sha256=sha, roundtrip=kw.get("roundtrip"), created_at=NOW,
    )  # fmt: skip


def test_export_facts_report_what_the_disk_says(tmp_path: Path) -> None:
    policy = PathPolicy([tmp_path])
    ok = tmp_path / "ok.glb"
    ok.write_bytes(b"glTF")
    changed = tmp_path / "changed.glb"
    changed.write_bytes(b"glTF-edited")
    facts = _export_facts(
        policy,
        [
            record(ok, sha256_file(ok), id="ok", roundtrip={"verified": True, "ok": True}),
            record(changed, "0" * 64, id="changed"),
            record(tmp_path / "gone.glb", "ab", id="gone"),
        ],
    )
    by_id = {f.id: f for f in facts}
    assert by_id["ok"].exists and by_id["ok"].current_sha256 == sha256_file(ok)
    assert by_id["ok"].size_bytes == 4 and by_id["ok"].roundtrip == {"verified": True, "ok": True}
    assert by_id["changed"].current_sha256 != by_id["changed"].sha256
    assert by_id["gone"].exists is False and by_id["gone"].current_sha256 is None


def test_a_recorded_path_outside_the_allowed_roots_is_not_read(tmp_path: Path) -> None:
    allowed = tmp_path / "home"
    allowed.mkdir()
    outside = tmp_path / "elsewhere.glb"
    outside.write_bytes(b"glTF")
    [fact] = _export_facts(PathPolicy([allowed]), [record(outside, "ab")])
    assert fact.current_sha256 is None, "the file must not be opened"
    assert fact.exists is True, "no claim is made about a file the policy hides"
    assert fact.size_bytes == 4, "the recorded size stands in, so no 'empty file' claim is made"
