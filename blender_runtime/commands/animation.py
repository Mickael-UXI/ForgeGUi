"""Animations: ready-made clips for skeletons and objects, keyframes, and what exists."""

from __future__ import annotations

import math
from typing import Any

import bpy
from mathutils import Euler, Matrix, Quaternion, Vector

from blender_runtime.commands import _r15, _skeletons
from blender_runtime.commands._common import get_object, round_list, update_depsgraph
from blender_runtime.commands.characters import KIND, rest_matrix, rig_facts
from blender_runtime.registry import CommandContext, InvalidParams, NotFound, S, command

LOOP = "forge_loop"
EVERY = 2  # frames between the keys of a ready-made clip
OBJECT_CLIPS = ("spin", "hover", "swing", "pulse", "bounce", "shake", "open")


def fps() -> float:
    render = bpy.context.scene.render
    return render.fps / render.fps_base


# --- clips --------------------------------------------------------------------------------------


def _owner(name: str) -> bpy.types.Object:
    """The object that carries the clips: for a mesh with a skeleton, that is the skeleton."""
    obj = get_object(name)
    for modifier in obj.modifiers:
        if modifier.type == "ARMATURE" and modifier.object is not None:
            return modifier.object
    return obj


def _clips_of(obj: bpy.types.Object) -> list[bpy.types.Action]:
    if obj.animation_data is None:
        return []
    found = [s.action for t in obj.animation_data.nla_tracks for s in t.strips if s.action]
    if obj.animation_data.action and obj.animation_data.action not in found:
        found.append(obj.animation_data.action)
    return found


def _show(obj: bpy.types.Object, action: bpy.types.Action) -> None:
    data = obj.animation_data
    data.action = action
    if hasattr(data, "action_slot") and data.action_slot is None and len(action.slots):
        data.action_slot = action.slots[0]


def _begin(obj: bpy.types.Object, name: str) -> bpy.types.Action:
    """An empty clip. One of the same name on the same object is replaced."""
    data = obj.animation_data or obj.animation_data_create()
    full = "%s_%s" % (obj.name.removesuffix("_Rig"), name)
    for old in [a for a in _clips_of(obj) if a.name == full]:
        for track in [t for t in data.nla_tracks if any(s.action == old for s in t.strips)]:
            data.nla_tracks.remove(track)
        data.action = None
        bpy.data.actions.remove(old)
    data.action = None
    _to_rest(obj)
    action = bpy.data.actions.new(full)
    data.action = action
    return action


def _finish(obj: bpy.types.Object, action: bpy.types.Action, loop: bool) -> dict[str, Any]:
    """Keep the clip in a muted track, so that several clips live side by side and are exported."""
    action[LOOP] = loop
    data = obj.animation_data
    track = data.nla_tracks.new()
    track.name = action.name
    start = round(action.frame_range[0])
    strip = track.strips.new(action.name, start, action)
    if hasattr(strip, "action_slot") and strip.action_slot is None and len(action.slots):
        strip.action_slot = action.slots[0]
    track.mute = True
    _show(obj, action)
    scene = bpy.context.scene
    scene.frame_start, scene.frame_end = 1, max(2, math.ceil(action.frame_range[1]))
    scene.frame_set(1)
    return _facts(obj, action)


def _facts(obj: bpy.types.Object, action: bpy.types.Action) -> dict[str, Any]:
    first, last = action.frame_range
    return {
        "name": action.name, "target": obj.name, "frames": round(last - first) + 1,
        "seconds": round((last - first) / fps(), 3), "loop": bool(action.get(LOOP, False)),
        "active": obj.animation_data.action == action,
    }  # fmt: skip


def _to_rest(obj: bpy.types.Object) -> None:
    if obj.type == "ARMATURE":
        for bone in obj.pose.bones:
            bone.matrix_basis = Matrix()


def _check_new(obj: bpy.types.Object, name: str) -> None:
    if not name.strip():
        raise InvalidParams("the clip needs a name")


# --- skeletons ----------------------------------------------------------------------------------


def _arm_down(rig: bpy.types.Object, bone: str) -> float:
    """How far below the horizontal the arm hangs in the rest pose, in degrees."""
    along = rest_matrix(rig, bone).col[1]
    return math.degrees(math.atan2(-along.z, abs(along.x)))


def _rotation(rig: bpy.types.Object, bone: str, angles: dict[str, float]) -> Quaternion:
    """Turn angles around the character's axes into the bone's own."""
    side = 1 if "Left" in bone else -1 if "Right" in bone else 0
    x, y, z = (math.radians(angles.get(axis, 0.0)) for axis in "xyz")
    sideways = -side * y if side else y
    if "down" in angles:
        sideways += side * math.radians(angles["down"] - _arm_down(rig, bone))
    turn = (
        Matrix.Rotation(-x, 3, "X") @ Matrix.Rotation(sideways, 3, "Y") @ Matrix.Rotation(z, 3, "Z")
    )
    rest = rest_matrix(rig, bone)
    return (rest.inverted() @ turn @ rest).to_quaternion()


def _lowest_foot(rig: bpy.types.Object) -> float:
    return min(
        min(b.head.z, b.tail.z) for b in rig.pose.bones if b.name.endswith("Foot")
    )  # fmt: skip


@command(
    "animation.character",
    {
        "target": S.str(required=True, max_len=63),
        "clip": S.str(required=True, max_len=20),
        "name": S.str(default=None, max_len=40),
        "speed": S.num(default=1.0, minimum=0.1, maximum=5),
        "strength": S.num(default=1.0, minimum=0.1, maximum=2),
    },
    mutating=True,
)  # fmt: skip
def animate_character(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    rig = _owner(params["target"])
    kind = rig.get(KIND)
    if kind == "creature":
        raise InvalidParams(
            "'%s' is a creature and brings its own clips" % params["target"],
            {"hint": "list them with forge_list_animations, or add one with forge_set_keyframes"},
        )
    if rig.type != "ARMATURE" or kind not in _skeletons.CLIPS:
        raise InvalidParams(
            "'%s' has no skeleton from Forge" % params["target"],
            {"hint": "give it one with forge_add_rig, or animate it as an object"},
        )
    clips = _skeletons.CLIPS[kind]
    if params["clip"] not in clips:
        raise InvalidParams(
            "a %s has no clip '%s'; it has %s" % (kind, params["clip"], ", ".join(clips)),
            {"choices": list(clips)},
        )
    moves = clips[params["clip"]]
    _, loop, seconds = moves

    def posed(t: float) -> Any:
        return _skeletons.pose_at(moves, t, params["strength"])

    action = _begin(rig, params["name"] or params["clip"].capitalize())
    hips = rig.pose.bones["Hips"]
    hips_rest = rest_matrix(rig, "Hips")
    head = rig.data.bones["Head"]
    height = max(head.head_local.z, head.tail_local.z)
    update_depsgraph()
    ground = _lowest_foot(rig)
    last = max(4, round(seconds / params["speed"] * fps()))
    frames = sorted({*range(0, last, EVERY), last})
    used = sorted({b for f in frames for b in posed(f / last) if b != "root"})
    before: dict[str, Quaternion] = {}
    for frame in frames:
        ctx.check_cancelled()
        pose = posed(frame / last)
        for name in used:
            bone = rig.pose.bones[name]
            turn = _rotation(rig, name, pose.get(name, {}))
            if name in before:
                turn.make_compatible(before[name])
            before[name] = bone.rotation_quaternion = turn
        move = Vector(pose.get("root", (0, 0, 0))) * height
        hips.location = hips_rest.inverted() @ move
        if params["clip"] not in _skeletons.IN_THE_AIR:
            bpy.context.view_layer.update()
            move.z += ground - (_lowest_foot(rig) - move.z)
            hips.location = hips_rest.inverted() @ move
        hips.keyframe_insert("location", frame=frame + 1)
        for name in used:
            rig.pose.bones[name].keyframe_insert("rotation_quaternion", frame=frame + 1)
    return {"clip": _finish(rig, action, loop), "rig": rig_facts(rig)}


@command(
    "animation.motion",
    {
        "target": S.str(required=True, max_len=63),
        "name": S.str(required=True, max_len=40),
        "speed": S.num(default=1.0, minimum=0.1, maximum=5),
        "loop": S.bool(default=False),
        "frames": S.list_of(S.dict(), required=True, max_items=600),
    },
    mutating=True,
)  # fmt: skip
def motion(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    """A motion recorded on an R15 body, on a humanoid of Forge."""
    rig = _owner(params["target"])
    if rig.type != "ARMATURE" or rig.get(KIND) != "humanoid":
        raise InvalidParams(
            "'%s' is not a humanoid with a skeleton from Forge" % params["target"],
            {"hint": "these clips are for two legs and two arms; see forge_add_rig"},
        )
    action = _begin(rig, params["name"])
    rate = fps() / params["speed"]
    _r15.play(rig, params["frames"], lambda t: t * rate + 1, _lowest_foot, ctx.check_cancelled)
    _straight(rig)
    return {"clip": _finish(rig, action, params["loop"]), "rig": rig_facts(rig)}


# --- objects ------------------------------------------------------------------------------------


@command(
    "animation.object",
    {
        "target": S.str(required=True, max_len=63),
        "clip": S.str(required=True, choices=OBJECT_CLIPS),
        "name": S.str(default=None, max_len=40),
        "axis": S.str(default="z", choices=("x", "y", "z")),
        "amount": S.num(default=None, minimum=-3600, maximum=3600),
        "seconds": S.num(default=None, minimum=0.05, maximum=60),
    },
    mutating=True,
)  # fmt: skip
def animate_object(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    obj = get_object(params["target"])
    if _owner(obj.name) is not obj:
        raise InvalidParams("'%s' moves with its skeleton; animate that" % obj.name)
    clip, axis = params["clip"], "xyz".index(params["axis"])
    base = [Vector(obj.location), obj.rotation_euler.copy(), Vector(obj.scale)]
    obj.rotation_mode = "XYZ"
    height = max(obj.dimensions.z, 0.01)
    plan: dict[str, tuple[float, float, bool]] = {
        "spin": (360.0, 2.0, True), "hover": (height * 0.15, 2.0, True), "swing": (25.0, 1.6, True),
        "pulse": (0.12, 1.2, True), "bounce": (height, 0.9, True), "shake": (6.0, 0.5, True),
        "open": (100.0, 0.8, False),
    }  # fmt: skip
    amount, seconds, loop = plan[clip]
    amount = params["amount"] if params["amount"] is not None else amount
    last = max(4, round((params["seconds"] or seconds) * fps()))
    action = _begin(obj, params["name"] or clip.capitalize())
    try:
        # A turn at an even speed only needs its ends; everything else is drawn finely.
        step = max(1, last // 4) if clip == "spin" else EVERY
        for frame in sorted({*range(0, last, step), last}):
            t = frame / last
            location, turn, scale = base[0].copy(), base[1].copy(), base[2].copy()
            wave = math.sin(2 * math.pi * t)
            if clip == "spin":
                turn[axis] += math.radians(amount) * t
            elif clip == "hover":
                location.z += amount * wave
            elif clip == "swing":
                turn[axis] += math.radians(amount) * wave
            elif clip == "pulse":
                scale *= 1 + amount * wave
            elif clip == "bounce":
                location.z += amount * 4 * t * (1 - t)
                squash = max(0.0, 1 - min(t, 1 - t) * 10) * 0.18
                scale = Vector(
                    (scale.x * (1 + squash), scale.y * (1 + squash), scale.z * (1 - squash))
                )
            elif clip == "shake":
                turn[axis] += (
                    math.radians(amount) * math.sin(2 * math.pi * 4 * t) * math.sin(math.pi * t)
                )
            else:  # open
                turn[axis] += math.radians(amount) * t * t * (3 - 2 * t)
            obj.location, obj.rotation_euler, obj.scale = location, turn, scale
            channel = {"spin": "rotation_euler", "swing": "rotation_euler", "shake": "rotation_euler",
                       "open": "rotation_euler", "hover": "location", "pulse": "scale"}  # fmt: skip
            for path in [channel[clip]] if clip in channel else ["location", "scale"]:
                obj.keyframe_insert(path, frame=frame + 1)
        if clip == "spin":
            _straight(obj)
    finally:
        obj.location, obj.rotation_euler, obj.scale = base
    return {"clip": _finish(obj, action, loop), "rig": None}


def _curves(action: bpy.types.Action) -> list[bpy.types.FCurve]:
    curves = getattr(action, "fcurves", None)
    if curves is None:  # Blender 5: the curves are in the channel bags of the layers
        return [
            c for layer in action.layers for strip in layer.strips for bag in strip.channelbags
            for c in bag.fcurves
        ]  # fmt: skip
    return list(curves)


def _straight(obj: bpy.types.Object, interpolation: str = "LINEAR") -> None:
    """Set how the active clip moves between its keys."""
    for curve in _curves(obj.animation_data.action):
        for key in curve.keyframe_points:
            key.interpolation = interpolation


@command(
    "animation.keyframes",
    {
        "target": S.str(required=True, max_len=63),
        "name": S.str(required=True, max_len=40),
        "keys": S.list_of(S.dict(), required=True, max_items=2000),
        "interpolation": S.str(default="BEZIER", choices=("BEZIER", "LINEAR", "CONSTANT")),
        "loop": S.bool(default=False),
    },
    mutating=True,
)  # fmt: skip
def keyframes(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    """Keys of an object, or of the bones of its skeleton. All of them are checked first."""
    owner = _owner(params["target"])
    is_rig = owner.type == "ARMATURE"
    times = {k["time"] for k in params["keys"]}
    if len(times) < 2:
        raise InvalidParams("an animation needs keys at two different times")
    for key in params["keys"]:
        bone = key.get("bone")
        if bone is None and is_rig:
            bone = key["bone"] = "Hips" if "Hips" in owner.pose.bones else owner.pose.bones[0].name
        if bone is not None and (not is_rig or bone not in owner.pose.bones):
            raise NotFound(
                "'%s' has no bone '%s'" % (owner.name, bone),
                {"available": [b.name for b in owner.pose.bones] if is_rig else []},
            )
    base = [Vector(owner.location), owner.rotation_euler.copy(), Vector(owner.scale)]
    action = _begin(owner, params["name"])
    try:
        for key in sorted(params["keys"], key=lambda k: k["time"]):
            frame = key["time"] * fps() + 1
            place = owner.pose.bones[key["bone"]] if is_rig else owner
            angles = [math.radians(a) for a in key.get("rotation_deg") or (0, 0, 0)]
            if key.get("location") is not None:
                move = Vector(key["location"])
                place.location = (
                    rest_matrix(owner, key["bone"]).inverted() @ move if is_rig else move
                )
                place.keyframe_insert("location", frame=frame)
            if key.get("rotation_deg") is not None:
                if is_rig:
                    place.rotation_mode = "QUATERNION"
                    rest = rest_matrix(owner, key["bone"])
                    turn = (rest.inverted() @ Euler(angles).to_matrix() @ rest).to_quaternion()
                    turn.make_compatible(place.rotation_quaternion)
                    place.rotation_quaternion = turn
                    place.keyframe_insert("rotation_quaternion", frame=frame)
                else:
                    owner.rotation_mode = "XYZ"
                    owner.rotation_euler = Euler(angles)
                    owner.keyframe_insert("rotation_euler", frame=frame)
            if key.get("scale") is not None:
                place.scale = key["scale"]
                place.keyframe_insert("scale", frame=frame)
        if params["interpolation"] != "BEZIER":
            _straight(owner, params["interpolation"])
    finally:
        if not is_rig:
            owner.location, owner.rotation_euler, owner.scale = base
    return {
        "clip": _finish(owner, action, params["loop"]),
        "rig": rig_facts(owner) if is_rig else None,
    }


# --- what exists --------------------------------------------------------------------------------


def _find(name: str) -> tuple[bpy.types.Object, bpy.types.Action]:
    for obj in bpy.context.scene.objects:
        for action in _clips_of(obj):
            if action.name == name:
                return obj, action
    raise NotFound(
        "there is no clip '%s'" % name,
        {"available": [a.name for o in bpy.context.scene.objects for a in _clips_of(o)][:50]},
    )


@command("animation.list")
def list_clips(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    objects = bpy.context.scene.objects
    return {
        "fps": round_list([fps()])[0],
        "rigs": [rig_facts(o) for o in objects if o.type == "ARMATURE"],
        "clips": [_facts(o, a) for o in objects for a in _clips_of(o)],
    }


WAYS = {"BEZIER": "smooth", "LINEAR": "linear", "CONSTANT": "steps"}
MOST_KEYS = 2000  # as many as animation.keyframes takes


@command("animation.read", {"clip": S.str(required=True, max_len=63)})
def read(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    """The keys of a clip in the form that animation.keyframes takes, so that it can be changed."""
    owner, action = _find(params["clip"])
    channels: dict[str | None, dict[str, dict[int, bpy.types.FCurve]]] = {}
    frames: dict[str | None, set[float]] = {}
    first = action.frame_range[0]
    way = "BEZIER"
    for curve in _curves(action):
        path, _, prop = curve.data_path.rpartition(".")
        bone = path.partition('["')[2].rpartition('"]')[0] or None
        if prop not in ("location", "rotation_euler", "rotation_quaternion", "scale"):
            continue
        channels.setdefault(bone, {}).setdefault(prop, {})[curve.array_index] = curve
        frames.setdefault(bone, set()).update(round(k.co.x, 3) for k in curve.keyframe_points)
        way = curve.keyframe_points[0].interpolation

    def at(curves: dict[int, bpy.types.FCurve], frame: float, rest: tuple[float, ...]) -> Any:
        return [curves[i].evaluate(frame) if i in curves else v for i, v in enumerate(rest)]

    keys = []
    for bone, props in channels.items():
        rest = rest_matrix(owner, bone) if bone else Matrix.Identity(3)
        for frame in sorted(frames[bone]):
            key: dict[str, Any] = {"time": round((frame - first) / fps(), 4)}
            if bone:
                key["bone"] = bone
            if "location" in props:
                key["location"] = round_list(rest @ Vector(at(props["location"], frame, (0,) * 3)))
            turn = None
            if "rotation_quaternion" in props:
                turn = Quaternion(
                    at(props["rotation_quaternion"], frame, (1, 0, 0, 0))
                ).normalized()
            elif "rotation_euler" in props:
                turn = Euler(at(props["rotation_euler"], frame, (0,) * 3))
            if turn is not None:
                if bone:
                    turn = (rest @ turn.to_matrix() @ rest.inverted()).to_euler()
                key["rotation_deg"] = round_list([math.degrees(a) for a in turn])
            if "scale" in props:
                key["scale"] = round_list(at(props["scale"], frame, (1,) * 3))
            keys.append(key)
    if len(keys) > MOST_KEYS:
        raise InvalidParams("this clip has %d keys; %d can be read" % (len(keys), MOST_KEYS))
    return {
        "clip": action.name, "target": owner.name, "keyframes": sorted(keys, key=lambda k: k["time"]),
        "interpolation": WAYS.get(way, "smooth"), "loop": bool(action.get(LOOP, False)),
    }  # fmt: skip


@command(
    "animation.manage",
    {
        "clip": S.str(required=True, max_len=63),
        "action": S.str(required=True, choices=("show", "rename", "delete")),
        "new_name": S.str(default=None, max_len=63),
        "time": S.num(default=None, minimum=0, maximum=3600),
    },
    mutating=True,
)  # fmt: skip
def manage(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    obj, action = _find(params["clip"])
    if params["action"] == "rename":
        if not params["new_name"]:
            raise InvalidParams("new_name is needed to rename a clip")
        action.name = params["new_name"]
    elif params["action"] == "delete":
        data = obj.animation_data
        for track in [t for t in data.nla_tracks if any(s.action == action for s in t.strips)]:
            data.nla_tracks.remove(track)
        if data.action == action:
            data.action = None
            _to_rest(obj)
        bpy.data.actions.remove(action)
    else:
        _show(obj, action)
        bpy.context.scene.frame_set(1 + round((params["time"] or 0) * fps()))
    return list_clips(ctx, {})
