"""Quality-control measurements: facts about meshes, never a verdict.

The rules that judge these numbers live on the server (``forge_studio.qc``) so they can be
tested without Blender and tuned per profile. Everything here is read-only and measured from
the scene as it is now: geometry health of the evaluated mesh (modifiers applied, which is what
an exporter sees), transforms and pivots, UV metrics of the active map, and what the materials
and textures actually reference.
"""

from __future__ import annotations

import math
from typing import Any

import bpy
from mathutils import Vector

from blender_runtime.commands import _meshstats
from blender_runtime.commands._common import round_list, update_depsgraph, world_bounds
from blender_runtime.commands._matutil import describe_material
from blender_runtime.commands._meshutil import mesh_objects
from blender_runtime.commands.materials import slot_report
from blender_runtime.commands.uv import TILED_UV, analyze_layer, map_list
from blender_runtime.registry import CommandContext, CommandError, InvalidParams, S, command

MAX_OBJECTS = 200  # UV analysis is the slow part; beyond this the caller should pick objects
MAX_SCENE_NAMES = 5000
SCALE_DIGITS = 9  # enough to tell 1.0000001 from 1.0 (float32 noise is ~1.2e-7)


def evaluated_health(
    obj: bpy.types.Object,
    depsgraph: bpy.types.Depsgraph,
    *,
    evaluated: bool,
    check_intersections: bool,
) -> dict[str, Any]:
    """Topology and geometry health of one mesh plus its triangulated size."""
    bm = _meshstats.bmesh_of(obj, depsgraph, evaluated=evaluated)
    try:
        health = _meshstats.health(bm, check_intersections=check_intersections)
        health["triangulated"] = sum(len(f.verts) - 2 for f in bm.faces)
    finally:
        bm.free()
    return health


def raw_extent(obj: bpy.types.Object) -> tuple[list[float], Any, Any]:
    """Size and world bounds of the mesh data under the modifiers.

    Blender only exposes the evaluated bounding box, so the raw one is rebuilt from the vertices:
    object-space extent times the world scale (what ``Object.dimensions`` means) and the world
    bounds of the eight corners of the object-space box.
    """
    mesh = obj.data
    count = len(mesh.vertices)
    coords = [0.0] * (count * 3)
    mesh.vertices.foreach_get("co", coords)
    if count == 0:
        zero = world_origin = obj.matrix_world.translation.copy()
        return [0.0, 0.0, 0.0], zero, world_origin
    lows = [min(coords[axis::3]) for axis in range(3)]
    highs = [max(coords[axis::3]) for axis in range(3)]
    scale = obj.matrix_world.to_scale()
    dims = [(highs[i] - lows[i]) * abs(scale[i]) for i in range(3)]
    corners = [
        obj.matrix_world @ Vector((x, y, z))
        for x in (lows[0], highs[0])
        for y in (lows[1], highs[1])
        for z in (lows[2], highs[2])
    ]
    lo = Vector((min(c.x for c in corners), min(c.y for c in corners), min(c.z for c in corners)))
    hi = Vector((max(c.x for c in corners), max(c.y for c in corners), max(c.z for c in corners)))
    return dims, lo, hi


def _transform_facts(obj: bpy.types.Object, depsgraph: bpy.types.Depsgraph) -> dict[str, Any]:
    world = obj.matrix_world
    lo, hi = world_bounds(obj, depsgraph)
    centre = (lo + hi) / 2
    origin = world.translation
    evaluated = obj.evaluated_get(depsgraph)
    return {
        "location": round_list(obj.location),
        "rotation_deg": round_list(math.degrees(a) for a in obj.rotation_euler),
        "scale": round_list(obj.scale, SCALE_DIGITS),
        "world_scale": round_list(world.to_scale(), SCALE_DIGITS),
        "mirrored": bool(world.determinant() < 0),
        "dimensions_m": round_list(evaluated.dimensions),
        "bounds_min": round_list(lo),
        "bounds_max": round_list(hi),
        "origin_offset_m": round_list(origin - centre),
        "origin_above_bottom_m": round(float(origin.z - lo.z), 6),
    }


def _uv_facts(obj: bpy.types.Object, texture_size: int, margin_px: float) -> dict[str, Any]:
    mesh = obj.data
    active = mesh.uv_layers.active
    block: dict[str, Any] = {
        "maps": map_list(mesh),
        "active_map": active.name if active is not None else None,
        "texture_size": texture_size,
        "margin_px": margin_px,
        "metrics": None,
        "error": None,
    }
    # A tile that repeats over all faces has no islands to keep apart.
    if active is not None and mesh.get(TILED_UV) != active.name:
        try:
            block["metrics"] = analyze_layer(obj, active.name, texture_size, margin_px)
        except CommandError as exc:
            block["error"] = exc.message
    return block


def _material_facts(obj: bpy.types.Object) -> list[dict[str, Any]]:
    seen: set[str] = set()
    described: list[dict[str, Any]] = []
    for slot in obj.material_slots:
        mat = slot.material
        if mat is not None and mat.name not in seen:
            seen.add(mat.name)
            described.append(describe_material(mat))
    return described


def object_facts(
    obj: bpy.types.Object,
    depsgraph: bpy.types.Depsgraph,
    *,
    texture_size: int,
    margin_px: float,
    check_intersections: bool,
    transform_only: bool = False,
) -> dict[str, Any]:
    mesh = obj.data
    facts: dict[str, Any] = {
        "name": obj.name,
        "data_name": mesh.name,
        "parent": obj.parent.name if obj.parent else None,
        "collections": [c.name for c in obj.users_collection],
        "modifiers": [
            {
                "name": m.name,
                "type": m.type,
                "show_viewport": bool(m.show_viewport),
                "show_render": bool(m.show_render),
            }
            for m in obj.modifiers
        ],
        "shape_keys": len(mesh.shape_keys.key_blocks) if mesh.shape_keys else 0,
        "mesh_users": mesh.users,
    }
    facts.update(_transform_facts(obj, depsgraph))
    if transform_only:  # sizes and pivots only: skips the slow geometry and UV measurements
        return facts
    facts.update(
        {
            "health": evaluated_health(
                obj, depsgraph, evaluated=True, check_intersections=check_intersections
            ),
            "uv": _uv_facts(obj, texture_size, margin_px),
            "slots": slot_report(obj),
            "materials": _material_facts(obj),
        }
    )
    return facts


@command(
    "qc.collect",
    {
        "objects": S.list_of(S.str(max_len=63), default=None, max_items=MAX_OBJECTS),
        "texture_size": S.int(default=1024, minimum=16, maximum=16384),
        "margin_px": S.num(default=4.0, minimum=0.0, maximum=512.0),
        "check_intersections": S.bool(default=True),
        "transform_only": S.bool(default=False),
    },
    mutating=False,
)  # fmt: skip
def collect(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    scene = bpy.context.scene
    if params["objects"] is None:
        objects = sorted((o for o in scene.objects if o.type == "MESH"), key=lambda o: o.name)
        if len(objects) > MAX_OBJECTS:
            raise InvalidParams(
                "the scene has %d mesh objects; name at most %d to validate"
                % (len(objects), MAX_OBJECTS),
                {"mesh_objects": len(objects), "limit": MAX_OBJECTS},
            )
    else:
        objects = mesh_objects(params["objects"])
    depsgraph = update_depsgraph()
    facts: list[dict[str, Any]] = []
    for index, obj in enumerate(objects):
        ctx.check_cancelled()
        ctx.progress(index / max(len(objects), 1), "measuring %s" % obj.name)
        facts.append(
            object_facts(
                obj,
                depsgraph,
                texture_size=params["texture_size"],
                margin_px=params["margin_px"],
                check_intersections=params["check_intersections"],
                transform_only=params["transform_only"],
            )
        )
    return {
        "objects": facts,
        "scene_object_names": sorted(o.name for o in scene.objects)[:MAX_SCENE_NAMES],
        "unit_system": scene.unit_settings.system,
        "unit_scale": round(float(scene.unit_settings.scale_length), SCALE_DIGITS),
    }


@command(
    "inspect.mesh",
    {
        "objects": S.list_of(S.str(max_len=63), required=True, max_items=MAX_OBJECTS),
        "evaluated": S.bool(default=True),
        "check_intersections": S.bool(default=True),
    },
    mutating=False,
)  # fmt: skip
def inspect_mesh(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    objects = mesh_objects(params["objects"])
    depsgraph = update_depsgraph()
    results: list[dict[str, Any]] = []
    for index, obj in enumerate(objects):
        ctx.check_cancelled()
        ctx.progress(index / len(objects), "inspecting %s" % obj.name)
        if params["evaluated"]:
            lo, hi = world_bounds(obj, depsgraph)
            dims = obj.evaluated_get(depsgraph).dimensions
        else:  # the numbers must describe the same mesh as the health block
            dims, lo, hi = raw_extent(obj)
        results.append(
            {
                "object": obj.name,
                "evaluated": params["evaluated"],
                "modifiers": len(obj.modifiers),
                "dimensions_m": round_list(dims),
                "bounds_world": {"min": round_list(lo), "max": round_list(hi)},
                "health": evaluated_health(
                    obj,
                    depsgraph,
                    evaluated=params["evaluated"],
                    check_intersections=params["check_intersections"],
                ),
            }
        )
    return {"results": results}
