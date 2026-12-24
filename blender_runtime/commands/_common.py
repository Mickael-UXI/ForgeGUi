"""Helpers shared by command modules. Only place (besides commands) that imports ``bpy``."""

from __future__ import annotations

import contextlib
import difflib
import math
import warnings
from typing import Any

import bpy
from mathutils import Vector

from blender_runtime.registry import NotFound

MESH_LIKE = {"MESH", "CURVE", "SURFACE", "META", "FONT"}


def round_list(values: Any, digits: int = 6) -> list[float]:
    return [round(float(v), digits) for v in values]


def get_object(name: str) -> bpy.types.Object:
    obj = bpy.data.objects.get(name)
    if obj is None:
        close = difflib.get_close_matches(name, list(bpy.data.objects.keys()), n=3)
        raise NotFound(
            "object not found: %s" % name,
            {
                "name": name,
                "did_you_mean": close,
                "available": sorted(bpy.data.objects.keys())[:50],
            },
        )
    return obj


def get_objects(names: list[str]) -> list[bpy.types.Object]:
    """Resolve all names or fail without partial effects."""
    missing = [n for n in names if n not in bpy.data.objects]
    if missing:
        close = {
            m: difflib.get_close_matches(m, list(bpy.data.objects.keys()), n=2) for m in missing
        }
        raise NotFound(
            "object(s) not found: %s" % ", ".join(missing),
            {"missing": missing, "did_you_mean": close},
        )
    return [bpy.data.objects[n] for n in names]


def mesh_counts(obj: bpy.types.Object, depsgraph: bpy.types.Depsgraph) -> dict[str, int] | None:
    """Vertex/edge/face/triangle counts of the *evaluated* geometry (modifiers applied)."""
    if obj.type not in MESH_LIKE:
        return None
    evaluated = obj.evaluated_get(depsgraph)
    mesh = evaluated.to_mesh()
    if mesh is None:
        return None
    try:
        mesh.calc_loop_triangles()
        return {
            "verts": len(mesh.vertices),
            "edges": len(mesh.edges),
            "faces": len(mesh.polygons),
            "tris": len(mesh.loop_triangles),
            "ngons": sum(1 for p in mesh.polygons if len(p.vertices) > 4),
        }
    finally:
        evaluated.to_mesh_clear()


def world_bounds(obj: bpy.types.Object, depsgraph: bpy.types.Depsgraph) -> tuple[Vector, Vector]:
    evaluated = obj.evaluated_get(depsgraph)
    corners = [evaluated.matrix_world @ Vector(c) for c in evaluated.bound_box]
    lo = Vector((min(c.x for c in corners), min(c.y for c in corners), min(c.z for c in corners)))
    hi = Vector((max(c.x for c in corners), max(c.y for c in corners), max(c.z for c in corners)))
    return lo, hi


def scene_bounds(
    objects: list[bpy.types.Object], depsgraph: bpy.types.Depsgraph
) -> tuple[Vector, Vector] | None:
    boxes = [world_bounds(o, depsgraph) for o in objects if o.type in MESH_LIKE]
    if not boxes:
        return None
    lo = Vector(
        (min(b[0].x for b in boxes), min(b[0].y for b in boxes), min(b[0].z for b in boxes))
    )
    hi = Vector(
        (max(b[1].x for b in boxes), max(b[1].y for b in boxes), max(b[1].z for b in boxes))
    )
    return lo, hi


BACKDROP = "forge_backdrop"  # on an object that is only looked at from afar, such as the sea


def in_view(scene: bpy.types.Scene) -> list[bpy.types.Object]:
    """What a picture of the scene is about: everything, except what lies behind it."""
    shown = [o for o in scene.objects if o.type in MESH_LIKE and not o.name.startswith("_forge_")]
    return [o for o in shown if not o.get(BACKDROP)] or shown


def object_summary(
    obj: bpy.types.Object, depsgraph: bpy.types.Depsgraph, *, detail: bool = False
) -> dict[str, Any]:
    evaluated = obj.evaluated_get(depsgraph)
    summary: dict[str, Any] = {
        "name": obj.name,
        "type": obj.type,
        "location": round_list(obj.location),
        "rotation_deg": round_list(math.degrees(a) for a in obj.rotation_euler),
        "scale": round_list(obj.scale),
        "dimensions_m": round_list(evaluated.dimensions),
        "parent": obj.parent.name if obj.parent else None,
        "collections": [c.name for c in obj.users_collection],
        "visible": not obj.hide_viewport and not obj.hide_render,
    }
    counts = mesh_counts(obj, depsgraph)
    if counts is not None:
        summary.update(counts)
        mesh = obj.data
        if hasattr(mesh, "uv_layers"):
            summary["uv_layers"] = len(mesh.uv_layers)
        summary["materials"] = [s.material.name for s in obj.material_slots if s.material]
    if detail:
        lo, hi = world_bounds(obj, depsgraph)
        summary["bounds_world"] = {"min": round_list(lo), "max": round_list(hi)}
        summary["modifiers"] = [{"name": m.name, "type": m.type} for m in obj.modifiers]
        summary["vertex_groups"] = len(obj.vertex_groups)
        summary["data_name"] = obj.data.name if obj.data else None
    return summary


def enable_nodes(datablock: Any) -> None:
    """Turn on node shading for a material or world.

    ``use_nodes`` is deprecated from Blender 5.0 (node trees become unconditional) but is still
    required on 4.x, so set it where it exists and keep the deprecation noise out of the logs.
    """
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        if not datablock.use_nodes:
            datablock.use_nodes = True


def nodes_enabled(datablock: Any) -> bool:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        return bool(datablock.use_nodes and datablock.node_tree)


def srgb_to_linear(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def get_or_create_simple_material(
    rgba_srgb: list[float], roughness: float, metallic: float, name: str | None = None
) -> bpy.types.Material:
    """A minimal Principled BSDF material. Colour arrives as sRGB (what humans type)."""
    r, g, b, a = (float(x) for x in rgba_srgb)
    key = "Forge_%02X%02X%02X" % tuple(round(max(0.0, min(1.0, x)) * 255) for x in (r, g, b))
    mat_name = name or "%s_r%d_m%d" % (key, int(roughness * 100), int(metallic * 100))
    existing = bpy.data.materials.get(mat_name)
    if existing is not None:
        return existing
    mat = bpy.data.materials.new(mat_name)
    enable_nodes(mat)
    linear = (srgb_to_linear(r), srgb_to_linear(g), srgb_to_linear(b), a)
    mat.diffuse_color = linear  # used by Workbench / solid viewport
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf is not None:
        bsdf.inputs["Base Color"].default_value = linear
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Alpha"].default_value = a
    if a < 1.0:
        mat.blend_method = "BLEND"
    return mat


def get_or_create_collection(name: str | None) -> bpy.types.Collection:
    scene = bpy.context.scene
    if not name:
        return scene.collection
    coll = bpy.data.collections.get(name)
    if coll is None:
        coll = bpy.data.collections.new(name)
        scene.collection.children.link(coll)
    elif coll.name not in scene.collection.children_recursive and coll is not scene.collection:
        with contextlib.suppress(RuntimeError):  # already linked deeper in the hierarchy
            scene.collection.children.link(coll)
    return coll


def update_depsgraph() -> bpy.types.Depsgraph:
    bpy.context.view_layer.update()
    return bpy.context.evaluated_depsgraph_get()


def carrier(obj: bpy.types.Object) -> bpy.types.Object:
    """What has to move so that ``obj`` moves: for the mesh of a character, its skeleton."""
    rig = obj.parent
    if rig is None or rig.type != "ARMATURE":
        return obj
    return rig if any(m.type == "ARMATURE" and m.object == rig for m in obj.modifiers) else obj
