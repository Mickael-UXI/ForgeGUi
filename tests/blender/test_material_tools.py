"""Material tools against a real Blender over the worker protocol (both launchers).

Graph-level details are checked in test_material_inprocess.py; this file covers what only the
tool layer adds: input validation, the path policy, error codes, snapshots and undo, the preview
job, and the library on disk (persistence, integrity checks and tampered entries).
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import shutil
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from forge_studio.context import AppContext
from tests.conftest import make_settings
from tests.helpers import call, png_size, write_png

pytestmark = pytest.mark.blender


@pytest.fixture
def tex(forge_home: Path) -> Path:
    """A folder inside FORGE_HOME, the only place (besides import dirs) textures may come from."""
    return forge_home / "tex"


async def make_box(app: AppContext, name: str = "Box") -> None:
    result = await call(
        app, "forge_create_3d_object", primitive="cube", name=name, dimensions=[1, 1, 1]
    )
    assert result.ok, result.summary


async def materials(app: AppContext) -> dict[str, Any]:
    result = await call(app, "forge_inspect_material", all_materials=True)
    assert result.ok, result.summary
    return {m.name: m for m in result.data.materials}


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


# --- creation ---------------------------------------------------------------------------------


async def test_pbr_values_hex_colours_and_textures(app: AppContext, tex: Path) -> None:
    files = {
        "base_color": str(write_png(tex / "albedo.png", 64, 32)),
        "normal": str(write_png(tex / "normal.png", 64, 32)),
    }
    assert (await call(app, "forge_create_project", name="Mats")).ok
    result = await call(
        app,
        "forge_create_pbr_material",
        name="Plaster",
        base_color="#808080",
        roughness=0.8,
        textures=files,
    )
    assert result.ok and not result.warnings, result.warnings
    assert "2 texture(s)" in result.summary and result.data.replaced is False
    spaces = {w.slot: w.color_space for w in result.data.wired}
    assert spaces == {"base_color": "sRGB", "normal": "Non-Color"}
    p = result.data.material.principled
    assert p is not None and p["roughness"] == 0.8 and p["normal_linked"] is True
    assert p["base_color"][0] == pytest.approx(0.2159, abs=1e-3)  # #80 -> 0.502 sRGB -> linear


async def test_invalid_inputs_say_what_is_wrong_and_the_valid_range(app: AppContext) -> None:
    cases: list[tuple[str, dict[str, Any], str]] = [
        (
            "forge_create_pbr_material",
            {"name": "x", "base_color": [1.5, 0, 0]},
            "less than or equal to 1",
        ),
        ("forge_create_pbr_material", {"name": "x", "base_color": "#12"}, "#RRGGBB"),
        ("forge_create_pbr_material", {"name": "x", "roughness": 2}, "less than or equal to 1"),
        (
            "forge_create_pbr_material",
            {"name": "x", "textures": {"shininess": "/a.png"}},
            "base_color",
        ),
        ("forge_create_pbr_material", {"name": "x", "tiling": [0, 1]}, "greater than 0"),
        ("forge_create_pbr_material", {"name": "", "roughness": 0.5}, "at least 1 character"),
        ("forge_create_pbr_material", {"name": "x", "bogus": 1}, "Extra inputs are not permitted"),
        ("forge_create_procedural_material", {"name": "x", "preset": "marble"}, "wood"),
        (
            "forge_create_procedural_material",
            {"name": "x", "preset": "wood", "seed": -1},
            "greater than or equal to 0",
        ),
        (
            "forge_apply_material",
            {"objects": ["a"], "material": "m", "mode": "faces"},
            "needs a 'selector'",
        ),
        (
            "forge_apply_material",
            {"objects": ["a"], "material": "m", "selector": {"all": True}},
            "only used with mode 'faces'",
        ),
        ("forge_inspect_material", {}, "give materials, objects or all_materials=true"),
        ("forge_set_texture_resolution", {"max_size": 64}, "give materials or objects"),
        (
            "forge_set_texture_resolution",
            {"materials": ["m"], "max_size": 8},
            "greater than or equal to 16",
        ),
        (
            "forge_material_library_save",
            {"material": "m", "library_name": "../evil"},
            "String should match pattern",
        ),
        ("forge_material_library_load", {"library_name": "a/b"}, "String should match pattern"),
        (
            "forge_render_material_preview",
            {"material": "m", "width": 8},
            "greater than or equal to 16",
        ),
    ]
    for tool, args, expected in cases:
        with pytest.raises(ValidationError) as caught:
            await call(app, tool, **args)
        assert expected in str(caught.value), f"{tool} {args}: {caught.value}"


async def test_texture_paths_must_stay_inside_the_allowed_directories(
    app: AppContext, tex: Path, tmp_path: Path
) -> None:
    outside = write_png(tmp_path / "outside" / "secret.png", 8, 8)
    for bad in (str(outside), "relative/path.png", str(tex / ".." / ".." / "x.png")):
        result = await call(
            app, "forge_create_pbr_material", name="M", textures={"base_color": bad}
        )
        assert not result.ok and result.error.code == "PATH_NOT_ALLOWED", bad
    assert await materials(app) == {}, "a refused request must not leave a material behind"
    await call(app, "forge_create_pbr_material", name="M")
    refused = await call(
        app, "forge_assign_texture", material="M", slot="base_color", path=str(outside)
    )
    assert refused.error.code == "PATH_NOT_ALLOWED"


async def test_bad_textures_have_distinct_codes_and_change_nothing(
    app: AppContext, tex: Path
) -> None:
    (tex).mkdir(parents=True)
    odd = tex / "texture.xyz"
    odd.write_text("not an image")
    missing = await call(
        app, "forge_create_pbr_material", name="A", textures={"base_color": str(tex / "gone.png")}
    )
    unsupported = await call(
        app, "forge_create_pbr_material", name="B", textures={"base_color": str(odd)}
    )
    assert missing.error.code == "TEXTURE_NOT_FOUND" and "FORGE_HOME" in (missing.error.hint or "")
    assert unsupported.error.code == "UNSUPPORTED_FORMAT"
    assert "supported" in unsupported.error.details
    assert await materials(app) == {}


async def test_the_configured_texture_limit_is_enforced(
    forge_home: Path, launcher: str, tex: Path
) -> None:
    context = AppContext(make_settings(forge_home, launcher, limits={"max_texture_px": 64}))
    try:
        big = write_png(tex / "big.png", 128, 32)
        result = await call(
            context, "forge_create_pbr_material", name="Big", textures={"base_color": str(big)}
        )
        assert not result.ok and result.error.code == "LIMIT_EXCEEDED"
        assert result.error.details["limit"] == 64
        ok = await call(
            context,
            "forge_create_pbr_material",
            name="Fine",
            textures={"base_color": str(write_png(tex / "ok.png", 64, 64))},
        )
        assert ok.ok
    finally:
        await context.aclose()


async def test_names_that_exist_need_overwrite_and_overwrite_is_undoable(app: AppContext) -> None:
    assert (await call(app, "forge_create_pbr_material", name="Paint", roughness=0.2)).ok
    clash = await call(app, "forge_create_pbr_material", name="Paint")
    assert not clash.ok and clash.error.code == "MATERIAL_EXISTS"
    assert "overwrite=true" in (clash.error.hint or "")
    redo = await call(app, "forge_create_pbr_material", name="Paint", roughness=0.9, overwrite=True)
    assert redo.ok and redo.data.replaced and redo.data.snapshot_id
    assert (await materials(app))["Paint"].principled["roughness"] == 0.9
    assert (await call(app, "forge_undo")).ok
    assert (await materials(app))["Paint"].principled["roughness"] == 0.2


# --- procedural ---------------------------------------------------------------------------------


async def test_all_thirteen_presets_build_and_differ_and_seeds_are_deterministic(
    app: AppContext,
) -> None:
    presets = [
        "metal", "brushed_metal", "painted_metal", "wood", "concrete", "brick", "stone",
        "fabric", "leather", "glass", "plastic", "rust", "scifi_panel",
    ]  # fmt: skip
    prints = {}
    for preset in presets:
        result = await call(
            app, "forge_create_procedural_material", name=f"M_{preset}", preset=preset, seed=7
        )
        assert result.ok, (preset, result.summary)
        assert result.data.parameters["seed"] == 7 and result.data.note
        prints[preset] = result.data.material.fingerprint
    assert len(set(prints.values())) == 13 and all(prints.values())
    same = await call(app, "forge_create_procedural_material", name="again", preset="wood", seed=7)
    other = await call(app, "forge_create_procedural_material", name="other", preset="wood", seed=8)
    assert same.data.material.fingerprint == prints["wood"] != other.data.material.fingerprint
    assert len(await materials(app)) == 13 + 2


async def test_preset_defaults_are_reported_and_overrides_win(app: AppContext) -> None:
    default = await call(app, "forge_create_procedural_material", name="D", preset="brick")
    custom = await call(
        app,
        "forge_create_procedural_material",
        name="C",
        preset="brick",
        color="#FF0000",
        scale=9.0,
        wear=0.0,
    )
    assert default.data.parameters["scale"] == 4.0 and default.data.parameters["wear"] == 0.4
    assert custom.data.parameters["scale"] == 9.0 and custom.data.parameters["wear"] == 0.0
    assert custom.data.parameters["color"] == [1.0, 0.0, 0.0]


# --- apply, undo, assign ----------------------------------------------------------------------------


async def slots(app: AppContext, name: str = "Box") -> list[tuple[str | None, int]]:
    result = await call(app, "forge_inspect_material", objects=[name])
    assert result.ok
    return [(s.material, s.faces) for s in result.data.objects[0].slots]


async def test_apply_modes_through_the_tool_and_undo(app: AppContext) -> None:
    await make_box(app)
    for name in ("Red", "Blue"):
        assert (await call(app, "forge_create_pbr_material", name=name)).ok
    first = await call(app, "forge_apply_material", objects=["Box"], material="Red")
    assert first.ok and first.data.snapshot_id and await slots(app) == [("Red", 6)]
    top = await call(
        app,
        "forge_apply_material",
        objects=["Box"],
        material="Blue",
        mode="faces",
        selector={"normal": [0, 0, 1]},
    )
    assert top.ok and top.data.results[0].faces_assigned == 1
    assert await slots(app) == [("Red", 5), ("Blue", 1)]
    assert (await call(app, "forge_undo")).ok
    assert await slots(app) == [("Red", 6)]
    assert (await call(app, "forge_undo")).ok
    assert await slots(app) == []


async def test_apply_errors_use_stable_codes_and_leave_the_scene_alone(app: AppContext) -> None:
    await make_box(app)
    await call(app, "forge_create_pbr_material", name="M")
    unknown = await call(app, "forge_apply_material", objects=["Box"], material="Nope")
    assert unknown.error.code == "MATERIAL_NOT_FOUND"
    assert "forge_inspect_material" in (unknown.error.hint or "")
    no_object = await call(app, "forge_apply_material", objects=["Ghost"], material="M")
    assert no_object.error.code == "OBJECT_NOT_FOUND"
    bad_slot = await call(
        app, "forge_apply_material", objects=["Box"], material="M", mode="slot", slot_index=3
    )
    assert bad_slot.error.code == "VALIDATION_ERROR" and "out of range" in bad_slot.error.message
    assert await slots(app) == []


async def test_assign_texture_wires_the_slot_and_undo_reverts_it(
    app: AppContext, tex: Path
) -> None:
    await call(app, "forge_create_procedural_material", name="Steel", preset="metal")
    before = (await materials(app))["Steel"].fingerprint
    normal = write_png(tex / "steel_n.png", 32, 32)
    result = await call(
        app,
        "forge_assign_texture",
        material="Steel",
        slot="normal",
        path=str(normal),
        normal_convention="directx",
    )
    assert result.ok and result.data.wired.color_space == "Non-Color"
    texture = result.data.material.textures[0]
    assert texture.linked_to == ["Normal"] and texture.file_exists is True
    assert result.data.material.fingerprint != before
    assert (await call(app, "forge_undo")).ok
    assert (await materials(app))["Steel"].fingerprint == before


async def test_inspect_flags_a_texture_that_disappeared_from_disk(
    app: AppContext, tex: Path
) -> None:
    path = write_png(tex / "a.png", 16, 16)
    await call(app, "forge_create_pbr_material", name="M", textures={"base_color": str(path)})
    path.unlink()
    result = await call(app, "forge_inspect_material", materials=["M"])
    assert result.data.materials[0].textures[0].file_exists is False
    assert "1 missing file(s)" in result.summary


# --- resolution ---------------------------------------------------------------------------------


async def test_resizing_defaults_to_the_project_folder_and_can_be_undone(
    app: AppContext, tex: Path
) -> None:
    project = await call(app, "forge_create_project", name="Res")
    source = write_png(tex / "wall.png", 300, 200)
    before = sha(source)
    await call(app, "forge_create_pbr_material", name="Wall", textures={"base_color": str(source)})
    plan = await call(
        app, "forge_set_texture_resolution", materials=["Wall"], max_size=128, dry_run=True
    )
    assert plan.ok and "Would resize 1 of 1" in plan.summary and plan.data.snapshot_id is None
    done = await call(app, "forge_set_texture_resolution", materials=["Wall"], max_size=128)
    assert done.ok and done.data.snapshot_id
    new = Path(done.data.images[0].path)
    assert new.parent == Path(project.data.directory) / "textures" / "resized"
    assert png_size(new) == (128, 64) and sha(source) == before
    assert (await materials(app))["Wall"].textures[0].size_px == [128, 64]
    assert (await call(app, "forge_undo")).ok
    restored = (await materials(app))["Wall"].textures[0]
    assert restored.size_px == [300, 200] and restored.path == str(source)


async def test_resizing_rejects_directories_outside_the_allowed_roots(
    app: AppContext, tex: Path, tmp_path: Path
) -> None:
    source = write_png(tex / "wall.png", 300, 200)
    await call(app, "forge_create_pbr_material", name="Wall", textures={"base_color": str(source)})
    result = await call(
        app,
        "forge_set_texture_resolution",
        materials=["Wall"],
        max_size=64,
        directory=str(tmp_path / "elsewhere"),
    )
    assert not result.ok and result.error.code == "PATH_NOT_ALLOWED"
    assert not (tmp_path / "elsewhere").exists()


# --- preview -----------------------------------------------------------------------------------


async def test_previews_are_versioned_non_blank_files_inside_the_project(app: AppContext) -> None:
    project = await call(app, "forge_create_project", name="Look")
    for name, preset in (("Brick", "brick"), ("Glass", "glass")):
        await call(app, "forge_create_procedural_material", name=name, preset=preset)
    first = await call(
        app,
        "forge_render_material_preview",
        material="Brick",
        width=96,
        height=96,
        samples=4,
        name="look",
    )
    second = await call(
        app,
        "forge_render_material_preview",
        material="Brick",
        width=96,
        height=96,
        samples=4,
        name="look",
    )
    glass = await call(
        app,
        "forge_render_material_preview",
        material="Glass",
        shape="cube",
        width=96,
        height=96,
        samples=4,
    )
    for result in (first, second, glass):
        assert result.ok, result.summary
        assert result.data.image.nonblank is True and result.job_id and result.artifacts[0].sha256
        assert Path(result.data.path).is_file()
        assert Path(result.data.path).is_relative_to(Path(project.data.directory) / "renders")
        assert png_size(Path(result.data.path)) == (96, 96)
    assert (
        Path(first.data.path).name == "look.png" and Path(second.data.path).name == "look_v002.png"
    )
    assert first.data.image.mean_rgb != glass.data.image.mean_rgb
    assert sha(Path(first.data.path)) != "" and first.data.path != second.data.path


async def test_preview_job_can_be_polled_and_unknown_materials_fail_cleanly(
    app: AppContext,
) -> None:
    await call(app, "forge_create_procedural_material", name="W", preset="wood")
    started = await call(
        app,
        "forge_render_material_preview",
        material="W",
        width=64,
        height=64,
        samples=2,
        wait=False,
    )
    assert started.ok and started.job_id
    for _ in range(200):
        status = await call(app, "forge_get_job_status", job_id=started.job_id)
        if status.data.job.state.terminal:
            break
        await asyncio.sleep(0.1)
    assert status.data.job.state.value == "succeeded" and status.data.job.artifacts
    failed = await call(app, "forge_render_material_preview", material="Nope", width=64, height=64)
    assert not failed.ok and failed.error.code == "MATERIAL_NOT_FOUND"


async def test_a_preview_does_not_change_the_scene(app: AppContext) -> None:
    await make_box(app)
    await call(app, "forge_create_procedural_material", name="W", preset="wood")
    before = await call(app, "forge_inspect_scene")
    assert (
        await call(
            app, "forge_render_material_preview", material="W", width=48, height=48, samples=2
        )
    ).ok
    after = await call(app, "forge_inspect_scene")
    assert after.data.totals == before.data.totals
    assert [o.name for o in after.data.objects] == ["Box"]


# --- library ------------------------------------------------------------------------------------


async def crate(app: AppContext, tex: Path, name: str = "Crate") -> dict[str, str]:
    files = {
        "base_color": str(write_png(tex / "crate_c.png", 64, 32, (200, 120, 60, 255))),
        "normal": str(write_png(tex / "crate_n.png", 64, 32, (128, 128, 255, 255))),
        "roughness": str(write_png(tex / "crate_r.png", 64, 32, (90, 90, 90, 255))),
    }
    result = await call(
        app,
        "forge_create_pbr_material",
        name=name,
        textures=files,
        normal_convention="directx",
        roughness=0.7,
    )
    assert result.ok, result.summary
    return files


async def test_a_material_round_trips_through_the_library_into_another_project(
    app: AppContext, tex: Path
) -> None:
    assert (await call(app, "forge_create_project", name="Source")).ok
    files = await crate(app, tex)
    original = (await materials(app))["Crate"]
    saved = await call(
        app,
        "forge_material_library_save",
        material="Crate",
        library_name="crate",
        description="Wooden crate",
        tags=["wood", "prop"],
    )
    assert saved.ok and saved.data.texture_count == 3 and saved.data.replaced is False
    entry = Path(saved.data.path)
    document = json.loads((entry / "material.json").read_text())
    assert document["kind"] == "forge-material" and document["format_version"] == 1
    assert document["fingerprint"] == original.fingerprint
    assert sorted(t["filename"] for t in document["textures"]) == [
        "crate_c.png",
        "crate_n.png",
        "crate_r.png",
    ]
    for record in document["textures"]:
        assert record["sha256"] == sha(entry / "textures" / record["filename"])
    assert not [p for p in entry.parent.iterdir() if p.name.startswith(".")], (
        "staging folders are cleaned up"
    )

    listed = await call(app, "forge_material_library_list", query="WOOD")
    assert listed.ok and [e.library_name for e in listed.data.entries] == ["crate"]
    assert listed.data.entries[0].valid and listed.data.entries[0].texture_count == 3
    assert listed.data.entries[0].tags == ["wood", "prop"]
    assert (await call(app, "forge_material_library_list", query="stone")).data.entries == []

    second = await call(app, "forge_create_project", name="Target")
    assert (await call(app, "forge_inspect_scene")).data.totals.objects == 0
    assert await materials(app) == {}
    loaded = await call(app, "forge_material_library_load", library_name="crate", name="CrateCopy")
    assert loaded.ok and not loaded.warnings, loaded.warnings
    assert loaded.data.integrity_verified and loaded.data.textures_copied == 3
    folder = Path(loaded.data.textures_dir)
    assert folder == Path(second.data.directory) / "textures" / "CrateCopy"
    for name in files:
        copied = folder / Path(files[name]).name
        assert sha(copied) == sha(Path(files[name]))
    copy = (await materials(app))["CrateCopy"]
    assert copy.fingerprint == original.fingerprint
    assert {t.slot: (t.color_space, t.size_px, t.linked_to) for t in copy.textures} == {
        t.slot: (t.color_space, t.size_px, t.linked_to) for t in original.textures
    }
    assert copy.principled["roughness"] == 0.7


async def test_library_names_are_not_overwritten_by_accident(app: AppContext, tex: Path) -> None:
    await crate(app, tex)
    first = await call(app, "forge_material_library_save", material="Crate", library_name="crate")
    clash = await call(app, "forge_material_library_save", material="Crate", library_name="crate")
    assert first.ok and not clash.ok and clash.error.code == "FILE_EXISTS"
    again = await call(
        app,
        "forge_material_library_save",
        material="Crate",
        library_name="crate",
        overwrite=True,
        description="v2",
    )
    assert again.ok and again.data.replaced
    entries = (await call(app, "forge_material_library_list")).data.entries
    assert [e.description for e in entries] == ["v2"]
    root = Path(first.data.path).parent
    assert sorted(p.name for p in root.iterdir()) == ["crate"], (
        "no staging or backup folders remain"
    )


async def test_default_library_name_is_the_safe_material_name(app: AppContext) -> None:
    await call(app, "forge_create_procedural_material", name="Old Rust (v2)", preset="rust")
    saved = await call(app, "forge_material_library_save", material="Old Rust (v2)")
    assert saved.ok and saved.data.library_name == "Old_Rust_v2"
    assert (await call(app, "forge_material_library_load", library_name="Old_Rust_v2")).ok


async def test_save_refuses_unknown_materials_without_creating_an_entry(app: AppContext) -> None:
    result = await call(app, "forge_material_library_save", material="Nope", library_name="nope")
    assert not result.ok and result.error.code == "MATERIAL_NOT_FOUND"
    listed = await call(app, "forge_material_library_list")
    assert listed.data.total == 0
    assert not [
        p for p in Path(listed.data.library_path).parent.rglob("*") if p.name.startswith(".staging")
    ]


async def test_loading_needs_overwrite_for_an_existing_name(app: AppContext, tex: Path) -> None:
    await crate(app, tex)
    await call(app, "forge_material_library_save", material="Crate", library_name="crate")
    clash = await call(app, "forge_material_library_load", library_name="crate", name="Crate")
    assert not clash.ok and clash.error.code == "MATERIAL_EXISTS"
    project = app.projects.active
    assert project is not None
    assert not (app.projects.manager.directory(project) / "textures" / "Crate").exists()
    fresh = await call(
        app, "forge_material_library_load", library_name="crate", name="Crate", overwrite=True
    )
    assert fresh.ok and fresh.data.replaced and fresh.data.snapshot_id


async def test_unknown_entries_and_damaged_json_are_reported(app: AppContext) -> None:
    missing = await call(app, "forge_material_library_load", library_name="ghost")
    assert not missing.ok and missing.error.code == "LIBRARY_ENTRY_NOT_FOUND"
    await call(app, "forge_create_procedural_material", name="Ok", preset="metal")
    saved = await call(app, "forge_material_library_save", material="Ok", library_name="ok")
    root = Path(saved.data.path).parent
    (root / "broken").mkdir()
    (root / "broken" / "material.json").write_text("{not json")
    (root / "empty").mkdir()
    listed = await call(app, "forge_material_library_list")
    by_name = {e.library_name: e for e in listed.data.entries}
    assert by_name["ok"].valid and not by_name["broken"].valid and not by_name["empty"].valid
    assert "not valid JSON" in by_name["broken"].problem and any(
        "broken" in w for w in listed.warnings
    )
    broken = await call(app, "forge_material_library_load", library_name="broken")
    assert broken.error.code == "LIBRARY_ENTRY_INVALID"


def tamper(entry: Path, change: Any) -> None:
    file = entry / "material.json"
    document = json.loads(file.read_text())
    change(document)
    file.write_text(json.dumps(document))


@pytest.mark.parametrize(
    ("how", "code"),
    [
        ("texture_bytes", "LIBRARY_ENTRY_INVALID"),
        ("texture_deleted", "LIBRARY_ENTRY_INVALID"),
        ("traversal", "LIBRARY_ENTRY_INVALID"),
        ("version", "LIBRARY_ENTRY_INVALID"),
        ("kind", "LIBRARY_ENTRY_INVALID"),
        ("script_node", "UNSUPPORTED_FEATURE"),
    ],
)
async def test_tampered_library_entries_are_refused_and_leave_no_trace(
    app: AppContext, tex: Path, how: str, code: str
) -> None:
    project = await call(app, "forge_create_project", name="Safe")
    await crate(app, tex)
    saved = await call(app, "forge_material_library_save", material="Crate", library_name="crate")
    entry = Path(saved.data.path)
    first_texture = entry / "textures" / "crate_c.png"
    if how == "texture_bytes":
        first_texture.write_bytes(first_texture.read_bytes() + b"\x00")
    elif how == "texture_deleted":
        first_texture.unlink()
    elif how == "traversal":
        tamper(entry, lambda d: d["textures"][0].update(filename="../../../escape.png"))
    elif how == "version":
        tamper(entry, lambda d: d.update(format_version=7))
    elif how == "kind":
        tamper(entry, lambda d: d.update(kind="something-else"))
    else:
        tamper(entry, lambda d: d["nodes"][0]["state"].update(type="ShaderNodeScript"))
    before = set(await materials(app))
    result = await call(app, "forge_material_library_load", library_name="crate", name="Loaded")
    assert not result.ok and result.error.code == code, result.error
    assert set(await materials(app)) == before
    assert not (Path(project.data.directory) / "textures" / "Loaded").exists(), (
        "partial copy left behind"
    )
    assert not (tex.parent / "escape.png").exists()


async def test_library_survives_a_new_server_instance(
    forge_home: Path, launcher: str, tex: Path
) -> None:
    first = AppContext(make_settings(forge_home, launcher))
    try:
        await crate(first, tex)
        assert (
            await call(first, "forge_material_library_save", material="Crate", library_name="crate")
        ).ok
    finally:
        await first.aclose()
    second = AppContext(make_settings(forge_home, launcher))
    try:
        listed = await call(second, "forge_material_library_list")
        assert [e.library_name for e in listed.data.entries] == ["crate"]
        loaded = await call(second, "forge_material_library_load", library_name="crate")
        assert loaded.ok and loaded.data.integrity_verified
        assert {t.slot for t in loaded.data.material.textures} == {
            "base_color",
            "normal",
            "roughness",
        }
    finally:
        await second.aclose()
    shutil.rmtree(forge_home / "library")
    gone = AppContext(make_settings(forge_home, launcher))
    try:
        assert (await call(gone, "forge_material_library_list")).data.total == 0
    finally:
        await gone.aclose()
