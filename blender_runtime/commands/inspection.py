"""Read-only scene and object inspection."""

from __future__ import annotations

from typing import Any

import bpy

from blender_runtime.commands._common import (
    get_objects,
    in_view,
    object_summary,
    round_list,
    scene_bounds,
    update_depsgraph,
)
from blender_runtime.registry import CommandContext, S, command


def _totals(summaries: list[dict[str, Any]]) -> dict[str, int]:
    return {
        "objects": len(summaries),
        "meshes": sum(1 for s in summaries if "tris" in s),
        "verts": sum(s.get("verts", 0) for s in summaries),
        "faces": sum(s.get("faces", 0) for s in summaries),
        "tris": sum(s.get("tris", 0) for s in summaries),
    }


@command(
    "inspect.objects",
    {"names": S.list_of(S.str(max_len=63), required=True, max_items=1000)},
)
def inspect_objects(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    depsgraph = update_depsgraph()
    objects = get_objects(params["names"])
    summaries = [object_summary(o, depsgraph, detail=True) for o in objects]
    bounds = scene_bounds(objects, depsgraph)
    return {
        "objects": summaries,
        "totals": _totals(summaries),
        "bounds_world": (
            {"min": round_list(bounds[0]), "max": round_list(bounds[1])} if bounds else None
        ),
    }


@command(
    "inspect.scene",
    {
        "limit": S.int(default=200, minimum=1, maximum=2000),
        "offset": S.int(default=0, minimum=0),
    },
)
def inspect_scene(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    depsgraph = update_depsgraph()
    scene = bpy.context.scene
    ordered = sorted(scene.objects, key=lambda o: o.name)
    window = ordered[params["offset"] : params["offset"] + params["limit"]]
    summaries = [object_summary(o, depsgraph) for o in window]
    everything = (
        summaries
        if len(window) == len(ordered)
        else [object_summary(o, depsgraph) for o in ordered]
    )
    bounds = scene_bounds(in_view(scene), depsgraph)
    return {
        "scene": {
            "name": scene.name,
            "unit_system": scene.unit_settings.system,
            "unit_scale": scene.unit_settings.scale_length,
            "render_engine": scene.render.engine,
            "fps": scene.render.fps,
            "frame_range": [scene.frame_start, scene.frame_end],
        },
        "objects": summaries,
        # "more objects exist after this page" (not "this page is smaller than the scene")
        "truncated": params["offset"] + len(window) < len(ordered),
        "next_offset": (
            params["offset"] + len(window)
            if params["offset"] + len(window) < len(ordered)
            else None
        ),
        "total_object_count": len(ordered),
        "totals": _totals(everything),
        "collections": sorted(c.name for c in bpy.data.collections),
        "materials": sorted(m.name for m in bpy.data.materials),
        "bounds_world": (
            {"min": round_list(bounds[0]), "max": round_list(bounds[1])} if bounds else None
        ),
    }
