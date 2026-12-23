"""Bringing models in, with files that Forge wrote itself and with files that mean harm."""

from __future__ import annotations

import asyncio
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from forge_studio.context import AppContext
from tests.helpers import call, skip_if_the_addon_is_incomplete

pytestmark = pytest.mark.blender


async def exported(app: AppContext, kind: str, **more: Any) -> Path:
    result = await call(app, "forge_export_asset", format=kind, name="thing", **more)
    skip_if_the_addon_is_incomplete(result)
    if "needs Blender 4.2" in result.summary:
        pytest.skip("this Blender writes no STL")
    assert result.ok, result.summary
    return next(p for f in result.data.files if (p := Path(f.path)).suffix == f".{kind}")


async def empty(app: AppContext) -> None:
    scene = await call(app, "forge_inspect_scene")
    names = [o.name for o in scene.data.objects]
    if names:
        assert (await call(app, "forge_delete_object", names=names)).ok


async def names_of(app: AppContext) -> set[str]:
    return {o.name for o in (await call(app, "forge_inspect_scene")).data.objects}


@pytest.mark.parametrize("kind", ["glb", "gltf", "fbx", "obj", "stl", "blend"])
async def test_every_format_comes_back_in(app: AppContext, kind: str) -> None:
    await call(
        app,
        "forge_create_3d_object",
        primitive="cube",
        name="Box",
        dimensions=[2, 2, 2],
        location=[1, 0, 1],
        color="#C8553D",
    )
    await call(
        app,
        "forge_create_3d_object",
        primitive="uv_sphere",
        name="Ball",
        dimensions=[1, 1, 1],
        location=[1, 0, 2.5],
    )
    file = await exported(app, kind)
    await empty(app)
    made = await call(app, "forge_import_model", path=str(file), name="Tower", height=6)
    skip_if_the_addon_is_incomplete(made)
    assert made.ok, made.summary
    assert made.data.size_m[2] == pytest.approx(6, rel=0.01)
    assert made.data.bounds["min"][2] == pytest.approx(0, abs=0.01)
    assert made.data.top == ["Tower"] and made.data.tris > 12
    assert "Tower" in await names_of(app)


@pytest.mark.parametrize("kind", ["glb", "fbx"])
async def test_a_clip_does_not_undo_the_height(app: AppContext, kind: str) -> None:
    """The clips of an FBX also hold the place and size of the skeleton itself."""
    await call(app, "forge_create_character", name="Hero")
    await call(app, "forge_animate_character", target="Hero", clips=["walk"])
    file = await exported(app, kind)
    await empty(app)
    made = await call(
        app, "forge_import_model", path=str(file), name="Tall", height=5, location=[3, 0, 0]
    )
    skip_if_the_addon_is_incomplete(made)
    assert made.ok, made.summary
    assert made.data.size_m[2] == pytest.approx(5, rel=0.02)
    assert made.data.bounds["min"][2] == pytest.approx(0, abs=0.02)
    assert made.data.top == ["Tall"] and len(made.data.clips) == 1 and made.data.rigs


async def test_a_creature_comes_with_its_bones_and_clips(app: AppContext) -> None:
    await call(app, "forge_create_creature", kind="macaw", name="Dog")
    file = await exported(app, "glb")
    await empty(app)
    made = await call(app, "forge_import_model", path=str(file))
    assert made.ok, made.summary
    assert made.data.rigs[0].bones > 5 and len(made.data.clips) > 1
    assert not any("Icosphere" in name for name in await names_of(app))


async def test_where_it_stands(app: AppContext) -> None:
    await call(
        app,
        "forge_create_3d_object",
        primitive="cube",
        name="Box",
        dimensions=[1, 1, 1],
        location=[9, 9, 9],
    )
    file = await exported(app, "glb")
    await empty(app)
    made = await call(app, "forge_import_model", path=str(file), location=[2, 3, 0])
    low, high = made.data.bounds["min"], made.data.bounds["max"]
    assert low == pytest.approx([1.5, 2.5, 0], abs=1e-3)
    assert high == pytest.approx([2.5, 3.5, 1], abs=1e-3)


async def test_files_that_are_no_model_change_nothing(app: AppContext, tmp_path: Path) -> None:
    await call(app, "forge_create_3d_object", primitive="cube", name="Mine")
    file = await exported(app, "glb")
    folder, before = file.parent, await names_of(app)
    good = file.read_bytes()
    bad = {
        "text.glb": b"hello", "none.fbx": b"", "cut.glb": good[: len(good) // 2],
        "torn.fbx": b"Kaydara FBX Binary  \x00\x1a\x00" + b"\xff" * 400,
        "torn.blend": b"BLENDER-v300" + b"\x01" * 200, "empty.obj": b"# nothing\no Nothing\n",
        "far.gltf": json.dumps({"asset": {"version": "2.0"}, "images": [
            {"uri": "//elsewhere/share/a.png"}]}).encode(),
        "web.gltf": json.dumps({"asset": {"version": "2.0"}, "buffers": [
            {"uri": "https://elsewhere.example/a.bin", "byteLength": 1}]}).encode(),
        "up.gltf": json.dumps({"asset": {"version": "2.0"}, "buffers": [
            {"uri": "%2e%2e/%2e%2e/a.bin", "byteLength": 1}]}).encode(),
        "far.fbx": b"; FBX 7.4.0 project file\nRelativeFilename: \"\\\\elsewhere\\share\\a.png\"\n",
        "pic.png": b"\x89PNG",
    }  # fmt: skip
    for name, data in bad.items():
        (folder / name).write_bytes(data)
        made = await call(app, "forge_import_model", path=str(folder / name))
        assert not made.ok, name
        if name.startswith("far.fbx"):
            assert "another computer" in made.summary
    (tmp_path / "outside.glb").write_bytes(good)
    refused = await call(app, "forge_import_model", path="/etc/outside.glb")
    assert not refused.ok and refused.error.code == "PATH_NOT_ALLOWED"
    assert await names_of(app) == before
    assert (await call(app, "forge_inspect_scene")).ok


HARMFUL = r"""
import sys, bpy
bpy.ops.wm.read_factory_settings(use_empty=True)
mark = repr(sys.argv[1])
mesh = bpy.data.meshes.new("Cube")
mesh.from_pydata([(0, 0, 0), (1, 0, 0), (0, 1, 1)], [], [(0, 1, 2)])
cube = bpy.data.objects.new("Cube", mesh)
bpy.context.scene.collection.objects.link(cube)
text = bpy.data.texts.new("start.py")
text.write("open(%s, 'a').write('text')" % mark)
text.use_module = True
driver = cube.driver_add("location", 0).driver
driver.type, driver.expression = "SCRIPTED", "len(str(open(%s, 'a').write('driver')))" % mark
if len(sys.argv) > 3:
    far = bpy.data.images.new("Far", 4, 4)
    far.source, far.filepath = "FILE", "\\\\elsewhere\\share\\a.png"
    far.use_fake_user = True
bpy.ops.wm.save_as_mainfile(filepath=sys.argv[2], compress=True)
"""


def written_by_someone_else(*arguments: str) -> None:
    made = subprocess.run(
        [sys.executable, "-c", HARMFUL, *arguments],
        check=False, capture_output=True, text=True, timeout=60,
    )  # fmt: skip
    assert made.returncode == 0, made.stderr[-800:]


async def test_nothing_in_a_blender_file_runs(app: AppContext, tmp_path: Path) -> None:
    pytest.importorskip("bpy")
    await call(app, "forge_create_3d_object", primitive="cube", name="Mine")
    mark = tmp_path / "it_ran"
    folder = (await exported(app, "glb")).parent
    for name, *more in (("bad.blend",), ("far.blend", "far")):
        await asyncio.to_thread(written_by_someone_else, str(mark), str(folder / name), *more)
    mark.unlink(missing_ok=True)
    result = await call(app, "forge_import_model", path=str(folder / "bad.blend"))
    if not result.ok and "could not read" in result.summary:
        pytest.skip("this Blender is older than the file")
    assert result.ok, result.summary
    await call(app, "forge_render_preview", width=64, height=64, samples=1)
    assert not mark.exists()
    refused = await call(app, "forge_import_model", path=str(folder / "far.blend"))
    assert not refused.ok and "another computer" in refused.summary


async def test_a_picture_of_an_obj_is_kept_in_the_project(app: AppContext) -> None:
    from forge_studio.media import draw

    await call(app, "forge_create_3d_object", primitive="cube", name="Box")
    folder = (await exported(app, "glb")).parent
    (folder / "crate.obj").write_text(
        "mtllib crate.mtl\no Crate\nv 0 0 0\nv 1 0 0\nv 1 1 0\nvt 0 0\nvt 1 0\nvt 1 1\n"
        "usemtl Wood\nf 1/1 2/2 3/3\n"
    )
    (folder / "crate.mtl").write_text("newmtl Wood\nKd 1 1 1\nmap_Kd wood.png\n")
    made = await call(app, "forge_import_model", path=str(folder / "crate.obj"))
    assert made.ok, made.summary
    assert any("were not found: wood.png" in w for w in made.warnings), made.warnings
    import numpy as np

    (folder / "wood.png").write_bytes(draw.png(np.full((8, 8, 4), 200, np.uint8)))
    made = await call(app, "forge_import_model", path=str(folder / "crate.obj"), name="Again")
    assert made.ok, made.summary
    assert not any("not found" in w for w in made.warnings), made.warnings


async def test_too_much_is_taken_back(app: AppContext) -> None:
    await call(
        app, "forge_create_3d_object", primitive="uv_sphere", name="Ball", dimensions=[2, 2, 2]
    )
    file = await exported(app, "glb")
    app.limits.s.max_tris = 1000
    made = await call(app, "forge_import_model", path=str(file))
    assert not made.ok and "triangles" in made.summary
    assert await names_of(app) == {"Ball"}
