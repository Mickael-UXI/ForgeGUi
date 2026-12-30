"""Creatures and props in studs: ready ones, and the user's own from described pieces.

The shapes come from ``blender_runtime.forgekit``, which works in Roblox space (x right, y up, -z
front, 1 unit = 1 stud). Here they become one mesh on a skeleton with one bone per piece, facing -Y.
"""

from __future__ import annotations

import colorsys
import math
import re
from itertools import pairwise
from typing import Any

import bpy
import numpy as np
from mathutils import Matrix, Vector

from blender_runtime import forgekit as kit
from blender_runtime.commands._common import (
    enable_nodes,
    get_or_create_collection,
    object_summary,
    update_depsgraph,
)
from blender_runtime.commands._meshutil import check_tri_limit, scene_tris
from blender_runtime.commands.animation import _begin, _finish, fps
from blender_runtime.commands.characters import KIND, bind, rig_facts
from blender_runtime.commands.uv import TILED_UV
from blender_runtime.forgekit import anims, blocks, creatures, voxel
from blender_runtime.registry import (
    CommandContext,
    CommandError,
    InvalidParams,
    S,
    command,
    validate_params,
)

STUD = 0.28  # metres
TALL = 6.0  # studs; the ready movements are made for a body of about this height
AXES = Matrix(
    ((-1, 0, 0, 0), (0, 0, 1, 0), (0, 1, 0, 0), (0, 0, 0, 1))
)  # Roblox space to facing -Y
HIDDEN = 1e-3
MAX_CELLS = 60_000  # blocks of one creature; each is a step in Python
MOTIONS = ("none", "quadruped", "biped")
SKINS = ("studs", "flat")
LOOKS = ("smooth", "blocks")
SHAPES = ("blocks", "block_ball", "pillow", "box", "ball", "tube", "horn", "crystal", "leaf", "eye")
GRID = ("blocks", "block_ball", "pillow")  # these fill cells, all others are drawn in metres
KINDS = ("stud", "plain", "metal", "glow")


# --- materials ----------------------------------------------------------------------------------


def _stud_image() -> bpy.types.Image:
    """One stud in shades of grey, repeated over the skin."""
    name = "Forge_Studs"
    image = bpy.data.images.get(name)
    if image is not None:
        return image
    size, fill, corner, edge = 128, 0.62, 0.16, 0.09
    y, x = (np.mgrid[0:size, 0:size] + 0.5) / size * 2 - 1
    q = np.stack([np.abs(x), np.abs(y)]) - (fill - corner)
    away = np.hypot(*np.maximum(q, 0)) + np.minimum(q.max(0), 0) - corner
    top = np.clip(-away / edge, 0, 1)
    light = np.clip((y - x) / 1.4, -1, 1) * np.exp(-(((away + edge * 0.5) / 0.08) ** 2))
    tone = 0.97 + 0.10 * top * top * (3 - 2 * top)
    tone += 0.17 * light - 0.30 * np.exp(-(((away - 0.03) / 0.07) ** 2))
    tone = np.clip(tone / 1.12, 0, 1)
    tone = np.where(tone <= 0.0031308, tone * 12.92, 1.055 * tone ** (1 / 2.4) - 0.055)
    image = bpy.data.images.new(name, size, size)
    pixels = np.repeat(tone.astype(np.float32).ravel(), 4)
    pixels[3::4] = 1.0
    image.pixels.foreach_set(pixels)
    image.pack()
    return image


def _material(kind: str, color: Any = None) -> bpy.types.Material:
    """The colour comes from the faces. Neon has one colour per material, as in Roblox."""
    name = "Forge_Studs_%s" % kind
    if kind == "glow":
        name = "Forge_Neon_%02X%02X%02X" % tuple(round(c * 255) for c in color)
    material = bpy.data.materials.get(name)
    if material is not None:
        return material
    material = bpy.data.materials.new(name)
    enable_nodes(material)
    tree = material.node_tree
    surface = tree.nodes["Principled BSDF"]
    if kind == "glow":
        paint = (*_linear(np.asarray(color)), 1.0)
        surface.inputs["Base Color"].default_value = paint
        surface.inputs["Emission Color"].default_value = paint
        surface.inputs["Emission Strength"].default_value = 1.6
        material.diffuse_color = paint
        return material
    rough, metal = {"stud": (0.5, 0.0), "metal": (0.32, 0.45), "wing": (0.4, 0.0)}.get(
        kind, (0.6, 0.0)
    )
    surface.inputs["Roughness"].default_value = rough
    surface.inputs["Metallic"].default_value = metal
    paint = tree.nodes.new("ShaderNodeVertexColor")
    paint.layer_name = "Col"
    if kind != "stud":
        tree.links.new(paint.outputs["Color"], surface.inputs["Base Color"])
        return material
    studs, both = tree.nodes.new("ShaderNodeTexImage"), tree.nodes.new("ShaderNodeMix")
    studs.image = _stud_image()
    both.data_type, both.blend_type = "RGBA", "MULTIPLY"
    both.inputs["Factor"].default_value = 1.0
    first, second = (s for s in both.inputs if s.type == "RGBA")
    result = next(s for s in both.outputs if s.type == "RGBA")
    tree.links.new(paint.outputs["Color"], first)
    tree.links.new(studs.outputs["Color"], second)
    tree.links.new(result, surface.inputs["Base Color"])
    return material


def _linear(color: Any) -> Any:
    return np.where(color <= 0.04045, color / 12.92, ((color + 0.055) / 1.055) ** 2.4)


# --- a mesh -------------------------------------------------------------------------------------


def _tint(mesh: Any, hue: float, saturation: float, brightness: float) -> None:
    if (hue, saturation, brightness) == (0, 1, 1) or not len(mesh.f):
        return
    done: dict[tuple[float, ...], tuple[float, ...]] = {}
    for i, color in enumerate(mesh.c):
        key = tuple(np.clip(color, 0, 1))
        if key not in done:
            h, s, v = colorsys.rgb_to_hsv(*key)
            done[key] = colorsys.hsv_to_rgb(
                (h + hue / 360) % 1, min(1, s * saturation), min(1, v * brightness)
            )
        mesh.c[i] = done[key]


def _stud_uvs(mesh: Any, pitch: float) -> Any:
    """Seen from the side that a face looks to most; neighbours vote, so studs do not break up."""
    v = mesh.v
    normals = np.array([
        np.cross(v[f[1]] - v[f[0]], v[f[2]] - v[f[0]]) if len(f) == 3
        else np.cross(v[f[2]] - v[f[0]], v[f[3]] - v[f[1]]) for f in mesh.f
    ])  # fmt: skip
    votes = np.zeros_like(v)
    for face, normal in zip(mesh.f, normals, strict=True):
        votes[list(face)] += normal
    around = np.array([votes[list(f)].sum(0) for f in mesh.f])
    sides = np.abs(around * 0.7 + normals * 0.3).argmax(1)
    pick = ((2, 1), (0, 2), (0, 1))
    return [
        point
        for face, side, own in zip(mesh.f, sides, mesh.uv, strict=True)
        for point in (
            own if own is not None
            else [(v[i][pick[side][0]] / pitch, v[i][pick[side][1]] / pitch) for i in face]
        )
    ]  # fmt: skip


def _outward(mesh: Any) -> None:
    """Turn the closed parts round that were drawn inside out, such as a mirrored plate."""
    top = list(range(len(mesh.v)))

    def find(i: int) -> int:
        while top[i] != i:
            top[i] = i = top[top[i]]
        return i

    for face in mesh.f:
        first = find(face[0])
        for corner in face[1:]:
            top[find(corner)] = first
    volume: dict[int, float] = {}
    edges: dict[int, dict[tuple[int, int], int]] = {}
    for face in mesh.f:
        part, a = find(face[0]), mesh.v[face[0]]
        for i, j in pairwise(face[1:]):
            volume[part] = volume.get(part, 0.0) + float(a @ np.cross(mesh.v[i], mesh.v[j]))
        around = edges.setdefault(part, {})
        for i, j in zip(face, (*face[1:], face[0]), strict=True):
            around[min(i, j), max(i, j)] = around.get((min(i, j), max(i, j)), 0) + 1
    inside_out = {
        p for p, v in volume.items() if v < 0 and all(n == 2 for n in edges[p].values())
    }  # fmt: skip
    if inside_out:
        for i, face in enumerate(mesh.f):
            if find(face[0]) in inside_out:
                mesh.f[i] = type(face)(reversed(face))
                if mesh.uv[i] is not None:
                    mesh.uv[i] = type(mesh.uv[i])(reversed(mesh.uv[i]))


def _object(
    mesh: Any, name: str, scale: float, pitch: float, smooth: float, collection: Any
) -> bpy.types.Object:
    _outward(mesh)
    data = bpy.data.meshes.new(name)
    v = mesh.v * scale
    data.from_pydata(np.stack([-v[:, 0], v[:, 2], v[:, 1]], 1).tolist(), [], mesh.f)
    slots: dict[Any, int] = {}
    neon: dict[Any, Any] = {}
    which = []
    for i, kind in enumerate(mesh.k):
        key: Any = kind
        if kind == "glow":  # shades of one neon colour are one material, in its brightest shade
            hue = mesh.c[i] / max(mesh.c[i].max(), 1e-3)
            key = next((k for k in neon if np.abs(np.array(k) - hue).max() < 0.25), tuple(hue))
            if key not in neon or mesh.c[i].sum() > neon[key].sum():
                neon[key] = mesh.c[i]
        which.append(slots.setdefault(key, len(slots)))
    for key in slots:
        data.materials.append(_material("glow", neon[key]) if key in neon else _material(key))
    data.polygons.foreach_set("material_index", which)
    corners = np.array([len(f) for f in mesh.f])
    paint = np.ones((int(corners.sum()), 4))
    paint[:, :3] = np.repeat(_linear(np.clip(mesh.c, 0, 1)), corners, 0)
    layer = data.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
    layer.data.foreach_set("color", paint.ravel())
    uvs = data.uv_layers.new(name="Studs")
    data[TILED_UV] = uvs.name
    uvs.data.foreach_set("uv", np.asarray(_stud_uvs(mesh, pitch), float).ravel())
    data.update()
    if smooth and hasattr(data, "set_sharp_from_angle"):
        data.shade_smooth()
        data.set_sharp_from_angle(angle=math.radians(smooth))
    elif smooth:  # Blender 4.0
        data.polygons.foreach_set("use_smooth", [True] * len(data.polygons))
        data.use_auto_smooth, data.auto_smooth_angle = True, math.radians(smooth)
    obj = bpy.data.objects.new(name, data)
    collection.objects.link(obj)
    return obj


# --- a creature in the scene --------------------------------------------------------------------


def _skeleton(
    c: Any, name: str, scale: float, collection: bpy.types.Collection
) -> bpy.types.Object:
    """One bone per piece. All of them lie the same way, so that a turn means the same on each."""
    data = bpy.data.armatures.new(name)
    rig = bpy.data.objects.new(name, data)
    collection.objects.link(rig)
    rig.show_in_front = True
    view_layer = bpy.context.view_layer
    before = view_layer.objects.active
    view_layer.objects.active = rig
    length = 0.6 * scale
    try:
        bpy.ops.object.mode_set(mode="EDIT")
        root = data.edit_bones.new("Root")
        root.head, root.tail = (0, 0, 0), (0, length, 0)
        for piece in c.pieces.values():
            bone = data.edit_bones.new(piece.name)
            bone.head = AXES @ (Vector(piece.pivot) * scale)
            bone.tail = bone.head + Vector((0, length, 0))
            bone.parent = data.edit_bones[piece.parent] if piece.parent else root
    finally:
        bpy.ops.object.mode_set(mode="OBJECT")
        view_layer.objects.active = before
    for bone in rig.pose.bones:
        bone.rotation_mode = "QUATERNION"
    rig[KIND] = "creature"
    return rig


def _clip(
    ctx: CommandContext, c: Any, rig: bpy.types.Object, name: str, scale: float
) -> dict[str, Any]:
    clip = c.anims[name]
    scaled = {n for n, tracks in clip["tracks"].items() if "s" in tracks}
    moved = [
        p for p in c.pieces.values() if p.name in clip["tracks"] or p.parent in scaled
    ]  # fmt: skip
    action = _begin(rig, name)
    frames = max(2, round(clip["duration"] * fps()))
    back = AXES.inverted()
    rests = {}
    for piece in moved:
        base = c.pieces[piece.parent].pivot if piece.parent else np.zeros(3)
        rests[piece.name] = np.eye(4)
        rests[piece.name][:3, 3] = base - piece.pivot
    before: dict[str, Any] = {}
    for frame in range(frames + 1):
        ctx.check_cancelled()
        world = c.pose(name, clip["duration"] * frame / frames)
        for piece in moved:
            above = np.linalg.inv(world[piece.parent]) if piece.parent else np.eye(4)
            local = AXES @ Matrix((rests[piece.name] @ above @ world[piece.name]).tolist()) @ back
            where, turn, size = local.decompose()
            bone = rig.pose.bones[piece.name]
            if piece.name in before:
                turn.make_compatible(before[piece.name])
            before[piece.name] = bone.rotation_quaternion = turn
            bone.location = where * scale
            bone.keyframe_insert("rotation_quaternion", frame=frame + 1)
            bone.keyframe_insert("location", frame=frame + 1)
            if piece.name in scaled or piece.parent in scaled:
                bone.scale = size
                bone.keyframe_insert("scale", frame=frame + 1)
    for at, mark in clip["marks"]:
        marker = action.pose_markers.new(mark)
        marker.frame = round(at * fps()) + 1
    facts = _finish(rig, action, clip["loop"])
    return {**facts, "marks": [[mark, round(at, 3)] for at, mark in clip["marks"]]}


def _soften(c: Any) -> None:
    """A creature whose blocks were rounded is shaded soft all over."""
    if any(voxel.ROUNDED in piece.mesh.k for piece in c.pieces.values()):
        c.smooth = 180
        for piece in c.pieces.values():
            piece.mesh.k = ["plain" if kind == voxel.ROUNDED else kind for kind in piece.mesh.k]


def _place(
    ctx: CommandContext, c: Any, params: dict[str, Any], scale: float
) -> dict[str, Any]:  # fmt: skip
    before = scene_tris()
    whole, owners = kit.join([p.mesh for p in c.pieces.values()]), []
    for piece in c.pieces.values():
        owners += [piece.name] * len(piece.mesh.v)
    collection = get_or_create_collection(None)
    body = _object(whole, params["name"], scale, c.pitch, c.smooth, collection)
    try:
        check_tri_limit(scene_tris(), before, params["max_tris"], "This creature")
    except CommandError:
        bpy.data.meshes.remove(body.data)
        raise
    rig = _skeleton(c, "%s_Rig" % body.name, scale, collection)
    at = 0
    for piece in c.pieces.values():
        group = body.vertex_groups.new(name=piece.name)
        group.add(range(at, at + len(piece.mesh.v)), 1.0, "REPLACE")
        at += len(piece.mesh.v)
    bind(rig, body)
    rig.location = params["location"]
    rig.rotation_euler.z = math.radians(params["rotation_deg"])
    clips = [_clip(ctx, c, rig, name, scale) for name in c.anims]
    if clips:
        idle = next((k for k in clips if k["name"].endswith("_Idle")), clips[0])
        rig.animation_data.action = bpy.data.actions[idle["name"]]
        if getattr(rig.animation_data, "action_slot", 1) is None:
            rig.animation_data.action_slot = rig.animation_data.action.slots[0]
        for clip in clips:
            clip["active"] = clip is idle
    bpy.context.scene.frame_set(1)
    return {
        "object": object_summary(body, update_depsgraph(), detail=True), "rig": rig_facts(rig),
        "clips": clips,
    }  # fmt: skip


@command(
    "creature.ready",
    {
        "name": S.str(required=True, max_len=50),
        "kind": S.str(required=True, choices=creatures.NAMES),
        "height": S.num(default=None, minimum=0.05, maximum=200),
        "hue": S.num(default=0, minimum=-180, maximum=180),
        "saturation": S.num(default=1, minimum=0, maximum=2),
        "brightness": S.num(default=1, minimum=0.3, maximum=2),
        "location": S.vec(3, default=[0.0, 0.0, 0.0]),
        "rotation_deg": S.num(default=0, minimum=-360, maximum=360),
        "look": S.str(default="smooth", choices=LOOKS),
        "max_tris": S.int(default=None, minimum=1),
    },
    mutating=True,
)  # fmt: skip
def ready(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    with voxel.soft(params["look"] == "smooth"):
        c = creatures.build(params["kind"])
    _soften(c)
    for piece in c.pieces.values():
        _tint(piece.mesh, params["hue"], params["saturation"], params["brightness"])
    low, high = c.bounds()
    scale = params["height"] / float(high[1] - low[1]) if params["height"] else STUD
    return _place(ctx, c, params, scale)


# --- the user's own creature --------------------------------------------------------------------


class _Pieces:
    """Turns described pieces (metres, facing -Y, Z up) into a Creature."""

    def __init__(self, params: dict[str, Any], scale: float) -> None:
        self.scale = scale  # metres of one stud of this creature
        self.cell = params["cell"] / scale
        self.pitch = params["stud"] / scale
        self.params = params

    def point(self, at: Any) -> tuple[float, float, float]:
        x, y, z = (float(v) / self.scale for v in at)
        return (-x, z, y)

    def size(self, size: Any) -> tuple[float, float, float]:
        x, y, z = (float(v) / self.scale for v in size)
        return (x, z, y)

    def blocks(self, shapes: list[dict[str, Any]]) -> Any:
        v = kit.Vox(self.cell, seed=self.params["seed"])
        for s in shapes:
            colors = [_hex(c) for c in s["colors"]]
            kind = s["surface"]
            x, y, z = s["at"]
            if s["shape"] == "blocks":
                w, d, h = (max(1, round(n)) for n in s["size"])
                v.box(-round(x) - w, round(z), round(y), w, h, d, colors, kind)
            elif s["shape"] == "pillow":
                w, d, h = (max(1, round(n)) for n in s["size"])
                v.pillow(-round(x) - w, round(z), round(y), w, h, d, colors, 1, kind)
            else:
                w, d, h = s["size"]
                v.ball((-x, z, y), (w / 2, h / 2, d / 2), colors, kind, power=s["square"])
        if self.params["skin"] == "flat":  # no studs on what looks forward: a face stays clean
            return v.smooth_mesh(keep=lambda _x, _y, _z, normal: normal[2] >= 0)
        return v.mesh()

    def shape(self, s: dict[str, Any]) -> tuple[Any, Any]:
        """The volume, and what lies on it or is too sharp to be melted; one of them can be None."""
        first = _hex(s["colors"][0])
        second = _hex(s["colors"][1]) if len(s["colors"]) > 1 else None
        kind, name = s["surface"], s["shape"]
        if name == "box":
            size = self.size(s["size"])
            return kit.box(self.point(s["at"]), size, bevel=0.12 * min(size), color=first,
                           kind=kind, taper=(s["taper"], s["taper"])), None  # fmt: skip
        if name == "ball":
            radii = [n / 2 for n in self.size(s["size"])]
            detail = 3 if max(radii) > 0.8 else 2
            return kit.blob(self.point(s["at"]), radii, detail, first, kind), None
        path = [self.point(p) for p in s["path"]]
        radii = [r / self.scale for r in s["radii"]]
        if name == "tube":
            under = second

            def paint(_t: float, around: float) -> str:
                return under if under and 0.34 < around < 0.66 else first

            limb = kit.tube(path, radii, 10, None, paint, kind)
            cover = s["cover"]
            if cover == "none":
                return limb, None
            wide = float(np.mean(radii))
            long = {"leaves": 1.0, "feathers": 1.25, "scales": 0.6}[cover] * wide
            colors = [_hex(c) for c in s["cover_colors"]] or [first]
            return limb, kit.shingles(
                limb, (0.05, 0.92), (-0.3, 0.3), 5, 7, long, long * 0.62, 0.3, color=colors,
                seed=self.params["seed"], shape=kit.LEAF_LOW, kind=kind)  # fmt: skip
        if name == "horn":
            return None, kit.horn(path, radii[0], color=first, tip=second, kind=kind)
        way = np.asarray(path[-1], float) - np.asarray(path[0], float)
        length = float(np.linalg.norm(way))
        if name == "crystal":
            return None, kit.crystal(
                path[0], way, length, radii[0], color=first, tip=second, kind=kind
            )
        if name == "leaf":
            return None, kit.leaf(path[0], way, kit.UP, length, radii[0] * 2, color=first, tip=second,
                            kind=kind)  # fmt: skip
        # an eye: a dark plate with one bright spot, on the point and towards the second one
        face = kit.unit(way)
        dark = kit.plate(kit.ngon(10, radii[0]), path[0], face, thick=radii[0] * 0.4, inset=0.85,
                         color=first, kind="plain")  # fmt: skip
        spot = np.asarray(path[0]) + face * radii[0] * 0.28 + kit.UP * radii[0] * 0.35
        return None, kit.join([dark, kit.plate(kit.ngon(8, radii[0] * 0.36), spot, face,
                                         thick=radii[0] * 0.3, inset=0.85,
                                         color=second or "#ffffff", kind="glow")])  # fmt: skip

    def build(self) -> Any:
        c = kit.Creature(self.params["name"], pitch=self.pitch, smooth=0)
        waiting = list(self.params["pieces"])
        while waiting:
            ready_now = [p for p in waiting if p["parent"] is None or p["parent"] in c.pieces]
            if not ready_now:
                lost = {p["parent"] for p in waiting} - {p["name"] for p in waiting}
                raise InvalidParams(
                    "no such parent: %s" % ", ".join(sorted(lost))
                    if lost
                    else "the pieces are each other's parents"
                )
            for p in ready_now:
                waiting.remove(p)
                self._piece(c, p)
        return c

    def _piece(self, c: Any, p: dict[str, Any]) -> None:
        voxels = [s for s in p["shapes"] if s["shape"] in GRID]
        made = [self.shape(s) for s in p["shapes"] if s not in voxels]
        meshes = [volume for volume, _ in made if volume is not None]
        if p["fuse"] and meshes:
            wide = [float(np.ptp(m.v, axis=0).max()) for m in (*meshes, kit.join(meshes))]
            cell = max(0.05, max(wide[:-1]) / 28, wide[-1] / 80)
            meshes = [kit.fuse(meshes, cell, p["fuse"], 4)]
        meshes += [sharp for _, sharp in made if sharp is not None]
        if voxels:
            meshes.append(self.blocks(voxels))
        c.piece(p["name"], self.point(p["pivot"]), p["parent"], *meshes)
        if p["mirror"]:
            sides = ("Right", "Left") if "Right" in p["name"] else ("Left", "Right")
            c.mirror(p["name"], a=sides[0], b=sides[1])


def _hex(color: Any) -> str:
    return "#%02x%02x%02x" % tuple(round(max(0.0, min(1.0, float(c))) * 255) for c in color[:3])


SHAPE = {
    "shape": S.str(required=True, choices=SHAPES),
    "at": S.vec(3, default=[0.0, 0.0, 0.0]),
    "size": S.vec(3, default=[1.0, 1.0, 1.0]),
    "path": S.list_of(S.vec(3), default=[], max_items=16),
    "radii": S.list_of(S.num(minimum=0.0001, maximum=100), default=[], max_items=16),
    "colors": S.list_of(S.vec(4), required=True, max_items=8),
    "surface": S.str(default="stud", choices=KINDS),
    "square": S.num(default=2.0, minimum=2, maximum=8),
    "taper": S.num(default=1.0, minimum=0.05, maximum=3),
    "cover": S.str(default="none", choices=("none", "leaves", "feathers", "scales")),
    "cover_colors": S.list_of(S.vec(4), default=[], max_items=8),
}

PIECE = {
    "name": S.str(required=True, max_len=40),
    "pivot": S.vec(3, required=True),
    "parent": S.str(default=None, max_len=40),
    "mirror": S.bool(default=False),
    "fuse": S.int(default=0, minimum=0, maximum=4000),
    "shapes": S.list_of(S.dict(), required=True, max_items=60),
}
WITH_PATH = {"tube": 2, "horn": 2, "crystal": 2, "leaf": 2, "eye": 2}


def _checked(piece: dict[str, Any]) -> dict[str, Any]:
    piece = validate_params(PIECE, piece)
    piece["shapes"] = [validate_params(SHAPE, s) for s in piece["shapes"]]
    for s in piece["shapes"]:
        points = WITH_PATH.get(s["shape"], 0)
        if len(s["path"]) < points or (points and not s["radii"]):
            raise InvalidParams(
                "a %s of '%s' needs a path of 2 or more points and radii"
                % (s["shape"], piece["name"])
            )
        if points and len(s["radii"]) not in (1, len(s["path"])):
            raise InvalidParams(
                "a %s of '%s' needs one radius, or one per point" % (s["shape"], piece["name"])
            )
        if points and (Vector(s["path"][-1]) - Vector(s["path"][0])).length < 1e-6:
            raise InvalidParams("a path of '%s' ends where it begins" % piece["name"])
    if piece["mirror"] and not {"Right", "Left"} & set(re.findall("Right|Left", piece["name"])):
        raise InvalidParams("mirror needs Right or Left in the name: '%s'" % piece["name"])
    return piece


@command(
    "creature.build",
    {
        "name": S.str(required=True, max_len=50),
        "height": S.num(required=True, minimum=0.05, maximum=200),
        "cell": S.num(required=True, minimum=0.001, maximum=20),
        "stud": S.num(required=True, minimum=0.001, maximum=20),
        "pieces": S.list_of(S.dict(), required=True, max_items=60),
        "skin": S.str(default="studs", choices=SKINS),
        "motion": S.str(default="none", choices=MOTIONS),
        "weight": S.num(default=1.0, minimum=0.4, maximum=3),
        "shade": S.bool(default=True),
        "seed": S.int(default=1, minimum=0),
        "location": S.vec(3, default=[0.0, 0.0, 0.0]),
        "rotation_deg": S.num(default=0, minimum=-360, maximum=360),
        "look": S.str(default="smooth", choices=LOOKS),
        "max_tris": S.int(default=None, minimum=1),
    },
    mutating=True,
)  # fmt: skip
def build(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    params["pieces"] = [_checked(p) for p in params["pieces"]]
    cells = sum(
        math.prod(abs(n) + 2 for n in s["size"])
        for p in params["pieces"] for s in p["shapes"] if s["shape"] in GRID
    )  # fmt: skip
    if cells > MAX_CELLS:
        raise InvalidParams(
            "too many blocks: %d, and %d are the limit" % (cells, MAX_CELLS),
            {"hint": "use a larger cell; pets are 10 to 24 blocks tall"},
        )
    names = [p["name"] for p in params["pieces"]]
    if len(set(names)) != len(names):
        raise InvalidParams("two pieces have the same name")
    with voxel.soft(params["look"] == "smooth"):
        c = _Pieces(params, params["height"] / TALL).build()
    _soften(c)
    if not any(len(p.mesh.f) for p in c.pieces.values()):
        raise InvalidParams("none of the shapes gave a surface")
    c.unstick()  # pieces that share a plane flicker in a game
    if params["shade"]:
        c.finish(floor=0.82, top=1.06)
    if params["motion"] == "biped":
        anims.biped(c, params["weight"])
    elif params["motion"] == "quadruped":
        anims.quadruped(c, params["weight"])
    low, _ = c.bounds()
    if low[1] * params["height"] / TALL < -0.01 * params["height"]:
        ctx.warn("Its lowest point is below the ground (Z = 0).")
    return _place(ctx, c, params, params["height"] / TALL)


# --- block props --------------------------------------------------------------------------------


@command(
    "props.blocks",
    {
        "name": S.str(required=True, max_len=50),
        "kind": S.str(required=True, choices=tuple(blocks.IDS)),
        "height": S.num(default=None, minimum=0.05, maximum=500),
        "hue": S.num(default=0, minimum=-180, maximum=180),
        "saturation": S.num(default=1, minimum=0, maximum=2),
        "brightness": S.num(default=1, minimum=0.3, maximum=2),
        "location": S.vec(3, default=[0.0, 0.0, 0.0]),
        "rotation_deg": S.num(default=0, minimum=-360, maximum=360),
        "max_tris": S.int(default=None, minimum=1),
    },
    mutating=True,
)  # fmt: skip
def block_prop(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    before = scene_tris()
    kind = blocks.IDS[params["kind"]]
    mesh = blocks.meshes([kind])[kind]
    _tint(mesh, params["hue"], params["saturation"], params["brightness"])
    tall = float(np.ptp(mesh.v[:, 1]))
    scale = params["height"] / tall if params["height"] and tall else STUD
    obj = _object(mesh, params["name"], scale, 1.0, 0, get_or_create_collection(None))
    try:
        check_tri_limit(scene_tris(), before, params["max_tris"], "This prop")
    except CommandError:
        bpy.data.meshes.remove(obj.data)
        raise
    obj.location = params["location"]
    obj.rotation_euler.z = math.radians(params["rotation_deg"])
    return {"object": object_summary(obj, update_depsgraph(), detail=True)}
