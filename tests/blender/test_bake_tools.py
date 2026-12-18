"""forge_bake_textures against a real Blender over the worker protocol (both launchers).

Map contents are checked in test_bake_inprocess.py; this file covers what the tool layer adds:
the project folder and its numbering, job handling, dry runs, error codes, limits, that the scene
and undo history stay untouched, and that a baked map can be fed straight back to a material.
"""

from __future__ import annotations

import asyncio
import hashlib
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from forge_studio.context import AppContext
from tests.conftest import make_settings
from tests.helpers import call, png_size

pytestmark = pytest.mark.blender


async def crate(app: AppContext, name: str = "Crate") -> None:
    made = await call(
        app, "forge_create_3d_object", primitive="cube", name=name, dimensions=[1, 1, 1]
    )
    assert made.ok, made.summary
    unwrapped = await call(
        app, "forge_generate_uv", objects=[name], texture_size=256, margin_px=4, overwrite=True
    )
    assert unwrapped.ok, unwrapped.summary
    paint = await call(
        app, "forge_create_pbr_material", name="Paint", base_color="#CC3319", metallic=0.9,
        roughness=0.3,
    )  # fmt: skip
    assert paint.ok, paint.summary
    assert (await call(app, "forge_apply_material", objects=[name], material="Paint")).ok


async def sphere_pair(app: AppContext) -> None:
    for name, segments, rings, smooth in (("Low", 12, 6, False), ("High", 64, 32, True)):
        made = await call(
            app, "forge_create_3d_object", primitive="uv_sphere", name=name,
            dimensions=[1, 1, 1], segments=segments, rings=rings, smooth=smooth,
        )  # fmt: skip
        assert made.ok, made.summary
    assert (
        await call(
            app, "forge_generate_uv", objects=["Low"], texture_size=256, margin_px=4, overwrite=True
        )
    ).ok


def sha(path: str) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def maps_by_name(result: Any) -> dict[str, Any]:
    return {m.map: m for m in result.data.maps}


async def bake(app: AppContext, **kw: Any) -> Any:
    kw.setdefault("object", "Crate")
    kw.setdefault("maps", ["diffuse"])
    kw.setdefault("resolution", 128)
    kw.setdefault("samples", 4)
    return await call(app, "forge_bake_textures", **kw)


# --- the happy path ---------------------------------------------------------------------------


async def test_maps_are_measured_files_in_a_fresh_numbered_folder(app: AppContext) -> None:
    project = await call(app, "forge_create_project", name="Bakery")
    await crate(app)
    maps = ["diffuse", "normal", "ao", "roughness", "metallic"]
    first = await bake(app, maps=maps)
    assert first.ok, first.summary
    assert first.job_id and len(first.artifacts) == len(maps)
    folder = Path(first.data.directory)
    assert folder == Path(project.data.directory) / "textures" / "baked" / "Crate"
    assert sorted(p.name for p in folder.iterdir()) == sorted(f"Crate_{m}.png" for m in maps)
    got = maps_by_name(first)
    assert got["diffuse"].stats["mean_rgb"] == pytest.approx((0.8, 0.2, 0.1), abs=0.02)
    assert got["roughness"].stats["mean_rgb"][0] == pytest.approx(0.3, abs=0.02)
    assert got["metallic"].stats["mean_rgb"][0] == pytest.approx(0.9, abs=0.02)
    assert got["normal"].stats["mean_rgb"] == pytest.approx((0.5, 0.5, 1.0), abs=0.02)
    assert got["diffuse"].color_space == "sRGB" and got["normal"].color_space == "Non-Color"
    for entry in got.values():
        assert png_size(Path(entry.path)) == (128, 128)
        assert sha(entry.path) == entry.sha256
    before = {m.map: sha(m.path) for m in first.data.maps}

    second = await bake(app, maps=maps)
    assert second.ok and Path(second.data.directory).name == "Crate_v002"
    assert {m.map: sha(m.path) for m in first.data.maps} == before, "the first bake is untouched"
    assert second.data.directory != first.data.directory


async def test_name_chooses_the_folder_and_cannot_escape_the_project(app: AppContext) -> None:
    project = await call(app, "forge_create_project", name="Names")
    await crate(app)
    named = await bake(app, name="hero_prop")
    assert Path(named.data.directory).name == "hero_prop"
    assert (Path(named.data.directory) / "hero_prop_diffuse.png").is_file()
    sneaky = await bake(app, name="../../../escape")
    assert sneaky.ok
    root = Path(project.data.directory).resolve()
    assert Path(sneaky.data.directory).resolve().is_relative_to(root / "textures" / "baked")
    assert not list(root.parent.glob("escape*"))


@pytest.mark.parametrize("fmt", ["png", "tga", "exr"])
async def test_formats_are_written_with_the_right_extension(app: AppContext, fmt: str) -> None:
    await crate(app)
    result = await bake(app, maps=["ao"], format=fmt)
    assert result.ok, result.summary
    [entry] = result.data.maps
    assert entry.path.endswith("." + fmt) and Path(entry.path).stat().st_size > 0
    assert entry.format == fmt and entry.stats["measured"] is True


async def test_a_high_poly_source_adds_normal_detail(app: AppContext) -> None:
    await sphere_pair(app)
    flat = await bake(app, object="Low", maps=["normal"], resolution=256, name="flat")
    detailed = await bake(
        app, object="Low", sources=["High"], maps=["normal"], resolution=256, name="detail"
    )
    assert flat.ok and detailed.ok, (flat.summary, detailed.summary)
    assert max(maps_by_name(flat)["normal"].stats["std_rgb"]) < 0.005
    assert max(maps_by_name(detailed)["normal"].stats["std_rgb"][:2]) > 0.02
    assert detailed.data.sources == ["High"] and detailed.data.cage_extrusion_m > 0


async def test_the_scene_materials_and_undo_history_are_untouched(app: AppContext) -> None:
    await crate(app)
    scene = await call(app, "forge_inspect_scene")
    materials = await call(app, "forge_inspect_material", all_materials=True)
    snapshots = await call(app, "forge_list_snapshots")
    result = await bake(app, maps=["diffuse", "metallic", "roughness", "curvature", "ao"])
    assert result.ok, result.summary
    assert (await call(app, "forge_inspect_scene")).data.totals == scene.data.totals
    after = await call(app, "forge_inspect_material", all_materials=True)
    assert [(m.name, m.fingerprint, m.users) for m in after.data.materials] == [
        (m.name, m.fingerprint, m.users) for m in materials.data.materials
    ]
    assert (await call(app, "forge_list_snapshots")).data.total == snapshots.data.total


async def test_a_baked_map_goes_straight_back_into_a_material(app: AppContext) -> None:
    await crate(app)
    baked = await bake(app, maps=["normal", "ao"])
    normal = maps_by_name(baked)["normal"].path
    wired = await call(app, "forge_assign_texture", material="Paint", slot="normal", path=normal)
    assert wired.ok, wired.summary
    assert wired.data.wired.color_space == "Non-Color"
    assert wired.data.wired.size_px == [128, 128]


# --- jobs and dry runs ------------------------------------------------------------------------


async def test_a_bake_can_run_in_the_background(app: AppContext) -> None:
    await crate(app)
    started = await bake(app, maps=["diffuse", "ao"], wait=False)
    assert started.ok and started.job_id
    status = None
    for _ in range(300):
        status = await call(app, "forge_get_job_status", job_id=started.job_id)
        if status.data.job.state.terminal:
            break
        await asyncio.sleep(0.1)
    assert status is not None and status.data.job.state.value == "succeeded"
    assert len(status.data.job.artifacts) == 2


async def test_dry_run_plans_and_warns_without_writing(app: AppContext) -> None:
    project = await call(app, "forge_create_project", name="Dry")
    await crate(app)
    result = await bake(app, maps=["diffuse", "curvature"], dry_run=True)
    assert result.ok and result.data.dry_run is True and result.job_id is None
    assert [m.map for m in result.data.maps] == ["diffuse", "curvature"]
    assert all(m.bake_type == "EMIT" and m.uses_emission_trick for m in result.data.maps)
    assert "nothing was written" in result.summary
    assert result.data.uv_checks["islands"] >= 1
    assert not (Path(project.data.directory) / "textures" / "baked").exists()


async def test_uv_problems_arrive_as_warnings(app: AppContext) -> None:
    await call(app, "forge_create_project", name="Tight")
    await crate(app)
    assert (
        await call(
            app, "forge_generate_uv", objects=["Crate"], texture_size=256, margin_px=0,
            overwrite=True, pack=True,
        )
    ).ok  # fmt: skip
    result = await bake(app, margin_px=32, dry_run=True)
    assert result.ok
    assert any("margin" in w for w in result.warnings), result.warnings


# --- failures --------------------------------------------------------------------------------


async def test_failures_carry_stable_codes_and_leave_nothing_behind(app: AppContext) -> None:
    project = await call(app, "forge_create_project", name="Errors")
    await crate(app)
    missing = await bake(app, object="Nope")
    assert not missing.ok and missing.error.code == "OBJECT_NOT_FOUND"
    assert (await call(app, "forge_create_3d_object", primitive="cube", name="Bare")).ok
    assert (
        await call(app, "forge_manage_uv_textures", object="Bare", action="remove", name="UVMap")
    ).ok
    no_uv = await bake(app, object="Bare")
    assert not no_uv.ok and no_uv.error.code == "UV_MISSING"
    assert "forge_generate_uv" in (no_uv.error.hint or "")
    own_source = await bake(app, sources=["Crate"])
    assert not own_source.ok and own_source.error.code == "VALIDATION_ERROR"
    bad_uv = await bake(app, uv_map="Nope")
    assert not bad_uv.ok and bad_uv.error.code == "VALIDATION_ERROR"
    assert "UVMap" in str(bad_uv.error.details)
    assert not (Path(project.data.directory) / "textures" / "baked").exists()


@pytest.mark.parametrize(
    "bad",
    [
        {"maps": []},
        {"maps": ["height"]},
        {"resolution": 64},
        {"resolution": 16384},
        {"format": "jpg"},
        {"samples": 0},
        {"unknown_field": 1},
    ],
)
async def test_invalid_arguments_are_rejected_before_blender_is_involved(
    app: AppContext, bad: dict[str, Any]
) -> None:
    with pytest.raises(ValidationError):
        await call(app, "forge_bake_textures", **{"object": "Crate", "maps": ["ao"], **bad})


async def test_the_configured_resolution_limit_is_enforced(forge_home: Path, launcher: str) -> None:
    context = AppContext(make_settings(forge_home, launcher, limits={"max_texture_px": 256}))
    try:
        await crate(context)
        too_big = await bake(context, resolution=512)
        assert not too_big.ok and too_big.error.code == "LIMIT_EXCEEDED"
        assert (await bake(context, resolution=256)).ok
    finally:
        await context.aclose()
