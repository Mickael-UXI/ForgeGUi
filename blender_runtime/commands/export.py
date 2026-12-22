"""Export to game/interchange formats and re-import for roundtrip verification.

Exports are written into a hidden temp directory under the destination folder using the
*final* file stem (so sidecar references such as ``mtllib`` stay correct) and then moved into
place with ``os.replace``. A crash therefore never leaves a half-written asset behind.
"""

from __future__ import annotations

import contextlib
import os
import shutil
from collections.abc import Iterator
from typing import Any

import bpy

from blender_runtime.commands._common import (
    MESH_LIKE,
    get_objects,
    mesh_counts,
    round_list,
    scene_bounds,
    update_depsgraph,
)
from blender_runtime.registry import (
    CommandContext,
    CommandError,
    S,
    UnsupportedFormat,
    check_path,
    command,
)

FORMATS = {
    "glb": ".glb", "gltf": ".gltf", "fbx": ".fbx", "obj": ".obj", "stl": ".stl", "blend": ".blend",
}  # fmt: skip
_DATA_KINDS = (
    "objects", "meshes", "materials", "images", "cameras", "lights", "actions", "armatures",
    "node_groups", "collections", "textures",
)  # fmt: skip


def _rigs_of(objects: list[bpy.types.Object]) -> list[bpy.types.Object]:
    """The skeletons that move these meshes."""
    found = [m.object for o in objects for m in o.modifiers if m.type == "ARMATURE" and m.object]
    return list(dict.fromkeys(found))


def clip_names(objects: list[bpy.types.Object]) -> list[str]:
    """The clips of these objects: the active one and those kept in tracks."""
    names: dict[str, None] = {}
    for obj in objects:
        if obj.animation_data is None:
            continue
        for track in obj.animation_data.nla_tracks:
            names.update({s.action.name: None for s in track.strips if s.action})
        if obj.animation_data.action:
            names[obj.animation_data.action.name] = None
    return list(names)


@contextlib.contextmanager
def _at_rest(objects: list[bpy.types.Object]) -> Iterator[None]:
    """Skeletons in their rest pose, so that sizes do not depend on the shown frame."""
    rigs = {r.data: r.data.pose_position for r in _rigs_of(objects)}
    for data in rigs:
        data.pose_position = "REST"
    try:
        yield
    finally:
        for data, position in rigs.items():
            data.pose_position = position


@contextlib.contextmanager
def _tracks_heard(objects: list[bpy.types.Object]) -> Iterator[None]:
    """The FBX exporter skips muted tracks; ours are muted so that they do not mix in the scene."""
    tracks = [t for o in objects if o.animation_data for t in o.animation_data.nla_tracks]
    before = [t.mute for t in tracks]
    for track in tracks:
        track.mute = False
    try:
        yield
    finally:
        for track, mute in zip(tracks, before, strict=True):
            track.mute = mute


def _measure(objects: list[bpy.types.Object]) -> dict[str, Any]:
    with _at_rest(objects):
        return _measure_now(objects)


def _measure_now(objects: list[bpy.types.Object]) -> dict[str, Any]:
    depsgraph = update_depsgraph()
    verts = tris = 0
    materials: set[str] = set()
    for obj in objects:
        counts = mesh_counts(obj, depsgraph)
        if counts:
            verts += counts["verts"]
            tris += counts["tris"]
        for slot in obj.material_slots:
            if slot.material:
                materials.add(slot.material.name)
    bounds = scene_bounds(objects, depsgraph)
    dims = round_list(bounds[1] - bounds[0]) if bounds else [0.0, 0.0, 0.0]
    return {
        "mesh_objects": sum(1 for o in objects if o.type in MESH_LIKE),
        "verts": verts,
        "tris": tris,
        "materials": len(materials),
        "dimensions_m": dims,
    }


def _select_only(objects: list[bpy.types.Object]) -> list[str]:
    """Select exactly ``objects``; return names that could not be selected (hidden)."""
    view_layer = bpy.context.view_layer
    view_layer.update()
    for obj in list(view_layer.objects):
        obj.select_set(False)
    skipped = []
    for obj in objects:
        try:
            obj.select_set(True)
        except RuntimeError:
            skipped.append(obj.name)
    chosen = [o for o in objects if o.name not in skipped]
    if chosen:
        view_layer.objects.active = chosen[0]
    return skipped


def _require_options(fmt: str, operator, *options: str) -> None:
    """Refuse clearly when this Blender's add-on for ``fmt`` is missing or incomplete.

    ``hasattr(bpy.ops...)`` is always true, so the registered type has to be asked. Ubuntu's Blender
    5.0.1 package, for example, registers the FBX exporter without any of its options.
    """
    try:
        known = set(operator.get_rna_type().properties.keys())
    except (AttributeError, KeyError):
        known = set()
    missing = [name for name in options if name not in known]
    if missing:
        raise UnsupportedFormat(
            "The %s add-on of this Blender (%s) is %s; try glb, or a Blender from blender.org"
            % (fmt.upper(), bpy.app.version_string, "incomplete" if known else "not available"),
            {"format": fmt, "missing_options": missing},
        )


def _run_exporter(
    fmt: str, filepath: str, apply_modifiers: bool, y_up: bool, animations: bool
) -> None:
    if fmt in ("glb", "gltf"):
        _require_options(
            fmt, bpy.ops.export_scene.gltf, "filepath", "use_selection", "export_format"
        )
        bpy.ops.export_scene.gltf(
            filepath=filepath,
            export_format="GLB" if fmt == "glb" else "GLTF_SEPARATE",
            use_selection=True,
            export_apply=apply_modifiers,
            export_yup=y_up,
            export_cameras=False,
            export_lights=False,
            export_animations=animations,
        )
    elif fmt == "fbx":
        _require_options(
            fmt, bpy.ops.export_scene.fbx, "filepath", "use_selection", "axis_up", "bake_anim"
        )
        bpy.ops.export_scene.fbx(
            filepath=filepath,
            use_selection=True,
            use_mesh_modifiers=apply_modifiers,
            apply_unit_scale=True,
            apply_scale_options="FBX_SCALE_NONE",
            axis_forward="-Z",
            axis_up="Y" if y_up else "Z",
            add_leaf_bones=False,
            bake_anim=animations,
            bake_anim_use_nla_strips=True,
            bake_anim_use_all_actions=False,
        )
    elif fmt == "obj":
        bpy.ops.wm.obj_export(
            filepath=filepath,
            export_selected_objects=True,
            apply_modifiers=apply_modifiers,
            export_materials=True,
            forward_axis="NEGATIVE_Z",
            up_axis="Y" if y_up else "Z",
        )
    elif fmt == "stl":
        if bpy.app.version < (
            4,
            2,
            0,
        ):  # wm.stl_export arrived in 4.2; bpy.ops hasattr() is always true
            raise UnsupportedFormat(
                "STL export needs Blender 4.2 or newer (found %s)" % bpy.app.version_string,
                {"format": "stl", "min_blender": "4.2"},
            )
        bpy.ops.wm.stl_export(
            filepath=filepath,
            export_selected_objects=True,
            apply_modifiers=apply_modifiers,
            ascii_format=False,
        )
    else:  # pragma: no cover - guarded by the schema
        raise CommandError("unsupported export format: %s" % fmt)


@command(
    "export.asset",
    {
        "path": S.str(required=True),
        "format": S.str(required=True, choices=tuple(FORMATS)),
        "objects": S.list_of(S.str(max_len=63), default=None, max_items=100000),
        "apply_modifiers": S.bool(default=True),
        "y_up": S.bool(default=True),
        "overwrite": S.bool(default=False),
        "animations": S.bool(default=True),
    },
)
def export_asset(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    fmt = params["format"]
    path = check_path(params["path"])
    if not path.lower().endswith(FORMATS[fmt]):
        raise CommandError(
            "path must end with %s for format %s" % (FORMATS[fmt], fmt), {"path": path}
        )
    if os.path.exists(path) and not params["overwrite"]:
        raise CommandError("destination exists and overwrite is false", {"path": path})

    if fmt == "blend":
        ctx.progress(0.2, "writing .blend")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path[: -len(".blend")] + ".forge-tmp.blend"
        try:
            bpy.ops.wm.save_as_mainfile(filepath=tmp, copy=True, check_existing=False)
            os.replace(tmp, path)
        finally:
            if os.path.exists(tmp):
                os.remove(tmp)
        ctx.add_artifact(path, "blend")
        scene_objs = list(bpy.context.scene.objects)
        return {"format": fmt, "files": [path], "exported": _measure(scene_objs),
                "animations": clip_names(scene_objs),
                "object_names": sorted(o.name for o in scene_objs)}  # fmt: skip

    candidates = (
        get_objects(params["objects"])
        if params["objects"]
        else [o for o in bpy.context.scene.objects if o.type in MESH_LIKE]
    )
    objects = [o for o in candidates if o.type in MESH_LIKE]
    wanted_rigs = [o for o in candidates if o.type == "ARMATURE"]
    for obj in bpy.context.scene.objects:  # a skeleton stands for the meshes that it moves
        if obj.type in MESH_LIKE and obj not in objects and set(_rigs_of([obj])) & set(wanted_rigs):
            objects.append(obj)
    if not objects:
        raise CommandError("nothing to export: no mesh-like objects selected")
    ignored = [o.name for o in candidates if o.type not in MESH_LIKE and o not in wanted_rigs]
    if ignored:
        ctx.warn("skipped non-geometry objects: %s" % ", ".join(ignored[:10]))
    rigs = _rigs_of(objects) if fmt in ("glb", "gltf", "fbx") else []
    clips = clip_names(objects + rigs) if rigs or fmt in ("glb", "gltf", "fbx") else []
    if not params["animations"]:
        clips = []
    skipped = _select_only(objects + rigs)
    if skipped:
        ctx.warn("hidden objects were not exported: %s" % ", ".join(skipped[:10]))
        objects = [o for o in objects if o.name not in skipped]
        if not objects:
            raise CommandError("every requested object is hidden")

    source = _measure(objects)
    dest_dir = os.path.dirname(path)
    stem = os.path.basename(path)[: -len(FORMATS[fmt])]
    work = os.path.join(dest_dir, ".%s.forge-tmp" % stem)
    os.makedirs(dest_dir, exist_ok=True)
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(work)
    ctx.progress(0.2, "exporting %s" % fmt)
    ctx.check_cancelled()
    try:
        # OBJ and STL hold no skeleton: they get the rest pose, not whatever frame is shown.
        shown = _at_rest(objects) if fmt in ("obj", "stl") else contextlib.nullcontext()
        with shown, _tracks_heard(objects + rigs) if fmt == "fbx" else contextlib.nullcontext():
            _run_exporter(
                fmt, os.path.join(work, stem + FORMATS[fmt]), params["apply_modifiers"],
                params["y_up"], bool(clips),
            )  # fmt: skip
        produced = sorted(os.listdir(work))
        if (stem + FORMATS[fmt]) not in produced:
            raise CommandError("exporter produced no output file", {"format": fmt})
        files = []
        for name in produced:
            target = os.path.join(dest_dir, name)
            if os.path.exists(target) and not params["overwrite"]:
                raise CommandError("sidecar file exists and overwrite is false", {"path": target})
            if os.path.isdir(os.path.join(work, name)):
                shutil.rmtree(target, ignore_errors=True)
            os.replace(os.path.join(work, name), target)
            files.append(target)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    for file in files:
        if os.path.isfile(file):
            ctx.add_artifact(file, "export_%s" % (fmt if file == path else "sidecar"))
    return {"format": fmt, "files": files, "exported": source, "animations": clips,
            "object_names": [o.name for o in objects]}  # fmt: skip


def _import_file(fmt: str, path: str) -> None:
    if fmt in ("glb", "gltf"):
        bpy.ops.import_scene.gltf(filepath=path)
    elif fmt == "fbx":
        bpy.ops.import_scene.fbx(filepath=path)
    elif fmt == "obj":
        bpy.ops.wm.obj_import(filepath=path)
    elif fmt == "stl":
        if bpy.app.version < (4, 2, 0):
            raise CommandError("STL import needs Blender 4.2 or newer")
        bpy.ops.wm.stl_import(filepath=path)
    else:
        raise CommandError("roundtrip verification is not available for format %s" % fmt)


@command(
    "export.verify_roundtrip",
    {
        "path": S.str(required=True),
        "format": S.str(required=True, choices=("glb", "gltf", "fbx", "obj", "stl")),
    },
)
def verify_roundtrip(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    """Import ``path`` into the live session, measure it, then remove everything it added.

    Measuring in the live session avoids a second Blender process; the before/after diff of
    ``bpy.data`` guarantees the user's scene is left exactly as it was.
    """
    path = check_path(params["path"])
    if not os.path.isfile(path):
        raise CommandError("file to verify does not exist", {"path": path})
    before = {kind: set(getattr(bpy.data, kind).keys()) for kind in _DATA_KINDS}
    scene = bpy.context.scene
    timing = (scene.frame_start, scene.frame_end, scene.frame_current, scene.render.fps)
    ctx.progress(0.2, "importing %s" % params["format"])
    try:
        _import_file(params["format"], path)
        added = [bpy.data.objects[n] for n in set(bpy.data.objects.keys()) - before["objects"]]
        # The glTF importer adds a ball that only draws the bones.
        handles = {b.custom_shape for o in added if o.type == "ARMATURE" for b in o.pose.bones}
        added = [o for o in added if o not in handles]
        imported = _measure([o for o in added if o.type in MESH_LIKE])
        imported["total_new_objects"] = len(added)
        imported["animations"] = sorted(set(bpy.data.actions.keys()) - before["actions"])
    finally:
        scene.frame_start, scene.frame_end, _, scene.render.fps = timing
        scene.frame_set(timing[2])
        for kind in _DATA_KINDS:  # objects first so datablocks lose their users
            collection = getattr(bpy.data, kind)
            for name in sorted(set(collection.keys()) - before[kind]):
                with contextlib.suppress(RuntimeError, ReferenceError, TypeError):
                    collection.remove(collection[name])
        bpy.context.view_layer.update()
    return {"path": path, "format": params["format"], "imported": imported}
