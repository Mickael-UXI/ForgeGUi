"""Phase 2 modeling tools against a real Blender (modifiers, booleans, edits, cleanup, pivots)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from forge_studio.context import AppContext
from tests.conftest import make_settings
from tests.helpers import call

pytestmark = pytest.mark.blender


async def make(app: AppContext, primitive: str = "cube", **kw: Any) -> Any:
    result = await call(app, "forge_create_3d_object", primitive=primitive, **kw)
    assert result.ok, result.summary
    return result.data.object


async def info(app: AppContext, name: str) -> Any:
    result = await call(app, "forge_inspect_asset", names=[name])
    assert result.ok, result.summary
    return result.data.objects[0]


async def health(app: AppContext, name: str) -> dict[str, Any]:
    """Measured topology problems of one object (read-only cleanup report)."""
    result = await call(app, "forge_cleanup_mesh", objects=[name], dry_run=True)
    assert result.ok, result.summary
    return result.data.reports[0].before


# --- modifiers -------------------------------------------------------------------------------

MODIFIER_CASES = [
    ({"type": "bevel", "width": 0.02, "limit": "none"}, lambda b, a: a > b),
    ({"type": "subdivision", "levels": 1}, lambda b, a: a > b * 3),
    ({"type": "mirror", "axes": [True, False, False], "merge": False}, lambda b, a: a == b * 2),
    ({"type": "array", "count": 3, "relative_offset": [1.5, 0, 0]}, lambda b, a: a == b * 3),
    ({"type": "solidify", "thickness": 0.1}, lambda b, a: a == b * 2),
    ({"type": "weld", "distance": 0.001}, lambda b, a: a == b),
    ({"type": "decimate", "mode": "collapse", "ratio": 0.5}, lambda b, a: a < b),
    ({"type": "triangulate"}, lambda b, a: a == b),
    ({"type": "remesh", "voxel_size": 0.2}, lambda b, a: a > 0),
]


@pytest.mark.parametrize("spec,expect", MODIFIER_CASES, ids=[c[0]["type"] for c in MODIFIER_CASES])
async def test_every_modifier_type_bakes_into_the_mesh(
    app: AppContext, spec: dict[str, Any], expect: Any
) -> None:
    await make(app, "uv_sphere", name="Ball", dimensions=[1, 1, 1], segments=16, rings=8)
    before = (await info(app, "Ball")).tris
    result = await call(app, "forge_apply_modifier", object="Ball", modifier=spec)
    assert result.ok, result.summary
    assert result.data.applied is not None and result.data.modifiers == []
    assert result.data.before.tris == before
    assert expect(before, result.data.after.tris), (before, result.data.after.tris)
    assert result.data.snapshot_id, "a geometry rewrite must leave an undo point"


async def test_live_modifier_stack_management(app: AppContext) -> None:
    await make(app, name="Body")
    live = await call(
        app, "forge_apply_modifier", object="Body", name="Soften", apply=False,
        modifier={"type": "bevel", "width": 0.1},
    )  # fmt: skip
    assert live.ok and [m.name for m in live.data.modifiers] == ["Soften"]
    assert live.data.snapshot_id is None, "a non-destructive add changes no geometry"
    await call(
        app, "forge_apply_modifier", object="Body", name="Thick", apply=False,
        modifier={"type": "solidify"},
    )  # fmt: skip

    moved = await call(
        app, "forge_apply_modifier", object="Body", action="move", name="Thick", index=0
    )
    assert [m.name for m in moved.data.modifiers] == ["Thick", "Soften"]
    hidden = await call(
        app, "forge_apply_modifier", object="Body", action="visibility", name="Soften",
        show_viewport=False,
    )  # fmt: skip
    assert hidden.data.modifiers[1].show_viewport is False
    listed = await call(app, "forge_apply_modifier", object="Body", action="list")
    assert [m.type for m in listed.data.modifiers] == ["SOLIDIFY", "BEVEL"]

    removed = await call(app, "forge_apply_modifier", object="Body", action="remove", name="Thick")
    assert [m.name for m in removed.data.modifiers] == ["Soften"]
    applied = await call(app, "forge_apply_modifier", object="Body", action="apply", name="Soften")
    assert applied.ok and applied.data.modifiers == [] and applied.data.snapshot_id


async def test_modifier_input_validation_names_the_problem(app: AppContext) -> None:
    await make(app, name="Body")
    with pytest.raises(ValidationError, match="needs the modifier 'name'"):
        await call(app, "forge_apply_modifier", object="Body", action="apply")
    with pytest.raises(ValidationError, match="needs the 'modifier' settings"):
        await call(app, "forge_apply_modifier", object="Body", action="add")
    with pytest.raises(ValidationError):  # unknown modifier type: the union is closed
        await call(app, "forge_apply_modifier", object="Body", modifier={"type": "explode"})
    unknown = await call(app, "forge_apply_modifier", object="Body", action="remove", name="Nope")
    assert not unknown.ok and unknown.error.code == "VALIDATION_ERROR"
    assert "Nope" in unknown.error.message
    ghost = await call(app, "forge_apply_modifier", object="Ghost", modifier={"type": "weld"})
    assert not ghost.ok and ghost.error.code == "OBJECT_NOT_FOUND"


async def test_triangle_limit_refuses_before_changing_anything(
    forge_home: Path, launcher: str
) -> None:
    context = AppContext(make_settings(forge_home, launcher, limits={"max_tris": 2000}))
    try:
        await make(context, "uv_sphere", name="Ball", segments=32, rings=16)
        before = await info(context, "Ball")
        result = await call(
            context, "forge_apply_modifier", object="Ball",
            modifier={"type": "subdivision", "levels": 3},
        )  # fmt: skip
        assert not result.ok and result.error.code == "LIMIT_EXCEEDED"
        after = await info(context, "Ball")
        assert after.tris == before.tris and after.modifiers == []
        dup = await call(context, "forge_duplicate_object", names=["Ball"], count=5)
        assert not dup.ok and dup.error.code == "LIMIT_EXCEEDED"
        assert (await call(context, "forge_inspect_scene")).data.totals.objects == 1
    finally:
        await context.aclose()


# --- boolean ---------------------------------------------------------------------------------


async def test_boolean_difference_cuts_a_watertight_hole_and_undo_restores(app: AppContext) -> None:
    await make(app, name="Block", dimensions=[2, 2, 1])
    await make(app, "cylinder", name="Drill", dimensions=[0.6, 0.6, 3], segments=24)
    before = await info(app, "Block")
    result = await call(
        app, "forge_boolean_operation", target="Block", cutters=["Drill"], operation="difference"
    )
    assert result.ok, result.summary
    assert result.data.watertight is True and result.data.non_manifold_edges == 0
    assert result.data.after.tris > before.tris
    assert result.data.cutters == {"Drill": "delete"}
    names = {o.name for o in (await call(app, "forge_inspect_scene")).data.objects}
    assert names == {"Block"}, "the deleted cutter must be gone, mesh data included"
    assert (await health(app, "Block"))["closed"] is True

    undone = await call(app, "forge_undo")
    assert undone.ok and undone.data.undone == "forge_boolean_operation"
    names = {o.name for o in (await call(app, "forge_inspect_scene")).data.objects}
    assert names == {"Block", "Drill"}
    assert (await info(app, "Block")).tris == before.tris


@pytest.mark.parametrize("operation", ["union", "intersect"])
async def test_boolean_union_and_intersect(app: AppContext, operation: str) -> None:
    await make(app, name="A", dimensions=[2, 2, 2])
    await make(app, "uv_sphere", name="B", dimensions=[2.4, 2.4, 2.4], location=[0.8, 0, 0])
    result = await call(
        app, "forge_boolean_operation", target="A", cutters=["B"], operation=operation,
        cutter_action="hide",
    )  # fmt: skip
    assert result.ok, result.summary
    assert result.data.watertight is True
    dims = result.data.object.dimensions_m
    if operation == "union":
        assert dims[0] > 2.5
    else:
        assert dims[0] < 2.0
    hidden = await info(app, "B")
    assert hidden.visible is False


async def test_boolean_rejects_bad_requests_without_touching_the_scene(app: AppContext) -> None:
    await make(app, name="Block")
    await make(app, "text", name="Label", text="Hi", dimensions=[0, 0.3, 0.05])
    with pytest.raises(ValidationError, match="cannot also be a cutter"):
        await call(app, "forge_boolean_operation", target="Block", cutters=["Block"])
    with pytest.raises(ValidationError, match="cutter_action"):
        await call(app, "forge_boolean_operation", target="Block", cutters=["Label"], apply=False)
    ghost = await call(app, "forge_boolean_operation", target="Block", cutters=["Ghost"])
    assert not ghost.ok and ghost.error.code == "OBJECT_NOT_FOUND"
    assert (await info(app, "Block")).tris == 12


async def test_boolean_that_leaves_nothing_is_rolled_back(app: AppContext) -> None:
    await make(app, name="Small", dimensions=[1, 1, 1])
    await make(app, name="Huge", dimensions=[10, 10, 10])
    result = await call(app, "forge_boolean_operation", target="Small", cutters=["Huge"])
    assert not result.ok and "empty" in result.error.message
    small = await info(app, "Small")
    assert small.tris == 12 and small.modifiers == []
    assert (await info(app, "Huge")).tris == 12, "cutters must survive a failed boolean"


# --- bevel / subdivide -----------------------------------------------------------------------


async def test_bevel_and_subdivide(app: AppContext) -> None:
    await make(app, name="Body", dimensions=[1, 1, 1])
    bevel = await call(app, "forge_bevel_edges", objects=["Body"], width=0.05, segments=3)
    assert bevel.ok, bevel.summary
    assert bevel.data.objects[0].after.tris > 100
    assert (await health(app, "Body"))["closed"] is True

    await make(app, name="Box", dimensions=[1, 1, 1])
    sub = await call(app, "forge_subdivide", object="Box", levels=1, method="simple")
    assert sub.ok and sub.data.after.tris == 48  # 6 quads -> 24 quads -> 48 triangles
    smooth = await call(app, "forge_subdivide", object="Box", levels=1)
    assert smooth.ok and smooth.data.after.tris == 192


async def test_multi_object_edit_rolls_back_when_a_later_object_fails(app: AppContext) -> None:
    await make(app, name="Good")
    before = (await info(app, "Good")).tris
    result = await call(app, "forge_bevel_edges", objects=["Good", "Missing"], width=0.05)
    assert not result.ok and result.error.code == "OBJECT_NOT_FOUND"
    assert (await info(app, "Good")).tris == before, "the first object must be restored"
    assert (await call(app, "forge_list_snapshots", kind="auto")).data.total == 0


# --- mesh edits ------------------------------------------------------------------------------


async def test_extrude_inset_move_and_delete_faces(app: AppContext) -> None:
    await make(app, name="Body", dimensions=[2, 2, 2], pivot="bottom")
    top = {"normal": [0, 0, 1], "tolerance_deg": 5}
    extrude = await call(
        app, "forge_edit_mesh", object="Body", operation="extrude_faces", selector=top, distance=0.5
    )  # fmt: skip
    assert extrude.ok, extrude.summary
    assert extrude.data.object.dimensions_m == pytest.approx([2, 2, 2.5], abs=1e-4)
    assert extrude.data.details["selected_faces"] == 1
    assert (await health(app, "Body"))["closed"] is True

    inset = await call(
        app, "forge_edit_mesh", object="Body", operation="inset_faces", selector=top,
        thickness=0.2, depth=-0.1,
    )  # fmt: skip
    assert inset.ok and inset.data.after.faces == extrude.data.after.faces + 4
    assert (await health(app, "Body"))["closed"] is True

    moved = await call(
        app, "forge_edit_mesh", object="Body", operation="move_faces",
        selector={"box_min": [-5, -5, 2.2], "box_max": [5, 5, 3]}, offset=[0, 0, 0.5],
    )  # fmt: skip
    assert moved.ok and moved.data.object.dimensions_m[2] > 2.5

    deleted = await call(
        app, "forge_edit_mesh", object="Body", operation="delete_faces", selector={"normal": [0, 0, -1]}
    )  # fmt: skip
    assert deleted.ok
    report = await health(app, "Body")
    assert report["closed"] is False and report["boundary_edges"] == 4


async def test_bisect_plane_cuts_and_caps(app: AppContext) -> None:
    await make(app, name="Body", dimensions=[2, 2, 2], pivot="bottom")
    cut = await call(
        app, "forge_edit_mesh", object="Body", operation="bisect_plane",
        plane_point=[0, 0, 1], plane_normal=[0, 0, 1], clear="above",
    )  # fmt: skip
    assert cut.ok, cut.summary
    assert cut.data.object.dimensions_m == pytest.approx([2, 2, 1], abs=1e-4)
    assert (await health(app, "Body"))["closed"] is True
    miss = await call(
        app, "forge_edit_mesh", object="Body", operation="bisect_plane",
        plane_point=[0, 0, 50], plane_normal=[0, 0, 1],
    )  # fmt: skip
    assert not miss.ok and "does not intersect" in miss.error.message


async def test_edit_mesh_selector_validation(app: AppContext) -> None:
    await make(app, name="Body")
    no_match = await call(
        app, "forge_edit_mesh", object="Body", operation="delete_faces",
        selector={"box_min": [50, 50, 50], "box_max": [60, 60, 60]},
    )  # fmt: skip
    assert not no_match.ok and "no faces" in no_match.error.message
    bad_index = await call(
        app, "forge_edit_mesh", object="Body", operation="flip_normals", selector={"indices": [999]}
    )  # fmt: skip
    assert not bad_index.ok and "out of range" in bad_index.error.message
    with pytest.raises(ValidationError, match="exactly one"):
        await call(
            app, "forge_edit_mesh", object="Body", operation="delete_faces",
            selector={"all": True, "indices": [1]},
        )  # fmt: skip
    with pytest.raises(ValidationError, match="needs a 'selector'"):
        await call(app, "forge_edit_mesh", object="Body", operation="extrude_faces")
    assert (await info(app, "Body")).tris == 12


# --- cleanup / shading / pivot / transforms --------------------------------------------------


async def test_cleanup_merges_duplicate_vertices(app: AppContext) -> None:
    await make(app, name="Left", dimensions=[1, 1, 1])
    await make(app, name="Right", dimensions=[1, 1, 1], location=[1, 0, 0])
    joined = await call(app, "forge_join_objects", names=["Left", "Right"], name="Pair")
    assert joined.ok, joined.summary
    assert (await health(app, "Pair"))["duplicate_verts"] == 4  # the touching face is doubled

    result = await call(app, "forge_cleanup_mesh", objects=["Pair"])
    assert result.ok and result.data.reports[0].steps["verts_merged"] == 4
    assert result.data.reports[0].after["duplicate_verts"] == 0
    assert result.data.snapshot_id


async def test_cleanup_fills_holes_until_watertight(app: AppContext) -> None:
    await make(app, name="Open", dimensions=[1, 1, 1])
    await call(
        app, "forge_edit_mesh", object="Open", operation="delete_faces",
        selector={"normal": [0, 0, 1], "tolerance_deg": 5},
    )  # fmt: skip
    assert (await health(app, "Open"))["boundary_edges"] == 4
    healed = await call(app, "forge_cleanup_mesh", objects=["Open"], fill_holes=True)
    assert healed.ok and healed.data.reports[0].after["closed"] is True
    assert healed.data.reports[0].steps["hole_faces_added"] == 1
    capped = await call(app, "forge_cleanup_mesh", objects=["Open"], fill_holes=True)
    assert capped.data.reports[0].steps["hole_faces_added"] == 0, "nothing left to fill"


async def test_cleanup_dry_run_changes_nothing(app: AppContext) -> None:
    await make(app, name="Body")
    await call(
        app, "forge_edit_mesh", object="Body", operation="delete_faces",
        selector={"normal": [0, 0, 1], "tolerance_deg": 5},
    )  # fmt: skip
    result = await call(app, "forge_cleanup_mesh", objects=["Body"], fill_holes=True, dry_run=True)
    assert result.ok and result.data.dry_run and result.data.snapshot_id is None
    assert result.data.reports[0].applied is False and result.data.reports[0].after is None
    assert (await health(app, "Body"))["boundary_edges"] == 4


async def test_shading_modes(app: AppContext) -> None:
    await make(app, name="Box")
    await make(app, "uv_sphere", name="Ball", segments=24, rings=12)
    by_angle = await call(app, "forge_set_shading", objects=["Box", "Ball"], mode="smooth_by_angle")
    assert by_angle.ok
    results = {r.object: r for r in by_angle.data.results}
    assert results["Box"].sharp_edges == 12 and results["Box"].smooth_faces == 6
    assert results["Ball"].sharp_edges == 0
    flat = await call(app, "forge_set_shading", objects=["Ball"], mode="flat")
    assert flat.data.results[0].smooth_faces == 0


async def test_set_pivot_moves_origin_but_not_geometry(app: AppContext) -> None:
    await make(app, name="Body", dimensions=[2, 2, 4], location=[3, 4, 5])
    before = await info(app, "Body")
    result = await call(app, "forge_set_pivot", objects=["Body"], mode="bottom")
    assert result.ok, result.summary
    after = result.data.objects[0]
    assert after.location == pytest.approx([3, 4, 3], abs=1e-4)  # world z of the lowest point
    assert after.bounds_world == before.bounds_world
    top = await call(app, "forge_set_pivot", objects=["Body"], mode="top")
    assert top.data.objects[0].location[2] == pytest.approx(7, abs=1e-4)
    explicit = await call(
        app, "forge_set_pivot", objects=["Body"], mode="location", location=[0, 0, 0]
    )
    assert explicit.data.objects[0].location == pytest.approx([0, 0, 0], abs=1e-6)
    assert explicit.data.objects[0].bounds_world == before.bounds_world
    bad = await call(app, "forge_set_pivot", objects=["Ghost"], mode="center")
    assert not bad.ok and bad.error.code == "OBJECT_NOT_FOUND"


async def test_apply_transforms_bakes_scale_and_rotation(app: AppContext) -> None:
    await make(app, name="Body", dimensions=[1, 1, 1], location=[0, 0, 2])
    await call(
        app, "forge_transform_object", names=["Body"], scale=[2, 3, 4], rotation_deg=[0, 0, 90]
    )
    before = await info(app, "Body")
    result = await call(app, "forge_apply_transforms", objects=["Body"])
    assert result.ok, result.summary
    after = result.data.objects[0]
    assert after.scale == pytest.approx([1, 1, 1]) and after.rotation_deg == pytest.approx(
        [0, 0, 0]
    )
    assert after.location == pytest.approx([0, 0, 2])
    # the 90-degree turn is baked in, so x and y swap in the axis-aligned size
    assert after.dimensions_m == pytest.approx([3, 2, 4], abs=1e-4)
    assert after.bounds_world == before.bounds_world
    with pytest.raises(ValidationError, match="at least one"):
        await call(app, "forge_apply_transforms", objects=["Body"], rotation=False, scale=False)


async def test_negative_scale_is_flipped_so_normals_stay_outward(app: AppContext) -> None:
    await make(app, "cone", name="Cone", dimensions=[1, 1, 1])
    await call(app, "forge_transform_object", names=["Cone"], scale=[-1, 1, 1])
    await call(app, "forge_apply_transforms", objects=["Cone"])
    report = await health(app, "Cone")
    assert report["inconsistent_normal_faces"] == 0 and report["inverted_volume"] is False


# --- duplicate / join / separate -------------------------------------------------------------


async def test_duplicate_join_and_separate_round_trip(app: AppContext) -> None:
    await make(app, name="Bolt", dimensions=[0.1, 0.1, 0.1])
    dup = await call(app, "forge_duplicate_object", names=["Bolt"], count=3, offset=[0.3, 0, 0])
    assert dup.ok and dup.data.created == ["Bolt.001", "Bolt.002", "Bolt.003"]
    assert dup.data.objects[2].location[0] == pytest.approx(0.9)

    join = await call(
        app, "forge_join_objects", names=["Bolt", *dup.data.created], name="Row"
    )  # fmt: skip
    assert join.ok and join.data.object.tris == 48
    scene = await call(app, "forge_inspect_scene")
    assert [o.name for o in scene.data.objects] == ["Row"]

    sep = await call(app, "forge_separate_objects", object="Row", by="loose")
    assert sep.ok and len(sep.data.names) == 4 and sep.data.names[0] == "Row"
    assert all(o.tris == 12 for o in sep.data.objects)
    again = await call(app, "forge_separate_objects", object="Row", by="loose")
    assert not again.ok and "nothing to separate" in again.error.message


async def test_linked_duplicates_share_mesh_and_single_name_rule(app: AppContext) -> None:
    await make(app, name="Post")
    linked = await call(app, "forge_duplicate_object", names=["Post"], linked=True, name="PostB")
    assert linked.ok and linked.data.created == ["PostB"]
    two = await call(app, "forge_duplicate_object", names=["Post", "PostB"], name="X")
    assert not two.ok and two.error.code == "VALIDATION_ERROR"
    # editing a shared mesh makes it single-user instead of silently changing both objects
    edit = await call(app, "forge_bevel_edges", objects=["Post"], width=0.05)
    assert edit.ok and any("single-user" in w for w in edit.warnings)
    assert (await info(app, "PostB")).tris == 12


async def test_separate_by_material(app: AppContext) -> None:
    await make(app, name="Red", color="red")
    await make(app, name="Blue", color="blue", location=[2, 0, 0])
    await call(app, "forge_join_objects", names=["Red", "Blue"], name="Two")
    sep = await call(app, "forge_separate_objects", object="Two", by="material")
    assert sep.ok and len(sep.data.names) == 2
    assert sorted(len(o.materials) for o in sep.data.objects) == [1, 1]
