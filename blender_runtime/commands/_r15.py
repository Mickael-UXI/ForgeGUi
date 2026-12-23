"""Plays a motion made for Roblox's R15 body on a skeleton of Forge.

The two bodies differ: R15 is wide and blocky, its arms hang at rest. So the trunk, the legs and the
hands take over how the parts are turned, while the arms reach for the same place in front of the
chest. The feet stay as far above the ground as they were.
"""

from __future__ import annotations

import math
from typing import Any, Callable

import bpy
from mathutils import Matrix, Quaternion, Vector

from blender_runtime.registry import InvalidParams

LEG, ARM = 1.748, 1.763  # studs from the hip to the ankle, and from the shoulder to the palm
SHOULDER_X, SHOULDER_Z = 1.5, 0.563  # seen from the middle of the chest
PARTS = {"Hips": "LowerTorso", "Chest": "UpperTorso", "Neck": "UpperTorso", "Head": "Head"}
for _side in ("Left", "Right"):
    for _part in ("UpperLeg", "LowerLeg", "Foot"):
        PARTS[_side + _part] = _side + _part
IN_HAND = 0.45  # where along the hand things are held


def _turn(values: list[float]) -> Matrix:
    return Quaternion(values).to_matrix()


def item_frame(up: Vector) -> Matrix:
    """The axes of something held: z along ``up`` (the blade), y to its back, x across."""
    up = up.normalized()
    back = Vector((0, 1, 0))
    back = (back - up * up.dot(back)).normalized()
    return Matrix((back.cross(up), back, up)).transposed()


class Body:
    """The measures of the skeleton that the motion has to fit."""

    def __init__(self, rig: bpy.types.Object) -> None:
        self.rig = rig
        bones = rig.data.bones
        needed = [*PARTS, "Spine", *(s + p for s in ("Left", "Right") for p in ("UpperArm", "LowerArm", "Hand"))]  # fmt: skip
        missing = [name for name in needed if name not in bones]
        if missing:
            raise InvalidParams("the skeleton has no %s" % ", ".join(missing))
        self.rest = {b.name: b.matrix_local.copy() for b in bones}
        self.turned = {name: m.to_3x3() for name, m in self.rest.items()}
        self.head = {b.name: b.head_local.copy() for b in bones}
        self.tail = {b.name: b.tail_local.copy() for b in bones}
        self.leg = (self.head["LeftUpperLeg"] - self.head["LeftFoot"]).length / LEG
        palm = self.palm("Left")
        reach = (self.head["LeftHand"] - self.head["LeftLowerArm"]).length
        reach += (self.head["LeftLowerArm"] - self.head["LeftUpperArm"]).length
        self.arm = (reach + (palm - self.head["LeftHand"]).length) / ARM
        self.shoulder = abs(self.head["LeftUpperArm"].x)
        self.hip = abs(self.head["LeftUpperLeg"].x)
        self.size = self.leg * LEG / 0.45  # an ordinary body of these legs
        self.middle = Vector((0, self.head["LeftUpperArm"].y, self.head["LeftUpperArm"].z))

    def palm(self, side: str) -> Vector:
        return self.head[side + "Hand"].lerp(self.tail[side + "Hand"], IN_HAND)

    def hang(self, side: str) -> Matrix:
        """Turns the arm of the rest pose until it hangs, as R15 arms do at rest."""
        along = self.tail[side + "LowerArm"] - self.head[side + "UpperArm"]
        return along.rotation_difference(Vector((0, 0, -1))).to_matrix()

    def reach(self, place: list[float]) -> Vector:
        """A place seen from an R15 chest, for these shoulders and arms."""
        x, y, z = place
        wide = min(abs(x), SHOULDER_X) / SHOULDER_X * self.shoulder
        wide += max(0.0, abs(x) - SHOULDER_X) * self.arm
        return Vector((math.copysign(wide, x), y * self.arm, (z - SHOULDER_Z) * self.arm))

    def basis(self, bone: str, turns: dict[str, Matrix]) -> Quaternion:
        """What the bone's own channel has to hold for it to be turned like this in the end."""
        parent = self.rig.data.bones[bone].parent
        before = turns[parent.name] if parent else Matrix.Identity(3)
        rest = self.turned[bone]
        return (rest.inverted() @ before.inverted() @ turns[bone] @ rest).to_quaternion()


def _bend(start: Vector, goal: Vector, pole: Vector, upper: float, lower: float) -> tuple[Vector, Vector]:  # fmt: skip
    """The elbow and the wrist of an arm that reaches for ``goal`` with its elbow near ``pole``."""
    way = goal - start
    far = max(abs(upper - lower) * 1.01 + 1e-5, min((upper + lower) * 0.9995, way.length))
    way = way.normalized() if way.length > 1e-6 else Vector((0, 0, -1))
    out = pole - start
    out -= way * out.dot(way)
    if out.length < 1e-4 * upper:
        out = Vector((0, 1, 0)) - way * way.y
    part = (upper**2 + far**2 - lower**2) / (2 * upper * far)
    part = max(-1.0, min(1.0, part))
    elbow = start + way * upper * part + out.normalized() * upper * math.sqrt(1 - part * part)
    return elbow, start + way * far


def _aim(turn: Matrix, rest_way: Vector, way: Vector) -> Matrix:
    return (turn @ rest_way).rotation_difference(way).to_matrix() @ turn


def play(
    rig: bpy.types.Object,
    frames: list[dict[str, Any]],
    at: Callable[[float], float],
    lowest: Callable[[bpy.types.Object], float],
    check: Callable[[], None],
) -> None:
    """Key the motion. ``at`` gives the frame of a time; ``lowest`` measures the lower foot."""
    body = Body(rig)
    pose = rig.pose.bones
    bpy.context.view_layer.update()
    ground = lowest(rig)
    hang = {side: body.hang(side) for side in ("Left", "Right")}
    held = "RightItem" if "RightItem" in rig.data.bones else None
    used = [*PARTS, "Spine", *(s + p for s in ("Left", "Right") for p in ("UpperArm", "LowerArm", "Hand"))]  # fmt: skip
    last: dict[str, Quaternion] = {}

    def key(name: str, turn: Quaternion, frame: float) -> None:
        if name in last:
            turn.make_compatible(last[name])
        last[name] = pose[name].rotation_quaternion = turn
        pose[name].keyframe_insert("rotation_quaternion", frame=frame)

    for data in frames:
        check()
        frame = at(data["time"])
        given = {name: _turn(q) for name, q in data["parts"].items()}
        turns = {bone: given[part] for bone, part in PARTS.items()}
        both = Quaternion(data["parts"]["LowerTorso"]).slerp(Quaternion(data["parts"]["UpperTorso"]), 0.5)  # fmt: skip
        turns["Spine"] = both.to_matrix()
        for bone in (*PARTS, "Spine"):
            pose[bone].rotation_quaternion = body.basis(bone, turns)
        move = Vector(data["move"]) * body.leg
        hips = pose["Hips"]
        hips.location = body.turned["Hips"].inverted() @ move
        bpy.context.view_layer.update()
        raised = ground + data["lift"] * body.leg - lowest(rig)
        hips.location = body.turned["Hips"].inverted() @ (move + Vector((0, 0, raised)))
        hips.keyframe_insert("location", frame=frame)
        bpy.context.view_layer.update()

        chest = pose["Chest"].matrix @ body.rest["Chest"].inverted()
        middle, torso = chest @ body.middle, turns["Chest"]
        places: dict[str, Vector] = {}
        item: tuple[Vector, Matrix] | None = None
        if held and "weapon" in data:
            way = _turn(data["weapon"])
            stored = data.get("stored")
            if stored:
                on = "Hips" if stored["part"] == "LowerTorso" else "Chest"
                x, y, z = stored["place"]
                across = body.hip / 0.5 if on == "Hips" else body.shoulder / SHOULDER_X
                start = chest @ (body.middle - Vector((0, 0, 0.045 * body.size)))
                if on == "Hips":
                    start = pose["Hips"].matrix.to_translation()
                spot = Vector((x * across, y * 0.16 * body.size, z * 0.2 * body.size))
                item = (start + turns[on] @ spot, way)
            else:
                item = (middle + torso @ body.reach(data["RightPalm"]), way)
        for side in ("Right", "Left"):
            palm = middle + torso @ body.reach(data[side + "Palm"])
            if side == "Left" and item and "second" in data:
                far = max(-0.09, min(0.09, data["second"] * body.arm / body.size)) * body.size
                palm = places["Right"] + item[1].col[2] * far
            turns[side + "Hand"] = given[side + "Hand"] @ hang[side]
            wrist = palm - turns[side + "Hand"] @ (body.palm(side) - body.head[side + "Hand"])
            shoulder = chest @ body.head[side + "UpperArm"]
            upper = body.head[side + "LowerArm"] - body.head[side + "UpperArm"]
            lower = body.head[side + "Hand"] - body.head[side + "LowerArm"]
            pole = middle + torso @ body.reach(data[side + "Elbow"])
            elbow, end = _bend(shoulder, wrist, pole, upper.length, lower.length)
            for name, rest_way, way_to in (("UpperArm", upper, elbow - shoulder), ("LowerArm", lower, end - elbow)):  # fmt: skip
                turns[side + name] = _aim(given[side + name] @ hang[side], rest_way, way_to)
            places[side] = end + turns[side + "Hand"] @ (body.palm(side) - body.head[side + "Hand"])
            if side == "Right" and item and "stored" not in data:
                item = (places["Right"], item[1])
        for bone in used:
            key(bone, body.basis(bone, turns), frame)
        if held and item:
            _place(body, held, item, turns, places["Right"])
            pose[held].keyframe_insert("location", frame=frame)
            key(held, pose[held].rotation_quaternion.copy(), frame)


def _place(
    body: Body, name: str, item: tuple[Vector, Matrix], turns: dict[str, Matrix], palm: Vector
) -> None:
    """Put what is held where it should be, by the bone that hangs on the hand."""
    rest = body.rest[name]
    spot, way = item
    turn = way @ item_frame(rest.to_3x3().col[1]).inverted()
    goal = Matrix.Translation(spot) @ (turn @ rest.to_3x3()).to_4x4()
    held = turns["RightHand"]
    start = palm - held @ (body.palm("Right") - body.head["RightHand"])
    hand = Matrix.Translation(start) @ (held @ body.turned["RightHand"]).to_4x4()
    basis = (hand @ body.rest["RightHand"].inverted() @ rest).inverted() @ goal
    bone = body.rig.pose.bones[name]
    bone.location = basis.to_translation()
    bone.rotation_quaternion = basis.to_quaternion()
