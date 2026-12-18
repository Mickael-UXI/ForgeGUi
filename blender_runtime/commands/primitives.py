"""Deterministic mesh builders (bmesh only, no bpy.ops, no dependence on context state).

Each builder returns a ``bmesh.types.BMesh`` roughly centred on the origin. The caller
normalises it to the requested dimensions, so a builder's own scale does not matter.
"""

from __future__ import annotations

import math
from typing import Any

import bmesh
import bpy
from mathutils import Matrix, Vector

SMOOTH_BY_DEFAULT = {"uv_sphere", "ico_sphere", "capsule", "torus", "curve_ring", "curve_helix"}


def _new_bm(with_uv: bool = False) -> bmesh.types.BMesh:
    """Fresh bmesh. ``calc_uvs`` in bmesh.ops only writes UVs if a UV layer already exists."""
    bm = bmesh.new()
    if with_uv:
        bm.loops.layers.uv.new("UVMap")
    return bm


def build_cube(p: dict[str, Any]) -> bmesh.types.BMesh:
    bm = _new_bm(with_uv=True)
    bmesh.ops.create_cube(bm, size=1.0, calc_uvs=True)
    return bm


def build_plane(p: dict[str, Any]) -> bmesh.types.BMesh:
    bm = _new_bm(with_uv=True)
    seg = max(1, p["segments"] or 1)
    bmesh.ops.create_grid(bm, x_segments=seg, y_segments=seg, size=0.5, calc_uvs=True)
    return bm


def build_uv_sphere(p: dict[str, Any]) -> bmesh.types.BMesh:
    bm = _new_bm(with_uv=True)
    bmesh.ops.create_uvsphere(
        bm, u_segments=p["segments"], v_segments=p["rings"], radius=0.5, calc_uvs=True
    )
    return bm


def build_ico_sphere(p: dict[str, Any]) -> bmesh.types.BMesh:
    bm = _new_bm(with_uv=True)
    bmesh.ops.create_icosphere(bm, subdivisions=p["subdivisions"], radius=0.5, calc_uvs=True)
    return bm


def build_cylinder(p: dict[str, Any]) -> bmesh.types.BMesh:
    bm = _new_bm(with_uv=True)
    bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=p["segments"],
        radius1=0.5, radius2=0.5, depth=1.0, calc_uvs=True,
    )  # fmt: skip
    return bm


def build_cone(p: dict[str, Any]) -> bmesh.types.BMesh:
    bm = _new_bm(with_uv=True)
    bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=p["segments"],
        radius1=0.5, radius2=0.0, depth=1.0, calc_uvs=True,
    )  # fmt: skip
    return bm


def _quad_grid(
    bm: bmesh.types.BMesh, rows: list[list[Any]], wrap_columns: bool, wrap_rows: bool
) -> None:
    n_rows, n_cols = len(rows), len(rows[0])
    r_end = n_rows if wrap_rows else n_rows - 1
    c_end = n_cols if wrap_columns else n_cols - 1
    for r in range(r_end):
        for c in range(c_end):
            r2, c2 = (r + 1) % n_rows, (c + 1) % n_cols
            bm.faces.new((rows[r][c], rows[r][c2], rows[r2][c2], rows[r2][c]))


def build_torus(p: dict[str, Any]) -> bmesh.types.BMesh:
    bm = _new_bm()
    major_r, minor_r = 1.0, 1.0 * p["minor_ratio"]
    rows = []
    for i in range(p["segments"]):
        u = 2.0 * math.pi * i / p["segments"]
        ring = []
        for j in range(p["rings"]):
            v = 2.0 * math.pi * j / p["rings"]
            radial = major_r + minor_r * math.cos(v)
            ring.append(
                bm.verts.new((radial * math.cos(u), radial * math.sin(u), minor_r * math.sin(v)))
            )
        rows.append(ring)
    _quad_grid(bm, rows, wrap_columns=True, wrap_rows=True)
    return bm


def build_capsule(p: dict[str, Any]) -> bmesh.types.BMesh:
    """Radius-0.5 hemispheres joined by a straight section of ``cylinder_length``."""
    bm = _new_bm()
    radius, half = 0.5, p["cylinder_length"] / 2.0
    steps, segs = p["rings"], p["segments"]
    # Rings from the south pole to the north pole as (ring radius, z); poles are single verts.
    profile: list[tuple[float, float]] = []
    for k in range(1, steps + 1):  # ends exactly on the southern rim (angle 0)
        angle = -math.pi / 2.0 + (math.pi / 2.0) * k / steps
        profile.append((radius * math.cos(angle), -half + radius * math.sin(angle)))
    first_north = 0 if half > 1e-9 else 1  # skip a duplicate rim when there is no straight part
    for k in range(first_north, steps):
        angle = (math.pi / 2.0) * k / steps
        profile.append((radius * math.cos(angle), half + radius * math.sin(angle)))
    south = bm.verts.new((0.0, 0.0, -half - radius))
    north = bm.verts.new((0.0, 0.0, half + radius))
    rows = [
        [
            bm.verts.new(
                (rad * math.cos(2 * math.pi * s / segs), rad * math.sin(2 * math.pi * s / segs), z)
            )
            for s in range(segs)
        ]
        for rad, z in profile
    ]
    if len(rows) > 1:
        _quad_grid(bm, rows, wrap_columns=True, wrap_rows=False)
    for s in range(segs):
        s2 = (s + 1) % segs
        bm.faces.new((south, rows[0][s2], rows[0][s]))
        bm.faces.new((north, rows[-1][s], rows[-1][s2]))
    return bm


def _mesh_to_bm(mesh: bpy.types.Mesh) -> bmesh.types.BMesh:
    bm = _new_bm()
    bm.from_mesh(mesh)
    return bm


def _curve_object_to_bm(curve: bpy.types.Curve, name: str) -> bmesh.types.BMesh:
    """Evaluate a curve datablock (bevel/extrude) into a bmesh without bpy.ops."""
    scene = bpy.context.scene
    temp = bpy.data.objects.new(name + "_forge_tmp", curve)
    scene.collection.objects.link(temp)
    try:
        bpy.context.view_layer.update()
        depsgraph = bpy.context.evaluated_depsgraph_get()
        mesh = bpy.data.meshes.new_from_object(temp.evaluated_get(depsgraph), depsgraph=depsgraph)
        bm = _mesh_to_bm(mesh)
        bpy.data.meshes.remove(mesh)
        return bm
    finally:
        bpy.data.objects.remove(temp)
        bpy.data.curves.remove(curve)


def _poly_curve(name: str, points: list[tuple[float, float, float]], closed: bool, bevel: float):
    curve = bpy.data.curves.new(name + "_forge_curve", "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = bevel
    curve.bevel_resolution = 3
    curve.use_fill_caps = True
    spline = curve.splines.new("POLY")
    spline.points.add(len(points) - 1)
    for i, (x, y, z) in enumerate(points):
        spline.points[i].co = (x, y, z, 1.0)
    spline.use_cyclic_u = closed
    return curve


def build_curve_ring(p: dict[str, Any], name: str) -> bmesh.types.BMesh:
    n = max(8, p["segments"])
    pts = [
        (math.cos(2 * math.pi * i / n), math.sin(2 * math.pi * i / n), 0.0) for i in range(n)
    ]
    return _curve_object_to_bm(_poly_curve(name, pts, True, p["minor_ratio"]), name)


def build_curve_helix(p: dict[str, Any], name: str) -> bmesh.types.BMesh:
    turns = p["turns"]
    n = max(8, int(p["segments"] * turns))
    pts = [
        (
            math.cos(2 * math.pi * turns * i / (n - 1)),
            math.sin(2 * math.pi * turns * i / (n - 1)),
            2.0 * i / (n - 1),
        )
        for i in range(n)
    ]
    return _curve_object_to_bm(_poly_curve(name, pts, False, p["minor_ratio"]), name)


def build_text(p: dict[str, Any], name: str) -> bmesh.types.BMesh:
    curve = bpy.data.curves.new(name + "_forge_text", "FONT")
    curve.body = p["text"]
    curve.size = 1.0
    curve.extrude = 0.1
    curve.align_x = "CENTER"
    curve.align_y = "CENTER"
    return _curve_object_to_bm(curve, name)


def bm_bounds(bm: bmesh.types.BMesh) -> tuple[Vector, Vector]:
    coords = [v.co for v in bm.verts]
    lo = Vector((min(c.x for c in coords), min(c.y for c in coords), min(c.z for c in coords)))
    hi = Vector((max(c.x for c in coords), max(c.y for c in coords), max(c.z for c in coords)))
    return lo, hi


def fit_to_dimensions(
    bm: bmesh.types.BMesh,
    dims: tuple[float, float, float],
    *,
    uniform: bool,
    axis_override: tuple[float, float, float] | None = None,
) -> None:
    """Scale ``bm`` so its bounding box equals ``dims`` (or fits inside it if ``uniform``).

    Scale is baked into the vertices so the object's transform stays identity (no unapplied
    scale to trip QC or engine importers later).
    """
    lo, hi = bm_bounds(bm)
    size = [max(hi[i] - lo[i], 0.0) for i in range(3)]
    if axis_override is not None:
        factors = list(axis_override)
    elif uniform:
        ratios = [dims[i] / size[i] for i in range(3) if size[i] > 1e-9]
        factors = [min(ratios)] * 3
    else:
        factors = [dims[i] / size[i] if size[i] > 1e-9 else 1.0 for i in range(3)]
    bmesh.ops.scale(bm, vec=Vector(factors), verts=bm.verts, space=Matrix.Identity(4))


def center_geometry(bm: bmesh.types.BMesh, pivot: str) -> None:
    lo, hi = bm_bounds(bm)
    centre = (lo + hi) / 2.0
    offset = Vector((-centre.x, -centre.y, -centre.z))
    if pivot == "bottom":
        offset.z = -lo.z
    bmesh.ops.translate(bm, vec=offset, verts=bm.verts)
