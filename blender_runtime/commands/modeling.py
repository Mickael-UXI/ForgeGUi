"""Object creation, transform and deletion."""

from __future__ import annotations

import math
from typing import Any

import bmesh
import bpy

from blender_runtime.commands import primitives as prim
from blender_runtime.commands._common import (
    carrier,
    get_objects,
    get_or_create_collection,
    get_or_create_simple_material,
    mesh_counts,
    object_summary,
    update_depsgraph,
)
from blender_runtime.registry import CommandContext, InvalidParams, S, command

PRIMITIVES = (
    "cube", "uv_sphere", "ico_sphere", "cylinder", "cone", "torus", "plane", "capsule",
    "text", "curve_ring", "curve_helix",
)  # fmt: skip
PIVOTS = ("center", "bottom")

# Natural default bounding boxes in metres when the caller gives none.
DEFAULT_DIMS: dict[str, tuple[float, float, float]] = {
    "cube": (1.0, 1.0, 1.0),
    "uv_sphere": (1.0, 1.0, 1.0),
    "ico_sphere": (1.0, 1.0, 1.0),
    "cylinder": (1.0, 1.0, 1.0),
    "cone": (1.0, 1.0, 1.0),
    "torus": (1.0, 1.0, 0.25),
    "plane": (1.0, 1.0, 0.0),
    "capsule": (0.5, 0.5, 1.0),
    "text": (0.0, 0.5, 0.1),  # x is derived from the text; y = glyph height, z = depth
    "curve_ring": (1.0, 1.0, 0.1),
    "curve_helix": (0.5, 0.5, 1.0),
}
DEFAULT_SEGMENTS = {
    "uv_sphere": (32, 16), "cylinder": (32, 1), "cone": (32, 1), "torus": (32, 16),
    "capsule": (24, 6), "plane": (1, 1), "cube": (1, 1), "ico_sphere": (1, 1),
    "text": (1, 1), "curve_ring": (48, 1), "curve_helix": (24, 1),
}  # fmt: skip

CREATE_SCHEMA = {
    "primitive": S.str(required=True, choices=PRIMITIVES),
    "name": S.str(default=None, max_len=63),
    "dimensions": S.vec(3, default=None),
    "location": S.vec(3, default=[0.0, 0.0, 0.0]),
    "rotation_deg": S.vec(3, default=[0.0, 0.0, 0.0]),
    "segments": S.int(default=None, minimum=3, maximum=1024),
    "rings": S.int(default=None, minimum=1, maximum=1024),
    "subdivisions": S.int(default=2, minimum=1, maximum=6),
    "minor_ratio": S.num(default=0.25, minimum=0.01, maximum=1.0),
    "turns": S.num(default=3.0, minimum=0.25, maximum=50.0),
    "text": S.str(default=None, max_len=200),
    "pivot": S.str(default="center", choices=PIVOTS),
    "collection": S.str(default=None, max_len=63),
    "smooth": S.bool(default=None),
    "color": S.vec(4, default=None),
    "roughness": S.num(default=0.5, minimum=0.0, maximum=1.0),
    "metallic": S.num(default=0.0, minimum=0.0, maximum=1.0),
}


def _build(kind: str, p: dict[str, Any], name: str) -> bmesh.types.BMesh:
    if kind == "cube":
        return prim.build_cube(p)
    if kind == "plane":
        return prim.build_plane(p)
    if kind == "uv_sphere":
        return prim.build_uv_sphere(p)
    if kind == "ico_sphere":
        return prim.build_ico_sphere(p)
    if kind == "cylinder":
        return prim.build_cylinder(p)
    if kind == "cone":
        return prim.build_cone(p)
    if kind == "torus":
        return prim.build_torus(p)
    if kind == "capsule":
        return prim.build_capsule(p)
    if kind == "curve_ring":
        return prim.build_curve_ring(p, name)
    if kind == "curve_helix":
        return prim.build_curve_helix(p, name)
    if kind == "text":
        if not p["text"]:
            raise InvalidParams("primitive 'text' requires the 'text' parameter")
        return prim.build_text(p, name)
    raise InvalidParams("unsupported primitive: %s" % kind)


@command("modeling.create_primitive", CREATE_SCHEMA, mutating=True)
def create_primitive(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    kind = params["primitive"]
    p = dict(params)
    seg_default, ring_default = DEFAULT_SEGMENTS[kind]
    p["segments"] = p["segments"] or seg_default
    p["rings"] = p["rings"] or ring_default
    requested = tuple(p["dimensions"]) if p["dimensions"] else None
    dims = requested or DEFAULT_DIMS[kind]
    name = p["name"] or kind.replace("_", " ").title().replace(" ", "")

    if kind == "capsule":
        # Straight section length so that the total height equals dims.z for a round capsule.
        diameter = max(min(dims[0], dims[1]), 1e-6)
        p["cylinder_length"] = max(dims[2] / diameter - 1.0, 0.0)

    ctx.progress(0.1, "building geometry")
    bm = _build(kind, p, name)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    if kind == "capsule":
        diameter = min(dims[0], dims[1])
        prim.fit_to_dimensions(bm, dims, uniform=False, axis_override=(dims[0], dims[1], diameter))
    elif kind == "text":
        # Width and height are fitted uniformly so the letter shapes stay undistorted (a zero x
        # means "no width limit"). Depth does not change how letters look, so it is set exactly.
        box = (dims[0] if dims[0] > 0 else 1e6, dims[1], 1e6)
        prim.fit_to_dimensions(bm, box, uniform=True)
        lo, hi = prim.bm_bounds(bm)
        if hi.z - lo.z > 1e-9:
            prim.fit_to_dimensions(
                bm, dims, uniform=False, axis_override=(1.0, 1.0, dims[2] / (hi.z - lo.z))
            )
    elif kind == "plane":
        prim.fit_to_dimensions(bm, (dims[0], dims[1], 1.0), uniform=False)
    else:
        prim.fit_to_dimensions(bm, dims, uniform=False)
    prim.center_geometry(bm, p["pivot"])

    ctx.progress(0.6, "creating object")
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    smooth = p["smooth"] if p["smooth"] is not None else kind in prim.SMOOTH_BY_DEFAULT
    for poly in mesh.polygons:
        poly.use_smooth = bool(smooth)
    mesh.update()

    obj = bpy.data.objects.new(name, mesh)
    get_or_create_collection(p["collection"]).objects.link(obj)
    obj.location = p["location"]
    obj.rotation_euler = [math.radians(a) for a in p["rotation_deg"]]

    if p["color"] is not None:
        obj.data.materials.append(
            get_or_create_simple_material(p["color"], p["roughness"], p["metallic"])
        )

    depsgraph = update_depsgraph()
    ctx.progress(1.0, "done")
    summary = object_summary(obj, depsgraph, detail=True)
    summary["has_uvs"] = len(mesh.uv_layers) > 0
    if not summary["has_uvs"]:
        ctx.warn("%s has no UV map." % obj.name)
    if kind == "text" and requested is not None and requested[0] > 0:
        ctx.warn("text width is derived from the glyphs; dimensions.x acts as a maximum.")
    if kind == "plane" and requested is not None and requested[2] > 0:
        ctx.warn("plane has no thickness; dimensions.z was ignored.")
    return {
        "object": summary,
        "manifest": {
            "primitive": kind,
            "segments": p["segments"],
            "rings": p["rings"],
            "pivot": p["pivot"],
            "smooth": bool(smooth),
            "dimensions_requested": list(requested) if requested else None,
        },
    }


@command(
    "modeling.transform_objects",
    {
        "names": S.list_of(S.str(max_len=63), required=True, max_items=1000),
        "location": S.vec(3, default=None),
        "rotation_deg": S.vec(3, default=None),
        "scale": S.vec(3, default=None),
        "mode": S.str(default="absolute", choices=("absolute", "relative")),
    },
    mutating=True,
)
def transform_objects(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    if not params["names"]:
        raise InvalidParams("names must contain at least one object")
    if params["location"] is None and params["rotation_deg"] is None and params["scale"] is None:
        raise InvalidParams("give at least one of location, rotation_deg or scale")
    objects = get_objects(params["names"])
    relative = params["mode"] == "relative"
    for obj in dict.fromkeys(carrier(o) for o in objects):
        if params["location"] is not None:
            loc = params["location"]
            obj.location = [obj.location[i] + loc[i] for i in range(3)] if relative else list(loc)
        if params["rotation_deg"] is not None:
            rot = [math.radians(a) for a in params["rotation_deg"]]
            obj.rotation_euler = (
                [obj.rotation_euler[i] + rot[i] for i in range(3)] if relative else rot
            )
        if params["scale"] is not None:
            sc = params["scale"]
            obj.scale = [obj.scale[i] * sc[i] for i in range(3)] if relative else list(sc)
    depsgraph = update_depsgraph()
    return {"objects": [object_summary(o, depsgraph, detail=True) for o in objects]}


@command(
    "modeling.delete_objects",
    {"names": S.list_of(S.str(max_len=63), required=True, max_items=1000)},
    mutating=True,
)
def delete_objects(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    """Delete objects, plus mesh data that nothing else uses (no orphan pile-up)."""
    if not params["names"]:
        raise InvalidParams("names must contain at least one object")
    objects = get_objects(params["names"])
    # A skeleton whose last mesh goes has no use any more.
    for rig in dict.fromkeys(carrier(o) for o in objects):
        if rig not in objects and all(child in objects for child in rig.children):
            objects.append(rig)
    clips = [
        s.action for o in objects if o.animation_data for t in o.animation_data.nla_tracks
        for s in t.strips if s.action
    ]  # fmt: skip
    removed, orphan_meshes = [], 0
    for obj in objects:
        data = obj.data
        removed.append(obj.name)
        bpy.data.objects.remove(obj, do_unlink=True)
        if isinstance(data, bpy.types.Mesh) and data.users == 0:
            bpy.data.meshes.remove(data)
            orphan_meshes += 1
    for clip in dict.fromkeys(clips):
        if clip.users == 0:
            bpy.data.actions.remove(clip)
    return {"deleted": removed, "orphan_meshes_removed": orphan_meshes}


@command(
    "modeling.object_counts",
    {"names": S.list_of(S.str(max_len=63), default=None, max_items=100000)},
)
def object_counts(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    """Cheap totals used for limit checks before and after mutations."""
    depsgraph = update_depsgraph()
    objs = get_objects(params["names"]) if params["names"] else list(bpy.context.scene.objects)
    tris = verts = 0
    for obj in objs:
        counts = mesh_counts(obj, depsgraph)
        if counts:
            tris += counts["tris"]
            verts += counts["verts"]
    return {"objects": len(objs), "tris": tris, "verts": verts}
