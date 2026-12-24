"""Characters: ready-made bodies with a skeleton, and skeletons for meshes that have none."""

from __future__ import annotations

import math
from typing import Any

import bpy
from mathutils import Matrix, Vector

from blender_runtime.commands import _skeletons
from blender_runtime.commands._animals import KINDS, animal
from blender_runtime.commands._common import (
    get_or_create_collection,
    object_summary,
    update_depsgraph,
    world_bounds,
)
from blender_runtime.commands._faces import HAIR
from blender_runtime.commands._meshutil import check_tri_limit, mesh_object, scene_tris
from blender_runtime.commands._people import person
from blender_runtime.commands._shapes import Builder
from blender_runtime.registry import CommandContext, CommandError, InvalidParams, S, command

KIND = "forge_rig"
EYES = ("dots", "round", "anime", "sleepy", "happy", "glow", "visor", "none")
BROWS = ("none", "flat", "angry", "worried", "thick")
NOSES = ("none", "small", "big", "snout")
MOUTHS = ("none", "smile", "line", "frown", "grin", "open", "fangs")
MARKS = ("blush", "freckles", "scar", "war_paint", "stitches")
BEARDS = ("none", "moustache", "goatee", "full", "long")
EARS = ("human", "elf", "pointy", "round", "long", "floppy", "none")
HORNS = ("none", "small", "curved", "ram", "antlers", "unicorn")
HATS = ("none", "cap", "beanie", "wizard", "witch", "crown", "straw", "cowboy", "top_hat", "chef", "pirate",
        "knight", "viking", "hood", "helmet", "hard_hat", "headband", "headphones", "halo")  # fmt: skip
OUTFITS = ("tshirt", "hoodie", "jacket", "suit", "overalls", "tunic", "dress", "robe", "armor", "jumpsuit", "bare")  # fmt: skip
BACKS = ("none", "cape", "backpack", "bat_wings", "feather_wings", "jetpack")
TAILS = ("none", "cat", "fox", "devil", "lizard", "bunny")
ITEMS = ("none", "sword", "katana", "greatsword", "pistol", "dagger", "axe", "hammer", "pickaxe", "spear", "staff", "wand", "torch",
         "lantern", "book", "shield")  # fmt: skip
MAX_INFLUENCES = 4


def build_armature(
    name: str, bones: _skeletons.Bones, kind: str, collection: bpy.types.Collection
) -> bpy.types.Object:
    data = bpy.data.armatures.new(name)
    rig = bpy.data.objects.new(name, data)
    collection.objects.link(rig)
    rig.show_in_front = True
    view_layer = bpy.context.view_layer
    before = view_layer.objects.active
    view_layer.objects.active = rig
    try:
        bpy.ops.object.mode_set(mode="EDIT")
        for bone_name, (parent, head, tail) in bones.items():
            bone = data.edit_bones.new(bone_name)
            bone.head, bone.tail = head, tail
            if parent:
                bone.parent = data.edit_bones[parent]
                bone.use_connect = (bone.head - bone.parent.tail).length < 1e-6
    finally:
        bpy.ops.object.mode_set(mode="OBJECT")
        view_layer.objects.active = before
    for bone in rig.pose.bones:
        bone.rotation_mode = "QUATERNION"
    rig[KIND] = kind
    return rig


def bind(rig: bpy.types.Object, mesh: bpy.types.Object) -> None:
    keep = mesh.matrix_world.copy()
    mesh.parent = rig
    mesh.matrix_parent_inverse = rig.matrix_world.inverted()
    mesh.matrix_world = keep
    mesh.modifiers.new("Armature", "ARMATURE").object = rig


def rig_facts(rig: bpy.types.Object) -> dict[str, Any]:
    return {
        "name": rig.name, "kind": rig.get(KIND), "bones": [b.name for b in rig.data.bones],
        "meshes": sorted(
            o.name for o in bpy.context.scene.objects
            if any(m.type == "ARMATURE" and m.object == rig for m in o.modifiers)
        ),
    }  # fmt: skip


# --- ready-made bodies --------------------------------------------------------------------------


@command(
    "character.create",
    {
        "name": S.str(required=True, max_len=50),
        "kind": S.str(required=True, choices=("humanoid", "quadruped")),
        "animal": S.str(default="dog", choices=tuple(KINDS)),
        "style": S.str(default="rounded", choices=("rounded", "blocky", "brick")),
        "height": S.num(default=1.7, minimum=0.1, maximum=50),
        "build": S.num(default=0.5, minimum=0, maximum=1),
        "head_scale": S.num(default=1.25, minimum=0.6, maximum=2.5),
        "eyes": S.str(default="dots", choices=EYES),
        "brows": S.str(default="none", choices=BROWS),
        "nose": S.str(default="small", choices=NOSES),
        "mouth": S.str(default="smile", choices=MOUTHS),
        "marks": S.list_of(S.str(choices=MARKS), default=[], max_len=5),
        "beard": S.str(default="none", choices=BEARDS),
        "hair": S.str(default="short", choices=("none", *HAIR)),
        "ears": S.str(default="human", choices=EARS),
        "horns": S.str(default="none", choices=HORNS),
        "headwear": S.str(default="none", choices=HATS),
        "outfit": S.str(default="tshirt", choices=OUTFITS),
        "boots": S.bool(default=False),
        "emblem": S.bool(default=False),
        "back": S.str(default="none", choices=BACKS),
        "tail": S.str(default="none", choices=TAILS),
        "right_hand": S.str(default="none", choices=ITEMS),
        "left_hand": S.str(default="none", choices=ITEMS),
        "colors": S.dict(required=True),
        "location": S.vec(3, default=[0.0, 0.0, 0.0]),
        "rotation_deg": S.num(default=0, minimum=-360, maximum=360),
        "max_tris": S.int(default=None, minimum=1),
    },
    mutating=True,
)  # fmt: skip
def create(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    before = scene_tris()
    builder = Builder()
    bones = (person if params["kind"] == "humanoid" else animal)(builder, params)
    collection = get_or_create_collection(None)
    body = builder.finish(params["name"], collection)
    try:
        check_tri_limit(scene_tris(), before, params["max_tris"], "This character")
    except CommandError:
        bpy.data.meshes.remove(body.data)
        raise
    rig = build_armature("%s_Rig" % body.name, bones, params["kind"], collection)
    bind(rig, body)
    rig.location = params["location"]
    rig.rotation_euler.z = math.radians(params["rotation_deg"])
    return {
        "object": object_summary(body, update_depsgraph(), detail=True), "rig": rig_facts(rig),
    }  # fmt: skip


# --- a skeleton for a mesh ----------------------------------------------------------------------


def _near(point: Vector, head: Vector, tail: Vector) -> float:
    line = tail - head
    part = max(0.0, min(1.0, (point - head).dot(line) / max(line.length_squared, 1e-12)))
    return (point - head - line * part).length


def _weigh_by_distance(rig: bpy.types.Object, mesh: bpy.types.Object, indices: list[int]) -> None:
    """Give these vertices to the bones that are nearest to them."""
    bones = [(b.name, rig.matrix_world @ b.head_local, rig.matrix_world @ b.tail_local)
             for b in rig.data.bones]  # fmt: skip
    groups = {
        name: mesh.vertex_groups.get(name) or mesh.vertex_groups.new(name=name)
        for name, _, _ in bones
    }
    for index in indices:
        point = mesh.matrix_world @ mesh.data.vertices[index].co
        near = sorted((_near(point, head, tail), name) for name, head, tail in bones)[:3]
        closest = max(near[0][0], 1e-5)
        shares = [(name, (closest / max(d, 1e-5)) ** 4) for d, name in near]
        whole = sum(s for _, s in shares)
        for name, share in shares:
            if share / whole > 0.02:
                groups[name].add([index], share / whole, "REPLACE")


def _weigh_by_heat(rig: bpy.types.Object, mesh: bpy.types.Object) -> list[int]:
    """Blender's automatic weights. Gives the vertices that got none."""
    with bpy.context.temp_override(
        object=rig, active_object=rig, selected_objects=[mesh, rig],
        selected_editable_objects=[mesh, rig],
    ):  # fmt: skip
        bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    return [v.index for v in mesh.data.vertices if not any(g.weight > 0 for g in v.groups)]


@command(
    "character.add_rig",
    {
        "mesh": S.str(required=True, max_len=63),
        "kind": S.str(required=True, choices=("humanoid", "quadruped")),
        "arms": S.str(default="t_pose", choices=("t_pose", "a_pose", "down")),
    },
    mutating=True,
)  # fmt: skip
def add_rig(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    mesh = mesh_object(params["mesh"])
    if any(m.type == "ARMATURE" for m in mesh.modifiers):
        raise InvalidParams("'%s' has a skeleton already" % mesh.name, {"object": mesh.name})
    low, high = world_bounds(mesh, update_depsgraph())
    size = high - low
    if min(size) <= 1e-6:
        raise InvalidParams("a flat mesh cannot get a skeleton", {"object": mesh.name})
    if params["kind"] == "humanoid":
        down = {"t_pose": 0.0, "a_pose": 45.0, "down": 80.0}[params["arms"]]
        shoulder = min(size.z * 0.112, size.x * 0.25)
        reach = size.x / 2 - shoulder
        arm = size.z * 0.42 if params["arms"] == "down" else reach / math.cos(math.radians(down))
        bones = _skeletons.humanoid(size.z, head=size.z * 0.19, shoulder=shoulder, arm=arm,
                                    arm_down_deg=down, hip=size.z * 0.055)  # fmt: skip
    else:
        if size.y < size.x:
            ctx.warn("The mesh is wider than it is long; a quadruped has to face -Y.")
        bones = _skeletons.quadruped(size.z * 0.72, size.y * 0.52, size.x / 2)
    collection = mesh.users_collection[0] if mesh.users_collection else bpy.context.scene.collection
    rig = build_armature("%s_Rig" % mesh.name, bones, params["kind"], collection)
    rig.location = ((low.x + high.x) / 2, (low.y + high.y) / 2, low.z)
    update_depsgraph()
    everything = list(range(len(mesh.data.vertices)))
    try:
        left = _weigh_by_heat(rig, mesh)
    except RuntimeError:
        left = everything
    method = "heat" if len(left) * 2 < len(everything) else "distance"
    if method == "distance":
        left = everything
        mesh.vertex_groups.clear()
    if left:  # Blender's method fails on loose and crossing parts
        _weigh_by_distance(rig, mesh, left)
        ctx.warn("%d of %d vertices follow the nearest bones, because Blender's automatic weights "
                 "left them out. Look at the joints in motion." % (len(left), len(everything)))  # fmt: skip
    if not any(m.type == "ARMATURE" for m in mesh.modifiers):
        bind(rig, mesh)
    return {
        "object": object_summary(mesh, update_depsgraph(), detail=True), "rig": rig_facts(rig),
        "weights": method,
    }  # fmt: skip


def rest_matrix(rig: bpy.types.Object, bone: str) -> Matrix:
    return rig.data.bones[bone].matrix_local.to_3x3()
