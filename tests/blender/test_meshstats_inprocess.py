"""Geometry health metrics and cleanup on hand-built defective meshes.

These run Blender's ``bpy`` module inside the test process (fast, and the only way to build
defects such as zero-area faces without an arbitrary-code tool). They are skipped when ``bpy``
is not installed; the launcher-based tests in test_modeling_tools.py cover the same commands over
the real worker protocol.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from typing import Any

import pytest

bpy = pytest.importorskip("bpy")
bmesh = pytest.importorskip("bmesh")

import blender_runtime.commands  # noqa: E402,F401  (registers every command)
from blender_runtime.commands import _meshstats  # noqa: E402
from blender_runtime.registry import CommandContext, dispatch  # noqa: E402

pytestmark = pytest.mark.blender


@pytest.fixture(autouse=True)
def empty_scene() -> Iterator[None]:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    yield


def run(command: str, **params: Any) -> dict[str, Any]:
    return dispatch(command, params, CommandContext())["data"]


def build(name: str, fill: Callable[[Any], None]) -> Any:
    """Create a mesh object from a BMesh filled by ``fill``."""
    bm = bmesh.new()
    fill(bm)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def measure(obj: Any) -> dict[str, Any]:
    bm = _meshstats.bmesh_of(obj, None, evaluated=False)
    try:
        return _meshstats.health(bm)
    finally:
        bm.free()


def cube(bm: Any, size: float = 1.0, offset: tuple[float, float, float] = (0, 0, 0)) -> None:
    result = bmesh.ops.create_cube(bm, size=size)
    bmesh.ops.translate(bm, verts=result["verts"], vec=offset)


def test_closed_cube_is_clean() -> None:
    stats = measure(build("Cube", cube))
    assert stats["closed"] is True and stats["inverted_volume"] is False
    for key in (
        "non_manifold_edges", "non_manifold_verts", "loose_verts", "wire_edges",
        "zero_area_faces", "duplicate_verts", "inconsistent_normal_faces",
        "self_intersecting_face_pairs", "ngons",
    ):  # fmt: skip
        assert stats[key] == 0, key
    assert stats["quads"] == 6 and stats["faces"] == 6


def test_open_mesh_reports_boundary_edges_with_indices() -> None:
    def fill(bm: Any) -> None:
        cube(bm)
        bm.faces.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[bm.faces[0]], context="FACES_ONLY")

    stats = measure(build("Open", fill))
    assert stats["closed"] is False
    assert stats["boundary_edges"] == 4 and stats["non_manifold_edges"] == 4
    assert len(stats["boundary_edge_indices"]) == 4
    assert stats["non_manifold_verts"] == 0, "corner vertices of an open box are still manifold"


def test_loose_wire_zero_area_and_duplicates_are_counted() -> None:
    def fill(bm: Any) -> None:
        cube(bm)
        bm.verts.new((5, 5, 5))  # loose vertex
        a, b = bm.verts.new((6, 0, 0)), bm.verts.new((7, 0, 0))
        bm.edges.new((a, b))  # wire edge
        p, q, r = (bm.verts.new((9, 0, 0)), bm.verts.new((10, 0, 0)), bm.verts.new((11, 0, 0)))
        bm.faces.new((p, q, r))  # three collinear points: zero area
        bm.verts.new((0.5, 0.5, 0.5))
        bm.verts.new((0.5, 0.5, 0.5))  # two vertices at the same spot

    stats = measure(build("Messy", fill))
    assert stats["loose_verts"] >= 3
    assert stats["wire_edges"] == 1
    assert stats["zero_area_faces"] == 1
    assert stats["duplicate_verts"] >= 1
    assert stats["closed"] is False


def test_inverted_and_partially_flipped_normals_are_told_apart() -> None:
    def inside_out(bm: Any) -> None:
        cube(bm)
        bmesh.ops.reverse_faces(bm, faces=list(bm.faces))

    def partly_flipped(bm: Any) -> None:
        cube(bm)
        bm.faces.ensure_lookup_table()
        bmesh.ops.reverse_faces(bm, faces=[bm.faces[0], bm.faces[1]])

    inverted = measure(build("Inverted", inside_out))
    assert inverted["inverted_volume"] is True and inverted["inconsistent_normal_faces"] == 0
    partial = measure(build("Partial", partly_flipped))
    assert partial["inverted_volume"] is False and partial["inconsistent_normal_faces"] == 2


def test_ngons_and_triangles_are_counted() -> None:
    def fill(bm: Any) -> None:
        result = bmesh.ops.create_circle(bm, cap_ends=True, radius=1.0, segments=8)
        assert result["verts"]

    stats = measure(build("Disc", fill))
    assert stats["ngons"] == 1 and stats["faces"] == 1


def test_self_intersection_heuristic_ignores_neighbours_but_finds_overlaps() -> None:
    clean = measure(build("One", cube))
    assert clean["self_intersecting_face_pairs"] == 0

    def two_overlapping(bm: Any) -> None:
        cube(bm, 1.0)
        cube(bm, 1.0, (0.5, 0.5, 0.5))

    crossing = measure(build("Two", two_overlapping))
    assert crossing["self_intersecting_face_pairs"] > 0
    assert crossing["self_intersection_samples"], "sample pairs help locate the problem"


def test_cleanup_removes_loose_geometry_and_degenerate_faces() -> None:
    def fill(bm: Any) -> None:
        cube(bm)
        bm.verts.new((5, 5, 5))
        a, b = bm.verts.new((6, 0, 0)), bm.verts.new((7, 0, 0))
        bm.edges.new((a, b))
        p, q, r = (bm.verts.new((9, 0, 0)), bm.verts.new((10, 0, 0)), bm.verts.new((11, 0, 0)))
        bm.faces.new((p, q, r))

    obj = build("Messy", fill)
    result = run("modeling.cleanup", objects=["Messy"], merge_distance=0.0001)
    after = result["reports"][0]["after"]
    assert after["loose_verts"] == 0 and after["wire_edges"] == 0 and after["zero_area_faces"] == 0
    assert after["closed"] is True
    stats = measure(obj)
    assert stats["verts"] == 8 and stats["faces"] == 6


def test_cleanup_recalculates_outward_normals_and_dry_run_is_pure() -> None:
    def fill(bm: Any) -> None:
        cube(bm)
        bmesh.ops.reverse_faces(bm, faces=list(bm.faces))

    obj = build("Inside", fill)
    preview = run("modeling.cleanup", objects=["Inside"], dry_run=True)
    assert preview["reports"][0]["applied"] is False
    assert measure(obj)["inverted_volume"] is True, "dry_run must not change the mesh"
    run("modeling.cleanup", objects=["Inside"])
    assert measure(obj)["inverted_volume"] is False


def test_cleanup_refuses_shape_keys_before_touching_anything() -> None:
    obj = build("Keyed", cube)
    obj.shape_key_add(name="Basis")
    plain = build("Plain", cube)
    with pytest.raises(Exception, match="shape keys"):
        run("modeling.cleanup", objects=["Plain", "Keyed"], merge_distance=0.5)
    assert len(plain.data.vertices) == 8, "the first object must not be half-cleaned"


def test_open_parts_are_not_called_flipped_when_all_their_faces_agree() -> None:
    def loose_sheet(bm: Any) -> None:
        cube(bm)
        made = bmesh.ops.create_grid(bm, x_segments=2, y_segments=2, size=0.2)
        bmesh.ops.translate(bm, verts=made["verts"], vec=(0, 0, -2))

    def turned_sheet(bm: Any) -> None:
        loose_sheet(bm)
        bm.faces.ensure_lookup_table()
        bmesh.ops.reverse_faces(bm, faces=[bm.faces[-1]])

    assert measure(build("Sheet", loose_sheet))["inconsistent_normal_faces"] == 0
    assert measure(build("Turned", turned_sheet))["inconsistent_normal_faces"] >= 1
