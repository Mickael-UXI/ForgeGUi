"""UV maps: generation (projections, seams + unwrap, packing), measurement and map management.

Quality metrics are computed with numpy on the *base* mesh (UVs belong to the mesh data, so
modifiers are ignored) in world scale, which keeps texel density comparable between objects.
Overlap and gap tests use mathutils BVH trees on the UV plane (z = 0).

``bpy.ops.uv.*`` operators are the only part that needs edit mode; they run inside
``_edit_mode`` which always restores mode, selection and tool settings.
"""

from __future__ import annotations

import contextlib
import math
from collections.abc import Iterator
from typing import Any

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from blender_runtime.commands._common import object_summary, update_depsgraph
from blender_runtime.commands._meshutil import mesh_object, mesh_objects
from blender_runtime.registry import (
    CommandContext,
    CommandError,
    InvalidParams,
    S,
    UnsupportedFeature,
    command,
)

MAX_UV_MAPS = 8  # hard limit of Blender meshes
INDEX_CAP = 25  # capped lists of offending face indices
OVERLAP_TRI_CAP = 400_000  # beyond this the overlap test is skipped (reported as unchecked)
OVERLAP_RESOLUTION = 1024  # raster size of the overlap test (pixels per side)
RASTER_CHUNK = 2_000_000  # pixel cells evaluated per numpy batch
TILED_UV = "forge_tiled_uv"  # on a mesh: the map on which one tile repeats on purpose
RASTER_PIXELS = 16_000_000  # looked at in one measurement, all triangles together
PAIR_CAP = 5_000
GAP_ISLAND_CAP = 400  # beyond this island count the gap test is skipped (reported as null)
UV_EPSILON = 1e-5  # two UVs closer than this are "the same point"
RANGE_EPSILON = 1e-4  # tolerance for the 0..1 range test
UV_AREA_EPSILON = 1e-12  # exactly-zero UV area (all coordinates equal)
AREA_EPSILON = 1e-12  # world area below this means a degenerate face (no density)
COLLAPSE_RATIO = 1e-4  # a face below this fraction of the typical UV-per-area is collapsed
FLIP_RATIO = 1e-3  # a mirrored triangle must reach this fraction of its expected UV area
STRETCH_WARN = 2.0  # anisotropy above this is worth telling the user about
FIT_PADDING = 0.0

PROJECTION_METHODS = ("box", "cylinder", "sphere")
GENERATE_METHODS = ("smart_project", "seams_unwrap", *PROJECTION_METHODS)
AXES = ("X", "Y", "Z")

# Tangent frames per dominant box-projection direction. t x b points along the face normal, so
# no island comes out mirrored.
_BOX_FRAMES: dict[int, tuple[tuple[float, float, float], tuple[float, float, float]]] = {
    0: ((0, 1, 0), (0, 0, 1)),  # +X
    1: ((0, 0, 1), (0, 1, 0)),  # -X
    2: ((0, 0, 1), (1, 0, 0)),  # +Y
    3: ((1, 0, 0), (0, 0, 1)),  # -Y
    4: ((1, 0, 0), (0, 1, 0)),  # +Z
    5: ((0, 1, 0), (1, 0, 0)),  # -Z
}


def _numpy() -> Any:
    try:
        import numpy as np
    except ImportError as exc:  # numpy ships with Blender; guard for distro builds without it
        raise UnsupportedFeature(
            "UV measurement needs numpy, which this Blender build does not provide",
            {"hint": "install python3-numpy for the Python that Blender uses"},
        ) from exc
    return np


# --- reading mesh data ---------------------------------------------------------------------


class _MeshArrays:
    """Flat numpy views of everything the UV metrics need (read-only snapshot)."""

    def __init__(self, obj: bpy.types.Object, mesh: bpy.types.Mesh, layer: Any) -> None:
        np = _numpy()
        self.np = np
        loops = len(mesh.loops)
        polys = len(mesh.polygons)
        self.loop_count = loops
        self.poly_count = polys

        raw_uv = np.empty(loops * 2, dtype=np.float32)
        layer.uv.foreach_get("vector", raw_uv)
        self.uv = raw_uv.reshape(-1, 2).astype(np.float64)

        self.loop_vertex = np.empty(loops, dtype=np.int64)
        mesh.loops.foreach_get("vertex_index", self.loop_vertex)
        self.loop_edge = np.empty(loops, dtype=np.int64)
        mesh.loops.foreach_get("edge_index", self.loop_edge)
        self.loop_start = np.empty(polys, dtype=np.int64)
        mesh.polygons.foreach_get("loop_start", self.loop_start)
        self.loop_total = np.empty(polys, dtype=np.int64)
        mesh.polygons.foreach_get("loop_total", self.loop_total)
        self.poly_of_loop = np.repeat(np.arange(polys), self.loop_total)

        mesh.calc_loop_triangles()
        tris = len(mesh.loop_triangles)
        self.tri_count = tris
        tri_loops = np.empty(tris * 3, dtype=np.int64)
        mesh.loop_triangles.foreach_get("loops", tri_loops)
        self.tri_loops = tri_loops.reshape(-1, 3)
        self.tri_poly = np.empty(tris, dtype=np.int64)
        mesh.loop_triangles.foreach_get("polygon_index", self.tri_poly)

        verts = len(mesh.vertices)
        co = np.empty(verts * 3, dtype=np.float32)
        mesh.vertices.foreach_get("co", co)
        matrix = np.array([list(row)[:3] for row in obj.matrix_world.to_3x3()], dtype=np.float64)
        self.positions = co.reshape(-1, 3).astype(np.float64) @ matrix.T

    def next_loop(self) -> Any:
        np = self.np
        start = self.loop_start[self.poly_of_loop]
        total = self.loop_total[self.poly_of_loop]
        return start + ((np.arange(self.loop_count) - start + 1) % total)


def _union_find_islands(arrays: _MeshArrays) -> tuple[Any, int]:
    """Label faces so that faces sharing a mesh edge *and* the same UV coordinates are one island."""
    np = arrays.np
    loops = arrays.loop_count
    if loops == 0:
        return np.zeros(0, dtype=np.int64), 0
    nxt = arrays.next_loop()
    va = arrays.loop_vertex
    vb = arrays.loop_vertex[nxt]
    uv_a = arrays.uv
    uv_b = arrays.uv[nxt]
    lower_first = (va < vb)[:, None]
    uv_lo = np.where(lower_first, uv_a, uv_b)
    uv_hi = np.where(lower_first, uv_b, uv_a)

    # Only plain two-face edges can join two faces into one island.
    order = np.argsort(arrays.loop_edge, kind="stable")
    _, first_pos, counts = np.unique(arrays.loop_edge[order], return_index=True, return_counts=True)
    pair_start = first_pos[counts == 2]
    l1 = order[pair_start]
    l2 = order[pair_start + 1]
    joined = (np.abs(uv_lo[l1] - uv_lo[l2]).max(axis=1) < UV_EPSILON) & (
        np.abs(uv_hi[l1] - uv_hi[l2]).max(axis=1) < UV_EPSILON
    )
    p1 = arrays.poly_of_loop[l1[joined]].tolist()
    p2 = arrays.poly_of_loop[l2[joined]].tolist()

    parent = list(range(arrays.poly_count))

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for a, b in zip(p1, p2, strict=True):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[max(ra, rb)] = min(ra, rb)
    roots = np.array([find(i) for i in range(arrays.poly_count)], dtype=np.int64)
    _, labels = np.unique(roots, return_inverse=True)
    return labels.astype(np.int64), int(labels.max()) + 1 if len(labels) else 0


# --- metrics -------------------------------------------------------------------------------


def _triangle_metrics(arrays: _MeshArrays) -> dict[str, Any]:
    """Per-triangle world area, UV area, signed UV area, density ratio and anisotropy."""
    np = arrays.np
    tri_p = arrays.positions[arrays.loop_vertex[arrays.tri_loops]]  # (T, 3, 3)
    tri_uv = arrays.uv[arrays.tri_loops]  # (T, 3, 2)
    e1 = tri_p[:, 1] - tri_p[:, 0]
    e2 = tri_p[:, 2] - tri_p[:, 0]
    cross = np.cross(e1, e2)
    area3 = 0.5 * np.linalg.norm(cross, axis=1)
    u1 = tri_uv[:, 1] - tri_uv[:, 0]
    u2 = tri_uv[:, 2] - tri_uv[:, 0]
    signed2 = 0.5 * (u1[:, 0] * u2[:, 1] - u1[:, 1] * u2[:, 0])
    area2 = np.abs(signed2)

    valid = area3 > AREA_EPSILON
    safe_area3 = np.where(valid, area3, 1.0)
    len1 = np.linalg.norm(e1, axis=1)
    safe_len1 = np.where(len1 > 0, len1, 1.0)
    xhat = e1 / safe_len1[:, None]
    normal = cross / (2.0 * safe_area3)[:, None]
    yhat = np.cross(normal, xhat)
    bx = np.einsum("ij,ij->i", e2, xhat)
    by = np.einsum("ij,ij->i", e2, yhat)
    # Jacobian J = [u1 u2] * inv([[len1, bx], [0, by]]) maps surface metres to UV units.
    safe_by = np.where(np.abs(by) > 1e-30, by, 1.0)
    inv00 = 1.0 / safe_len1
    inv01 = -bx / (safe_len1 * safe_by)
    inv11 = 1.0 / safe_by
    p = u1[:, 0] * inv00
    q = u1[:, 0] * inv01 + u2[:, 0] * inv11
    r = u1[:, 1] * inv00
    s = u1[:, 1] * inv01 + u2[:, 1] * inv11
    a = (p + s) / 2.0
    b = (p - s) / 2.0
    c = (r + q) / 2.0
    d = (r - q) / 2.0
    big = np.sqrt(a * a + d * d) + np.sqrt(b * b + c * c)
    small = np.abs(np.sqrt(a * a + d * d) - np.sqrt(b * b + c * c))
    anisotropy = np.where(small > 1e-12, big / np.where(small > 1e-12, small, 1.0), np.inf)
    anisotropy = np.where(valid & (area2 > UV_AREA_EPSILON), anisotropy, np.nan)
    ratio = np.where(valid, np.sqrt(area2 / safe_area3), np.nan)  # UV units per metre
    return {
        "area3": area3,
        "area2": area2,
        "signed2": signed2,
        "valid": valid,
        "anisotropy": anisotropy,
        "uv_per_m": ratio,
    }


def _weighted_stats(values: Any, weights: Any, np: Any) -> dict[str, float] | None:
    ok = np.isfinite(values) & (weights > 0)
    if not ok.any():
        return None
    v = values[ok]
    w = weights[ok]
    mean = float(np.average(v, weights=w))
    var = float(np.average((v - mean) ** 2, weights=w))
    return {
        "mean": mean,
        "min": float(v.min()),
        "max": float(v.max()),
        "std": math.sqrt(var),
        "cv": math.sqrt(var) / mean if mean > 0 else 0.0,
    }


def _round(value: float | None, digits: int = 4) -> float | None:
    if value is None or not math.isfinite(value):
        return None
    return round(float(value), digits)


def _uv_trees(arrays: _MeshArrays, mask: Any | None = None, shrink: float = 1.0) -> Any:
    """BVH tree over UV triangles in the z = 0 plane; indices are positions in ``selected``."""
    np = arrays.np
    selected = np.arange(arrays.tri_count) if mask is None else np.nonzero(mask)[0]
    tri_uv = arrays.uv[arrays.tri_loops[selected]]
    if shrink != 1.0:
        centre = tri_uv.mean(axis=1, keepdims=True)
        tri_uv = centre + (tri_uv - centre) * shrink
    verts = np.zeros((len(selected) * 3, 3), dtype=np.float64)
    verts[:, :2] = tri_uv.reshape(-1, 2)
    polys = [(i * 3, i * 3 + 1, i * 3 + 2) for i in range(len(selected))]
    return BVHTree.FromPolygons(verts.tolist(), polys), selected


def _rasterize(
    arrays: _MeshArrays, sel: Any, resolution: int, lo: Any, span: float, *, inclusive: bool = False
) -> Any:
    """Pixel centres covered by each selected triangle: (pixel index, selected-triangle index).

    Triangles are grouped by padded bounding-box size so each group is one numpy expression.
    Pixels are only claimed when the centre is strictly inside, so islands that merely touch
    along an edge do not collide. ``inclusive`` also claims centres exactly on an edge (a quad's
    diagonal, a shared border), which a coverage mask needs and an overlap test must not do.
    """
    np = arrays.np
    tri_uv = arrays.uv[arrays.tri_loops[sel]]
    px = (tri_uv - lo) / span * resolution
    i0 = np.maximum(np.ceil(px[:, :, 0].min(axis=1) - 0.5), 0).astype(np.int64)
    i1 = np.minimum(np.floor(px[:, :, 0].max(axis=1) - 0.5), resolution - 1).astype(np.int64)
    j0 = np.maximum(np.ceil(px[:, :, 1].min(axis=1) - 0.5), 0).astype(np.int64)
    j1 = np.minimum(np.floor(px[:, :, 1].max(axis=1) - 0.5), resolution - 1).astype(np.int64)
    side = np.maximum(i1 - i0, j1 - j0) + 1
    live = np.nonzero(side > 0)[0]
    pad = 2 ** np.ceil(np.log2(np.maximum(side[live], 1))).astype(np.int64)
    pixels: list[Any] = []
    triangles: list[Any] = []
    eps = -1e-9 if inclusive else 1e-9
    for size in np.unique(pad):
        members = live[pad == size]
        step = max(1, RASTER_CHUNK // int(size * size))
        offsets = np.arange(int(size))
        for begin in range(0, len(members), step):
            ids = members[begin : begin + step]
            gx = (i0[ids, None, None] + offsets[None, None, :]) + np.zeros((1, int(size), 1), int)
            gy = (j0[ids, None, None] + offsets[None, :, None]) + np.zeros((1, 1, int(size)), int)
            cx, cy = gx + 0.5, gy + 0.5
            a, b, c = px[ids, 0], px[ids, 1], px[ids, 2]
            ax, ay = a[:, 0, None, None], a[:, 1, None, None]
            bx, by = b[:, 0, None, None], b[:, 1, None, None]
            cxx, cyy = c[:, 0, None, None], c[:, 1, None, None]
            den = (by - cyy) * (ax - cxx) + (cxx - bx) * (ay - cyy)
            den = np.where(np.abs(den) > 1e-12, den, np.nan)
            w1 = ((by - cyy) * (cx - cxx) + (cxx - bx) * (cy - cyy)) / den
            w2 = ((cyy - ay) * (cx - cxx) + (ax - cxx) * (cy - cyy)) / den
            w3 = 1.0 - w1 - w2
            inside = (
                (w1 > eps)
                & (w2 > eps)
                & (w3 > eps)
                & (gx <= i1[ids, None, None])
                & (gy <= j1[ids, None, None])
            )
            tri_local, yy, xx = np.nonzero(inside)
            pixels.append(gy[tri_local, yy, xx] * resolution + gx[tri_local, yy, xx])
            triangles.append(ids[tri_local])
    if not pixels:
        return np.zeros(0, np.int64), np.zeros(0, np.int64)
    return np.concatenate(pixels), np.concatenate(triangles)


def _affordable(arrays: _MeshArrays, sel: Any, resolution: int, span: float) -> int:
    """Faces that all repeat one tile cover the whole map each: then a coarser grid has to do."""
    tri_uv = arrays.uv[arrays.tri_loops[sel]]
    sides = (tri_uv.max(axis=1) - tri_uv.min(axis=1)).max(axis=1) / span
    while resolution > 32 and float(((sides * resolution + 1) ** 2).sum()) > RASTER_PIXELS:
        resolution //= 2
    return resolution


def _overlap(arrays: _MeshArrays, island: Any, island_count: int, usable: Any) -> dict[str, Any]:
    """Faces of *different* islands that cover the same part of the map.

    ``mathutils`` BVH trees cannot be used here: they ignore coplanar triangles, and every UV
    triangle lies in the same plane. Instead the triangles are rasterised (pixel centres) and a
    pixel covered by two islands is an overlap; pieces thinner than one pixel can be missed.
    """
    np = arrays.np
    if arrays.tri_count > OVERLAP_TRI_CAP:
        return {"checked": False, "reason": "more than %d triangles" % OVERLAP_TRI_CAP}
    sel = np.nonzero(usable)[0]
    empty = {"checked": True, "overlapping_faces": 0, "overlapping_island_pairs": 0}
    if len(sel) == 0 or island_count < 2:
        return {**empty, "area_ratio": 0.0}
    pts = arrays.uv[arrays.tri_loops[sel]].reshape(-1, 2)
    lo = np.minimum(pts.min(axis=0), 0.0)
    span = float(max((np.maximum(pts.max(axis=0), 1.0) - lo).max(), 1e-9))
    resolution = _affordable(arrays, sel, OVERLAP_RESOLUTION, span)
    pixels, tris = _rasterize(arrays, sel, resolution, lo, span)
    hit_island = island[arrays.tri_poly[sel[tris]]]
    keys = np.unique(pixels * island_count + hit_island)
    key_pixel = keys // island_count
    key_island = keys % island_count
    distinct, first, counts = np.unique(key_pixel, return_index=True, return_counts=True)
    shared = counts >= 2
    if not shared.any():
        return {**empty, "area_ratio": 0.0, "resolution": resolution}
    hot = distinct[shared]
    in_hot = np.isin(pixels, hot)
    faces = np.unique(arrays.tri_poly[sel[tris[in_hot]]])
    starts = first[shared]
    sizes = counts[shared]
    pairs = {
        tuple(sorted(p))
        for p in zip(
            key_island[starts[sizes == 2]].tolist(),
            key_island[starts[sizes == 2] + 1].tolist(),
            strict=True,
        )
    }
    piles = zip(starts[sizes > 2][:1000].tolist(), sizes[sizes > 2][:1000].tolist(), strict=True)
    for members in {tuple(key_island[start : start + size].tolist()) for start, size in piles}:
        if len(pairs) >= PAIR_CAP:
            break
        pairs.update((a, b) for i, a in enumerate(members[:200]) for b in members[i + 1 : 200])
    return {
        "checked": True,
        "overlapping_faces": len(faces),
        "overlapping_island_pairs": len(pairs),
        "face_indices": faces[:INDEX_CAP].tolist(),
        "area_ratio": _round(len(hot) / float(resolution * resolution) * (span * span), 5),
        "resolution": resolution,
    }


def _island_gap(
    arrays: _MeshArrays, island: Any, island_count: int, usable: Any, required_uv: float
) -> dict[str, Any]:
    """Smallest distance between two islands (exact: polygon distance sits at a vertex)."""
    np = arrays.np
    if island_count < 2:
        return {"checked": True, "min_gap_uv": None, "pairs_below_required": 0}
    if island_count > GAP_ISLAND_CAP:
        return {"checked": False, "reason": "more than %d islands" % GAP_ISLAND_CAP}
    tri_island = island[arrays.tri_poly]
    boxes = np.full((island_count, 4), [np.inf, np.inf, -np.inf, -np.inf])
    for k in range(island_count):
        mask = (tri_island == k) & usable
        if not mask.any():
            continue
        pts = arrays.uv[arrays.tri_loops[mask]].reshape(-1, 2)
        boxes[k] = [pts[:, 0].min(), pts[:, 1].min(), pts[:, 0].max(), pts[:, 1].max()]
    trees: dict[int, Any] = {}
    points: dict[int, Any] = {}

    def tree_of(k: int) -> Any:
        if k not in trees:
            tri_mask = (tri_island == k) & usable
            trees[k] = _uv_trees(arrays, tri_mask)[0]
            points[k] = np.unique(
                np.round(arrays.uv[arrays.tri_loops[tri_mask]].reshape(-1, 2), 7), axis=0
            )
        return trees[k]

    def distance(a: int, b: int) -> float:
        tree = tree_of(b)
        tree_of(a)  # fills the vertex list of island a
        pts = points[a]
        best = math.inf
        for u, v in pts.tolist():
            hit = tree.find_nearest(Vector((u, v, 0.0)))
            if hit[0] is not None:
                best = min(best, float(hit[3]))
        return best

    # Exact distance of one pair costs a BVH query per vertex, so visit pairs by increasing
    # bounding-box distance (a lower bound) and stop once no pair can beat the best one or still
    # be below the required gap.
    candidates: list[tuple[float, int, int]] = []
    for a in range(island_count):
        if not np.isfinite(boxes[a][0]):
            continue
        for b in range(a + 1, island_count):
            if not np.isfinite(boxes[b][0]):
                continue
            gap_x = max(boxes[a][0] - boxes[b][2], boxes[b][0] - boxes[a][2], 0.0)
            gap_y = max(boxes[a][1] - boxes[b][3], boxes[b][1] - boxes[a][3], 0.0)
            candidates.append((math.hypot(gap_x, gap_y), a, b))
    candidates.sort()
    min_gap = math.inf
    below = 0
    for lower_bound, a, b in candidates:
        if lower_bound >= max(min_gap, required_uv):
            break
        gap = min(distance(a, b), distance(b, a))
        if gap < required_uv - UV_EPSILON:  # packing lands exactly on the margin
            below += 1
        min_gap = min(min_gap, gap)
    return {
        "checked": True,
        "min_gap_uv": _round(min_gap, 6) if math.isfinite(min_gap) else None,
        "pairs_below_required": below,
    }


def coverage_mask(obj: bpy.types.Object, layer_name: str, resolution: int) -> Any:
    """Boolean ``(resolution, resolution)`` array, row 0 at v = 0: True where a UV face covers the pixel.

    Used to measure only the pixels a bake can have written (what lies between islands is
    background or margin). A pixel counts when its centre is inside or on the edge of a triangle.
    """
    layer = obj.data.uv_layers.get(layer_name)
    if layer is None:
        raise CommandError(
            "'%s' has no UV map named '%s'" % (obj.name, layer_name),
            {"available": [uv.name for uv in obj.data.uv_layers]},
        )
    arrays = _MeshArrays(obj, obj.data, layer)
    np = arrays.np
    mask = np.zeros(resolution * resolution, dtype=bool)
    if arrays.tri_count:
        pixels, _ = _rasterize(
            arrays, np.arange(arrays.tri_count), resolution, 0.0, 1.0, inclusive=True
        )
        mask[pixels] = True
    return mask.reshape(resolution, resolution)


def analyze_layer(
    obj: bpy.types.Object, layer_name: str, texture_size: int, margin_px: float
) -> dict[str, Any]:
    """Measure one UV map of ``obj``; every number is derived from the mesh as it is now."""
    mesh = obj.data
    layer = mesh.uv_layers.get(layer_name)
    if layer is None:
        raise CommandError(
            "'%s' has no UV map named '%s'" % (obj.name, layer_name),
            {"available": [uv.name for uv in mesh.uv_layers]},
        )
    arrays = _MeshArrays(obj, mesh, layer)
    np = arrays.np
    if arrays.poly_count == 0:
        raise CommandError("'%s' has no faces, so it has nothing to unwrap" % obj.name)

    island, island_count = _union_find_islands(arrays)
    tri = _triangle_metrics(arrays)
    # A face is "collapsed" when it has (almost) no UV area for its size: never unwrapped, or
    # flattened to a line or point (cylinder caps). The test is relative to the object's typical
    # density because float32 UV noise makes an absolute epsilon unreliable.
    poly_uv_area = np.zeros(arrays.poly_count)
    np.add.at(poly_uv_area, arrays.tri_poly, tri["area2"])
    poly_area3 = np.zeros(arrays.poly_count)
    np.add.at(poly_area3, arrays.tri_poly, tri["area3"])
    real = poly_area3 > AREA_EPSILON
    ratio_poly = np.where(real, poly_uv_area / np.where(real, poly_area3, 1.0), np.nan)
    typical = float(np.nanmedian(ratio_poly)) if real.any() else 0.0
    collapsed_mask = real & (
        (poly_uv_area <= UV_AREA_EPSILON) | (ratio_poly < typical * COLLAPSE_RATIO)
    )
    collapsed = np.nonzero(collapsed_mask)[0]

    usable = tri["valid"] & (tri["area2"] > UV_AREA_EPSILON) & ~collapsed_mask[arrays.tri_poly]
    all_same = (
        bool(np.all(np.abs(arrays.uv - arrays.uv[0]) < UV_EPSILON)) if len(arrays.uv) else True
    )

    u, v = arrays.uv[:, 0], arrays.uv[:, 1]
    outside_loops = (
        (u < -RANGE_EPSILON)
        | (u > 1 + RANGE_EPSILON)
        | (v < -RANGE_EPSILON)
        | (v > 1 + RANGE_EPSILON)
    )
    outside_polys = np.unique(arrays.poly_of_loop[outside_loops])

    weights = np.where(usable, tri["area3"], 0.0)
    density = _weighted_stats(tri["uv_per_m"] * texture_size, weights, np)
    stretch = _weighted_stats(tri["anisotropy"], weights, np)
    aniso = np.where(usable, tri["anisotropy"], np.nan)
    finite_aniso = np.where(np.isfinite(aniso), aniso, -1.0)
    worst = np.argsort(-finite_aniso)[: INDEX_CAP * 2]
    worst_faces: list[int] = []
    for t in worst:
        if finite_aniso[t] <= STRETCH_WARN:
            break
        face = int(arrays.tri_poly[t])
        if face not in worst_faces:
            worst_faces.append(face)
        if len(worst_faces) >= INDEX_CAP:
            break
    if stretch is not None:
        finite = aniso[np.isfinite(aniso)]
        stretch["p95"] = float(np.percentile(finite, 95)) if len(finite) else stretch["max"]

    typical_density = float(np.nanmedian(tri["uv_per_m"][usable])) if usable.any() else 0.0
    expected2 = tri["area3"] * typical_density**2
    flipped = np.nonzero(usable & (tri["signed2"] < -FLIP_RATIO * expected2))[0]
    flipped_faces = np.unique(arrays.tri_poly[flipped])

    required_uv = 2.0 * max(margin_px, 0.0) / texture_size  # padding applies to both islands
    overlap = _overlap(arrays, island, island_count, usable)
    gap = _island_gap(arrays, island, island_count, usable, required_uv)
    if gap.get("min_gap_uv") is not None:
        gap["min_gap_px"] = _round(gap["min_gap_uv"] * texture_size, 3)
    in_range = not outside_loops.any()
    border_px = None
    if in_range and len(u):
        border_px = _round(
            min(float(u.min()), float(v.min()), 1 - float(u.max()), 1 - float(v.max()))
            * texture_size,
            3,
        )

    density_out = None
    if density is not None:
        density_out = {k: _round(val, 3) for k, val in density.items()}
        density_out["texture_size_px"] = texture_size
    stretch_out = None
    if stretch is not None:
        stretch_out = {k: _round(val, 4) for k, val in stretch.items() if k != "std"}
        stretch_out["worst_faces"] = worst_faces
    return {
        "uv_map": layer_name,
        "faces": arrays.poly_count,
        "islands": island_count,
        "uv_bounds": {
            "min": [_round(float(u.min()), 5), _round(float(v.min()), 5)],
            "max": [_round(float(u.max()), 5), _round(float(v.max()), 5)],
        },
        "uv_area": _round(float(tri["area2"].sum()), 5),
        "all_uvs_identical": all_same,
        "collapsed_faces": {
            "count": len(collapsed),
            "indices": collapsed[:INDEX_CAP].tolist(),
        },
        "out_of_range": {
            "faces": len(outside_polys),
            "indices": outside_polys[:INDEX_CAP].tolist(),
            "within_0_1": in_range,
        },
        "flipped_faces": {
            "count": len(flipped_faces),
            "indices": flipped_faces[:INDEX_CAP].tolist(),
        },
        "overlap": overlap,
        "island_gap": {**gap, "required_px": _round(2.0 * margin_px, 3)},
        "padding_px": margin_px,
        "border_gap_px": border_px,
        "texel_density_px_per_m": density_out,
        "stretch": stretch_out,
    }


def map_list(mesh: bpy.types.Mesh) -> list[dict[str, Any]]:
    return [
        {"name": uv.name, "active": bool(uv.active), "active_render": bool(uv.active_render)}
        for uv in mesh.uv_layers
    ]


@command(
    "uv.inspect",
    {
        "objects": S.list_of(S.str(max_len=63), required=True, max_items=50),
        "uv_map": S.str(default=None, max_len=63),
        "texture_size": S.int(default=1024, minimum=16, maximum=16384),
        "margin_px": S.num(default=4.0, minimum=0.0, maximum=512.0),
    },
    mutating=False,
)  # fmt: skip
def inspect_uv(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    objects = mesh_objects(params["objects"])
    results: list[dict[str, Any]] = []
    for index, obj in enumerate(objects):
        ctx.check_cancelled()
        ctx.progress(index / len(objects), "measuring UVs of %s" % obj.name)
        mesh = obj.data
        maps = map_list(mesh)
        entry: dict[str, Any] = {"object": obj.name, "uv_maps": maps, "has_uvs": bool(maps)}
        if len(maps) > 1:
            entry["multiple_maps"] = True
        wanted = params["uv_map"]
        if wanted is None:
            active = mesh.uv_layers.active
            wanted = active.name if active is not None else None
        if wanted is None:
            entry["metrics"] = None
            ctx.warn("'%s' has no UV map; run forge_generate_uv." % obj.name)
        else:
            entry["metrics"] = analyze_layer(
                obj, wanted, params["texture_size"], params["margin_px"]
            )
        results.append(entry)
    return {"results": results}


# --- generation ----------------------------------------------------------------------------


@contextlib.contextmanager
def _edit_mode(ctx: CommandContext, obj: bpy.types.Object) -> Iterator[None]:
    """Edit mode with every face selected, restoring mode, selection and UV sync afterwards."""
    view_layer = bpy.context.view_layer
    view_layer.update()  # objects linked a moment ago appear in the view layer only after this
    if obj.name not in view_layer.objects:
        raise CommandError(
            "'%s' is not in the active view layer, so it cannot be edited" % obj.name
        )
    if obj.hide_viewport:
        raise CommandError(
            "'%s' is disabled in viewports; enable it before generating UVs" % obj.name
        )
    previous_active = view_layer.objects.active
    previous_selected = [o for o in view_layer.objects if o.select_get()]
    was_hidden = obj.hide_get()
    tool = bpy.context.scene.tool_settings
    previous_sync = tool.use_uv_select_sync
    try:
        if bpy.context.object is not None and bpy.context.object.mode != "OBJECT":
            bpy.ops.object.mode_set(mode="OBJECT")
        if was_hidden:
            obj.hide_set(False)
        for other in previous_selected:
            other.select_set(False)
        obj.select_set(True)
        view_layer.objects.active = obj
        bpy.ops.object.mode_set(mode="EDIT")
        bm = bmesh.from_edit_mesh(obj.data)
        hidden = sum(1 for f in bm.faces if f.hide)
        if hidden:
            bpy.ops.mesh.reveal(select=False)
            ctx.warn(
                "'%s' had %d hidden faces; they were revealed so they get UVs." % (obj.name, hidden)
            )
        bpy.ops.mesh.select_all(action="SELECT")
        tool.use_uv_select_sync = True
        yield
    finally:
        with contextlib.suppress(Exception):
            if obj.mode != "OBJECT":
                bpy.ops.object.mode_set(mode="OBJECT")
        tool.use_uv_select_sync = previous_sync
        if was_hidden:
            obj.hide_set(True)
        obj.select_set(False)
        for other in previous_selected:
            if other.name in view_layer.objects:
                other.select_set(True)
        if previous_active is not None and previous_active.name in view_layer.objects:
            view_layer.objects.active = previous_active


def _mark_seams(obj: bpy.types.Object, angle_deg: float) -> tuple[int, int]:
    """Replace seams by every edge whose faces meet at more than ``angle_deg`` (edit mode)."""
    bm = bmesh.from_edit_mesh(obj.data)
    limit = math.radians(angle_deg)
    marked = 0
    boundary = 0
    for edge in bm.edges:
        angle = edge.calc_face_angle(None)
        sharp = angle is not None and angle > limit
        edge.seam = bool(sharp)
        marked += 1 if sharp else 0
        boundary += 1 if edge.is_boundary else 0
    bmesh.update_edit_mesh(obj.data)
    return marked, boundary


def _count_seams(obj: bpy.types.Object) -> tuple[int, int]:
    bm = bmesh.from_edit_mesh(obj.data)
    seams = sum(1 for e in bm.edges if e.seam)
    boundary = sum(1 for e in bm.edges if e.is_boundary)
    return seams, boundary


def _project(
    obj: bpy.types.Object, mesh: bpy.types.Mesh, arrays: _MeshArrays, method: str, axis: str
) -> Any:
    """UVs for box / cylinder / sphere projection in object space with the object's scale."""
    np = arrays.np
    scale = np.array([abs(s) for s in obj.scale], dtype=np.float64)
    co = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
    mesh.vertices.foreach_get("co", co)
    local = co.reshape(-1, 3).astype(np.float64) * scale
    lo, hi = local.min(axis=0), local.max(axis=0)
    centre = (lo + hi) / 2.0
    extent = float(max((hi - lo).max(), 1e-9))
    pts = local[arrays.loop_vertex] - centre

    if method == "box":
        normals = np.empty(arrays.poly_count * 3, dtype=np.float32)
        mesh.polygons.foreach_get("normal", normals)
        normals = normals.reshape(-1, 3).astype(np.float64) / np.where(scale > 0, scale, 1.0)
        dominant = np.abs(normals).argmax(axis=1)
        sign_neg = normals[np.arange(len(normals)), dominant] < 0
        group = dominant * 2 + sign_neg.astype(np.int64)  # 0:+X 1:-X 2:+Y 3:-Y 4:+Z 5:-Z
        group_of_loop = group[arrays.poly_of_loop]
        uv = np.zeros((arrays.loop_count, 2))
        for g, (t, b) in _BOX_FRAMES.items():
            mask = group_of_loop == g
            if not mask.any():
                continue
            uv[mask, 0] = pts[mask] @ np.array(t, dtype=np.float64) / extent + 0.5 + (g % 3) * 1.25
            uv[mask, 1] = pts[mask] @ np.array(b, dtype=np.float64) / extent + 0.5 + (g // 3) * 1.25
        return uv

    axis_index = AXES.index(axis)
    h_idx = axis_index
    p_idx, q_idx = [(1, 2), (2, 0), (0, 1)][axis_index]  # right-handed plane around the axis
    pp, qq, hh = pts[:, p_idx], pts[:, q_idx], pts[:, h_idx]
    radius = np.hypot(pp, qq)
    r_mean = float(max(radius.mean(), 1e-9))
    u = np.arctan2(qq, pp) / (2.0 * math.pi) + 0.5
    pole = radius < extent * 1e-6
    if method == "cylinder":
        v = (hh - hh.min()) / (2.0 * math.pi * r_mean)
    else:  # sphere: latitude, scaled so one UV unit is the same length in u and v
        v = (np.arctan2(hh, radius) / math.pi + 0.5) * 0.5

    # Faces that straddle the u = 0 / 1 cut get their low-u loops shifted by one, so they stay
    # whole instead of smearing across the map.
    keep = ~pole
    big = np.where(keep, u, -np.inf)
    small = np.where(keep, u, np.inf)
    u_max = np.full(arrays.poly_count, -np.inf)
    u_min = np.full(arrays.poly_count, np.inf)
    np.maximum.at(u_max, arrays.poly_of_loop, big)
    np.minimum.at(u_min, arrays.poly_of_loop, small)
    straddle = (u_max - u_min)[arrays.poly_of_loop] > 0.5
    u = np.where(keep & straddle & (u < 0.5), u + 1.0, u)

    # A loop at a pole has no meaningful angle: borrow the mean of its face's other loops.
    sums = np.zeros(arrays.poly_count)
    counts = np.zeros(arrays.poly_count)
    np.add.at(sums, arrays.poly_of_loop, np.where(keep, u, 0.0))
    np.add.at(counts, arrays.poly_of_loop, keep.astype(np.float64))
    mean_u = np.where(counts > 0, sums / np.where(counts > 0, counts, 1.0), 0.5)
    u = np.where(pole, mean_u[arrays.poly_of_loop], u)
    return np.stack([u, v], axis=1)


def _fit_unit_square(uv: Any, np: Any, padding: float) -> Any:
    lo = uv.min(axis=0)
    span = float(max((uv.max(axis=0) - lo).max(), 1e-12))
    scale = (1.0 - 2.0 * padding) / span
    return (uv - lo) * scale + padding


def _write_uv(layer: Any, uv: Any, np: Any) -> None:
    layer.uv.foreach_set("vector", uv.astype(np.float32).ravel())


@command(
    "uv.generate",
    {
        "objects": S.list_of(S.str(max_len=63), required=True, max_items=50),
        "method": S.str(default="smart_project", choices=GENERATE_METHODS),
        "uv_map": S.str(default="UVMap", max_len=63),
        "overwrite": S.bool(default=False),
        "make_active": S.bool(default=True),
        "angle_limit_deg": S.num(default=66.0, minimum=1.0, maximum=89.0),
        "seams": S.str(default="by_angle", choices=("by_angle", "keep")),
        "seam_angle_deg": S.num(default=60.0, minimum=1.0, maximum=179.0),
        "unwrap_algorithm": S.str(default="angle_based", choices=("angle_based", "conformal")),
        "axis": S.str(default="Z", choices=AXES),
        "pack": S.bool(default=True),
        "rotate_islands": S.bool(default=False),
        "equalize_density": S.bool(default=True),
        "margin_px": S.num(default=4.0, minimum=0.0, maximum=512.0),
        "texture_size": S.int(default=1024, minimum=16, maximum=16384),
        "target_texel_density": S.num(default=None, minimum=0.1, maximum=1_000_000.0),
    },
    mutating=True,
)  # fmt: skip
def generate(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    objects = mesh_objects(params["objects"])
    name = params["uv_map"].strip()
    if not name:
        raise InvalidParams("uv_map must not be empty")
    margin_fraction = params["margin_px"] / params["texture_size"]
    if margin_fraction >= 0.25:
        raise InvalidParams(
            "margin_px %s is %.0f%% of a %d px map; use at most %d px"
            % (
                params["margin_px"],
                margin_fraction * 100,
                params["texture_size"],
                params["texture_size"] // 8,
            ),
            {"margin_px": params["margin_px"], "texture_size": params["texture_size"]},
        )

    # Objects sharing one mesh share its UVs: process each mesh once.
    seen: dict[str, bpy.types.Object] = {}
    sharers: dict[str, list[str]] = {}
    for obj in objects:
        key = obj.data.name
        sharers.setdefault(key, []).append(obj.name)
        seen.setdefault(key, obj)
    for key, users in sharers.items():
        extra = [o.name for o in bpy.data.objects if o.type == "MESH" and o.data.name == key]
        if len(users) > 1 or len(extra) > len(users):
            ctx.warn(
                "Mesh '%s' is shared by %s; its UVs change for all of them."
                % (key, ", ".join(sorted(set(extra) | set(users))))
            )

    # Check everything that can fail cheaply before touching any mesh.
    for obj in seen.values():
        mesh = obj.data
        if not mesh.polygons:
            raise CommandError("'%s' has no faces, so it cannot be unwrapped" % obj.name)
        if mesh.uv_layers.get(name) is None and len(mesh.uv_layers) >= MAX_UV_MAPS:
            raise CommandError(
                "'%s' already has %d UV maps (Blender's limit); remove one with forge_manage_uv_textures"
                % (obj.name, MAX_UV_MAPS),
                {"uv_maps": [uv.name for uv in mesh.uv_layers]},
            )
        if mesh.uv_layers.get(name) is not None and not params["overwrite"]:
            raise CommandError(
                "'%s' already has a UV map named '%s'; pass overwrite=true to replace its coordinates, "
                "or pick another uv_map name" % (obj.name, name),
                {"uv_maps": [uv.name for uv in mesh.uv_layers]},
            )

    reports: list[dict[str, Any]] = []
    done: list[tuple[bpy.types.Object, Any]] = []
    try:
        for index, obj in enumerate(seen.values()):
            ctx.check_cancelled()
            ctx.progress(index / len(seen), "unwrapping %s" % obj.name)
            backup = _prepare_layer(obj, name)
            done.append((obj, backup))
            reports.append(_generate_one(ctx, obj, name, params, margin_fraction))
    except BaseException:
        for obj, backup in reversed(done):
            _rollback_layer(obj, name, backup)
        raise
    ctx.progress(1.0, "UV generation finished")

    depsgraph = update_depsgraph()
    return {
        "reports": reports,
        "objects": [object_summary(o, depsgraph) for o in seen.values()],
    }


def _prepare_layer(obj: bpy.types.Object, name: str) -> dict[str, Any]:
    """Create the map (or remember the old one) so a failure can put things back."""
    np = _numpy()
    mesh = obj.data
    existing = mesh.uv_layers.get(name)
    state: dict[str, Any] = {
        "created": existing is None,
        "active": mesh.uv_layers.active.name if mesh.uv_layers.active else None,
        "active_render": next((uv.name for uv in mesh.uv_layers if uv.active_render), None),
        "seams": None,
    }
    if existing is not None:
        raw = np.empty(len(mesh.loops) * 2, dtype=np.float32)
        existing.uv.foreach_get("vector", raw)
        state["uv"] = raw
    else:
        mesh.uv_layers.new(name=name, do_init=False)
    state["seams"] = [bool(e.use_seam) for e in mesh.edges]
    return state


def _rollback_layer(obj: bpy.types.Object, name: str, state: dict[str, Any]) -> None:
    mesh = obj.data
    with contextlib.suppress(Exception):
        if obj.mode != "OBJECT":
            bpy.ops.object.mode_set(mode="OBJECT")
    layer = mesh.uv_layers.get(name)
    if state["created"]:
        if layer is not None:
            mesh.uv_layers.remove(layer)
    elif layer is not None and "uv" in state:
        layer.uv.foreach_set("vector", state["uv"])
    seams = state.get("seams")
    if seams is not None and len(seams) == len(mesh.edges):
        mesh.edges.foreach_set("use_seam", seams)
    for key, attr in (("active", "active"), ("active_render", "active_render")):
        target = mesh.uv_layers.get(state[key]) if state[key] else None
        if target is not None:
            setattr(target, attr, True)
    mesh.update()


def _generate_one(
    ctx: CommandContext,
    obj: bpy.types.Object,
    name: str,
    params: dict[str, Any],
    margin_fraction: float,
) -> dict[str, Any]:
    np = _numpy()
    mesh = obj.data
    layer = mesh.uv_layers.get(name)
    mesh.uv_layers.active = layer  # the UV operators work on the active map
    method = params["method"]
    notes: dict[str, Any] = {}

    if method in PROJECTION_METHODS:
        arrays = _MeshArrays(obj, mesh, layer)
        uv = _project(obj, mesh, arrays, method, params["axis"])
        _write_uv(layer, _fit_unit_square(uv, np, FIT_PADDING), np)
        mesh.update()

    with _edit_mode(ctx, obj):
        if method == "smart_project":
            bpy.ops.uv.smart_project(
                angle_limit=math.radians(params["angle_limit_deg"]),
                margin_method="FRACTION",
                island_margin=margin_fraction,
                area_weight=0.0,
                correct_aspect=True,
                scale_to_bounds=False,
            )
        elif method == "seams_unwrap":
            if params["seams"] == "by_angle":
                marked, boundary = _mark_seams(obj, params["seam_angle_deg"])
            else:
                marked, boundary = _count_seams(obj)
            notes["seams"] = marked
            if marked == 0 and boundary == 0:
                raise CommandError(
                    "'%s' is a closed surface with no seams, so unwrapping would collapse it"
                    % obj.name,
                    {
                        "seam_angle_deg": params["seam_angle_deg"],
                        "hint": "lower seam_angle_deg, mark seams yourself and use seams=keep, "
                        "or use method smart_project",
                    },
                )
            algorithm = (
                "ANGLE_BASED" if params["unwrap_algorithm"] == "angle_based" else "CONFORMAL"
            )
            bpy.ops.uv.unwrap(
                method=algorithm,
                fill_holes=True,
                correct_aspect=True,
                margin_method="FRACTION",
                margin=margin_fraction,
            )
        if params["equalize_density"]:
            bpy.ops.uv.average_islands_scale(scale_uv=False, shear=False)
        if params["pack"]:
            bpy.ops.uv.pack_islands(
                udim_source="CLOSEST_UDIM",
                rotate=bool(params["rotate_islands"]),
                margin_method="FRACTION",
                margin=margin_fraction,
                scale=True,
            )
    mesh.update()

    if params["make_active"]:
        layer = mesh.uv_layers.get(name)
        mesh.uv_layers.active = layer
        layer.active_render = True

    if mesh.get(TILED_UV) == name:
        del mesh[TILED_UV]
    metrics = analyze_layer(obj, name, params["texture_size"], params["margin_px"])
    _judge(ctx, obj, params, metrics, notes)
    return {"object": obj.name, "method": method, **notes, "metrics": metrics}


def _judge(
    ctx: CommandContext,
    obj: bpy.types.Object,
    params: dict[str, Any],
    metrics: dict[str, Any],
    notes: dict[str, Any],
) -> None:
    """Turn the metrics into plain-language warnings (and the density-target verdict)."""
    if metrics["collapsed_faces"]["count"]:
        ctx.warn(
            "%d face(s) of '%s' have no UV area (for example cylinder caps under a cylinder "
            "projection); use box or smart_project for them."
            % (metrics["collapsed_faces"]["count"], obj.name)
        )
    if not metrics["out_of_range"]["within_0_1"]:
        ctx.warn("UVs of '%s' leave the 0..1 square; textures will tile or clamp there." % obj.name)
    overlap = metrics["overlap"]
    if overlap.get("overlapping_faces"):
        ctx.warn(
            "%d face(s) of '%s' overlap other islands; baking and painting will conflict."
            % (overlap["overlapping_faces"], obj.name)
        )
    stretch = metrics["stretch"]
    if stretch is not None and stretch["p95"] is not None and stretch["p95"] > STRETCH_WARN:
        ctx.warn(
            "'%s' is noticeably stretched (the worst 5%% of faces are at least %.2f:1, the worst "
            "%.2f:1); try seams_unwrap with more seams or a smaller angle_limit_deg."
            % (obj.name, stretch["p95"], stretch["max"] or 0.0)
        )
    target = params["target_texel_density"]
    density = metrics["texel_density_px_per_m"]
    if target is not None and density is not None and density["mean"]:
        size = params["texture_size"]
        needed = size * target / density["mean"]
        notes["texel_density_target"] = {
            "target_px_per_m": target,
            "achieved_px_per_m": density["mean"],
            "met": density["mean"] >= target * 0.98,
            "texture_size_needed_px": int(2 ** math.ceil(math.log2(max(needed, 1.0)))),
        }
        if not notes["texel_density_target"]["met"]:
            ctx.warn(
                "'%s' reaches %.0f px/m on a %d px map; %d px per side would meet the target of %.0f px/m."
                % (
                    obj.name,
                    density["mean"],
                    size,
                    notes["texel_density_target"]["texture_size_needed_px"],
                    target,
                )
            )


# --- map management ------------------------------------------------------------------------


@command(
    "uv.manage",
    {
        "object": S.str(required=True, max_len=63),
        "action": S.str(
            required=True,
            choices=("list", "add", "duplicate", "rename", "remove", "set_active", "set_render"),
        ),
        "name": S.str(default=None, max_len=63),
        "new_name": S.str(default=None, max_len=63),
    },
    mutating=True,
)  # fmt: skip
def manage(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    obj = mesh_object(params["object"])
    mesh = obj.data
    action = params["action"]
    name = params["name"]
    new_name = params["new_name"]

    def existing(label: str) -> Any:
        if not name:
            raise InvalidParams("action '%s' needs name (the UV map to %s)" % (action, label))
        layer = mesh.uv_layers.get(name)
        if layer is None:
            raise CommandError(
                "'%s' has no UV map named '%s'" % (obj.name, name),
                {"available": [uv.name for uv in mesh.uv_layers]},
            )
        return layer

    def check_new(label: str) -> str:
        if not label or not label.strip():
            raise InvalidParams("action '%s' needs new_name" % action)
        label = label.strip()
        if mesh.uv_layers.get(label) is not None:
            raise CommandError(
                "'%s' already has a UV map named '%s'" % (obj.name, label),
                {"available": [uv.name for uv in mesh.uv_layers]},
            )
        if len(mesh.uv_layers) >= MAX_UV_MAPS:
            raise CommandError(
                "'%s' already has %d UV maps (Blender's limit)" % (obj.name, MAX_UV_MAPS)
            )
        return label

    if action == "add":
        mesh.uv_layers.new(name=check_new(new_name or name or ""), do_init=False)
    elif action == "duplicate":
        source = existing("duplicate")
        label = check_new(new_name or "")
        np = _numpy()
        raw = np.empty(len(mesh.loops) * 2, dtype=np.float32)
        source.uv.foreach_get("vector", raw)
        copy = mesh.uv_layers.new(name=label, do_init=False)
        copy.uv.foreach_set("vector", raw)
    elif action == "rename":
        layer = existing("rename")
        layer.name = check_new(new_name or "")
    elif action == "remove":
        layer = existing("remove")
        mesh.uv_layers.remove(layer)
    elif action == "set_active":
        mesh.uv_layers.active = existing("activate")
    elif action == "set_render":
        existing("use for rendering and export").active_render = True
    mesh.update()
    return {
        "object": obj.name,
        "action": action,
        "uv_maps": map_list(mesh),
    }
