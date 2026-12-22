"""Characters: ready-made bodies with a skeleton, and skeletons for meshes that have none."""

from __future__ import annotations

import math
from typing import Any

import bpy
from mathutils import Matrix, Vector

from blender_runtime.commands import _skeletons
from blender_runtime.commands._common import (
    get_or_create_collection,
    object_summary,
    update_depsgraph,
    world_bounds,
)
from blender_runtime.commands._meshutil import check_tri_limit, mesh_object, scene_tris
from blender_runtime.commands._shapes import Builder, Weights, shade
from blender_runtime.registry import CommandContext, CommandError, InvalidParams, S, command

KIND = "forge_rig"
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


def _mix(a: str, b: str, part: float) -> Weights:
    return {a: 1 - part, b: part}


def _limb(
    b: Builder, bones: _skeletons.Bones, chain: list[str], sizes: list[float], colors: list[Any],
    sides: int, up: Any = (0, 1, 0),
) -> None:  # fmt: skip
    """A tube along ``chain``. ``sizes`` are the radii at every joint; it bends softly there."""
    for index, name in enumerate(chain):
        head, tail = Vector(bones[name][1]), Vector(bones[name][2])
        before = chain[index - 1] if index else None
        after = chain[index + 1] if index + 1 < len(chain) else None
        low, high = sizes[index], sizes[index + 1]
        rings = []
        for part in (0.0, 0.12, 0.5, 0.88, 1.0):
            size = low + (high - low) * part
            weights: Weights = {name: 1.0}
            if part == 0.0 and before:
                weights = _mix(before, name, 0.5)
            elif part == 0.12 and before:
                weights = _mix(before, name, 0.8)
            elif part == 0.88 and after:
                weights = _mix(name, after, 0.2)
            elif part == 1.0 and after:
                weights = _mix(name, after, 0.5)
            rings.append((head.lerp(tail, part), size, size, weights))
        b.tube(rings, colors[index], sides=sides, up=up)


def _person(b: Builder, p: dict[str, Any]) -> _skeletons.Bones:
    height, build, colors = p["height"], p["build"], p["colors"]
    head = height * 0.19 * p["head_scale"]
    h = (height - head) / 0.81
    wide = 0.8 + 0.4 * build  # 0 slim, 1 broad
    shoulder, hip = h * 0.108 * wide, h * 0.053 * wide
    bones = _skeletons.humanoid(
        height, head=head, shoulder=shoulder, arm=h * 0.40, arm_down_deg=42, hip=hip
    )
    sides = 8 if p["style"] == "blocky" else 14
    # the trunk
    r = h * 0.075 * wide
    trunk = (
        (0.485, 0.92, 0.74, {"Hips": 1.0}, "bottom"), (0.535, 1.08, 0.86, {"Hips": 1.0}, "bottom"),
        (0.575, 1.00, 0.80, _mix("Hips", "Spine", 0.5), "bottom"),
        (0.576, 1.02, 0.82, _mix("Hips", "Spine", 0.5), "top"),
        (0.630, 0.98, 0.78, {"Spine": 1.0}, "top"), (0.665, 1.08, 0.84, _mix("Spine", "Chest", 0.5), "top"),
        (0.725, 1.34, 0.90, {"Chest": 1.0}, "top"), (0.760, 1.22, 0.80, {"Chest": 1.0}, "top"),
        (0.785, 0.55, 0.52, _mix("Chest", "Neck", 0.4), "top"),
    )  # fmt: skip
    for part in ("bottom", "top"):
        b.tube(
            [(Vector((0, 0, z * h)), x * r, y * r, w) for z, x, y, w, c in trunk if c == part],
            colors[part], sides=sides,
        )  # fmt: skip
    b.tube(
        [(Vector((0, 0, h * 0.765)), r * 0.40, r * 0.42, {"Chest": 1.0}),
         (Vector((0, 0, h * 0.79)), r * 0.38, r * 0.40, _mix("Chest", "Neck", 0.7)),
         (Vector((0, 0, h * 0.84)), r * 0.38, r * 0.40, _mix("Neck", "Head", 0.6))],
        colors["skin"], sides=sides,
    )  # fmt: skip
    # the head
    base, on_head = h * 0.81, {"Head": 1.0}
    middle = Vector((0, 0, base + head * 0.5))
    size = Vector((head * 0.42, head * 0.43, head * 0.52))
    if p["style"] == "blocky":
        b.box(middle, size * 1.9, colors["skin"], weights=on_head)
        front = middle.y - size.y * 0.95
    else:
        b.ball(middle, size, colors["skin"], detail=3, weights=on_head)
        front = middle.y - size.y * 0.90
    for sign in (1, -1):
        eye = Vector((sign * size.x * 0.40, front, middle.z + size.z * 0.02))
        flat = 0.35 if p["style"] == "blocky" else 0.6
        b.ball(eye, (head * 0.052, head * 0.052 * flat, head * 0.080), (0.06, 0.05, 0.07, 1),
               detail=2, weights=on_head, roughness=0.25)  # fmt: skip
        b.ball(eye + Vector((head * 0.018, -head * 0.03 * flat, head * 0.030)),
               (head * 0.016,) * 3, (1, 1, 1, 1), detail=1, weights=on_head, roughness=0.3)  # fmt: skip
        b.ball(Vector((sign * size.x * 1.0, 0, middle.z - size.z * 0.02)),
               (head * 0.05, head * 0.08, head * 0.10), colors["skin"], detail=1, weights=on_head)  # fmt: skip
    if p["hair"] != "none":
        _hair(b, p, middle, size, head)
    # the limbs
    arm, leg = h * 0.035 * (0.85 + 0.3 * build), h * 0.050 * (0.85 + 0.3 * build)
    for side, sign in _skeletons.SIDES:
        up = (0, 1, 0)
        _limb(b, bones, [f"{side}UpperArm", f"{side}LowerArm"], [arm * 1.25, arm, arm * 0.8],
              [colors["top"], colors["skin"]], sides, up)  # fmt: skip
        top = Vector(bones[f"{side}UpperArm"][1])
        b.ball(top, (arm * 1.32,) * 3, colors["top"], weights=_mix("Chest", f"{side}UpperArm", 0.6))
        hand = Vector(bones[f"{side}Hand"][1]).lerp(Vector(bones[f"{side}Hand"][2]), 0.45)
        b.ball(hand, (arm * 1.25, arm * 1.05, arm * 1.45), colors["skin"], weights={f"{side}Hand": 1.0},
               detail=1 if p["style"] == "blocky" else 2)  # fmt: skip
        thumb = hand + Vector((-sign * arm * 0.5, -arm * 1.0, arm * 0.35))
        b.ball(thumb, (arm * 0.42, arm * 0.62, arm * 0.42), colors["skin"], detail=1,
               weights={f"{side}Hand": 1.0})  # fmt: skip
        _limb(b, bones, [f"{side}UpperLeg", f"{side}LowerLeg"], [leg * 1.15, leg * 0.88, leg * 0.72],
              [colors["bottom"], colors["bottom"]], sides)  # fmt: skip
        x = sign * hip
        on_foot = {f"{side}Foot": 1.0}
        if p["style"] == "blocky":
            b.box((x, -h * 0.026, h * 0.026), (leg * 2.0, h * 0.135, h * 0.052), colors["shoes"],
                  weights=on_foot, taper=0.86)  # fmt: skip
        else:
            b.ball((x, -h * 0.026, h * 0.030), (leg * 1.02, h * 0.074, h * 0.034), colors["shoes"],
                   weights=on_foot)  # fmt: skip
            b.box((x, -h * 0.026, h * 0.006), (leg * 1.45, h * 0.105, h * 0.012), shade(colors["shoes"], -0.4),
                  weights=on_foot)  # fmt: skip
    return bones


def _hair(b: Builder, p: dict[str, Any], middle: Vector, size: Vector, head: float) -> None:
    color, on_head = p["colors"]["hair"], {"Head": 1.0}
    if p["style"] == "blocky":
        b.box(middle + Vector((0, head * 0.02, size.z * 0.78)), (size.x * 2.05, size.y * 2.05, size.z * 0.62),
              color, weights=on_head)  # fmt: skip
        b.box(middle + Vector((0, size.y * 0.82, 0)), (size.x * 2.05, size.y * 0.5, size.z * 1.5), color,
              weights=on_head)  # fmt: skip
    else:
        # A cap that is cut off above the face: its lower front points are pulled up.
        cap = b.ball(middle + Vector((0, head * 0.025, head * 0.045)), size * 1.09, color, detail=3,
                     weights=on_head)  # fmt: skip
        for vert in cap:
            line = middle.z + size.z * (0.42 if vert.co.y < middle.y + head * 0.05 else -0.30)
            vert.co.z = max(vert.co.z, line)
        for index in range(5):
            x = (index - 2) * size.x * 0.34
            b.ball(middle + Vector((x, -size.y * 0.86 + abs(x) * 0.35, size.z * 0.50)),
                   (size.x * 0.26, size.y * 0.26, size.z * 0.24), color, detail=2, weights=on_head)  # fmt: skip
    if p["hair"] == "long":
        back = middle + Vector((0, size.y * 0.72, -size.z * 0.62))
        b.ball(
            back, (size.x * 0.92, size.y * 0.42, size.z * 1.12), color, detail=2, weights=on_head
        )


def _animal(b: Builder, p: dict[str, Any]) -> _skeletons.Bones:
    colors, h = p["colors"], p["height"] * 0.72  # the back is lower than the head
    length, half = h * 1.30, h * 0.20 * (0.75 + 0.5 * p["build"])
    bones = _skeletons.quadruped(h, length, half)
    sides = 8 if p["style"] == "blocky" else 14
    body, dark, belly = colors["top"], colors["bottom"], colors["skin"]
    front, back = -length / 2, length / 2
    b.tube(
        [(Vector((0, y, h * z)), half * x, half * d, w) for y, z, x, d, w in (
            (back * 1.18, 0.82, 0.45, 0.45, {"Hips": 1.0}), (back, 0.80, 1.0, 1.05, {"Hips": 1.0}),
            (back * 0.4, 0.78, 1.0, 1.05, _mix("Hips", "Spine", 0.5)), (0, 0.77, 0.98, 1.0, {"Spine": 1.0}),
            (front * 0.4, 0.78, 1.06, 1.12, _mix("Spine", "Chest", 0.5)),
            (front * 0.9, 0.82, 1.08, 1.18, {"Chest": 1.0}), (front * 1.14, 0.88, 0.62, 0.7, {"Chest": 1.0}),
        )], body, sides=sides, up=(0, 0, 1),
    )  # fmt: skip
    neck, nose = Vector(bones["Neck"][1]), Vector(bones["Neck"][2])
    b.tube([(neck + Vector((0, h * 0.05, -h * 0.08)), half * 0.74, half * 0.80, {"Chest": 1.0}),
            (neck.lerp(nose, 0.5), half * 0.62, half * 0.66, {"Neck": 1.0}),
            (nose, half * 0.60, half * 0.60, _mix("Neck", "Head", 0.6))],
           body, sides=sides, up=(0, 1, 0))  # fmt: skip
    skull = nose + Vector((0, -h * 0.10, h * 0.03)) * 1.0
    big, on_head = half * 0.86 * p["head_scale"], {"Head": 1.0}
    b.ball(skull, (big, big * 1.05, big * 0.95), body, detail=3, weights=on_head)
    muzzle = skull + Vector((0, -big * 1.05, -big * 0.28))
    b.ball(muzzle, (big * 0.50, big * 0.72, big * 0.44), belly, detail=2, weights=on_head)
    b.ball(muzzle + Vector((0, -big * 0.68, big * 0.16)), (big * 0.17, big * 0.12, big * 0.12),
           (0.05, 0.04, 0.05, 1), detail=2, weights=on_head, roughness=0.3)  # fmt: skip
    for side, sign in _skeletons.SIDES:
        b.ball(skull + Vector((sign * big * 0.46, -big * 0.82, big * 0.20)), (big * 0.12, big * 0.09, big * 0.17),
               (0.05, 0.04, 0.05, 1), detail=2, weights=on_head, roughness=0.25)  # fmt: skip
        ear = skull + Vector((sign * big * 0.60, big * 0.05, big * 0.62))
        b.tube([(ear, big * 0.30, big * 0.15, on_head),
                (ear + Vector((sign * big * 0.16, 0, big * 0.70)), big * 0.05, big * 0.04, on_head)],
               dark, sides=8)  # fmt: skip
        if p["horns"]:
            horn = skull + Vector((sign * big * 0.34, -big * 0.25, big * 0.78))
            b.tube([(horn, big * 0.13, big * 0.13, on_head),
                    (horn + Vector((sign * big * 0.18, -big * 0.10, big * 0.42)), big * 0.09, big * 0.09, on_head),
                    (horn + Vector((sign * big * 0.10, -big * 0.36, big * 0.80)), big * 0.015, big * 0.015, on_head)],
                   colors["hair"], sides=8, roughness=0.4)  # fmt: skip
        for end in ("Front", "Back"):
            leg = f"{end}{side}"
            _limb(b, bones, [f"{leg}UpperLeg", f"{leg}LowerLeg"], [half * 0.50, half * 0.30, half * 0.24],
                  [body, dark], sides)  # fmt: skip
            foot = Vector(bones[f"{leg}Foot"][1])
            b.ball((foot.x, foot.y - h * 0.035, h * 0.05), (half * 0.32, half * 0.46, h * 0.05), colors["shoes"],
                   detail=2, weights={f"{leg}Foot": 1.0})  # fmt: skip
    root, bend, tip = (
        Vector(bones["Tail1"][1]),
        Vector(bones["Tail2"][1]),
        Vector(bones["Tail2"][2]),
    )
    b.tube([(root, half * 0.30, half * 0.30, {"Hips": 0.5, "Tail1": 0.5}),
            (root.lerp(bend, 0.5), half * 0.30, half * 0.30, {"Tail1": 1.0}),
            (bend, half * 0.26, half * 0.26, _mix("Tail1", "Tail2", 0.5)),
            (bend.lerp(tip, 0.6), half * 0.22, half * 0.22, {"Tail2": 1.0}),
            (tip, half * 0.04, half * 0.04, {"Tail2": 1.0})],
           dark, sides=8, up=(0, 0, 1))  # fmt: skip
    return bones


@command(
    "character.create",
    {
        "name": S.str(required=True, max_len=50),
        "kind": S.str(required=True, choices=("humanoid", "quadruped")),
        "style": S.str(default="rounded", choices=("rounded", "blocky")),
        "height": S.num(default=1.7, minimum=0.1, maximum=50),
        "build": S.num(default=0.5, minimum=0, maximum=1),
        "head_scale": S.num(default=1.25, minimum=0.6, maximum=2.5),
        "hair": S.str(default="short", choices=("none", "short", "long")),
        "horns": S.bool(default=False),
        "colors": S.dict(required=True),
        "location": S.vec(3, default=[0.0, 0.0, 0.0]),
        "max_tris": S.int(default=None, minimum=1),
    },
    mutating=True,
)  # fmt: skip
def create(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    before = scene_tris()
    builder = Builder()
    bones = (_person if params["kind"] == "humanoid" else _animal)(builder, params)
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
