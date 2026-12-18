"""Primitive creation, transforms, deletion and inspection against a real Blender."""

from __future__ import annotations

import math
from pathlib import Path

import pytest

from forge_studio.context import AppContext
from forge_studio.models.objects import PrimitiveKind
from tests.helpers import call, tool_names

pytestmark = pytest.mark.blender

# primitives whose bounding box must match the requested dimensions exactly
BOX_FITTED = [
    PrimitiveKind.cube, PrimitiveKind.plane, PrimitiveKind.uv_sphere, PrimitiveKind.ico_sphere,
    PrimitiveKind.cylinder, PrimitiveKind.cone, PrimitiveKind.torus, PrimitiveKind.capsule,
]  # fmt: skip


@pytest.mark.parametrize("kind", BOX_FITTED, ids=lambda k: k.value)
async def test_dimensions_are_honoured_for_every_primitive(
    app: AppContext, kind: PrimitiveKind
) -> None:
    dims = [2.0, 3.0, 4.0] if kind is not PrimitiveKind.plane else [2.0, 3.0, 0.0]
    result = await call(
        app, "forge_create_3d_object", primitive=kind.value, name="Thing", dimensions=dims
    )
    assert result.ok, result.summary
    obj = result.data.object
    assert obj.dimensions_m == pytest.approx(dims, abs=1e-3), f"{kind}: got {obj.dimensions_m}"
    assert obj.scale == pytest.approx([1, 1, 1]), "scale must be baked, not left on the transform"
    assert obj.tris and obj.tris > 0 and obj.verts and obj.verts > 0
    assert result.data.manifest["primitive"] == kind.value


@pytest.mark.parametrize(
    "kind",
    [PrimitiveKind.cube, PrimitiveKind.plane, PrimitiveKind.uv_sphere, PrimitiveKind.ico_sphere,
     PrimitiveKind.cylinder, PrimitiveKind.cone],
    ids=lambda k: k.value,
)  # fmt: skip
async def test_uv_mapped_primitives_have_uvs(app: AppContext, kind: PrimitiveKind) -> None:
    result = await call(app, "forge_create_3d_object", primitive=kind.value)
    assert result.ok and result.data.object.has_uvs is True


async def test_curves_and_text(app: AppContext) -> None:
    ring = await call(app, "forge_create_3d_object", primitive="curve_ring", dimensions=[2, 2, 0.2])
    helix = await call(app, "forge_create_3d_object", primitive="curve_helix", turns=2)
    text = await call(
        app, "forge_create_3d_object", primitive="text", text="Forge", dimensions=[0, 0.5, 0.1]
    )
    for res in (ring, helix, text):
        assert res.ok, res.summary
    assert text.data.object.type in {"MESH", "CURVE", "FONT"}
    assert text.data.object.dimensions_m[1] == pytest.approx(0.5, rel=0.25)


async def test_name_collisions_return_the_final_blender_name(app: AppContext) -> None:
    first = await call(app, "forge_create_3d_object", primitive="cube", name="Crate")
    second = await call(app, "forge_create_3d_object", primitive="cube", name="Crate")
    assert first.data.object.name == "Crate"
    assert second.data.object.name != "Crate" and second.data.object.name.startswith("Crate")
    listed = await call(app, "forge_inspect_scene")
    assert {o.name for o in listed.data.objects} == {
        first.data.object.name,
        second.data.object.name,
    }


async def test_color_creates_a_shared_material(app: AppContext) -> None:
    a = await call(app, "forge_create_3d_object", primitive="cube", name="A", color="#FF0000")
    b = await call(app, "forge_create_3d_object", primitive="cube", name="B", color="#FF0000")
    c = await call(app, "forge_create_3d_object", primitive="cube", name="C", color="blue")
    assert a.data.object.materials == b.data.object.materials != c.data.object.materials
    uncolored = await call(app, "forge_create_3d_object", primitive="cube", name="D")
    assert uncolored.data.object.materials == []


async def test_pivot_bottom_puts_the_base_on_the_ground(app: AppContext) -> None:
    result = await call(
        app, "forge_create_3d_object", primitive="cylinder", dimensions=[1, 1, 2], pivot="bottom"
    )
    bounds = result.data.object.bounds_world
    assert bounds is not None and bounds["min"][2] == pytest.approx(0.0, abs=1e-4)
    assert bounds["max"][2] == pytest.approx(2.0, abs=1e-4)


async def test_location_and_rotation_on_create(app: AppContext) -> None:
    result = await call(
        app, "forge_create_3d_object", primitive="cube", location=[1, 2, 3], rotation_deg=[0, 0, 90]
    )
    obj = result.data.object
    assert obj.location == pytest.approx([1, 2, 3], abs=1e-4)
    assert obj.rotation_deg[2] == pytest.approx(90, abs=1e-3)


async def test_transform_absolute_and_relative(app: AppContext) -> None:
    await call(app, "forge_create_3d_object", primitive="cube", name="Box", dimensions=[1, 1, 1])
    moved = await call(app, "forge_transform_object", names=["Box"], location=[5, 0, 1])
    assert moved.data.objects[0].location == pytest.approx([5, 0, 1], abs=1e-4)
    relative = await call(
        app, "forge_transform_object", names=["Box"], location=[1, 1, 1], mode="relative"
    )
    assert relative.data.objects[0].location == pytest.approx([6, 1, 2], abs=1e-4)
    scaled = await call(app, "forge_transform_object", names=["Box"], scale=[2, 2, 2])
    assert scaled.data.objects[0].dimensions_m == pytest.approx([2, 2, 2], abs=1e-4)
    rotated = await call(app, "forge_transform_object", names=["Box"], rotation_deg=[0, 0, 45])
    assert rotated.data.objects[0].rotation_deg[2] == pytest.approx(45, abs=1e-3)
    # a 45 degree turn about Z grows the world-space bounding box on x and y
    bounds = rotated.data.objects[0].bounds_world
    assert bounds is not None
    assert bounds["max"][0] - bounds["min"][0] == pytest.approx(2 * math.sqrt(2), rel=1e-3)


async def test_transform_is_atomic_when_a_name_is_wrong(app: AppContext) -> None:
    await call(app, "forge_create_3d_object", primitive="cube", name="Box")
    result = await call(app, "forge_transform_object", names=["Box", "Ghost"], location=[9, 9, 9])
    assert not result.ok and result.error.code == "OBJECT_NOT_FOUND"
    assert "Ghost" in result.error.message or "Ghost" in str(result.error.details)
    still = await call(app, "forge_inspect_asset", names=["Box"])
    assert still.data.objects[0].location == pytest.approx([0, 0, 0]), "nothing may move on error"


async def test_error_suggests_close_names(app: AppContext) -> None:
    await call(app, "forge_create_3d_object", primitive="cube", name="RedCube")
    result = await call(app, "forge_transform_object", names=["RedCub"], location=[1, 1, 1])
    assert not result.ok
    assert "RedCube" in (result.error.hint or "") + str(result.error.details)


async def test_delete_with_dry_run_backup_and_audit(app: AppContext) -> None:
    await call(app, "forge_create_3d_object", primitive="cube", name="Keep")
    await call(app, "forge_create_3d_object", primitive="cube", name="Drop")
    dry = await call(app, "forge_delete_object", names=["Drop"], dry_run=True)
    assert dry.ok and dry.data.dry_run and dry.data.deleted == ["Drop"] and dry.data.backup is None
    assert (await call(app, "forge_inspect_scene")).data.totals.objects == 2

    real = await call(app, "forge_delete_object", names=["Drop"])
    assert real.ok and real.data.deleted == ["Drop"]
    assert real.data.backup and Path(real.data.backup).is_file(), (
        "a backup must exist before deleting"
    )
    assert [o.name for o in (await call(app, "forge_inspect_scene")).data.objects] == ["Keep"]
    assert any(row["action"] == "object.delete" for row in app.store.list_audit())

    missing = await call(app, "forge_delete_object", names=["Keep", "Nope"])
    assert not missing.ok
    assert (await call(app, "forge_inspect_scene")).data.totals.objects == 1, "all-or-nothing"


async def test_deleting_removes_orphan_mesh_data(app: AppContext) -> None:
    for i in range(3):
        await call(app, "forge_create_3d_object", primitive="uv_sphere", name=f"S{i}")
    result = await call(app, "forge_delete_object", names=["S0", "S1", "S2"])
    assert result.data.orphan_meshes_removed == 3


async def test_inspect_scene_paging_and_totals(app: AppContext) -> None:
    for i in range(5):
        await call(
            app, "forge_create_3d_object", primitive="cube", name=f"C{i}", location=[i, 0, 0]
        )
    page = await call(app, "forge_inspect_scene", limit=2, offset=0)
    assert len(page.data.objects) == 2 and page.data.truncated is True
    assert page.data.next_offset == 2 and "offset=2" in page.warnings[0]
    assert page.data.totals.objects == 5 and page.data.totals.tris == 60
    rest = await call(app, "forge_inspect_scene", limit=10, offset=2)
    assert len(rest.data.objects) == 3 and rest.data.truncated is False
    assert rest.data.next_offset is None and rest.warnings == []
    middle = await call(app, "forge_inspect_scene", limit=2, offset=2)
    assert [o.name for o in middle.data.objects] == ["C2", "C3"] and middle.data.next_offset == 4
    beyond = await call(app, "forge_inspect_scene", limit=2, offset=50)
    assert beyond.ok and beyond.data.objects == [] and beyond.data.truncated is False
    assert page.data.bounds_world is not None
    assert page.data.bounds_world["max"][0] - page.data.bounds_world["min"][0] == pytest.approx(
        5.0, abs=1e-3
    )


async def test_configured_limits_are_enforced_before_reaching_blender(
    forge_home: Path, launcher: str
) -> None:
    from forge_studio.context import AppContext
    from tests.conftest import make_settings

    limits = {"max_primitive_segments": 16, "max_objects": 2, "max_tris": 500}
    app = AppContext(make_settings(forge_home, launcher, limits=limits))
    try:
        too_fine = await call(app, "forge_create_3d_object", primitive="uv_sphere", segments=64)
        assert not too_fine.ok and too_fine.error.code == "LIMIT_EXCEEDED"
        assert too_fine.error.details["setting"] == "limits.max_primitive_segments"
        too_heavy = await call(
            app, "forge_create_3d_object", primitive="uv_sphere", segments=16, rings=16
        )
        assert too_heavy.ok, "16x16 is under the triangle cap"
        assert (await call(app, "forge_create_3d_object", primitive="cube")).ok
        third = await call(app, "forge_create_3d_object", primitive="cube")
        assert not third.ok and third.error.code == "LIMIT_EXCEEDED"
        assert (await call(app, "forge_inspect_scene")).data.totals.objects == 2, (
            "rejected, not created"
        )
        # the schema itself also caps the request size, before any limit object is consulted
        from pydantic import ValidationError

        with pytest.raises(ValidationError):
            await call(app, "forge_create_3d_object", primitive="uv_sphere", segments=100_000)
    finally:
        await app.aclose()


async def test_text_primitive_requires_text() -> None:
    from pydantic import ValidationError

    from forge_studio.models.objects import CreateObjectInput

    with pytest.raises(ValidationError, match="requires the 'text' field"):
        CreateObjectInput(primitive="text")
    with pytest.raises(ValidationError):
        CreateObjectInput(primitive="cube", dimensions=[0, 1, 1])
    with pytest.raises(ValidationError):
        CreateObjectInput(primitive="cube", bogus=1)  # type: ignore[call-arg]


async def test_next_steps_only_name_real_tools(app: AppContext) -> None:
    result = await call(app, "forge_create_3d_object", primitive="cube")
    assert result.next_steps and set(result.next_steps) <= tool_names()


async def test_triangle_limit_rejection_leaves_the_scene_untouched(
    forge_home: Path, launcher: str
) -> None:
    """The triangle count is only known after building, so the object must be rolled back."""
    from forge_studio.context import AppContext
    from tests.conftest import make_settings

    app = AppContext(make_settings(forge_home, launcher, limits={"max_tris": 500}))
    try:
        assert (await call(app, "forge_create_3d_object", primitive="cube", name="Small")).ok
        heavy = await call(app, "forge_create_3d_object", primitive="uv_sphere", name="Heavy")
        assert not heavy.ok and heavy.error.code == "LIMIT_EXCEEDED"
        scene = await call(app, "forge_inspect_scene")
        assert [o.name for o in scene.data.objects] == ["Small"], (
            "the rejected object must not linger"
        )
        assert scene.data.totals.tris == 12
    finally:
        await app.aclose()


async def test_text_depth_is_exact_and_does_not_distort_the_letters(app: AppContext) -> None:
    """Regression: a height limit used to shrink the depth (0.2 m asked, 0.143 m produced)."""
    thin = await call(
        app, "forge_create_3d_object", primitive="text", text="FORGE", dimensions=[0, 0.5, 0.2]
    )
    deep = await call(
        app, "forge_create_3d_object", primitive="text", text="FORGE", dimensions=[0, 0.5, 1.0]
    )
    a, b = thin.data.object.dimensions_m, deep.data.object.dimensions_m
    assert a[2] == pytest.approx(0.2, abs=1e-3) and b[2] == pytest.approx(1.0, abs=1e-3)
    assert a[1] == pytest.approx(0.5, abs=1e-3), "height is fitted to the requested value"
    assert a[0] == pytest.approx(b[0], abs=1e-4) and a[1] == pytest.approx(b[1], abs=1e-4), (
        "changing the depth must not change the letter shapes"
    )
    capped = await call(
        app, "forge_create_3d_object", primitive="text", text="FORGE", dimensions=[0.5, 2.0, 0.1]
    )
    assert capped.data.object.dimensions_m[0] <= 0.5 + 1e-4, "x is a maximum width"
    assert capped.data.object.dimensions_m[2] == pytest.approx(0.1, abs=1e-3)
