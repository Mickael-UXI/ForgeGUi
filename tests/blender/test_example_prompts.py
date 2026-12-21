"""The tool sequences promised in examples/README.md really work (both launchers).

No language model is involved: these are the calls a client would make for each prompt.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from forge_studio.context import AppContext
from tests.helpers import call, skip_if_the_addon_is_incomplete

pytestmark = pytest.mark.blender


async def test_prompt_3_cylinder_standing_on_the_ground(app: AppContext) -> None:
    assert (await call(app, "forge_create_project", name="Garden props")).ok
    made = await call(
        app,
        "forge_create_3d_object",
        primitive="cylinder",
        name="Post",
        dimensions=[0.3, 0.3, 2.0],
        pivot="bottom",
    )
    obj = made.data.object
    assert obj.dimensions_m == pytest.approx([0.3, 0.3, 2.0], abs=1e-4)
    assert obj.bounds_world["min"][2] == pytest.approx(0.0, abs=1e-4), "base sits on the ground"


async def test_prompt_4_metallic_torus_top_view(app: AppContext) -> None:
    made = await call(
        app,
        "forge_create_3d_object",
        primitive="torus",
        dimensions=[1, 1, 0.25],
        color="#D4AF37",
        metallic=1.0,
        roughness=0.3,
    )
    assert made.ok and made.data.object.materials
    shot = await call(app, "forge_render_preview", width=96, height=96, view="top")
    assert shot.ok and shot.data.image.nonblank


async def test_prompt_5_move_and_rotate_then_show(app: AppContext) -> None:
    await call(app, "forge_create_3d_object", primitive="cube", name="Box")
    await call(app, "forge_create_3d_object", primitive="uv_sphere", name="Ball")
    moved = await call(app, "forge_transform_object", names=["Ball"], location=[3, 0, 0])
    turned = await call(app, "forge_transform_object", names=["Box"], rotation_deg=[0, 0, 45])
    assert moved.ok and turned.ok
    scene = {o.name: o for o in (await call(app, "forge_inspect_scene")).data.objects}
    assert scene["Ball"].location == pytest.approx([3, 0, 0], abs=1e-5)
    assert scene["Box"].rotation_deg[2] == pytest.approx(45, abs=1e-3)
    assert (await call(app, "forge_render_preview", width=64, height=64)).ok


async def test_prompt_7_delete_dry_run_then_real(app: AppContext) -> None:
    await call(app, "forge_create_3d_object", primitive="cube", name="Box")
    await call(app, "forge_create_3d_object", primitive="uv_sphere", name="Ball")
    preview = await call(app, "forge_delete_object", names=["Ball"], dry_run=True)
    assert preview.data.deleted == ["Ball"] and preview.data.dry_run
    assert (await call(app, "forge_inspect_scene")).data.totals.objects == 2, (
        "dry run deletes nothing"
    )
    real = await call(app, "forge_delete_object", names=["Ball"])
    assert real.ok and real.data.backup and Path(real.data.backup).is_file()
    assert [o.name for o in (await call(app, "forge_inspect_scene")).data.objects] == ["Box"]


async def test_prompt_8_export_only_the_cube_as_obj_and_fbx(app: AppContext) -> None:
    await call(app, "forge_create_3d_object", primitive="cube", name="Box")
    await call(app, "forge_create_3d_object", primitive="uv_sphere", name="Ball")
    for fmt in ("obj", "fbx"):
        out = await call(app, "forge_export_asset", format=fmt, objects=["Box"], name="box_only")
        skip_if_the_addon_is_incomplete(out)
        assert out.ok and out.data.exported["tris"] == 12 and out.data.roundtrip.ok, fmt


async def test_prompt_9_export_reports_path_size_hash_and_match(app: AppContext) -> None:
    await call(app, "forge_create_3d_object", primitive="cube", color="red")
    out = await call(app, "forge_export_asset", format="glb")
    main = out.data.files[0]
    assert Path(main.path).stat().st_size == main.size_bytes
    assert hashlib.sha256(Path(main.path).read_bytes()).hexdigest() == main.sha256
    assert out.data.roundtrip.verified and out.data.roundtrip.ok


async def test_prompt_13_helix_and_ring(app: AppContext) -> None:
    helix = await call(
        app, "forge_create_3d_object", primitive="curve_helix", turns=3, name="Spring"
    )
    ring = await call(app, "forge_create_3d_object", primitive="curve_ring", name="Ring")
    assert helix.ok and ring.ok
    assert (await call(app, "forge_transform_object", names=["Ring"], location=[0, 0, 2])).ok
    assert (await call(app, "forge_export_asset", format="glb", name="spring_toy")).ok


async def test_prompt_14_three_d_text_depth_and_export(app: AppContext) -> None:
    made = await call(
        app,
        "forge_create_3d_object",
        primitive="text",
        text="FORGE",
        dimensions=[0, 0.5, 0.2],
        name="Title",
    )
    assert made.ok
    assert made.data.object.dimensions_m[2] == pytest.approx(0.2, abs=1e-3), "0.2 m deep"
    out = await call(app, "forge_export_asset", format="glb", name="title")
    assert out.ok and out.data.roundtrip.ok
