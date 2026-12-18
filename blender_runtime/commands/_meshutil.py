"""Helpers for commands that rewrite meshes: resolution, limits, rollback, child fix-ups."""

from __future__ import annotations

from typing import Any

import bpy
from mathutils import Matrix

from blender_runtime.commands._common import (
    MESH_LIKE,
    get_object,
    get_objects,
    mesh_counts,
    update_depsgraph,
)
from blender_runtime.registry import CommandContext, InvalidParams, LimitExceeded


def mesh_object(name: str) -> bpy.types.Object:
    obj = get_object(name)
    if obj.type != "MESH":
        raise InvalidParams(
            "'%s' is a %s object; this operation needs a MESH object" % (name, obj.type),
            {"object": name, "type": obj.type, "hint": "convert curves or text to a mesh first"},
        )
    return obj


def mesh_objects(names: list[str]) -> list[bpy.types.Object]:
    """Resolve all names (all-or-nothing), drop repeats and insist on mesh objects."""
    unique = list(dict.fromkeys(names))
    objects = get_objects(unique)
    wrong = [o.name for o in objects if o.type != "MESH"]
    if wrong:
        raise InvalidParams("not mesh objects: %s" % ", ".join(wrong), {"objects": wrong})
    return objects


def ensure_single_user(ctx: CommandContext, obj: bpy.types.Object) -> None:
    """Edit private mesh data: never change other objects that share it by accident."""
    if obj.data.users > 1:
        obj.data = obj.data.copy()
        ctx.warn("'%s' shared its mesh with other objects, so it was made single-user." % obj.name)


def scene_tris() -> int:
    depsgraph = update_depsgraph()
    total = 0
    for obj in bpy.context.scene.objects:
        if obj.type in MESH_LIKE:
            counts = mesh_counts(obj, depsgraph)
            if counts:
                total += counts["tris"]
    return total


def object_tris(obj: bpy.types.Object) -> int:
    counts = mesh_counts(obj, update_depsgraph())
    return counts["tris"] if counts else 0


def check_tri_limit(after: int, before: int, max_tris: int | None, what: str) -> None:
    """Refuse growth past the configured scene limit (shrinking is always allowed)."""
    if max_tris is not None and after > max_tris and after > before:
        raise LimitExceeded(
            "%s would bring the scene to %d triangles (limit %d)." % (what, after, max_tris),
            {"triangles_after": after, "limit": max_tris, "triangles_before": before},
        )


def rebase_children(obj: bpy.types.Object, old_world: Matrix) -> None:
    """Keep children where they are after ``obj``'s own world matrix changed."""
    new_inverse = obj.matrix_world.inverted()
    for child in obj.children:
        child.matrix_parent_inverse = new_inverse @ old_world @ child.matrix_parent_inverse


def remove_object_and_orphan_mesh(obj: bpy.types.Object) -> None:
    data = obj.data
    bpy.data.objects.remove(obj, do_unlink=True)
    if isinstance(data, bpy.types.Mesh) and data.users == 0:
        bpy.data.meshes.remove(data)


class MeshBackup:
    """Copy mesh data before a risky edit and put it back if the edit raises.

    Also removes modifiers that were added during the block, so a failed command leaves the
    object exactly as it found it.
    """

    def __init__(self, objects: list[bpy.types.Object]) -> None:
        self._saved: list[
            tuple[bpy.types.Object, bpy.types.Mesh, bpy.types.Mesh, str, set[str]]
        ] = []
        for obj in objects:
            mesh = obj.data
            self._saved.append((obj, mesh, mesh.copy(), mesh.name, {m.name for m in obj.modifiers}))

    def __enter__(self) -> MeshBackup:
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> bool:
        if exc_type is None:
            self.discard()
        else:
            self.restore()
        return False

    def discard(self) -> None:
        for _obj, _mesh, copy, _name, _mods in self._saved:
            if copy.users == 0:
                bpy.data.meshes.remove(copy)
        self._saved.clear()

    def restore(self) -> None:
        for obj, original, copy, name, mod_names in self._saved:
            for mod in [m for m in obj.modifiers if m.name not in mod_names]:
                obj.modifiers.remove(mod)
            if obj.name in bpy.data.objects:
                obj.data = copy
                if original.users == 0:
                    bpy.data.meshes.remove(original)
                copy.name = name
        self._saved.clear()
