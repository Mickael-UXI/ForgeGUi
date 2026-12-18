"""Snapshots, restore and undo against a real Blender."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from forge_studio.context import AppContext
from forge_studio.models.snapshots import SnapshotKind
from tests.conftest import make_settings
from tests.helpers import call

pytestmark = pytest.mark.blender


async def _names(app: AppContext) -> list[str]:
    scene = await call(app, "forge_inspect_scene")
    return sorted(o.name for o in scene.data.objects)


async def _cube(app: AppContext, name: str) -> None:
    result = await call(app, "forge_create_3d_object", primitive="cube", name=name)
    assert result.ok, result.summary


async def test_restore_by_name_brings_back_deleted_objects_and_can_be_redone(
    app: AppContext,
) -> None:
    await _cube(app, "Keep")
    await _cube(app, "Doomed")
    snap = await call(app, "forge_snapshot", name="Before-Delete", note="two cubes")
    assert snap.ok, snap.summary
    assert snap.data.snapshot.objects == 2 and snap.data.snapshot.kind is SnapshotKind.manual

    assert (await call(app, "forge_delete_object", names=["Doomed"])).ok
    assert await _names(app) == ["Keep"]

    restored = await call(app, "forge_restore_snapshot", snapshot="before-delete")  # case-blind
    assert restored.ok, restored.summary
    assert await _names(app) == ["Doomed", "Keep"]
    assert restored.data.previous_snapshot is not None

    # the bookmark taken before the restore is the redo path
    redo = await call(app, "forge_restore_snapshot", snapshot=restored.data.previous_snapshot.id)
    assert redo.ok and await _names(app) == ["Keep"]


async def test_snapshot_errors_are_specific(app: AppContext) -> None:
    await _cube(app, "A")
    assert (await call(app, "forge_snapshot", name="one")).ok
    duplicate = await call(app, "forge_snapshot", name="ONE")
    assert not duplicate.ok and duplicate.error.code == "VALIDATION_ERROR"
    missing = await call(app, "forge_restore_snapshot", snapshot="nope")
    assert not missing.ok and missing.error.code == "SNAPSHOT_NOT_FOUND"
    assert "one" in str(missing.error.details["available"])


async def test_listing_filters_and_orders_newest_first(app: AppContext) -> None:
    await _cube(app, "A")
    await call(app, "forge_snapshot", name="first")
    async with app.snapshots.guard("some-tool"):
        pass
    await call(app, "forge_snapshot", name="second")
    everything = await call(app, "forge_list_snapshots")
    assert [s.name for s in everything.data.snapshots] == ["second", "auto: some-tool", "first"]
    manual = await call(app, "forge_list_snapshots", kind="manual")
    assert [s.name for s in manual.data.snapshots] == ["second", "first"]
    assert everything.data.total == 3


async def test_undo_walks_back_through_edits_and_failed_edits_leave_no_undo_point(
    app: AppContext,
) -> None:
    await _cube(app, "Base")
    async with app.snapshots.guard("edit-one"):
        await _cube(app, "AddedByEditOne")
    async with app.snapshots.guard("edit-two"):
        await _cube(app, "AddedByEditTwo")

    class Boom(Exception):
        pass

    with pytest.raises(Boom):
        async with app.snapshots.guard("failing-edit"):
            raise Boom
    listed = await call(app, "forge_list_snapshots", kind="auto")
    assert "auto: failing-edit" not in [s.name for s in listed.data.snapshots]

    first = await call(app, "forge_undo")
    assert first.ok and first.data.undone == "edit-two"
    assert await _names(app) == ["AddedByEditOne", "Base"]
    second = await call(app, "forge_undo")
    assert second.ok and second.data.undone == "edit-one"
    assert await _names(app) == ["Base"]
    third = await call(app, "forge_undo")
    assert not third.ok and third.error.code == "SNAPSHOT_NOT_FOUND"

    # redo: the bookmark saved by the last undo holds the scene as it was before it
    assert second.data.previous_snapshot is not None
    assert (await call(app, "forge_restore_snapshot", snapshot=second.data.previous_snapshot.id)).ok
    assert await _names(app) == ["AddedByEditOne", "Base"]


async def test_damaged_snapshot_is_refused_and_live_scene_untouched(app: AppContext) -> None:
    await _cube(app, "Precious")
    snap = await call(app, "forge_snapshot", name="good")
    path = Path(snap.data.snapshot.path)
    path.write_bytes(path.read_bytes() + b"tampered")
    await _cube(app, "Later")
    result = await call(app, "forge_restore_snapshot", snapshot="good")
    assert not result.ok and result.error.code == "SNAPSHOT_CORRUPT"
    assert await _names(app) == ["Later", "Precious"]


async def test_restore_never_loads_a_file_that_is_not_the_snapshots_own(
    app: AppContext, tmp_path: Path
) -> None:
    """meta.json is data on disk: a poisoned path must not turn restore into 'open any file'."""
    await _cube(app, "A")
    snap = await call(app, "forge_snapshot", name="victim")
    foreign = tmp_path / "foreign.blend"
    foreign.write_bytes(Path(snap.data.snapshot.path).read_bytes())
    meta = Path(snap.data.snapshot.path).with_name("meta.json")
    raw = json.loads(meta.read_text())
    raw["path"] = str(foreign)
    meta.write_text(json.dumps(raw))
    result = await call(app, "forge_restore_snapshot", snapshot="victim")
    assert not result.ok and result.error.code == "SNAPSHOT_NOT_FOUND"


async def test_auto_snapshots_are_pruned_and_named_ones_are_limited(
    forge_home: Path, launcher: str
) -> None:
    settings = make_settings(
        forge_home, launcher, projects={"auto_snapshot_retention": 2, "max_snapshots": 2}
    )
    context = AppContext(settings)
    try:
        await _cube(context, "A")
        for index in range(4):
            async with context.snapshots.guard(f"edit-{index}"):
                pass
        autos = await call(context, "forge_list_snapshots", kind="auto")
        assert [s.reason for s in autos.data.snapshots] == ["edit-3", "edit-2"]
        folders = list((forge_home / "projects" / "scratch" / "snapshots").iterdir())
        assert len(folders) == 2, "pruned snapshots must be deleted from disk, not just hidden"

        assert (await call(context, "forge_snapshot", name="s1")).ok
        assert (await call(context, "forge_snapshot", name="s2")).ok
        third = await call(context, "forge_snapshot", name="s3")
        assert not third.ok and third.error.code == "LIMIT_EXCEEDED"
    finally:
        await context.aclose()


async def test_snapshot_requires_no_prior_project_and_creates_scratch(app: AppContext) -> None:
    result = await call(app, "forge_snapshot")
    assert result.ok and result.data.project == "scratch"
    assert result.data.snapshot.name.startswith("snapshot-")
