"""Bring a model file into the scene. The file comes from outside: nothing in it is trusted."""

from __future__ import annotations

import contextlib
import gzip
import os
import re
from collections.abc import Iterable, Iterator
from typing import Any

import bpy
from mathutils import Matrix, Vector

from blender_runtime.commands._common import (
    MESH_LIKE,
    object_summary,
    round_list,
    scene_bounds,
    update_depsgraph,
)
from blender_runtime.commands._meshutil import scene_tris
from blender_runtime.commands.export import clip_names
from blender_runtime.registry import (
    CommandContext,
    CommandError,
    LimitExceeded,
    S,
    check_path,
    command,
)

FORMATS = ("glb", "gltf", "fbx", "obj", "stl", "ply", "blend")
KINDS = (
    "objects", "meshes", "curves", "materials", "images", "cameras", "lights", "actions",
    "armatures", "node_groups", "collections", "textures", "texts", "worlds",
)  # fmt: skip
WANTED = MESH_LIKE | {"ARMATURE", "EMPTY"}
# A picture or a library on another computer. Windows would send the user's name and password hash there.
FAR_PICTURE = re.compile(
    rb"\\\\[\w.$-]{2,}\\[^\x00\r\n\"]{1,200}\.(?:png|jpe?g|tga|tiff?|bmp|exr|hdr|psd|dds|webp|blend)",
    re.I,
)
MOST_SHOWN = 60


def _names() -> dict[str, set[str]]:
    return {kind: set(getattr(bpy.data, kind).keys()) for kind in KINDS}


def _take_back(before: dict[str, set[str]]) -> None:
    """Remove everything that came since ``before``. Objects go first, so data loses its users."""
    for kind, names in before.items():
        there = getattr(bpy.data, kind)
        for name in sorted(set(there.keys()) - names):
            with contextlib.suppress(RuntimeError, ReferenceError, TypeError, KeyError):
                there.remove(there[name])
    bpy.context.view_layer.update()


@contextlib.contextmanager
def _plain(path: str) -> Iterator[Any]:
    """The bytes of a file. Blender files are usually compressed."""
    with open(path, "rb") as handle:
        magic = handle.read(4)
        handle.seek(0)
        if magic[:2] == b"\x1f\x8b":
            yield gzip.GzipFile(fileobj=handle)
        elif magic == b"\x28\xb5\x2f\xfd":
            try:
                import zstandard  # comes with Blender, but not with every Linux package of it
            except ImportError:
                yield handle
            else:
                yield zstandard.ZstdDecompressor().stream_reader(handle, read_across_frames=True)
        else:
            yield handle


def _refuse_far_files(path: str) -> None:
    """Before an importer looks for the pictures that the file, or the .mtl beside it, names."""
    beside = os.path.splitext(path)[0] + ".mtl"
    for file in (path, beside) if os.path.isfile(beside) else (path,):
        with _plain(file) as handle:
            tail = b""
            while piece := handle.read(8 << 20):
                if FAR_PICTURE.search(tail + piece):
                    raise CommandError(
                        "this file names files on another computer of the network; it was not "
                        "opened. Export it again with its pictures inside, as glb"
                    )
                tail = piece[-512:]


def _read(kind: str, path: str) -> None:
    ops = bpy.ops
    if kind in ("glb", "gltf"):
        ops.import_scene.gltf(filepath=path)
    elif kind == "fbx":
        ops.import_scene.fbx(filepath=path)
    elif kind == "obj":
        ops.wm.obj_import(filepath=path)
    elif kind == "ply":
        ops.wm.ply_import(filepath=path)
    elif kind == "stl" and bpy.app.version >= (4, 2, 0):
        ops.wm.stl_import(filepath=path)
    elif kind == "stl":
        ops.import_mesh.stl(filepath=path)
    else:  # Scripts and drivers of the file do not run: the worker starts without autoexec.
        with bpy.data.libraries.load(path, link=False) as (inside, wanted):
            wanted.objects = list(inside.objects)
        for obj in wanted.objects:
            if obj is not None:
                bpy.context.scene.collection.objects.link(obj)


def _tidy(ctx: CommandContext, added: list[bpy.types.Object]) -> list[bpy.types.Object]:
    """Without cameras, lights and the balls by which the glTF importer draws bones."""
    balls = set()
    for obj in added:
        if obj.type == "ARMATURE":
            for bone in obj.pose.bones:
                if bone.custom_shape is not None:
                    balls.add(bone.custom_shape)
                    bone.custom_shape = None
    others = [o for o in added if o.type not in WANTED and o not in balls]
    if others:
        ctx.warn("left out %d camera(s), light(s) or other helpers of the file" % len(others))
    keep = [o for o in added if o.type in WANTED and o not in balls]
    for obj in (*others, *balls):
        for child in obj.children:  # a lamp that holds a mesh
            child.matrix_world, child.parent = child.matrix_world.copy(), None
        bpy.data.objects.remove(obj)
    ball_house = bpy.data.collections.get("glTF_not_exported")
    if ball_house is not None and not ball_house.objects:
        bpy.data.collections.remove(ball_house)
    return keep


def _pack(images: Iterable[bpy.types.Image]) -> list[str]:
    """Keep the pictures in the project. Gives the names of those that were not found."""
    lost = []
    for image in images:
        if image.packed_file is not None or image.source not in ("FILE", "TILED"):
            continue
        where = bpy.path.abspath(image.filepath, library=image.library)
        if image.filepath.startswith("\\\\"):
            image.filepath = ""
        elif os.path.isfile(where):
            with contextlib.suppress(RuntimeError):
                image.pack()
                continue
        lost.append(image.name)
    return lost


def _place(
    top: list[bpy.types.Object], added: list[bpy.types.Object], height: float | None,
    location: list[float] | None,
) -> None:  # fmt: skip
    box = scene_bounds(added, update_depsgraph())
    if box is None or (height is None and location is None):
        return
    low, high = box
    foot = Vector(((low.x + high.x) / 2, (low.y + high.y) / 2, low.z))
    size = height / (high.z - low.z) if height is not None and high.z - low.z > 1e-6 else 1.0
    goal = Vector(location) if location is not None else foot
    move = Matrix.Translation(goal) @ Matrix.Scale(size, 4) @ Matrix.Translation(-foot)
    for obj in top:
        obj.matrix_world = move @ obj.matrix_world


@command(
    "import.model",
    {
        "path": S.str(required=True),
        "format": S.str(required=True, choices=FORMATS),
        "name": S.str(default=None, max_len=50),
        "height": S.num(default=None, minimum=0.001, maximum=10_000.0),
        "location": S.vec(3, default=None),
        "max_objects": S.int(required=True, minimum=1),
        "max_tris": S.int(required=True, minimum=1),
    },
    mutating=True,
)
def import_model(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    path = check_path(params["path"])
    if not os.path.isfile(path):
        raise CommandError("there is no file at this path", {"path": params["path"]})
    _refuse_far_files(path)
    scene = bpy.context.scene
    timing = (scene.frame_start, scene.frame_end, scene.frame_current, scene.render.fps)
    before = _names()
    ctx.progress(0.1, "reading the file")
    try:
        try:
            _read(params["format"], path)
        except (RuntimeError, OSError, ValueError, KeyError, IndexError, TypeError) as exc:
            said = str(exc).strip().splitlines()
            raise CommandError(
                "Blender could not read this file: %s" % (said[-1] if said else exc)
            ) from exc
        added = [bpy.data.objects[n] for n in set(bpy.data.objects.keys()) - before["objects"]]
        added = _tidy(ctx, sorted(added, key=lambda o: o.name))
        if not any(o.type in MESH_LIKE for o in added):
            raise CommandError("there is no model in this file")
        if len(scene.objects) > params["max_objects"]:
            raise LimitExceeded("this file has %d objects, too many" % len(added))
        update_depsgraph()
        if (tris := scene_tris()) > params["max_tris"]:
            raise LimitExceeded("the scene would have %d triangles, too many" % tris)
        pictures = sorted(set(bpy.data.images.keys()) - before["images"])
        lost = _pack(bpy.data.images[n] for n in pictures)
        if lost:
            ctx.warn(
                "%d picture(s) of the model were not found: %s. Attach them together with the "
                "model, or export it as glb" % (len(lost), ", ".join(lost[:8]))
            )
        top = [o for o in added if o.parent is None]
        # A clip may hold the place and size of the object itself, and would undo what is set here.
        placed = params["height"] is not None or params["location"] is not None
        moved = placed and any(o.animation_data and o.animation_data.action for o in top)
        if moved or (params["name"] and len(top) > 1):  # one thing to move, turn and scale
            named = params["name"] or os.path.splitext(os.path.basename(path))[0]
            holder = bpy.data.objects.new(named, None)
            scene.collection.objects.link(holder)
            for obj in top:
                obj.parent = holder
            top = [holder]
            added = [holder, *added]
        elif params["name"]:
            top[0].name = params["name"]
        _place(top, added, params["height"], params["location"])
        depsgraph = update_depsgraph()
    except BaseException:
        _take_back(before)
        raise
    finally:
        scene.frame_start, scene.frame_end, _, scene.render.fps = timing
        scene.frame_set(timing[2])
    low, high = scene_bounds(added, depsgraph) or (Vector(), Vector())
    size = high - low
    if not 0.02 <= max(size) <= 500:
        ctx.warn("this model is %.4g m tall and %.4g m wide; its file probably has another unit. "
                 "Import it again with 'height'" % (size.z, max(size.x, size.y)))  # fmt: skip
    solid = [o for o in added if o.type in MESH_LIKE]
    infos = [object_summary(o, depsgraph) for o in solid]
    return {
        "objects": infos[:MOST_SHOWN],
        "object_count": len(added),
        "top": [o.name for o in top][:MOST_SHOWN],
        "rigs": [
            {"name": o.name, "bones": len(o.data.bones)} for o in added if o.type == "ARMATURE"
        ],
        "clips": clip_names(added)[:200],
        "tris": sum(i.get("tris") or 0 for i in infos),
        "materials": sorted({m for i in infos for m in i.get("materials", [])})[:MOST_SHOWN],
        "size_m": round_list(size),
        "bounds": {"min": round_list(low), "max": round_list(high)},
    }
