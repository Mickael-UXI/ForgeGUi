"""Preview rendering with a temporary studio rig (camera + lights + world).

The rig and every render setting touched are restored afterwards, so a preview never alters
the project's saved look. Engines:

* ``cycles_cpu``  works everywhere, including GPU-less CI (default);
* ``workbench``   fast, needs an OpenGL context (a display or Xvfb on Linux);
* ``eevee``       needs OpenGL; very slow on software GL.
"""

from __future__ import annotations

import os
from typing import Any

import bpy
from mathutils import Vector

from blender_runtime.commands._common import (
    MESH_LIKE,
    get_objects,
    round_list,
    scene_bounds,
    update_depsgraph,
)
from blender_runtime.commands._stage import LOOKS, SCENE, VIEWS, Stage, direction, use_engine
from blender_runtime.registry import CommandContext, CommandError, S, check_path, command

ENGINES = {
    "cycles_cpu": "CYCLES",
    "workbench": "BLENDER_WORKBENCH",
    "eevee": None,  # resolved at runtime: BLENDER_EEVEE (4.2+) or BLENDER_EEVEE_NEXT
}


def _resolve_eevee() -> str:
    items = {e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items}
    for candidate in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        if candidate in items:
            return candidate
    raise CommandError("no Eevee engine available in this Blender build")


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
        "turn": S.num(default=None, minimum=-360, maximum=360),
        "rise": S.num(default=None, minimum=-89, maximum=89),
        "zoom": S.num(default=1.0, minimum=0.1, maximum=20),
        "lens": S.num(default=50.0, minimum=8, maximum=300),
        "tilt": S.num(default=0.0, minimum=-90, maximum=90),
        "look": S.str(default="plain", choices=(*LOOKS, SCENE)),
        "floor": S.bool(default=False),
        "objects": S.list_of(S.str(max_len=63), default=None, max_items=100000),
        "transparent": S.bool(default=False),
        "background": S.vec(3, default=None),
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
    if params["look"] == SCENE and not any(o.type == "LIGHT" for o in scene.objects):
        ctx.warn(
            "The project has no lights of its own, so the picture is dark; another look has them."
        )
    tmp = path[: -len(".png")] + ".forge-tmp.png"
    ctx.progress(0.1, "preparing studio rig")
    stage = Stage(
        scene, params["look"], centre, radius, width=params["width"], height=params["height"],
        lens=params["lens"], background=params["background"], floor=lo.z if params["floor"] else None,
    )  # fmt: skip
    try:
        with stage:
            way = Vector(VIEWS[params["view"]])
            if params["turn"] is not None or params["rise"] is not None:
                way = direction(
                    params["turn"] or 0.0, 15.0 if params["rise"] is None else params["rise"]
                )
            if params["look"] != "plain":
                stage.fit(bounds, [way])
            stage.look_from(way, params["zoom"], tilt=params["tilt"])
            scene.render.film_transparent = params["transparent"]
            scene.render.image_settings.file_format = "PNG"
            scene.render.image_settings.color_mode = "RGBA"
            scene.render.use_file_extension = False
            scene.render.filepath = tmp
            # The plain look is as it always was. The others have dark corners, where noise shows.
            use_engine(scene, engine, params["samples"], denoise=params["look"] != "plain")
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
        if os.path.exists(tmp):
            os.remove(tmp)

    ctx.add_artifact(path, "preview_png")
    return {
        "path": path,
        "engine": params["engine"],
        "blender_engine": engine,
        "view": params["view"],
        "look": params["look"],
        "samples": params["samples"] if engine == "CYCLES" else None,
        "image": stats,
        "framed_objects": [o.name for o in targets][:100],
        "framing": {"centre": round_list(centre), "radius_m": round(radius, 4)},
    }
