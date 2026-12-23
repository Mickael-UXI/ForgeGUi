"""Geometry health metrics shared by cleanup, mesh inspection and the QC engine.

Everything here is measured from the mesh, never assumed. Index lists are capped so a damaged
million-face mesh cannot flood a response; the counts stay exact.
"""

from __future__ import annotations

from typing import Any

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

INDEX_CAP = 25
AREA_EPSILON = 1e-10  # m^2: below this a face has no usable surface
DOUBLE_DISTANCE = 1e-5  # m: vertices closer than this are duplicates
SELF_INTERSECT_MAX_TRIS = 60_000  # BVH overlap is O(n log n) but memory-hungry; cap the check


def bmesh_of(obj: bpy.types.Object, depsgraph: bpy.types.Depsgraph | None, evaluated: bool):
    """A fresh BMesh of the object's base or modifier-evaluated mesh. The caller frees it."""
    bm = bmesh.new()
    if evaluated and depsgraph is not None:
        eval_obj = obj.evaluated_get(depsgraph)
        mesh = eval_obj.to_mesh()
        try:
            bm.from_mesh(mesh)
        finally:
            eval_obj.to_mesh_clear()
    else:
        bm.from_mesh(obj.data)
    return bm


def _cap(indices: list[int]) -> list[int]:
    return indices[:INDEX_CAP]


def health(bm: bmesh.types.BMesh, *, check_intersections: bool = True) -> dict[str, Any]:
    """Measure topology and geometry problems of ``bm`` (not modified)."""
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    boundary = [e.index for e in bm.edges if len(e.link_faces) == 1]
    wire = [e.index for e in bm.edges if len(e.link_faces) == 0]
    over_shared = [e.index for e in bm.edges if len(e.link_faces) > 2]
    non_manifold_verts = [v.index for v in bm.verts if v.link_faces and not v.is_manifold]
    loose_verts = [v.index for v in bm.verts if not v.link_edges]
    zero_area = [f.index for f in bm.faces if f.calc_area() < AREA_EPSILON]
    ngons = [f.index for f in bm.faces if len(f.verts) > 4]
    tris = sum(1 for f in bm.faces if len(f.verts) == 3)
    quads = sum(1 for f in bm.faces if len(f.verts) == 4)

    doubles = 0
    if bm.verts:
        found = bmesh.ops.find_doubles(bm, verts=list(bm.verts), dist=DOUBLE_DISTANCE)
        doubles = len(found["targetmap"])

    # Orientation: compare each face with what a consistent recalculation would give. On a
    # closed mesh recalculation points normals outward, so "every face flips" means the whole
    # mesh is inside out, while a partial flip is an inconsistent mesh.
    closed = bool(bm.faces) and not boundary and not wire and not over_shared
    inconsistent = 0
    inverted_volume = False
    if bm.faces:
        probe = bm.copy()
        try:
            probe.normal_update()
            before = {f.index: f.normal.copy() for f in probe.faces}
            bmesh.ops.recalc_face_normals(probe, faces=list(probe.faces))
            probe.faces.ensure_lookup_table()
            turned = {f.index for f in probe.faces if f.normal.dot(before[f.index]) < 0}
            inconsistent = len(turned - _guessed(bm, turned))
        finally:
            probe.free()
        if closed and inconsistent == len(bm.faces):
            inverted_volume, inconsistent = True, 0

    intersecting: list[list[int]] = []
    intersect_note = None
    if check_intersections and bm.faces:
        tri_count = sum(len(f.verts) - 2 for f in bm.faces)
        if tri_count > SELF_INTERSECT_MAX_TRIS:
            intersect_note = "skipped: %d triangles exceed the %d heuristic cap" % (
                tri_count, SELF_INTERSECT_MAX_TRIS,
            )  # fmt: skip
        else:
            intersecting = _self_intersections(bm)

    return {
        "verts": len(bm.verts),
        "edges": len(bm.edges),
        "faces": len(bm.faces),
        "tris": tris,
        "quads": quads,
        "ngons": len(ngons),
        "ngon_indices": _cap(ngons),
        "boundary_edges": len(boundary),
        "boundary_edge_indices": _cap(boundary),
        "wire_edges": len(wire),
        "over_shared_edges": len(over_shared),
        "non_manifold_edges": len(boundary) + len(over_shared),
        "non_manifold_verts": len(non_manifold_verts),
        "non_manifold_vert_indices": _cap(non_manifold_verts),
        "loose_verts": len(loose_verts),
        "loose_vert_indices": _cap(loose_verts),
        "zero_area_faces": len(zero_area),
        "zero_area_face_indices": _cap(zero_area),
        "duplicate_verts": doubles,
        "inconsistent_normal_faces": inconsistent,
        "inverted_volume": inverted_volume,
        "closed": closed,
        "self_intersecting_face_pairs": len(intersecting),
        "self_intersection_samples": intersecting[:INDEX_CAP],
        "self_intersection_note": intersect_note,
    }


def _guessed(bm: Any, turned: set[int]) -> set[int]:
    """Faces of open parts that were turned as a whole. Nothing tells which side of an open part is
    the outer one, so that is a guess of the recalculation, and all neighbours agree there."""
    guessed: set[int] = set()
    waiting = set(turned)
    while waiting:
        part, edge = set(), [waiting.pop()]
        whole, is_open = True, False
        while edge:
            face = bm.faces[edge.pop()]
            part.add(face.index)
            whole = whole and face.index in turned
            for e in face.edges:
                is_open = is_open or len(e.link_faces) == 1
                if len(e.link_faces) == 2:
                    edge += [f.index for f in e.link_faces if f.index not in part]
                    part.update(edge)
        waiting -= part
        if whole and is_open:
            guessed |= part
    return guessed


def _self_intersections(bm: bmesh.types.BMesh) -> list[list[int]]:
    """Triangle pairs that overlap although they share no vertex (a heuristic, not a proof)."""
    tris = bm.calc_loop_triangles()
    tree = BVHTree.FromBMesh(bm, epsilon=1e-6)
    pairs: list[list[int]] = []
    for a, b in tree.overlap(tree):
        if a >= b:
            continue
        va = {loop.vert.index for loop in tris[a]}
        vb = {loop.vert.index for loop in tris[b]}
        if va & vb:
            continue  # neighbours that touch at an edge or corner are normal
        fa, fb = tris[a][0].face.index, tris[b][0].face.index
        if fa != fb:
            pairs.append([fa, fb])
    return pairs


def bounds_of(bm: bmesh.types.BMesh) -> tuple[Vector, Vector] | None:
    if not bm.verts:
        return None
    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    zs = [v.co.z for v in bm.verts]
    return Vector((min(xs), min(ys), min(zs))), Vector((max(xs), max(ys), max(zs)))
