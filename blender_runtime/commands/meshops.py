"""Direct mesh editing, cleanup, shading, pivots and transform baking (BMesh based, no UI ops)."""

from __future__ import annotations

import math
from typing import Any

import bmesh
import bpy
from mathutils import Matrix, Vector

from blender_runtime.commands import _meshstats
from blender_runtime.commands._common import mesh_counts, object_summary, update_depsgraph
from blender_runtime.commands._meshutil import (
    MeshBackup,
    check_tri_limit,
    ensure_single_user,
    mesh_object,
    mesh_objects,
    rebase_children,
    scene_tris,
)
from blender_runtime.registry import CommandContext, CommandError, InvalidParams, S, command

SELECTOR_KEYS = ("all", "normal", "indices", "box_min")


def _refuse_shape_keys(obj: bpy.types.Object) -> None:
    if obj.data.shape_keys is not None:
        raise CommandError(
            "'%s' has shape keys; editing its vertices would corrupt them" % obj.name,
            {"object": obj.name},
        )


def _commit(obj: bpy.types.Object, bm: bmesh.types.BMesh) -> None:
    bm.to_mesh(obj.data)
    obj.data.update()
    bm.free()


def _warn_if_scaled(ctx: CommandContext, obj: bpy.types.Object) -> None:
    if any(abs(s - 1.0) > 1e-6 for s in obj.scale):
        ctx.warn(
            "'%s' has scale %s, so distances below are in local units; run forge_apply_transforms "
            "first for exact metres." % (obj.name, [round(s, 4) for s in obj.scale])
        )


# --- face selection --------------------------------------------------------------------------


def select_faces(
    bm: bmesh.types.BMesh, obj: bpy.types.Object, selector: dict[str, Any]
) -> list[bmesh.types.BMFace]:
    """Resolve a selector (exactly one rule) to faces; an empty result is an error."""
    given = [k for k in SELECTOR_KEYS if selector.get(k) not in (None, False)]
    if len(given) != 1:
        raise InvalidParams(
            "selector needs exactly one of: all, normal, indices, box_min+box_max",
            {"given": given},
        )
    bm.faces.ensure_lookup_table()
    rule = given[0]
    if rule == "all":
        faces = list(bm.faces)
    elif rule == "indices":
        indices = selector["indices"]
        bad = [i for i in indices if not isinstance(i, int) or not 0 <= i < len(bm.faces)]
        if bad:
            raise InvalidParams(
                "face indices out of range 0..%d: %s" % (len(bm.faces) - 1, bad[:10])
            )
        faces = [bm.faces[i] for i in dict.fromkeys(indices)]
    elif rule == "normal":
        direction = Vector(selector["normal"])
        if direction.length < 1e-9:
            raise InvalidParams("selector.normal must not be the zero vector")
        direction.normalize()
        limit = math.cos(math.radians(selector.get("tolerance_deg") or 10.0))
        to_world = obj.matrix_world.to_3x3().inverted_safe().transposed()
        faces = [f for f in bm.faces if (to_world @ f.normal).normalized().dot(direction) >= limit]
    else:
        lo, hi = Vector(selector["box_min"]), Vector(selector.get("box_max") or (0, 0, 0))
        if any(lo[i] > hi[i] for i in range(3)):
            raise InvalidParams("selector.box_min must be <= box_max on every axis")
        world = obj.matrix_world
        faces = [
            f
            for f in bm.faces
            if all(
                lo[i] - 1e-6 <= (world @ f.calc_center_median())[i] <= hi[i] + 1e-6
                for i in range(3)
            )
        ]
    if not faces:
        raise CommandError(
            "the selector matched no faces", {"selector": {k: selector.get(k) for k in given}}
        )
    return faces


def _local_normal(faces: list[bmesh.types.BMFace]) -> Vector:
    total = Vector((0.0, 0.0, 0.0))
    for face in faces:
        total += face.normal * face.calc_area()
    return total.normalized() if total.length > 1e-12 else Vector((0.0, 0.0, 1.0))


def _world_length(obj: bpy.types.Object, local_vec: Vector) -> float:
    return (obj.matrix_world.to_3x3() @ local_vec).length


@command(
    "modeling.edit_mesh",
    {
        "object": S.str(required=True, max_len=63),
        "operation": S.str(
            required=True,
            choices=("extrude_faces", "inset_faces", "delete_faces", "move_faces", "flip_normals", "bisect_plane"),
        ),
        "selector": S.dict(default=None),
        "distance": S.num(default=0.1, minimum=-1000.0, maximum=1000.0),
        "thickness": S.num(default=0.05, minimum=0.0, maximum=1000.0),
        "depth": S.num(default=0.0, minimum=-1000.0, maximum=1000.0),
        "offset": S.vec(3, default=[0.0, 0.0, 0.0]),
        "plane_point": S.vec(3, default=[0.0, 0.0, 0.0]),
        "plane_normal": S.vec(3, default=[0.0, 0.0, 1.0]),
        "clear": S.str(default="none", choices=("none", "above", "below")),
        "cap": S.bool(default=True),
        "max_tris": S.int(default=None, minimum=1),
    },
    mutating=True,
)  # fmt: skip
def edit_mesh(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    obj = mesh_object(params["object"])
    _refuse_shape_keys(obj)
    op = params["operation"]
    if op != "bisect_plane" and not params["selector"]:
        raise InvalidParams("operation '%s' needs a selector" % op)
    ensure_single_user(ctx, obj)
    _warn_if_scaled(ctx, obj)
    before = mesh_counts(obj, update_depsgraph())
    scene_before = scene_tris()
    details: dict[str, Any] = {}

    with MeshBackup([obj]):
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        try:
            bm.normal_update()
            if op == "bisect_plane":
                details.update(_bisect(bm, obj, params))
            else:
                faces = select_faces(bm, obj, params["selector"])
                details["selected_faces"] = len(faces)
                if op == "extrude_faces":
                    normal = _local_normal(faces)
                    scale = max(_world_length(obj, normal), 1e-9)
                    region = bmesh.ops.extrude_face_region(bm, geom=faces)
                    verts = [e for e in region["geom"] if isinstance(e, bmesh.types.BMVert)]
                    bmesh.ops.translate(bm, verts=verts, vec=normal * (params["distance"] / scale))
                    # The region op keeps the source faces as an internal wall; drop them or the
                    # mesh ends up with edges shared by three faces.
                    bmesh.ops.delete(bm, geom=faces, context="FACES_ONLY")
                elif op == "inset_faces":
                    bmesh.ops.inset_region(
                        bm, faces=faces, thickness=params["thickness"], depth=params["depth"],
                        use_even_offset=True, use_boundary=True, use_relative_offset=False,
                    )  # fmt: skip
                elif op == "delete_faces":
                    bmesh.ops.delete(bm, geom=faces, context="FACES")
                elif op == "move_faces":
                    verts = list({v for f in faces for v in f.verts})
                    local = obj.matrix_world.to_3x3().inverted_safe() @ Vector(params["offset"])
                    bmesh.ops.translate(bm, verts=verts, vec=local)
                elif op == "flip_normals":
                    bmesh.ops.reverse_faces(bm, faces=faces)
            bm.normal_update()
            _commit(obj, bm)
        except BaseException:
            if bm.is_valid:
                bm.free()
            raise
        check_tri_limit(scene_tris(), scene_before, params["max_tris"], "Edit '%s'" % op)

    depsgraph = update_depsgraph()
    return {
        "object": object_summary(obj, depsgraph, detail=True),
        "operation": op,
        "details": details,
        "before": before,
        "after": mesh_counts(obj, depsgraph),
    }


def _bisect(bm: bmesh.types.BMesh, obj: bpy.types.Object, params: dict[str, Any]) -> dict[str, Any]:
    normal_world = Vector(params["plane_normal"])
    if normal_world.length < 1e-9:
        raise InvalidParams("plane_normal must not be the zero vector")
    inverse = obj.matrix_world.inverted_safe()
    point = inverse @ Vector(params["plane_point"])
    normal = (obj.matrix_world.to_3x3().transposed() @ normal_world).normalized()
    geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
    result = bmesh.ops.bisect_plane(
        bm, geom=geom, dist=1e-6, plane_co=point, plane_no=normal,
        clear_inner=params["clear"] == "below", clear_outer=params["clear"] == "above",
    )  # fmt: skip
    cut_edges = [e for e in result["geom_cut"] if isinstance(e, bmesh.types.BMEdge)]
    capped = 0
    if params["clear"] != "none" and params["cap"] and cut_edges:
        filled = bmesh.ops.holes_fill(bm, edges=[e for e in cut_edges if e.is_valid], sides=0)
        capped = len(filled["faces"])
    if not cut_edges:
        raise CommandError("the plane does not intersect the mesh")
    return {"cut_edges": len(cut_edges), "cap_faces": capped}


# --- cleanup ---------------------------------------------------------------------------------

CLEAN_KEYS = (
    "duplicate_verts", "loose_verts", "wire_edges", "zero_area_faces", "boundary_edges",
    "inconsistent_normal_faces", "non_manifold_edges", "inverted_volume",
)  # fmt: skip


def _quick(bm: bmesh.types.BMesh) -> dict[str, Any]:
    stats = _meshstats.health(bm, check_intersections=False)
    return {key: stats[key] for key in (*CLEAN_KEYS, "verts", "faces", "closed")}


@command(
    "modeling.cleanup",
    {
        "objects": S.list_of(S.str(max_len=63), required=True, max_items=1000),
        "merge_distance": S.num(default=0.0001, minimum=0.0, maximum=1.0),
        "delete_loose": S.bool(default=True),
        "dissolve_degenerate": S.bool(default=True),
        "fill_holes": S.bool(default=False),
        "max_hole_sides": S.int(default=0, minimum=0, maximum=1000),
        "recalc_normals": S.bool(default=True),
        "dry_run": S.bool(default=False),
    },
    mutating=True,
)  # fmt: skip
def cleanup(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    objects = mesh_objects(params["objects"])
    for obj in objects:
        _refuse_shape_keys(obj)  # check everything first: no half-cleaned scene
    reports: list[dict[str, Any]] = []
    for index, obj in enumerate(objects):
        ctx.check_cancelled()
        ctx.progress(index / len(objects), "cleaning %s" % obj.name)
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        try:
            bm.normal_update()
            before = _quick(bm)
            if params["dry_run"]:
                reports.append(
                    {"object": obj.name, "before": before, "after": None, "applied": False}
                )
                continue
            ensure_single_user(ctx, obj)
            steps = _clean_bmesh(bm, params)
            after = _quick(bm)
            _commit_clean(obj, bm)
            reports.append(
                {
                    "object": obj.name,
                    "before": before,
                    "after": after,
                    "applied": True,
                    "steps": steps,
                }
            )
        finally:
            if bm.is_valid:
                bm.free()
    depsgraph = update_depsgraph()
    return {
        "reports": reports,
        "dry_run": params["dry_run"],
        "objects": [object_summary(o, depsgraph, detail=True) for o in objects],
    }


def _commit_clean(obj: bpy.types.Object, bm: bmesh.types.BMesh) -> None:
    bm.to_mesh(obj.data)
    obj.data.update()


def _clean_bmesh(bm: bmesh.types.BMesh, params: dict[str, Any]) -> dict[str, int]:
    steps: dict[str, int] = {}
    if params["merge_distance"] > 0 and bm.verts:
        before = len(bm.verts)
        bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=params["merge_distance"])
        steps["verts_merged"] = before - len(bm.verts)
    if params["dissolve_degenerate"] and bm.edges:
        faces_before, edges_before = len(bm.faces), len(bm.edges)
        bmesh.ops.dissolve_degenerate(
            bm, edges=list(bm.edges), dist=max(params["merge_distance"], 1e-6)
        )
        flat = [f for f in bm.faces if f.calc_area() < _meshstats.AREA_EPSILON]
        if flat:
            bmesh.ops.delete(bm, geom=flat, context="FACES_ONLY")
        steps["degenerate_faces_removed"] = max(faces_before - len(bm.faces), 0)
        steps["degenerate_edges_removed"] = max(edges_before - len(bm.edges), 0)
    if params["delete_loose"]:
        has_faces = len(bm.faces) > 0
        loose_edges = [e for e in bm.edges if not e.link_faces] if has_faces else []
        if loose_edges:
            bmesh.ops.delete(bm, geom=loose_edges, context="EDGES")
        loose_verts = [v for v in bm.verts if not v.link_edges]
        if loose_verts:
            bmesh.ops.delete(bm, geom=loose_verts, context="VERTS")
        steps["loose_edges_removed"] = len(loose_edges)
        steps["loose_verts_removed"] = len(loose_verts)
    if params["fill_holes"]:
        boundary = [e for e in bm.edges if len(e.link_faces) == 1]
        faces_before = len(bm.faces)
        if boundary:
            bmesh.ops.holes_fill(bm, edges=boundary, sides=params["max_hole_sides"])
        steps["hole_faces_added"] = len(bm.faces) - faces_before
    if params["recalc_normals"] and bm.faces:
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        steps["normals_recalculated"] = len(bm.faces)
    bm.normal_update()
    return steps


# --- shading ---------------------------------------------------------------------------------


@command(
    "modeling.shading",
    {
        "objects": S.list_of(S.str(max_len=63), required=True, max_items=1000),
        "mode": S.str(required=True, choices=("smooth", "flat", "smooth_by_angle")),
        "angle_deg": S.num(default=30.0, minimum=0.1, maximum=180.0),
    },
    mutating=True,
)  # fmt: skip
def shading(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    objects = mesh_objects(params["objects"])
    limit = math.radians(params["angle_deg"])
    results = []
    for obj in objects:
        ensure_single_user(ctx, obj)
        mesh = obj.data
        sharp = 0
        if params["mode"] == "flat":
            for poly in mesh.polygons:
                poly.use_smooth = False
        elif params["mode"] == "smooth":
            for poly in mesh.polygons:
                poly.use_smooth = True
        else:
            bm = bmesh.new()
            bm.from_mesh(mesh)
            try:
                for face in bm.faces:
                    face.smooth = True
                for edge in bm.edges:
                    keep_smooth = len(edge.link_faces) != 2 or edge.calc_face_angle(0.0) <= limit
                    edge.smooth = keep_smooth
                    sharp += 0 if keep_smooth else 1
                bm.to_mesh(mesh)
            finally:
                bm.free()
            if hasattr(mesh, "use_auto_smooth"):  # Blender 4.0: sharp edges need auto smooth
                mesh.use_auto_smooth = True
                mesh.auto_smooth_angle = math.pi
        mesh.update()
        results.append(
            {
                "object": obj.name,
                "smooth_faces": sum(1 for p in mesh.polygons if p.use_smooth),
                "faces": len(mesh.polygons),
                "sharp_edges": sharp,
            }
        )
    depsgraph = update_depsgraph()
    return {
        "mode": params["mode"],
        "results": results,
        "objects": [object_summary(o, depsgraph, detail=True) for o in objects],
    }


# --- pivot -----------------------------------------------------------------------------------


def set_origin_world(ctx: CommandContext, obj: bpy.types.Object, point: Vector) -> None:
    """Move the object's origin to ``point`` (world space) without moving its geometry."""
    _refuse_shape_keys(obj)
    ensure_single_user(ctx, obj)
    old_world = obj.matrix_world.copy()
    local = old_world.inverted_safe() @ point
    obj.data.transform(Matrix.Translation(-local))
    new_world = old_world.copy()
    new_world.translation = point
    obj.matrix_world = new_world
    obj.data.update()
    bpy.context.view_layer.update()
    rebase_children(obj, old_world)


def _world_bounds_of_mesh(obj: bpy.types.Object) -> tuple[Vector, Vector]:
    corners = [obj.matrix_world @ v.co for v in obj.data.vertices]
    if not corners:
        raise CommandError("'%s' has no vertices" % obj.name)
    lo = Vector((min(c.x for c in corners), min(c.y for c in corners), min(c.z for c in corners)))
    hi = Vector((max(c.x for c in corners), max(c.y for c in corners), max(c.z for c in corners)))
    return lo, hi


@command(
    "modeling.set_pivot",
    {
        "objects": S.list_of(S.str(max_len=63), required=True, max_items=1000),
        "mode": S.str(required=True, choices=("center", "bottom", "top", "world_origin", "center_of_mass", "location")),
        "location": S.vec(3, default=None),
    },
    mutating=True,
)  # fmt: skip
def set_pivot(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    objects = mesh_objects(params["objects"])
    mode = params["mode"]
    if mode == "location" and params["location"] is None:
        raise InvalidParams("mode 'location' needs a world-space location")
    for obj in objects:
        _refuse_shape_keys(obj)
        if mode in ("center", "bottom", "top", "center_of_mass") and not obj.data.vertices:
            raise CommandError("'%s' has no vertices" % obj.name)
    moved = []
    for obj in objects:
        if mode == "world_origin":
            target = Vector((0.0, 0.0, 0.0))
        elif mode == "location":
            target = Vector(params["location"])
        elif mode == "center_of_mass":
            verts = obj.data.vertices
            if not verts:
                raise CommandError("'%s' has no vertices" % obj.name)
            mean = sum((v.co for v in verts), Vector((0.0, 0.0, 0.0))) / len(verts)
            target = obj.matrix_world @ mean
        else:
            lo, hi = _world_bounds_of_mesh(obj)
            centre = (lo + hi) / 2.0
            z = {"center": centre.z, "bottom": lo.z, "top": hi.z}[mode]
            target = Vector((centre.x, centre.y, z))
        set_origin_world(ctx, obj, target)
        moved.append({"object": obj.name, "origin_world": [round(c, 6) for c in target]})
    depsgraph = update_depsgraph()
    return {
        "mode": mode,
        "pivots": moved,
        "objects": [object_summary(o, depsgraph, detail=True) for o in objects],
    }


# --- apply transforms ------------------------------------------------------------------------


@command(
    "modeling.apply_transforms",
    {
        "objects": S.list_of(S.str(max_len=63), required=True, max_items=1000),
        "location": S.bool(default=False),
        "rotation": S.bool(default=True),
        "scale": S.bool(default=True),
    },
    mutating=True,
)  # fmt: skip
def apply_transforms(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    if not (params["location"] or params["rotation"] or params["scale"]):
        raise InvalidParams("choose at least one of location, rotation, scale")
    objects = mesh_objects(params["objects"])
    for obj in objects:
        _refuse_shape_keys(obj)
    changed = []
    for obj in objects:
        ensure_single_user(ctx, obj)
        old_world = obj.matrix_world.copy()
        basis = obj.matrix_basis.copy()
        loc, rot, sc = obj.location.copy(), obj.rotation_euler.copy(), obj.scale.copy()
        if params["location"]:
            loc = Vector((0.0, 0.0, 0.0))
        if params["rotation"]:
            rot = type(rot)((0.0, 0.0, 0.0), rot.order)
        if params["scale"]:
            sc = Vector((1.0, 1.0, 1.0))
        new_basis = Matrix.Translation(loc) @ rot.to_matrix().to_4x4() @ Matrix.Diagonal((*sc, 1.0))
        bake = new_basis.inverted_safe() @ basis
        obj.data.transform(bake)
        if bake.determinant() < 0:  # mirrored: flip faces so normals still point outward
            bm = bmesh.new()
            bm.from_mesh(obj.data)
            bmesh.ops.reverse_faces(bm, faces=list(bm.faces))
            bm.to_mesh(obj.data)
            bm.free()
        obj.location, obj.rotation_euler, obj.scale = loc, rot, sc
        obj.data.update()
        bpy.context.view_layer.update()
        rebase_children(obj, old_world)
        if obj.modifiers and params["scale"]:
            ctx.warn(
                "'%s' has modifiers; their sizes (for example bevel width) are now measured "
                "in the baked space." % obj.name
            )
        changed.append(obj.name)
    depsgraph = update_depsgraph()
    return {
        "applied": {k: params[k] for k in ("location", "rotation", "scale")},
        "objects": [object_summary(o, depsgraph, detail=True) for o in objects],
    }
