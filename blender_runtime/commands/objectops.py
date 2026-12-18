"""Object-level operations: duplicate, join and separate."""

from __future__ import annotations

from typing import Any

import bmesh
import bpy
from mathutils import Vector

from blender_runtime.commands import _meshstats  # noqa: F401  (keeps import order explicit)
from blender_runtime.commands._common import mesh_counts, object_summary, update_depsgraph
from blender_runtime.commands._meshutil import (
    check_tri_limit,
    mesh_object,
    mesh_objects,
    object_tris,
    scene_tris,
)
from blender_runtime.commands.meshops import set_origin_world
from blender_runtime.registry import (
    CommandContext,
    CommandError,
    InvalidParams,
    LimitExceeded,
    S,
    command,
)

MAX_PARTS = 64


@command(
    "modeling.duplicate",
    {
        "names": S.list_of(S.str(max_len=63), required=True, max_items=100),
        "count": S.int(default=1, minimum=1, maximum=100),
        "offset": S.vec(3, default=[0.0, 0.0, 0.0]),
        "linked": S.bool(default=False),
        "name": S.str(default=None, max_len=63),
        "max_objects": S.int(default=None, minimum=1),
        "max_tris": S.int(default=None, minimum=1),
    },
    mutating=True,
)  # fmt: skip
def duplicate(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    sources = mesh_objects(params["names"])
    if params["name"] and len(sources) != 1:
        raise InvalidParams("'name' can only be used when duplicating a single object")
    new_total = len(sources) * params["count"]
    if params["max_objects"] is not None:
        current = len(bpy.context.scene.objects)
        if current + new_total > params["max_objects"]:
            raise LimitExceeded(
                "duplicating would create %d objects (limit %d)"
                % (current + new_total, params["max_objects"]),
                {"objects_after": current + new_total, "limit": params["max_objects"]},
            )
    scene_before = scene_tris()
    added_tris = sum(object_tris(o) * params["count"] for o in sources)
    check_tri_limit(scene_before + added_tris, scene_before, params["max_tris"], "Duplicating")

    offset = Vector(params["offset"])
    created: list[bpy.types.Object] = []
    for source in sources:
        if source.children:
            ctx.warn("'%s' has children; they are not duplicated." % source.name)
        for step in range(1, params["count"] + 1):
            ctx.check_cancelled()
            copy = source.copy()  # Blender names it '<source>.001' and so on
            if params["name"]:
                copy.name = params["name"]
            if not params["linked"]:
                copy.data = source.data.copy()
            copy.location = source.location + offset * step
            collections = source.users_collection or [bpy.context.scene.collection]
            for collection in collections:
                collection.objects.link(copy)
            created.append(copy)
    depsgraph = update_depsgraph()
    return {
        "created": [o.name for o in created],
        "linked": params["linked"],
        "objects": [object_summary(o, depsgraph, detail=True) for o in created[:100]],
    }


@command(
    "modeling.join",
    {
        "names": S.list_of(S.str(max_len=63), required=True, max_items=500),
        "target": S.str(default=None, max_len=63),
        "name": S.str(default=None, max_len=63),
    },
    mutating=True,
)  # fmt: skip
def join(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    objects = mesh_objects(params["names"])
    if len(objects) < 2:
        raise InvalidParams("join needs at least two distinct mesh objects")
    target = mesh_object(params["target"]) if params["target"] else objects[0]
    if target not in objects:
        raise InvalidParams("target must be one of the objects to join", {"target": target.name})
    others = [o for o in objects if o is not target]
    for obj in objects:
        if obj.data.shape_keys is not None:
            raise CommandError("'%s' has shape keys and cannot be joined" % obj.name)
    before_tris = sum(object_tris(o) for o in objects)
    old_meshes = [o.data for o in others]
    try:
        with bpy.context.temp_override(
            object=target, active_object=target, selected_objects=objects,
            selected_editable_objects=objects,
        ):  # fmt: skip
            result = bpy.ops.object.join()
    except RuntimeError as exc:
        raise CommandError("join failed: %s" % str(exc).strip()) from exc
    if "FINISHED" not in result:
        raise CommandError("join did not finish")
    for mesh in old_meshes:
        if mesh.name in bpy.data.meshes and mesh.users == 0:
            bpy.data.meshes.remove(mesh)
    if params["name"]:
        target.name = params["name"]
    depsgraph = update_depsgraph()
    after = mesh_counts(target, depsgraph)
    if after is not None and after["tris"] != before_tris:
        ctx.warn("triangle count changed during join (%d -> %d)." % (before_tris, after["tris"]))
    return {
        "object": object_summary(target, depsgraph, detail=True),
        "joined": [o for o in params["names"] if o != target.name],
    }


def _face_groups(bm: bmesh.types.BMesh, by: str) -> list[list[int]]:
    bm.faces.ensure_lookup_table()
    if by == "material":
        groups: dict[int, list[int]] = {}
        for face in bm.faces:
            groups.setdefault(face.material_index, []).append(face.index)
        return [groups[k] for k in sorted(groups)]
    seen: set[int] = set()
    components: list[list[int]] = []
    for start in bm.faces:
        if start.index in seen:
            continue
        stack, members = [start], []
        seen.add(start.index)
        while stack:
            face = stack.pop()
            members.append(face.index)
            for vert in face.verts:
                for neighbour in vert.link_faces:
                    if neighbour.index not in seen:
                        seen.add(neighbour.index)
                        stack.append(neighbour)
        components.append(sorted(members))
    components.sort(key=lambda m: -len(m))  # biggest part keeps the original object
    return components


def _bmesh_for(bm_source: bmesh.types.BMesh, keep: set[int]) -> bmesh.types.BMesh:
    part = bm_source.copy()
    part.faces.ensure_lookup_table()
    drop = [f for f in part.faces if f.index not in keep]
    if drop:
        bmesh.ops.delete(part, geom=drop, context="FACES")
    stray = [v for v in part.verts if not v.link_faces]
    if stray:
        bmesh.ops.delete(part, geom=stray, context="VERTS")
    return part


def _compact_materials(
    part: bmesh.types.BMesh, materials: list[bpy.types.Material | None]
) -> list[bpy.types.Material | None]:
    """Keep only the material slots a part uses, renumbering its faces to match."""
    used = sorted({f.material_index for f in part.faces})
    remap = {old: new for new, old in enumerate(used)}
    for face in part.faces:
        face.material_index = remap[face.material_index]
    return [materials[i] if i < len(materials) else None for i in used]


@command(
    "modeling.separate",
    {
        "object": S.str(required=True, max_len=63),
        "by": S.str(default="loose", choices=("loose", "material")),
        "pivot": S.str(default="center", choices=("keep", "center", "bottom")),
        "max_objects": S.int(default=None, minimum=1),
    },
    mutating=True,
)  # fmt: skip
def separate(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    obj = mesh_object(params["object"])
    if obj.data.shape_keys is not None:
        raise CommandError("'%s' has shape keys and cannot be separated" % obj.name)
    source_bm = bmesh.new()
    source_bm.from_mesh(obj.data)
    try:
        groups = _face_groups(source_bm, params["by"])
        if len(groups) < 2:
            raise CommandError(
                "nothing to separate: the mesh has a single %s part" % params["by"],
                {"parts": len(groups)},
            )
        if len(groups) > MAX_PARTS:
            raise LimitExceeded(
                "the mesh has %d separate parts (limit %d per call)" % (len(groups), MAX_PARTS),
                {"parts": len(groups), "limit": MAX_PARTS},
            )
        if params["max_objects"] is not None:
            after = len(bpy.context.scene.objects) + len(groups) - 1
            if after > params["max_objects"]:
                raise LimitExceeded(
                    "separating would create %d objects (limit %d)"
                    % (after, params["max_objects"]),
                    {"objects_after": after, "limit": params["max_objects"]},
                )
        base_name = obj.name
        parts: list[bpy.types.Object] = [obj]
        meshes = []
        for index, members in enumerate(groups):
            ctx.check_cancelled()
            part_bm = _bmesh_for(source_bm, set(members))
            meshes.append((index, part_bm))
        original_mesh = obj.data
        materials = list(original_mesh.materials)
        for index, part_bm in meshes:
            slots = _compact_materials(part_bm, materials)
            if index == 0:
                part_bm.to_mesh(original_mesh)
                original_mesh.materials.clear()
                for material in slots:
                    original_mesh.materials.append(material)
                original_mesh.update()
            else:
                mesh = bpy.data.meshes.new("%s.part%03d" % (base_name, index))
                for material in slots:
                    mesh.materials.append(material)
                part_bm.to_mesh(mesh)
                part = bpy.data.objects.new("%s.part%03d" % (base_name, index), mesh)
                for collection in obj.users_collection or [bpy.context.scene.collection]:
                    collection.objects.link(part)
                part.parent = obj.parent
                part.matrix_parent_inverse = obj.matrix_parent_inverse.copy()
                part.location, part.rotation_euler = obj.location.copy(), obj.rotation_euler.copy()
                part.scale = obj.scale.copy()
                parts.append(part)
            part_bm.free()
    finally:
        source_bm.free()
    bpy.context.view_layer.update()
    if params["pivot"] != "keep":
        for part in parts:
            corners = [part.matrix_world @ v.co for v in part.data.vertices]
            lo = Vector(
                (min(c.x for c in corners), min(c.y for c in corners), min(c.z for c in corners))
            )
            hi = Vector(
                (max(c.x for c in corners), max(c.y for c in corners), max(c.z for c in corners))
            )
            centre = (lo + hi) / 2.0
            z = centre.z if params["pivot"] == "center" else lo.z
            set_origin_world(ctx, part, Vector((centre.x, centre.y, z)))
    depsgraph = update_depsgraph()
    return {
        "by": params["by"],
        "objects": [object_summary(p, depsgraph, detail=True) for p in parts],
        "names": [p.name for p in parts],
    }
