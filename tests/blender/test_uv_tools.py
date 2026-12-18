"""UV tools against a real Blender over the worker protocol (generate, inspect, manage maps)."""

from __future__ import annotations

from typing import Any

import pytest
from pydantic import ValidationError

from forge_studio.context import AppContext
from tests.helpers import call

pytestmark = pytest.mark.blender


async def make(app: AppContext, primitive: str = "cube", **kw: Any) -> None:
    result = await call(app, "forge_create_3d_object", primitive=primitive, **kw)
    assert result.ok, result.summary


async def maps(app: AppContext, name: str) -> list[str]:
    result = await call(app, "forge_manage_uv_textures", object=name, action="list")
    assert result.ok, result.summary
    return [m.name for m in result.data.uv_maps]


# --- generation -------------------------------------------------------------------------------


async def test_smart_project_makes_a_packed_map_whose_numbers_check_out(app: AppContext) -> None:
    await make(app, name="Crate", dimensions=[1, 1, 1])
    result = await call(
        app, "forge_generate_uv", objects=["Crate"], uv_map="Atlas", texture_size=1024, margin_px=8
    )
    assert result.ok, result.summary
    m = result.data.reports[0].metrics
    assert m.islands == 6 and m.uv_map == "Atlas"
    assert m.out_of_range.within_0_1 and m.overlap.overlapping_faces == 0
    assert m.collapsed_faces.count == 0 and m.flipped_faces.count == 0
    assert m.border_gap_px == pytest.approx(8.0, abs=1.0)  # padding the pack was asked for
    assert m.island_gap.min_gap_px is not None and m.island_gap.min_gap_px >= 15.0
    assert m.island_gap.pairs_below_required == 0
    density = m.texel_density_px_per_m
    assert density is not None and density.mean is not None
    assert 100 < density.mean < 1024 and (density.cv or 0) < 0.01  # cube faces all alike
    assert m.stretch is not None and m.stretch.max == pytest.approx(1.0, abs=0.01)
    assert "Atlas" in await maps(app, "Crate")

    # An independent read-back through the inspection tool must agree.
    again = await call(app, "forge_inspect_uv", objects=["Crate"], uv_map="Atlas", margin_px=8)
    assert again.ok
    read_back = again.data.results[0].metrics
    assert read_back is not None and read_back.islands == 6
    assert read_back.texel_density_px_per_m is not None
    assert read_back.texel_density_px_per_m.mean == pytest.approx(density.mean, rel=1e-3)


async def test_margin_follows_the_requested_pixels(app: AppContext) -> None:
    await make(app, name="Crate")
    narrow = await call(app, "forge_generate_uv", objects=["Crate"], uv_map="M", margin_px=2)
    wide = await call(
        app, "forge_generate_uv", objects=["Crate"], uv_map="M", overwrite=True, margin_px=16
    )
    assert narrow.ok and wide.ok
    assert narrow.data.reports[0].metrics.border_gap_px == pytest.approx(2.0, abs=0.7)
    assert wide.data.reports[0].metrics.border_gap_px == pytest.approx(16.0, abs=1.0)


PROJECTIONS = [
    ("smart_project", "cube", 6),
    ("box", "cube", 6),
    ("seams_unwrap", "cube", 6),
    ("box", "cylinder", None),
    ("smart_project", "uv_sphere", None),
    ("sphere", "uv_sphere", 1),
    ("seams_unwrap", "plane", 1),
]


@pytest.mark.parametrize(
    "method,primitive,islands", PROJECTIONS, ids=[f"{m}-{p}" for m, p, _ in PROJECTIONS]
)
async def test_every_method_gives_valid_non_overlapping_uvs(
    app: AppContext, method: str, primitive: str, islands: int | None
) -> None:
    await make(app, primitive, name="Shape", dimensions=[1, 1, 1])
    result = await call(
        app, "forge_generate_uv", objects=["Shape"], method=method, uv_map="Test", overwrite=True
    )
    assert result.ok, result.summary
    m = result.data.reports[0].metrics
    assert m.faces > 0 and m.islands >= 1
    if islands is not None:
        assert m.islands == islands
    assert m.out_of_range.within_0_1, m.uv_bounds
    assert m.overlap.checked and m.overlap.overlapping_faces == 0
    assert m.collapsed_faces.count == 0
    assert m.texel_density_px_per_m is not None and (m.texel_density_px_per_m.mean or 0) > 0
    assert m.stretch is not None and (m.stretch.p95 or 0) < 20


async def test_cylinder_projection_wraps_the_wall_and_admits_the_caps_collapse(
    app: AppContext,
) -> None:
    await make(app, "cylinder", name="Can", dimensions=[1, 1, 2])
    result = await call(app, "forge_generate_uv", objects=["Can"], method="cylinder", uv_map="Test")
    assert result.ok, result.summary
    m = result.data.reports[0].metrics
    assert m.islands == 1 and m.out_of_range.within_0_1
    assert m.collapsed_faces.count == 2  # top and bottom cap have no area in a wrap-around map
    assert any("no UV area" in w for w in result.warnings)
    assert m.stretch is not None and (m.stretch.max or 0) < 1.5  # the wall itself is clean
    assert m.flipped_faces.count == 0 and m.overlap.overlapping_faces == 0


async def test_unwrapping_a_closed_surface_without_seams_is_refused_with_advice(
    app: AppContext,
) -> None:
    await make(app, "uv_sphere", name="Ball", dimensions=[1, 1, 1])
    result = await call(
        app, "forge_generate_uv", objects=["Ball"], method="seams_unwrap", uv_map="Test"
    )
    assert not result.ok
    assert "closed surface" in result.error.message and "smart_project" in str(result.error.details)
    assert "Test" not in await maps(app, "Ball")


async def test_existing_map_needs_overwrite_and_other_names_add_maps(app: AppContext) -> None:
    await make(app, name="Crate")
    first = await call(app, "forge_generate_uv", objects=["Crate"], uv_map="Main")
    assert first.ok
    clash = await call(app, "forge_generate_uv", objects=["Crate"], uv_map="Main")
    assert not clash.ok and "overwrite=true" in clash.error.message
    other = await call(app, "forge_generate_uv", objects=["Crate"], uv_map="Second", method="box")
    assert other.ok
    names = await maps(app, "Crate")
    assert "Main" in names and "Second" in names
    # Second was generated last and made active.
    listing = await call(app, "forge_manage_uv_textures", object="Crate", action="list")
    active = [m.name for m in listing.data.uv_maps if m.active]
    assert active == ["Second"]


async def test_generation_across_objects_is_all_or_nothing(app: AppContext) -> None:
    await make(app, name="Crate")
    await make(app, "uv_sphere", name="Ball", dimensions=[1, 1, 1])
    result = await call(
        app, "forge_generate_uv", objects=["Crate", "Ball"], method="seams_unwrap", uv_map="Test"
    )
    assert not result.ok and "closed surface" in result.error.message
    assert "Test" not in await maps(app, "Crate")  # the cube was unwrapped first, then rolled back
    assert "Test" not in await maps(app, "Ball")


async def test_undo_removes_a_generated_map(app: AppContext) -> None:
    await make(app, name="Crate")
    generated = await call(app, "forge_generate_uv", objects=["Crate"], uv_map="Test")
    assert generated.ok and generated.data.snapshot_id
    assert "Test" in await maps(app, "Crate")
    undone = await call(app, "forge_undo")
    assert undone.ok, undone.summary
    assert "Test" not in await maps(app, "Crate")


async def test_shared_mesh_is_called_out(app: AppContext) -> None:
    await make(app, name="Crate")
    copies = await call(app, "forge_duplicate_object", names=["Crate"], linked=True)
    assert copies.ok, copies.summary
    result = await call(app, "forge_generate_uv", objects=["Crate"], uv_map="Test")
    assert result.ok
    assert any("shared" in w for w in result.warnings)


async def test_texel_density_target_reports_the_texture_size_that_meets_it(app: AppContext) -> None:
    await make(app, name="Crate", dimensions=[1, 1, 1])
    result = await call(
        app, "forge_generate_uv", objects=["Crate"], uv_map="Test",
        texture_size=512, target_texel_density=2000,
    )  # fmt: skip
    assert result.ok
    verdict = result.data.reports[0].texel_density_target
    assert verdict is not None and verdict["met"] is False
    achieved = result.data.reports[0].metrics.texel_density_px_per_m.mean
    # Density scales linearly with the texture size, so the answer is a power of two >= needed.
    needed = 512 * 2000 / achieved
    assert verdict["texture_size_needed_px"] >= needed
    assert verdict["texture_size_needed_px"] < needed * 2
    assert any("would meet the target" in w for w in result.warnings)
    easy = await call(
        app, "forge_generate_uv", objects=["Crate"], uv_map="Test", overwrite=True,
        texture_size=2048, target_texel_density=100,
    )  # fmt: skip
    assert easy.data.reports[0].texel_density_target["met"] is True


async def test_input_validation_names_the_problem(app: AppContext) -> None:
    await make(app, name="Crate")
    ghost = await call(app, "forge_generate_uv", objects=["Nope"])
    assert not ghost.ok and ghost.error.code == "OBJECT_NOT_FOUND"
    huge = await call(app, "forge_generate_uv", objects=["Crate"], margin_px=400, texture_size=1024)
    assert not huge.ok and "margin_px" in huge.error.message
    with pytest.raises(ValidationError):
        await call(app, "forge_generate_uv", objects=["Crate"], method="lscm")
    with pytest.raises(ValidationError):
        await call(app, "forge_generate_uv", objects=["Crate"], texture_size=8)


# --- inspection -------------------------------------------------------------------------------


async def test_joined_copies_with_identical_layouts_are_reported_as_overlapping(
    app: AppContext,
) -> None:
    await make(app, name="A", location=[0, 0, 0])
    await make(app, name="B", location=[3, 0, 0])
    for name in ("A", "B"):
        generated = await call(
            app, "forge_generate_uv", objects=[name], uv_map="UVMap", overwrite=True
        )
        assert generated.ok, generated.summary
    joined = await call(app, "forge_join_objects", names=["A", "B"], name="AB")
    assert joined.ok, joined.summary
    result = await call(app, "forge_inspect_uv", objects=["AB"])
    m = result.data.results[0].metrics
    assert m is not None and m.islands == 12
    assert m.overlap.overlapping_faces == 12  # every face of both cubes sits on another island
    assert m.overlap.overlapping_island_pairs == 6
    assert m.overlap.face_indices


async def test_inspecting_objects_without_uvs_says_so(app: AppContext) -> None:
    await make(app, name="Crate")
    await call(app, "forge_manage_uv_textures", object="Crate", action="remove", name="UVMap")
    result = await call(app, "forge_inspect_uv", objects=["Crate"])
    assert result.ok
    entry = result.data.results[0]
    if not entry.uv_maps:  # primitives may or may not start with a map
        assert entry.has_uvs is False and entry.metrics is None
        assert any("forge_generate_uv" in w for w in result.warnings)


async def test_an_empty_map_reads_as_never_unwrapped(app: AppContext) -> None:
    await make(app, name="Crate")
    added = await call(
        app, "forge_manage_uv_textures", object="Crate", action="add", new_name="Blank"
    )
    assert added.ok
    result = await call(app, "forge_inspect_uv", objects=["Crate"], uv_map="Blank")
    m = result.data.results[0].metrics
    assert m is not None
    assert m.all_uvs_identical and m.collapsed_faces.count == m.faces
    assert m.texel_density_px_per_m is None
    assert "problems found" in result.summary


async def test_inspect_flags_multiple_maps_and_validates_the_map_name(app: AppContext) -> None:
    await make(app, name="Crate")
    await call(app, "forge_generate_uv", objects=["Crate"], uv_map="One")
    await call(app, "forge_generate_uv", objects=["Crate"], uv_map="Two")
    result = await call(app, "forge_inspect_uv", objects=["Crate"])
    entry = result.data.results[0]
    assert entry.multiple_maps and {m.name for m in entry.uv_maps} >= {"One", "Two"}
    assert entry.metrics is not None and entry.metrics.uv_map == "Two"  # the active map
    bad = await call(app, "forge_inspect_uv", objects=["Crate"], uv_map="Missing")
    assert not bad.ok and "Missing" in bad.error.message


# --- map management ---------------------------------------------------------------------------


async def test_manage_maps_end_to_end(app: AppContext) -> None:
    await make(app, name="Crate")
    await call(app, "forge_generate_uv", objects=["Crate"], uv_map="Main", method="box")
    dup = await call(
        app,
        "forge_manage_uv_textures",
        object="Crate",
        action="duplicate",
        name="Main",
        new_name="Lightmap",
    )
    assert dup.ok and "Lightmap" in [m.name for m in dup.data.uv_maps]
    a = await call(app, "forge_inspect_uv", objects=["Crate"], uv_map="Main")
    b = await call(app, "forge_inspect_uv", objects=["Crate"], uv_map="Lightmap")
    assert a.data.results[0].metrics.uv_area == b.data.results[0].metrics.uv_area  # a true copy

    renamed = await call(
        app,
        "forge_manage_uv_textures",
        object="Crate",
        action="rename",
        name="Lightmap",
        new_name="Light",
    )
    assert renamed.ok and "Light" in [m.name for m in renamed.data.uv_maps]
    active = await call(
        app, "forge_manage_uv_textures", object="Crate", action="set_active", name="Main"
    )
    assert [m.name for m in active.data.uv_maps if m.active] == ["Main"]
    render = await call(
        app, "forge_manage_uv_textures", object="Crate", action="set_render", name="Light"
    )
    assert [m.name for m in render.data.uv_maps if m.active_render] == ["Light"]
    removed = await call(
        app, "forge_manage_uv_textures", object="Crate", action="remove", name="Light"
    )
    assert removed.ok and "Light" not in [m.name for m in removed.data.uv_maps]
    assert removed.data.snapshot_id  # a removal can be undone
    back = await call(app, "forge_undo")
    assert back.ok and "Light" in await maps(app, "Crate")


async def test_manage_maps_rejects_bad_requests(app: AppContext) -> None:
    await make(app, name="Crate")
    await call(app, "forge_generate_uv", objects=["Crate"], uv_map="Main")
    missing = await call(
        app, "forge_manage_uv_textures", object="Crate", action="remove", name="Nope"
    )
    assert not missing.ok and "Main" in str(missing.error.details)
    clash = await call(
        app, "forge_manage_uv_textures", object="Crate", action="add", new_name="Main"
    )
    assert not clash.ok and "already has" in clash.error.message
    with pytest.raises(ValidationError, match="needs 'name'"):
        await call(app, "forge_manage_uv_textures", object="Crate", action="rename", new_name="X")
    with pytest.raises(ValidationError, match="needs 'new_name'"):
        await call(app, "forge_manage_uv_textures", object="Crate", action="add")
    wrong = await call(app, "forge_manage_uv_textures", object="Ghost", action="list")
    assert not wrong.ok and wrong.error.code == "OBJECT_NOT_FOUND"


async def test_a_mesh_holds_at_most_eight_maps(app: AppContext) -> None:
    await make(app, name="Crate")
    existing = len(await maps(app, "Crate"))
    for index in range(8 - existing):
        added = await call(
            app, "forge_manage_uv_textures", object="Crate", action="add", new_name=f"Extra{index}"
        )
        assert added.ok, added.summary
    ninth = await call(
        app, "forge_manage_uv_textures", object="Crate", action="add", new_name="Ninth"
    )
    assert not ninth.ok and "limit" in ninth.error.message
    generated = await call(app, "forge_generate_uv", objects=["Crate"], uv_map="Ninth")
    assert not generated.ok and "limit" in generated.error.message
