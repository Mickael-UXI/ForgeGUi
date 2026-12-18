"""Scene lifecycle commands: reset, open, save (atomic), info."""

from __future__ import annotations

import os
import sys
from typing import Any

import bpy

from blender_runtime.commands._common import update_depsgraph
from blender_runtime.registry import CommandContext, CommandError, S, check_path, command


@command("scene.reset", {}, mutating=True)
def reset(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    """Replace the current scene with an empty one (no default cube, camera or light)."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    # read_factory_settings restores preferences, so re-assert the security default.
    bpy.context.preferences.filepaths.use_scripts_auto_execute = False
    return {"objects": len(bpy.data.objects), "scene": bpy.context.scene.name}


@command("scene.open_blend", {"path": S.str(required=True)}, mutating=True)
def open_blend(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    """Load a .blend file. Scripts are never auto-executed (see forge_worker)."""
    path = check_path(params["path"])
    if not os.path.isfile(path):
        raise CommandError("blend file does not exist", {"path": path})
    bpy.ops.wm.open_mainfile(filepath=path, load_ui=False)
    bpy.context.preferences.filepaths.use_scripts_auto_execute = False
    return {"path": path, "objects": len(bpy.data.objects), "scene": bpy.context.scene.name}


@command("scene.save_blend", {"path": S.str(required=True)})
def save_blend(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    """Write a copy of the session to ``path`` atomically (temp file + rename).

    ``copy=True`` keeps Blender's notion of the "current file" unchanged, so autosaves and
    explicit saves never retarget later saves.
    """
    path = check_path(params["path"])
    if not path.lower().endswith(".blend"):
        raise CommandError("path must end with .blend", {"path": path})
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path[: -len(".blend")] + ".forge-tmp.blend"
    try:
        bpy.ops.wm.save_as_mainfile(filepath=tmp, copy=True, check_existing=False)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    ctx.add_artifact(path, "blend")
    return {"path": path, "size_bytes": os.path.getsize(path)}


@command("scene.info", {})
def info(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    """Blender build, Python and scene unit information."""
    scene = bpy.context.scene
    depsgraph = update_depsgraph()
    mesh_objects = [o for o in scene.objects if o.type == "MESH"]
    return {
        "blender_version": list(bpy.app.version),
        "blender_version_string": bpy.app.version_string,
        "python": sys.version.split()[0],
        "mode": "blender_binary" if bpy.app.binary_path else "bpy_module",
        "scene": scene.name,
        "unit_system": scene.unit_settings.system,
        "unit_scale": scene.unit_settings.scale_length,
        "objects": len(scene.objects),
        "mesh_objects": len(mesh_objects),
        "materials": len(bpy.data.materials),
        "render_engine": scene.render.engine,
        "autoexec_scripts_enabled": bool(
            bpy.context.preferences.filepaths.use_scripts_auto_execute
        ),
        "depsgraph_ok": depsgraph is not None,
    }
