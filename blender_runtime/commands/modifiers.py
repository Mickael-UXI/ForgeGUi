"""Modifier stack management and boolean operations."""

from __future__ import annotations

import math
from typing import Any

import bpy

from blender_runtime.commands import _meshstats
from blender_runtime.commands._common import (
    get_objects,
    mesh_counts,
    object_summary,
    update_depsgraph,
)
from blender_runtime.commands._meshutil import (
    MeshBackup,
    check_tri_limit,
    ensure_single_user,
    mesh_object,
    object_tris,
    remove_object_and_orphan_mesh,
    scene_tris,
)
from blender_runtime.registry import (
    CommandContext,
    CommandError,
    InvalidParams,
    S,
    command,
    validate_params,
)

BLENDER_TYPE = {
    "bevel": "BEVEL", "subdivision": "SUBSURF", "mirror": "MIRROR", "array": "ARRAY",
    "solidify": "SOLIDIFY", "weld": "WELD", "decimate": "DECIMATE",
    "triangulate": "TRIANGULATE", "remesh": "REMESH",
}  # fmt: skip
AXES3 = {"length": 3}
QUAD_METHODS = ("beauty", "fixed", "fixed_alternate", "shortest_diagonal", "longest_diagonal")

# Typed settings per modifier. The server resolves defaults too; validating again here keeps the
# runtime safe when it is driven directly.
SETTINGS: dict[str, dict[str, Any]] = {
    "bevel": {
        "width": S.num(default=0.02, minimum=1e-5, maximum=100.0),
        "segments": S.int(default=2, minimum=1, maximum=16),
        "limit": S.str(default="angle", choices=("none", "angle", "weight")),
        "angle_limit_deg": S.num(default=30.0, minimum=0.1, maximum=180.0),
        "profile": S.num(default=0.5, minimum=0.0, maximum=1.0),
        "harden_normals": S.bool(default=False),
        "affect": S.str(default="edges", choices=("edges", "vertices")),
        "clamp_overlap": S.bool(default=True),
    },
    "subdivision": {
        "levels": S.int(default=1, minimum=1, maximum=6),
        "mode": S.str(default="catmull_clark", choices=("catmull_clark", "simple")),
    },
    "mirror": {
        "axes": S.list_of(S.bool(), default=[True, False, False], **AXES3),
        "bisect": S.list_of(S.bool(), default=[False, False, False], **AXES3),
        "clip": S.bool(default=True),
        "merge": S.bool(default=True),
        "merge_distance": S.num(default=0.001, minimum=0.0, maximum=1.0),
        "mirror_object": S.str(default=None, max_len=63),
    },
    "array": {
        "count": S.int(default=2, minimum=2, maximum=1000),
        "relative_offset": S.vec(3, default=[1.0, 0.0, 0.0]),
        "constant_offset": S.vec(3, default=[0.0, 0.0, 0.0]),
        "merge": S.bool(default=False),
        "merge_distance": S.num(default=0.001, minimum=0.0, maximum=1.0),
    },
    "solidify": {
        "thickness": S.num(default=0.02, minimum=-10.0, maximum=10.0),
        "offset": S.num(default=-1.0, minimum=-1.0, maximum=1.0),
        "even": S.bool(default=True),
    },
    "weld": {
        "distance": S.num(default=0.0001, minimum=1e-7, maximum=1.0),
        "mode": S.str(default="all", choices=("all", "connected")),
    },
    "decimate": {
        "mode": S.str(default="collapse", choices=("collapse", "planar")),
        "ratio": S.num(default=0.5, minimum=0.01, maximum=1.0),
        "angle_limit_deg": S.num(default=5.0, minimum=0.1, maximum=180.0),
        "triangulate": S.bool(default=False),
    },
    "triangulate": {
        "quad_method": S.str(default="beauty", choices=QUAD_METHODS),
        "min_vertices": S.int(default=4, minimum=4, maximum=32),
    },
    "remesh": {"voxel_size": S.num(default=0.05, minimum=0.001, maximum=10.0)},
}  # fmt: skip


def _configure(mod: bpy.types.Modifier, kind: str, s: dict[str, Any]) -> None:
    if kind == "bevel":
        mod.width = s["width"]
        mod.segments = s["segments"]
        mod.limit_method = s["limit"].upper()
        mod.angle_limit = math.radians(s["angle_limit_deg"])
        mod.profile = s["profile"]
        mod.harden_normals = s["harden_normals"]
        mod.affect = s["affect"].upper()
        mod.use_clamp_overlap = s["clamp_overlap"]
    elif kind == "subdivision":
        mod.levels = mod.render_levels = s["levels"]
        mod.subdivision_type = s["mode"].upper()
    elif kind == "mirror":
        for i in range(3):
            mod.use_axis[i] = s["axes"][i]
            mod.use_bisect_axis[i] = s["bisect"][i]
        mod.use_clip = s["clip"]
        mod.use_mirror_merge = s["merge"]
        mod.merge_threshold = s["merge_distance"]
        if s["mirror_object"]:
            mod.mirror_object = bpy.data.objects.get(s["mirror_object"])
            if mod.mirror_object is None:
                raise InvalidParams("mirror_object not found: %s" % s["mirror_object"])
    elif kind == "array":
        mod.fit_type = "FIXED_COUNT"
        mod.count = s["count"]
        mod.use_relative_offset = any(abs(v) > 0 for v in s["relative_offset"])
        mod.relative_offset_displace = s["relative_offset"]
        mod.use_constant_offset = any(abs(v) > 0 for v in s["constant_offset"])
        mod.constant_offset_displace = s["constant_offset"]
        mod.use_merge_vertices = s["merge"]
        mod.merge_threshold = s["merge_distance"]
    elif kind == "solidify":
        mod.thickness = s["thickness"]
        mod.offset = s["offset"]
        mod.use_even_offset = s["even"]
    elif kind == "weld":
        mod.merge_threshold = s["distance"]
        mod.mode = s["mode"].upper()
    elif kind == "decimate":
        if s["mode"] == "collapse":
            mod.decimate_type = "COLLAPSE"
            mod.ratio = s["ratio"]
            mod.use_collapse_triangulate = s["triangulate"]
        else:
            mod.decimate_type = "DISSOLVE"
            mod.angle_limit = math.radians(s["angle_limit_deg"])
    elif kind == "triangulate":
        mod.quad_method = s["quad_method"].upper()
        mod.min_vertices = s["min_vertices"]
    elif kind == "remesh":
        mod.mode = "VOXEL"
        mod.voxel_size = s["voxel_size"]


def _growth_estimate(obj: bpy.types.Object, kind: str, s: dict[str, Any]) -> float:
    """Upper-bound triangle multiplier, used to refuse hopeless requests *before* evaluating."""
    if kind == "subdivision":
        return 1.5 * 4 ** s["levels"]
    if kind == "array":
        return float(s["count"])
    if kind == "solidify":
        return 2.2
    if kind == "mirror":
        return float(2 ** sum(1 for a in s["axes"] if a))
    if kind == "remesh":
        x, y, z = (max(d, 1e-6) for d in obj.dimensions)
        surface = 2.0 * (x * y + y * z + x * z)
        wanted = 3.0 * surface / (s["voxel_size"] ** 2)
        return max(wanted / max(object_tris(obj), 1), 1.0)
    return 1.0


def _apply_modifier(obj: bpy.types.Object, name: str) -> None:
    try:
        with bpy.context.temp_override(object=obj, active_object=obj, selected_objects=[obj]):
            result = bpy.ops.object.modifier_apply(modifier=name)
    except RuntimeError as exc:
        raise CommandError("could not apply modifier '%s': %s" % (name, str(exc).strip())) from exc
    if "FINISHED" not in result:
        raise CommandError("applying modifier '%s' did not finish" % name)


def _modifier_list(obj: bpy.types.Object) -> list[dict[str, Any]]:
    return [
        {
            "name": m.name,
            "type": m.type,
            "show_viewport": m.show_viewport,
            "show_render": m.show_render,
        }
        for m in obj.modifiers
    ]


@command(
    "modeling.modifier",
    {
        "object": S.str(required=True, max_len=63),
        "action": S.str(required=True, choices=("add", "apply", "remove", "list", "move", "visibility")),
        "type": S.str(default=None, choices=tuple(BLENDER_TYPE)),
        "settings": S.dict(default=None),
        "name": S.str(default=None, max_len=63),
        "apply": S.bool(default=True),
        "index": S.int(default=None, minimum=0, maximum=255),
        "show_viewport": S.bool(default=None),
        "show_render": S.bool(default=None),
        "max_tris": S.int(default=None, minimum=1),
    },
    mutating=True,
)  # fmt: skip
def modifier(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    obj = mesh_object(params["object"])
    action = params["action"]
    before = mesh_counts(obj, update_depsgraph())
    applied: str | None = None

    if action == "list":
        return {
            "object": object_summary(obj, update_depsgraph(), detail=True),
            "modifiers": _modifier_list(obj),
        }

    if action == "add":
        kind = params["type"]
        if kind is None:
            raise InvalidParams("action 'add' needs a modifier type", {"types": list(BLENDER_TYPE)})
        settings = validate_params(SETTINGS[kind], params["settings"] or {})
        scene_before = scene_tris()
        growth = _growth_estimate(obj, kind, settings)
        estimate = scene_before + int(object_tris(obj) * (growth - 1.0))
        check_tri_limit(estimate, scene_before, params["max_tris"], "A %s modifier" % kind)
        if params["apply"]:
            ensure_single_user(ctx, obj)
        mod = obj.modifiers.new(
            name=params["name"] or "Forge_%s" % kind.title(), type=BLENDER_TYPE[kind]
        )
        mod_name = mod.name
        try:
            _configure(mod, kind, settings)
            check_tri_limit(scene_tris(), scene_before, params["max_tris"], "A %s modifier" % kind)
            if params["apply"]:
                with MeshBackup([obj]):
                    _apply_modifier(obj, mod_name)
                applied = mod_name
        except Exception:
            leftover = obj.modifiers.get(mod_name)
            if leftover is not None:
                obj.modifiers.remove(leftover)
            raise
        ctx.progress(1.0, "done")
    else:
        mod = obj.modifiers.get(params["name"] or "")
        if mod is None:
            raise InvalidParams(
                "no modifier named '%s' on %s" % (params["name"], obj.name),
                {"modifiers": [m.name for m in obj.modifiers]},
            )
        if action == "remove":
            obj.modifiers.remove(mod)
        elif action == "apply":
            ensure_single_user(ctx, obj)
            with MeshBackup([obj]):
                _apply_modifier(obj, mod.name)
            applied = params["name"]
        elif action == "move":
            if params["index"] is None:
                raise InvalidParams("action 'move' needs index")
            index = min(params["index"], len(obj.modifiers) - 1)
            with bpy.context.temp_override(object=obj, active_object=obj):
                bpy.ops.object.modifier_move_to_index(modifier=mod.name, index=index)
        elif action == "visibility":
            if params["show_viewport"] is None and params["show_render"] is None:
                raise InvalidParams("action 'visibility' needs show_viewport and/or show_render")
            if params["show_viewport"] is not None:
                mod.show_viewport = params["show_viewport"]
            if params["show_render"] is not None:
                mod.show_render = params["show_render"]

    depsgraph = update_depsgraph()
    return {
        "object": object_summary(obj, depsgraph, detail=True),
        "modifiers": _modifier_list(obj),
        "applied": applied,
        "before": before,
        "after": mesh_counts(obj, depsgraph),
    }


@command(
    "modeling.boolean",
    {
        "target": S.str(required=True, max_len=63),
        "cutters": S.list_of(S.str(max_len=63), required=True, max_items=64),
        "operation": S.str(default="difference", choices=("union", "difference", "intersect")),
        "solver": S.str(default="exact", choices=("exact", "fast")),
        "cutter_action": S.str(default="delete", choices=("keep", "hide", "delete")),
        "apply": S.bool(default=True),
        "max_tris": S.int(default=None, minimum=1),
    },
    mutating=True,
)  # fmt: skip
def boolean(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    target = mesh_object(params["target"])
    names = list(dict.fromkeys(params["cutters"]))
    if not names:
        raise InvalidParams("give at least one cutter object")
    if target.name in names:
        raise InvalidParams("the target cannot also be a cutter", {"object": target.name})
    cutters = get_objects(names)
    not_mesh = [c.name for c in cutters if c.type != "MESH"]
    if not_mesh:
        raise InvalidParams("cutters must be mesh objects: %s" % ", ".join(not_mesh))
    if not params["apply"] and params["cutter_action"] == "delete":
        raise InvalidParams(
            "a live (apply=false) boolean needs its cutters: use cutter_action 'keep' or 'hide'"
        )

    depsgraph = update_depsgraph()
    if params["solver"] == "exact":
        for obj in (target, *cutters):
            bm = _meshstats.bmesh_of(obj, depsgraph, evaluated=True)
            try:
                stats = _meshstats.health(bm, check_intersections=False)
            finally:
                bm.free()
            if not stats["closed"]:
                ctx.warn(
                    "'%s' is not a closed (watertight) mesh (%d open edges); the exact solver "
                    "may give unexpected results. Run forge_cleanup_mesh with fill_holes first."
                    % (obj.name, stats["non_manifold_edges"])
                )
    before = mesh_counts(target, depsgraph)
    scene_before = scene_tris()
    operation = params["operation"].upper()
    solver = params["solver"].upper()
    ensure_single_user(ctx, target)
    created: list[str] = []
    try:
        with MeshBackup([target]):
            for index, cutter in enumerate(cutters):
                ctx.check_cancelled()
                ctx.progress(0.1 + 0.8 * index / len(cutters), "boolean with %s" % cutter.name)
                mod = target.modifiers.new(name="Forge_Boolean_%d" % index, type="BOOLEAN")
                mod_name = mod.name  # the modifier is freed by apply: never touch it afterwards
                created.append(mod_name)
                mod.operation = operation
                mod.operand_type = "OBJECT"
                mod.object = cutter
                mod.solver = solver
                if params["apply"]:
                    _apply_modifier(target, mod_name)
                    created.remove(mod_name)
            after = mesh_counts(target, update_depsgraph())
            if after is None or after["verts"] == 0:
                raise CommandError(
                    "the boolean produced an empty mesh; the target was left unchanged",
                    {"operation": params["operation"], "solver": params["solver"]},
                )
            check_tri_limit(scene_tris(), scene_before, params["max_tris"], "The boolean")
    except Exception:
        for leftover in created:
            if leftover in target.modifiers:
                target.modifiers.remove(target.modifiers[leftover])
        raise

    handled: dict[str, str] = {}
    for cutter in cutters:
        handled[cutter.name] = params["cutter_action"]
        if params["cutter_action"] == "delete":
            remove_object_and_orphan_mesh(cutter)
        elif params["cutter_action"] == "hide":
            cutter.hide_viewport = True
            cutter.hide_render = True
    depsgraph = update_depsgraph()
    bm = _meshstats.bmesh_of(target, depsgraph, evaluated=True)
    try:
        result_health = _meshstats.health(bm, check_intersections=False)
    finally:
        bm.free()
    return {
        "object": object_summary(target, depsgraph, detail=True),
        "watertight": result_health["closed"],
        "non_manifold_edges": result_health["non_manifold_edges"],
        "operation": params["operation"],
        "solver": params["solver"],
        "applied": params["apply"],
        "cutters": handled,
        "before": before,
        "after": mesh_counts(target, depsgraph),
    }
