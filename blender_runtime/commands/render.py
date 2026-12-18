"""Preview rendering with a temporary studio rig (camera + lights + world).

The rig and every render setting touched are restored afterwards, so a preview never alters
the project's saved look. Engines:

* ``cycles_cpu``  works everywhere, including GPU-less CI (default);
* ``workbench``   fast, needs an OpenGL context (a display or Xvfb on Linux);
* ``eevee``       needs OpenGL; very slow on software GL.
"""

from __future__ import annotations

import math
import os
from typing import Any

import bpy
from mathutils import Vector

from blender_runtime.commands._common import (
    MESH_LIKE,
    enable_nodes,
    get_objects,
    round_list,
    scene_bounds,
    update_depsgraph,
)
from blender_runtime.registry import CommandContext, CommandError, S, check_path, command

ENGINES = {
    "cycles_cpu": "CYCLES",
    "workbench": "BLENDER_WORKBENCH",
    "eevee": None,  # resolved at runtime: BLENDER_EEVEE (4.2+) or BLENDER_EEVEE_NEXT
}
VIEWS = {
    "iso": (1.0, -1.0, 0.8),
    "front": (0.0, -1.0, 0.25),
    "back": (0.0, 1.0, 0.25),
    "side": (1.0, 0.0, 0.25),
    "top": (0.0, -0.001, 1.0),
}
_RENDER_ATTRS = (
    "engine", "resolution_x", "resolution_y", "resolution_percentage", "film_transparent",
    "filepath", "use_file_extension",
)  # fmt: skip


def _resolve_eevee() -> str:
    items = {e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items}
    for candidate in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        if candidate in items:
            return candidate
    raise CommandError("no Eevee engine available in this Blender build")


def _snapshot(scene: bpy.types.Scene) -> dict[str, Any]:
    return {
        "render": {a: getattr(scene.render, a) for a in _RENDER_ATTRS},
        "image": (scene.render.image_settings.file_format, scene.render.image_settings.color_mode),
        "view": scene.view_settings.view_transform,
        "camera": scene.camera,
        "world": scene.world,
        "cycles": (scene.cycles.samples, scene.cycles.device, scene.cycles.use_denoising)
        if hasattr(scene, "cycles")
        else None,
    }


def _restore(scene: bpy.types.Scene, snap: dict[str, Any]) -> None:
    for attr, value in snap["render"].items():
        setattr(scene.render, attr, value)
    scene.render.image_settings.file_format, scene.render.image_settings.color_mode = snap["image"]
    scene.view_settings.view_transform = snap["view"]
    scene.camera = snap["camera"]
    scene.world = snap["world"]
    if snap["cycles"] is not None:
        scene.cycles.samples, scene.cycles.device, scene.cycles.use_denoising = snap["cycles"]


def _add_camera(scene, centre: Vector, radius: float, *, view: str, width: int, height: int):
    data = bpy.data.cameras.new("_forge_preview_cam")
    data.lens = 50.0
    data.clip_start = 0.01
    data.clip_end = max(1000.0, radius * 50.0)
    cam = bpy.data.objects.new("_forge_preview_cam", data)
    scene.collection.objects.link(cam)
    direction = Vector(VIEWS[view]).normalized()
    # The tighter of the horizontal/vertical fields of view limits how close we may be.
    hfov = data.angle_x
    vfov = 2.0 * math.atan(math.tan(hfov / 2.0) * height / width) if width >= height else hfov
    fov = min(hfov, vfov)
    distance = radius / math.sin(fov / 2.0) * 1.15
    cam.location = centre + direction * distance
    cam.rotation_euler = (centre - cam.location).to_track_quat("-Z", "Y").to_euler()
    return cam, data


def _add_lights(scene, centre: Vector, radius: float) -> list[tuple[Any, Any]]:
    made = []
    rig = (
        ("sun", "SUN", (0.6, -0.8, 1.0), 3.0, {"angle": math.radians(10)}),
        ("fill", "AREA", (-1.0, -0.6, 0.5), 150.0, {"size": max(radius * 2.0, 1.0)}),
    )
    for name, kind, direction, energy, props in rig:
        data = bpy.data.lights.new("_forge_preview_" + name, kind)
        data.energy = energy
        for key, value in props.items():
            setattr(data, key, value)
        light = bpy.data.objects.new("_forge_preview_" + name, data)
        scene.collection.objects.link(light)
        d = Vector(direction).normalized()
        light.location = centre + d * max(radius * 4.0, 3.0)
        light.rotation_euler = (centre - light.location).to_track_quat("-Z", "Y").to_euler()
        made.append((light, data))
    return made


def _image_stats(path: str, transparent: bool) -> dict[str, Any]:
    """Measure the written PNG so callers get evidence the render is not blank."""
    image = bpy.data.images.load(path)
    try:
        width, height = image.size
        stats: dict[str, Any] = {"width": width, "height": height}
        try:
            import numpy as np
        except ImportError:  # numpy ships with Blender; guard anyway
            return stats
        buf = np.empty(width * height * 4, dtype=np.float32)
        image.pixels.foreach_get(buf)
        px = buf.reshape(-1, 4)
        stats["mean_rgb"] = [round(float(x), 4) for x in px[:, :3].mean(axis=0)]
        stats["rgb_stddev"] = round(float(px[:, :3].std()), 5)
        stats["nonblank"] = bool(px[:, :3].std() > 1e-4 or (transparent and px[:, 3].max() > 0.01))
        if transparent:
            stats["coverage"] = round(float((px[:, 3] > 0.01).mean()), 4)
        return stats
    finally:
        bpy.data.images.remove(image)


@command(
    "render.preview",
    {
        "path": S.str(required=True),
        "width": S.int(default=512, minimum=16, maximum=8192),
        "height": S.int(default=512, minimum=16, maximum=8192),
        "engine": S.str(default="cycles_cpu", choices=tuple(ENGINES)),
        "samples": S.int(default=16, minimum=1, maximum=4096),
        "view": S.str(default="iso", choices=tuple(VIEWS)),
        "objects": S.list_of(S.str(max_len=63), default=None, max_items=100000),
        "transparent": S.bool(default=False),
        "background": S.vec(3, default=[0.18, 0.18, 0.2]),
    },
)
def preview(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    path = check_path(params["path"])
    if not path.lower().endswith(".png"):
        raise CommandError("preview path must end with .png", {"path": path})
    scene = bpy.context.scene
    targets = (
        get_objects(params["objects"])
        if params["objects"]
        else [o for o in scene.objects if o.type in MESH_LIKE and not o.name.startswith("_forge_")]
    )
    depsgraph = update_depsgraph()
    bounds = scene_bounds(targets, depsgraph)
    if bounds is None:
        raise CommandError("nothing to render: the scene has no geometry")
    lo, hi = bounds
    centre = (lo + hi) / 2.0
    radius = max((hi - lo).length / 2.0, 0.05)

    engine = ENGINES[params["engine"]] or _resolve_eevee()
    snap = _snapshot(scene)
    cam = cam_data = world = None
    lights: list[tuple[Any, Any]] = []
    tmp = path[: -len(".png")] + ".forge-tmp.png"
    try:
        ctx.progress(0.1, "preparing studio rig")
        scene.render.engine = engine
        scene.render.resolution_x = params["width"]
        scene.render.resolution_y = params["height"]
        scene.render.resolution_percentage = 100
        scene.render.film_transparent = params["transparent"]
        scene.render.image_settings.file_format = "PNG"
        scene.render.image_settings.color_mode = "RGBA"
        scene.view_settings.view_transform = "Standard"
        scene.render.use_file_extension = False
        scene.render.filepath = tmp
        if engine == "CYCLES":
            scene.cycles.device = "CPU"
            scene.cycles.samples = params["samples"]
            scene.cycles.use_denoising = False

        world = bpy.data.worlds.new("_forge_preview_world")
        enable_nodes(world)
        bg = world.node_tree.nodes.get("Background")
        if bg is not None:
            bg.inputs["Color"].default_value = (*params["background"], 1.0)
            bg.inputs["Strength"].default_value = 1.0
        scene.world = world

        cam, cam_data = _add_camera(
            scene,
            centre,
            radius,
            view=params["view"],
            width=params["width"],
            height=params["height"],
        )
        scene.camera = cam
        lights = _add_lights(scene, centre, radius)
        update_depsgraph()

        ctx.progress(0.3, "rendering (%s)" % params["engine"])
        ctx.check_cancelled()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        bpy.ops.render.render(write_still=True)
        if not os.path.isfile(tmp):
            raise CommandError("renderer produced no output file", {"path": path})
        os.replace(tmp, path)
        ctx.progress(0.9, "measuring result")
        stats = _image_stats(path, params["transparent"])
    finally:
        _restore(scene, snap)
        for light, data in lights:
            bpy.data.objects.remove(light)
            bpy.data.lights.remove(data)
        if cam is not None:
            bpy.data.objects.remove(cam)
            bpy.data.cameras.remove(cam_data)
        if world is not None:
            bpy.data.worlds.remove(world)
        if os.path.exists(tmp):
            os.remove(tmp)

    ctx.add_artifact(path, "preview_png")
    return {
        "path": path,
        "engine": params["engine"],
        "blender_engine": engine,
        "view": params["view"],
        "samples": params["samples"] if engine == "CYCLES" else None,
        "image": stats,
        "framed_objects": [o.name for o in targets][:100],
        "framing": {"centre": round_list(centre), "radius_m": round(radius, 4)},
    }
