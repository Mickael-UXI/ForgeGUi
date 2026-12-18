"""UV measurement and generation on hand-built meshes with known coordinates.

Every expected number here is computed by hand from the construction (a 1 m quad that covers the
whole 0..1 square is 1024 px/m on a 1024 px map, and so on), so these tests fail if the metrics
are wrong rather than merely different. They run ``bpy`` in the test process and are skipped
when it is not installed; test_uv_tools.py covers the same commands over the worker protocol.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest

bpy = pytest.importorskip("bpy")
bmesh = pytest.importorskip("bmesh")

import blender_runtime.commands  # noqa: E402,F401  (registers every command)
from blender_runtime.commands.uv import analyze_layer  # noqa: E402
from blender_runtime.registry import CommandContext, CommandError, dispatch  # noqa: E402

pytestmark = pytest.mark.blender

Quad = tuple[tuple[float, float], tuple[float, float], tuple[float, float], tuple[float, float]]


@pytest.fixture(autouse=True)
def empty_scene() -> Iterator[None]:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    yield


def run(command: str, **params: Any) -> tuple[dict[str, Any], list[str]]:
    ctx = CommandContext()
    out = dispatch(command, params, ctx)
    return out["data"], ctx.warnings


def link(name: str, mesh: Any) -> Any:
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def quads(name: str, layout: list[tuple[tuple[float, float], Quad]]) -> Any:
    """Separate 1 m x 1 m quads, each with its own corners and the given UVs.

    ``layout`` holds (world offset in x/y, uv corners counter-clockwise from the origin corner).
    """
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    for (ox, oy), corners in layout:
        verts = [bm.verts.new((ox + x, oy + y, 0.0)) for x, y in ((0, 0), (1, 0), (1, 1), (0, 1))]
        face = bm.faces.new(verts)
        for loop, uv in zip(face.loops, corners, strict=True):
            loop[uv_layer].uv = uv
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    return link(name, mesh)


def rect(u0: float, v0: float, u1: float, v1: float) -> Quad:
    return ((u0, v0), (u1, v0), (u1, v1), (u0, v1))


def measure(obj: Any, size: int = 1024, margin: float = 4.0) -> dict[str, Any]:
    return analyze_layer(obj, "UVMap", size, margin)


# --- measurement ------------------------------------------------------------------------------


def test_a_quad_filling_the_map_is_1024_px_per_m_with_no_stretch() -> None:
    m = measure(quads("A", [((0, 0), rect(0, 0, 1, 1))]))
    assert m["islands"] == 1
    assert m["texel_density_px_per_m"]["mean"] == pytest.approx(1024.0, rel=1e-4)
    assert m["texel_density_px_per_m"]["cv"] == pytest.approx(0.0, abs=1e-6)
    assert m["stretch"]["max"] == pytest.approx(1.0, abs=1e-4)
    assert m["out_of_range"]["within_0_1"] is True
    assert m["collapsed_faces"]["count"] == 0 and m["flipped_faces"]["count"] == 0
    assert m["overlap"]["overlapping_faces"] == 0
    assert m["uv_area"] == pytest.approx(1.0, abs=1e-4)


def test_non_uniform_uv_scale_shows_up_as_exact_stretch_and_half_density() -> None:
    # u spans 1.0 and v only 0.25 for a square surface: 4:1 stretch, sqrt(0.25) = half density.
    m = measure(quads("A", [((0, 0), rect(0, 0, 1, 0.25))]))
    assert m["stretch"]["mean"] == pytest.approx(4.0, rel=1e-3)
    assert m["texel_density_px_per_m"]["mean"] == pytest.approx(512.0, rel=1e-3)


def test_texel_density_spread_between_islands_is_measured() -> None:
    # Second quad gets half the UV width and height: a quarter of the area, half the density.
    m = measure(quads("A", [((0, 0), rect(0, 0, 0.5, 0.5)), ((2, 0), rect(0.6, 0, 0.85, 0.25))]))
    density = m["texel_density_px_per_m"]
    assert density["max"] == pytest.approx(512.0, rel=1e-3)
    assert density["min"] == pytest.approx(256.0, rel=1e-3)
    assert density["mean"] == pytest.approx(384.0, rel=1e-3)  # equal world areas -> plain mean
    assert density["cv"] == pytest.approx(128.0 / 384.0, rel=1e-3)


def test_uvs_outside_the_unit_square_are_counted() -> None:
    m = measure(quads("A", [((0, 0), rect(1, 1, 2, 2)), ((2, 0), rect(0, 0, 0.5, 0.5))]))
    assert m["out_of_range"]["within_0_1"] is False
    assert m["out_of_range"]["faces"] == 1 and m["out_of_range"]["indices"] == [0]
    assert m["border_gap_px"] is None


def test_stacked_islands_are_reported_as_overlapping() -> None:
    stacked = quads("A", [((0, 0), rect(0, 0, 0.5, 0.5)), ((2, 0), rect(0, 0, 0.5, 0.5))])
    m = measure(stacked)
    assert m["islands"] == 2
    assert m["overlap"]["overlapping_faces"] == 2
    assert m["overlap"]["overlapping_island_pairs"] == 1


def test_islands_that_only_touch_do_not_overlap_but_have_zero_gap() -> None:
    m = measure(quads("A", [((0, 0), rect(0, 0, 0.5, 1)), ((2, 0), rect(0.5, 0, 1, 1))]))
    assert m["overlap"]["overlapping_faces"] == 0
    assert m["island_gap"]["min_gap_uv"] == pytest.approx(0.0, abs=1e-6)
    assert m["island_gap"]["pairs_below_required"] == 1


def test_gap_between_islands_is_exact_and_compared_with_the_required_margin() -> None:
    obj = quads("A", [((0, 0), rect(0, 0, 0.4, 1)), ((2, 0), rect(0.5, 0, 0.9, 1))])
    ok = measure(obj, 1024, margin=8)  # needs 16 px apart, has 0.1 * 1024 = 102.4
    assert ok["island_gap"]["min_gap_uv"] == pytest.approx(0.1, abs=1e-5)
    assert ok["island_gap"]["min_gap_px"] == pytest.approx(102.4, abs=0.05)
    assert ok["island_gap"]["pairs_below_required"] == 0
    tight = measure(obj, 1024, margin=60)  # needs 120 px apart
    assert tight["island_gap"]["pairs_below_required"] == 1
    assert tight["border_gap_px"] == pytest.approx(0.0, abs=1e-6)  # the left island sits on u = 0


def test_collapsed_and_never_unwrapped_faces() -> None:
    m = measure(quads("A", [((0, 0), rect(0, 0, 0, 0))]))
    assert m["collapsed_faces"]["count"] == 1
    assert m["all_uvs_identical"] is True
    assert m["texel_density_px_per_m"] is None and m["stretch"] is None


def test_a_line_shaped_face_next_to_normal_faces_is_collapsed_not_stretched() -> None:
    m = measure(quads("A", [((0, 0), rect(0, 0, 0.5, 0.5)), ((2, 0), rect(0.6, 0.1, 0.9, 0.1))]))
    assert m["collapsed_faces"]["indices"] == [1]
    assert m["stretch"]["max"] == pytest.approx(1.0, abs=1e-3)  # the line does not poison stats


def test_mirrored_islands_are_flagged() -> None:
    mirrored: Quad = ((0.9, 0), (0.6, 0), (0.6, 0.3), (0.9, 0.3))
    m = measure(quads("A", [((0, 0), rect(0, 0, 0.3, 0.3)), ((2, 0), mirrored)]))
    assert m["flipped_faces"]["count"] == 1 and m["flipped_faces"]["indices"] == [1]
    assert m["overlap"]["overlapping_faces"] == 0


def test_islands_follow_uv_connectivity_not_mesh_connectivity() -> None:
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    v = [bm.verts.new((x, y, 0.0)) for y in (0, 1) for x in (0, 1, 2)]
    faces = [bm.faces.new([v[0], v[1], v[4], v[3]]), bm.faces.new([v[1], v[2], v[5], v[4]])]

    def assign(joined: bool) -> None:
        offsets = (0.0, 0.4 if joined else 0.5)
        for face, offset in zip(faces, offsets, strict=True):
            for loop in face.loops:
                loop[uv_layer].uv = (
                    offset + (loop.vert.co.x - (0 if face is faces[0] else 1)) * 0.4,
                    loop.vert.co.y * 0.4,
                )

    mesh = bpy.data.meshes.new("Strip")
    assign(True)
    bm.to_mesh(mesh)
    obj = link("Strip", mesh)
    assert measure(obj)["islands"] == 1  # same coordinates along the shared edge
    assign(False)
    bm.to_mesh(mesh)
    assert measure(obj)["islands"] == 2  # shared edge, but the UVs are cut there
    bm.free()


def test_missing_map_names_the_available_ones() -> None:
    obj = quads("A", [((0, 0), rect(0, 0, 1, 1))])
    with pytest.raises(CommandError) as error:
        analyze_layer(obj, "Nope", 1024, 4.0)
    assert "UVMap" in error.value.data["available"]


# --- generation: state handling ---------------------------------------------------------------


def cube_object(name: str) -> Any:
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    return link(name, mesh)


def sphere_object(name: str) -> Any:
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=8, radius=0.5)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    return link(name, mesh)


def test_generate_restores_mode_selection_active_object_and_hidden_state() -> None:
    target = cube_object("Target")
    other = cube_object("Other")
    hidden = cube_object("Hidden")
    layer = bpy.context.view_layer
    other.select_set(True)
    layer.objects.active = other
    hidden.hide_set(True)

    run("uv.generate", objects=["Target"], uv_map="Atlas")
    run("uv.generate", objects=["Hidden"], uv_map="Atlas")

    assert layer.objects.active is other
    assert other.select_get() and not target.select_get() and not hidden.select_get()
    assert hidden.hide_get() is True
    assert other.mode == target.mode == hidden.mode == "OBJECT"
    assert target.data.uv_layers.active.name == "Atlas"


def test_generate_reveals_hidden_faces_and_says_so() -> None:
    obj = cube_object("Target")
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.faces.ensure_lookup_table()
    bm.faces[0].hide_set(True)
    bm.to_mesh(obj.data)
    bm.free()
    data, warnings = run("uv.generate", objects=["Target"], uv_map="Atlas")
    assert any("hidden" in w for w in warnings)
    assert data["reports"][0]["metrics"]["collapsed_faces"]["count"] == 0


def test_failed_unwrap_puts_everything_back() -> None:
    cube = cube_object("Cube")
    ball = sphere_object("Ball")
    seams_before = [e.use_seam for e in cube.data.edges]
    with pytest.raises(CommandError, match="closed surface"):
        run(
            "uv.generate",
            objects=["Cube", "Ball"],
            method="seams_unwrap",
            uv_map="Atlas",
            seam_angle_deg=60,
        )
    # The cube was unwrapped first; the failure on the sphere must undo it completely.
    assert cube.data.uv_layers.get("Atlas") is None
    assert ball.data.uv_layers.get("Atlas") is None
    assert [e.use_seam for e in cube.data.edges] == seams_before
    assert cube.mode == ball.mode == "OBJECT"


def test_refused_overwrite_leaves_the_old_coordinates_alone() -> None:
    ball = sphere_object("Ball")
    layer = ball.data.uv_layers.new(name="UVMap")
    layer.uv.foreach_set("vector", [0.25] * (len(ball.data.loops) * 2))
    with pytest.raises(CommandError, match="closed surface"):
        run("uv.generate", objects=["Ball"], method="seams_unwrap", uv_map="UVMap", overwrite=True)
    restored = ball.data.uv_layers["UVMap"]
    assert all(
        abs(d.vector[0] - 0.25) < 1e-6 and abs(d.vector[1] - 0.25) < 1e-6 for d in restored.uv
    )
    with pytest.raises(CommandError, match="already has a UV map"):
        run("uv.generate", objects=["Ball"], uv_map="UVMap")  # no overwrite flag


def test_margin_that_swallows_the_map_is_refused_before_anything_changes() -> None:
    obj = quads("B", [((0, 0), rect(0.1, 0.1, 0.4, 0.4))])
    before = [tuple(d.vector) for d in obj.data.uv_layers["UVMap"].uv]
    with pytest.raises(Exception, match="margin_px"):
        run("uv.generate", objects=["B"], uv_map="UVMap", overwrite=True, margin_px=400)
    assert [tuple(d.vector) for d in obj.data.uv_layers["UVMap"].uv] == before
