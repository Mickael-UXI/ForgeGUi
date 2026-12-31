"""Export, render and project persistence against a real Blender (both launchers)."""

from __future__ import annotations

import asyncio
import hashlib
import struct
from pathlib import Path

import anyio
import pytest

from forge_studio.context import AppContext
from tests.conftest import make_settings
from tests.helpers import call, skip_if_the_addon_is_incomplete, tool_names

pytestmark = pytest.mark.blender

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


async def _two_shapes(app: AppContext) -> None:
    await call(app, "forge_create_3d_object", primitive="cube", name="RedCube", color="red")
    await call(
        app,
        "forge_create_3d_object",
        primitive="uv_sphere",
        name="Ball",
        color="blue",
        location=[2, 0, 0.5],
    )


# ---- export -----------------------------------------------------------------------------


@pytest.mark.parametrize("fmt", ["glb", "gltf", "fbx", "obj"])
async def test_export_roundtrip_is_verified(app: AppContext, fmt: str) -> None:
    await _two_shapes(app)
    result = await call(app, "forge_export_asset", format=fmt, name="scene")
    skip_if_the_addon_is_incomplete(result)
    assert result.ok, result.summary
    data = result.data
    assert data.roundtrip.verified and data.roundtrip.ok, data.roundtrip
    checks = {c.name: c for c in data.roundtrip.checks}
    assert checks["triangles"].actual == checks["triangles"].expected == 972
    assert checks["dimensions_m"].ok
    assert data.exported["mesh_objects"] == 2 and data.exported["tris"] == 972
    main = Path(data.files[0].path)
    assert main.is_file() and main.stat().st_size == data.files[0].size_bytes > 0
    assert hashlib.sha256(main.read_bytes()).hexdigest() == data.files[0].sha256
    assert f"/assets/{data.asset.id}/exports/" in main.as_posix()
    assert "verified by re-import" in result.summary
    assert set(result.next_steps) <= tool_names()


async def test_glb_file_is_a_real_glb(app: AppContext) -> None:
    await _two_shapes(app)
    result = await call(app, "forge_export_asset", format="glb")
    blob = Path(result.data.files[0].path).read_bytes()
    magic, version, length = struct.unpack("<4sII", blob[:12])
    assert magic == b"glTF" and version == 2 and length == len(blob)


async def test_stl_is_exported_or_cleanly_refused_by_version(app: AppContext) -> None:
    await _two_shapes(app)
    result = await call(app, "forge_export_asset", format="stl")
    if result.ok:
        assert result.data.roundtrip.ok
        names = {c.name for c in result.data.roundtrip.checks}
        assert "materials" not in names, "STL has no materials, so it must not be compared"
    else:
        assert result.error.code == "UNSUPPORTED_FORMAT" and "4.2" in result.error.message
        assert (await call(app, "forge_inspect_scene")).ok, (
            "the worker must survive a refused format"
        )


async def test_blend_export(app: AppContext) -> None:
    await _two_shapes(app)
    result = await call(app, "forge_export_asset", format="blend", verify=False)
    assert result.ok, result.summary
    assert (
        Path(result.data.files[0].path).read_bytes()[:7] in {b"BLENDER"}
        or result.data.files[0].size_bytes > 0
    )


async def test_exports_never_overwrite_unless_asked(app: AppContext) -> None:
    await _two_shapes(app)
    first = await call(app, "forge_export_asset", format="glb", name="car")
    second = await call(app, "forge_export_asset", format="glb", name="car")
    assert Path(first.data.files[0].path).name == "car.glb"
    assert Path(second.data.files[0].path).name == "car_v002.glb"
    assert first.data.asset.id == second.data.asset.id, "same name = same asset, new export"
    first_hash = first.data.files[0].sha256
    assert hashlib.sha256(Path(first.data.files[0].path).read_bytes()).hexdigest() == first_hash

    await call(app, "forge_transform_object", names=["Ball"], location=[5, 0, 0])
    replaced = await call(app, "forge_export_asset", format="glb", name="car", overwrite=True)
    assert Path(replaced.data.files[0].path).name == "car.glb"
    assert replaced.data.files[0].sha256 != first_hash, "overwrite=true really replaced the file"

    asset = await call(app, "forge_get_asset", asset_id=first.data.asset.id)
    assert asset.ok and len(asset.data.exports) == 3


async def test_export_subset_and_errors(app: AppContext) -> None:
    await _two_shapes(app)
    subset = await call(
        app, "forge_export_asset", format="glb", objects=["RedCube"], name="just_cube"
    )
    assert subset.ok and subset.data.exported["tris"] == 12 and subset.data.objects == ["RedCube"]
    missing = await call(app, "forge_export_asset", format="glb", objects=["Nope"])
    assert not missing.ok and missing.error.code == "OBJECT_NOT_FOUND"


async def test_empty_scene_cannot_be_exported(app: AppContext) -> None:
    result = await call(app, "forge_export_asset", format="glb")
    assert not result.ok and result.error.code == "VALIDATION_ERROR"
    assert "nothing to export" in result.error.message.lower()
    assert (await call(app, "forge_list_assets")).data.assets == [], "no phantom asset on failure"


async def test_export_as_job_without_waiting(app: AppContext) -> None:
    await _two_shapes(app)
    started = await call(app, "forge_export_asset", format="glb", wait=False)
    assert started.ok and started.job_id
    for _ in range(100):
        status = await call(app, "forge_get_job_status", job_id=started.job_id)
        if status.data.job.state.terminal:
            break
        await asyncio.sleep(0.1)
    job = status.data.job
    assert job.state.value == "succeeded" and job.progress == 1.0
    assert job.artifacts and job.artifacts[0].sha256
    listed = await call(app, "forge_list_jobs", state="succeeded")
    assert started.job_id in [j.id for j in listed.data.jobs]


async def test_exported_files_stay_inside_the_project(app: AppContext) -> None:
    await _two_shapes(app)
    result = await call(app, "forge_export_asset", format="glb", name="../../escape")
    assert result.ok
    path = Path(result.data.files[0].path).resolve()
    assert path.is_relative_to(app.home.resolve()), "a hostile asset name must not leave FORGE_HOME"
    assert ".." not in path.name


# ---- render -----------------------------------------------------------------------------


async def test_render_preview_is_a_real_nonblank_png(app: AppContext) -> None:
    await _two_shapes(app)
    before = await call(app, "forge_inspect_scene")
    result = await call(app, "forge_render_preview", width=160, height=120)
    assert result.ok, result.summary
    data = result.data
    assert Path(data.path).read_bytes()[:8] == PNG_SIGNATURE
    assert (data.image.width, data.image.height) == (160, 120)
    assert data.image.nonblank is True and data.image.rgb_stddev > 0.005
    assert data.engine == "cycles_cpu"
    assert set(data.framed_objects) == {"RedCube", "Ball"}
    assert result.artifacts and result.artifacts[0].path == data.path and result.job_id
    after = await call(app, "forge_inspect_scene")
    assert [o.name for o in after.data.objects] == [o.name for o in before.data.objects], (
        "the preview camera and lights must not stay in the user's scene"
    )
    assert after.data.totals == before.data.totals


async def test_render_files_are_versioned_and_views_differ(app: AppContext) -> None:
    await call(
        app,
        "forge_create_3d_object",
        primitive="cube",
        name="Box",
        dimensions=[1, 2, 3],
        color="orange",
    )
    iso = await call(app, "forge_render_preview", width=96, height=96, view="iso")
    again = await call(app, "forge_render_preview", width=96, height=96, view="iso")
    top = await call(app, "forge_render_preview", width=96, height=96, view="top")
    assert (
        Path(iso.data.path).name == "preview.png"
        and Path(again.data.path).name == "preview_v002.png"
    )
    digest = lambda r: hashlib.sha256(Path(r.data.path).read_bytes()).hexdigest()  # noqa: E731
    assert digest(iso) != digest(top), "a different camera direction must give a different image"


async def test_render_frames_only_the_requested_objects(app: AppContext) -> None:
    await _two_shapes(app)
    result = await call(app, "forge_render_preview", width=96, height=96, objects=["Ball"])
    assert result.ok and result.data.framed_objects == ["Ball"]
    bad = await call(app, "forge_render_preview", objects=["Nope"])
    assert not bad.ok and bad.error.code == "OBJECT_NOT_FOUND"


async def test_transparent_render_has_partial_coverage(app: AppContext) -> None:
    await call(app, "forge_create_3d_object", primitive="uv_sphere", color="red")
    result = await call(app, "forge_render_preview", width=96, height=96, transparent=True)
    assert result.ok
    assert 0.02 < result.data.image.coverage < 0.98, "object visible, background transparent"


async def test_render_of_an_empty_scene_fails_clearly(app: AppContext) -> None:
    result = await call(app, "forge_render_preview")
    assert not result.ok and "no geometry" in result.error.message


async def test_render_limits(forge_home: Path, launcher: str) -> None:
    app = AppContext(
        make_settings(forge_home, launcher, limits={"max_render_px": 256, "max_render_samples": 8})
    )
    try:
        await call(app, "forge_create_3d_object", primitive="cube")
        big = await call(app, "forge_render_preview", width=512, height=64)
        assert not big.ok and big.error.code == "LIMIT_EXCEEDED"
        noisy = await call(app, "forge_render_preview", width=64, height=64, samples=64)
        assert not noisy.ok and noisy.error.code == "LIMIT_EXCEEDED"
    finally:
        await app.aclose()


async def test_cancelling_a_render_stops_it_and_the_server_keeps_working(app: AppContext) -> None:
    await _two_shapes(app)
    started = await call(
        app, "forge_render_preview", width=2048, height=2048, samples=512, wait=False
    )
    assert started.ok and started.job_id
    await asyncio.sleep(1.0)
    cancelled = await call(app, "forge_cancel_job", job_id=started.job_id)
    assert cancelled.ok and cancelled.data.job.state.value == "cancelled"
    # the worker was interrupted/restarted; the scene must be intact and tools must work again
    scene = await call(app, "forge_inspect_scene")
    assert scene.ok and scene.data.totals.objects == 2
    quick = await call(app, "forge_render_preview", width=64, height=64)
    assert quick.ok and quick.data.image.nonblank


SLOW = {"width": 2048, "height": 2048, "samples": 4096, "engine": "cycles_cpu"}


async def test_a_job_cancelled_twice_still_frees_the_worker(app: AppContext) -> None:
    """A server that stops cancels a job again that a closed request cancelled already."""
    await _two_shapes(app)
    started = await call(app, "forge_render_preview", wait=False, **SLOW)
    await asyncio.sleep(2.0)
    first = asyncio.create_task(app.jobs.cancel(started.job_id))
    await asyncio.sleep(0.2)
    await app.jobs.shutdown()
    await first
    scene = await asyncio.wait_for(call(app, "forge_inspect_scene"), 30)
    assert scene.ok and scene.data.totals.objects == 2


async def test_a_command_in_a_cancelled_scope_still_frees_the_worker(app: AppContext) -> None:
    """The SDK cancels a request with an anyio scope, which cancels every later await too."""
    await _two_shapes(app)
    project, _ = await app.projects.ensure_active()
    path = app.projects.manager.render_path(project, "slow")
    await app.projects.flush_autosave()  # as every long job does before its command
    payload = {"path": str(path), "view": "iso", "objects": None, "transparent": False, **SLOW}
    with anyio.move_on_after(2.0) as scope:
        await app.backend.execute("render.preview", payload, timeout_s=600)
    assert scope.cancelled_caught
    scene = await asyncio.wait_for(call(app, "forge_inspect_scene"), 30)
    assert scene.ok and scene.data.totals.objects == 2


async def test_a_slow_render_hands_back_a_running_job_to_poll(app: AppContext) -> None:
    """wait=true only waits up to timeout_s; a longer job is returned as 'running', not as an error."""
    await _two_shapes(app)
    result = await call(
        app, "forge_render_preview", width=2048, height=2048, samples=1024, timeout_s=1
    )
    assert result.ok and result.job_id and "running" in result.summary
    assert result.next_steps[:2] == ["forge_get_job_status", "forge_cancel_job"]
    status = await call(app, "forge_get_job_status", job_id=result.job_id)
    assert status.data.job.state.value == "running"
    cancelled = await call(app, "forge_cancel_job", job_id=result.job_id)
    assert cancelled.data.job.state.value == "cancelled"
    assert (await call(app, "forge_inspect_scene")).ok, "the worker is usable again after the kill"


# ---- projects ---------------------------------------------------------------------------


async def test_project_save_and_reopen_in_a_new_process(forge_home: Path, launcher: str) -> None:
    first = AppContext(make_settings(forge_home, launcher))
    try:
        created = await call(first, "forge_create_project", name="Sci-fi Props", description="demo")
        assert created.ok and created.data.project.slug == "sci-fi-props"
        await _two_shapes(first)
        exported = await call(first, "forge_export_asset", format="glb", name="pair")
        assert exported.ok
        job_id = exported.job_id
        saved = await call(first, "forge_save_project")
        assert saved.ok and Path(saved.data.blend_file).is_file()
        assert (Path(created.data.directory) / "project.json").is_file()
    finally:
        await first.aclose()

    second = AppContext(make_settings(forge_home, launcher))  # simulates a server restart
    try:
        listed = await call(second, "forge_list_projects")
        assert [p.slug for p in listed.data.projects] == ["sci-fi-props"]
        opened = await call(second, "forge_open_project", project="sci-fi-props")
        assert opened.ok and opened.data.objects_in_scene == 2
        scene = await call(second, "forge_inspect_scene")
        assert {o.name for o in scene.data.objects} == {"RedCube", "Ball"}
        assert scene.data.project == "sci-fi-props"
        old_job = await call(second, "forge_get_job_status", job_id=job_id)
        assert old_job.ok and old_job.data.job.state.value == "succeeded", (
            "job history is persistent"
        )
        assets = await call(second, "forge_list_assets")
        assert [a.name for a in assets.data.assets] == ["pair"]
    finally:
        await second.aclose()


async def test_saves_are_versioned_and_never_destroy_the_previous_file(app: AppContext) -> None:
    await call(app, "forge_create_project", name="p")
    await call(app, "forge_create_3d_object", primitive="cube")
    one = await call(app, "forge_save_project")
    two = await call(app, "forge_save_project")
    assert (
        Path(one.data.blend_file).name == "main.blend"
        and Path(two.data.blend_file).name == "main_v002.blend"
    )
    assert Path(one.data.blend_file).is_file() and Path(two.data.blend_file).is_file()


async def test_duplicate_and_unknown_projects(app: AppContext) -> None:
    assert (await call(app, "forge_create_project", name="Demo")).ok
    dup = await call(app, "forge_create_project", name="demo")
    assert not dup.ok and dup.error.code == "PROJECT_EXISTS"
    missing = await call(app, "forge_open_project", project="ghost")
    assert not missing.ok and missing.error.code == "PROJECT_NOT_FOUND"
    assert (
        await call(app, "forge_get_asset", asset_id="01ZZZZZZZZZZZZZZZZZZZZZZZZ")
    ).error.code == "ASSET_NOT_FOUND"


async def test_switching_projects_backs_up_unsaved_work(app: AppContext) -> None:
    a = await call(app, "forge_create_project", name="A")
    await call(app, "forge_create_3d_object", primitive="cube", name="Unsaved")
    await call(app, "forge_create_project", name="B")  # leaves A with unsaved changes
    backups = list((Path(a.data.directory) / "backups").rglob("*.blend"))
    assert backups, "unsaved work must be backed up when switching away"
    fresh = await call(app, "forge_inspect_scene")
    assert fresh.data.totals.objects == 0, "a new project starts with an empty scene"


async def names(app: AppContext) -> list[str]:
    return sorted(o.name for o in (await call(app, "forge_inspect_scene")).data.objects)


async def test_unsaved_work_is_there_again_when_its_project_is_opened(app: AppContext) -> None:
    await call(app, "forge_create_project", name="A")
    await call(app, "forge_create_3d_object", primitive="cube", name="Saved")
    await call(app, "forge_save_project")
    await call(app, "forge_create_3d_object", primitive="cube", name="Later")
    await call(app, "forge_create_project", name="B")
    back = await call(app, "forge_open_project", project="A")
    assert await names(app) == ["Later", "Saved"]
    assert "not saved" in (back.data.note or "")
    again = await call(app, "forge_open_project", project="A")  # it is open already
    assert await names(app) == ["Later", "Saved"]
    assert "not saved" in (again.data.note or "")
    await call(app, "forge_save_project")
    assert (await call(app, "forge_open_project", project="A")).data.note is None


async def test_unsaved_work_survives_the_end_of_the_app(forge_home: Path, launcher: str) -> None:
    first = AppContext(make_settings(forge_home, launcher))
    try:
        await call(first, "forge_create_project", name="A")
        for name in ("One", "Two"):  # the second one comes too soon for the autosave
            await call(first, "forge_create_3d_object", primitive="cube", name=name)
    finally:
        await first.aclose()
    second = AppContext(make_settings(forge_home, launcher))
    try:
        await call(second, "forge_open_project", project="A")
        assert await names(second) == ["One", "Two"]
    finally:
        await second.aclose()


async def test_after_a_crash_the_newest_file_counts(app: AppContext) -> None:
    await call(app, "forge_create_project", name="A")
    for name in ("One", "Two"):
        await call(app, "forge_create_3d_object", primitive="cube", name=name)
    await call(app, "forge_save_project")  # newer than the last autosave
    app.backend.kill_for_test()  # type: ignore[attr-defined]
    await asyncio.sleep(0.5)
    assert await names(app) == ["One", "Two"]


async def test_modelling_without_a_project_creates_a_scratch_project(app: AppContext) -> None:
    result = await call(app, "forge_create_3d_object", primitive="cube")
    assert result.ok and result.data.project == "scratch"
    assert any("scratch" in w for w in result.warnings)
    again = await call(app, "forge_create_3d_object", primitive="cube")
    assert not again.warnings, "the notice appears only once"


async def test_the_gate_scenario_end_to_end(app: AppContext) -> None:
    """'A red cube and a sphere, render a preview, export GLB' (Phase 1 gate)."""
    assert (await call(app, "forge_create_project", name="Gate")).ok
    await _two_shapes(app)
    preview = await call(app, "forge_render_preview", width=256, height=192)
    export = await call(app, "forge_export_asset", format="glb", name="red_cube_and_sphere")
    assert preview.ok and preview.data.image.nonblank
    assert export.ok and export.data.roundtrip.ok and export.data.exported["tris"] == 972
    assets = await call(app, "forge_list_assets")
    assert [a.name for a in assets.data.assets] == ["red_cube_and_sphere"]
    jobs = await call(app, "forge_list_jobs")
    assert {j.tool for j in jobs.data.jobs} == {"forge_render_preview", "forge_export_asset"}
