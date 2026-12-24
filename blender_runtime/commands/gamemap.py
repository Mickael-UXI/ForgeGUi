"""Maps for games: builds what the planner of the server has laid out, in studs, out of simple parts.

The planner works as Roblox does: y goes up, and a wedge rises to the back. So a part is made in
that space first and then turned into the space of Blender.
"""

from __future__ import annotations

import math
import os
from typing import Any

import bmesh
import bpy
import numpy as np

from blender_runtime.commands._common import (
    BACKDROP,
    get_or_create_collection,
    get_or_create_simple_material,
    srgb_to_linear,
    update_depsgraph,
    world_bounds,
)
from blender_runtime.commands._meshutil import (
    check_tri_limit,
    object_tris,
    remove_object_and_orphan_mesh,
    scene_tris,
)
from blender_runtime.commands.world import _check_objects
from blender_runtime.registry import CommandContext, InvalidParams, S, command

STUD = 0.28  # metres
MAP = "forge_map"  # on every object of a map: its name
BLOCK, WEDGE, TUBE, BALL = range(4)
BLENDER = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float)  # its axes, from those of the planner
Template = tuple[np.ndarray, list[tuple[int, ...]]]


# --- shapes ---------------------------------------------------------------------------------------


def _outwards(points: np.ndarray, faces: list[tuple[int, ...]]) -> list[tuple[int, ...]]:
    """Every face of a shape around the origin turned so that it looks away from there."""
    done = []
    for face in faces:
        a, b, c = (points[i] for i in face[:3])
        done.append(face if np.cross(b - a, c - b) @ points[list(face)].mean(0) > 0 else face[::-1])
    return done


def _block() -> tuple[np.ndarray, np.ndarray, list[tuple[int, ...]]]:
    """Corners as signs, which of their sides are cut off by the bevel, and the faces."""
    signs = np.array([(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], float)
    corner = {tuple(s): i for i, s in enumerate(signs.astype(int).tolist())}
    cut = np.tile(1 - np.eye(3), (8, 1))
    faces: list[tuple[int, ...]] = [(3 * i, 3 * i + 1, 3 * i + 2) for i in range(8)]
    for axis in range(3):
        u, v = (axis + 1) % 3, (axis + 2) % 3
        for side in (-1, 1):
            ring = []
            for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                at = [0, 0, 0]
                at[axis], at[u], at[v] = side, a, b
                ring.append(3 * corner[tuple(at)] + axis)
            faces.append(tuple(ring))
        for a in (-1, 1):  # the edges along this axis
            for b in (-1, 1):
                ends = []
                for side in (-1, 1):
                    at = [0, 0, 0]
                    at[axis], at[u], at[v] = side, a, b
                    ends.append(3 * corner[tuple(at)])
                faces.append((ends[0] + u, ends[1] + u, ends[1] + v, ends[0] + v))
    points = np.repeat(signs, 3, 0)
    return points, cut, _outwards(points * (1 - 0.2 * cut), faces)


SIGNS, CUT, BLOCK_FACES = _block()
_WEDGE = np.array([(-1, -1, -1), (1, -1, -1), (1, -1, 1), (-1, -1, 1), (-1, 1, 1), (1, 1, 1)]) / 2.0
WEDGE_FACES = _outwards(_WEDGE - _WEDGE.mean(0), [(0, 1, 2, 3), (3, 2, 5, 4), (0, 1, 5, 4), (0, 3, 4), (1, 2, 5)])  # fmt: skip


def _tube(sides: int) -> tuple[np.ndarray, np.ndarray, list[tuple[int, ...]]]:
    """Unit circle and height of four rings, how much the bevel takes from both, and the faces."""
    around = 2 * np.pi * (np.arange(sides) + 0.5) / sides
    circle = np.stack([np.cos(around), np.sin(around)], 1)
    rings = [(-1, 1, 0), (-1, 0, 1), (1, 0, 1), (1, 1, 0)]  # side, cut of width, cut of height
    points = np.concatenate([np.column_stack([circle[:, 0], np.full(sides, s), circle[:, 1]]) for s, _, _ in rings])  # fmt: skip
    cuts = np.repeat([(w, h) for _, w, h in rings], sides, 0).astype(float)
    faces: list[tuple[int, ...]] = []
    for ring in range(3):
        for i in range(sides):
            j = (i + 1) % sides
            faces.append((ring * sides + i, ring * sides + j, (ring + 1) * sides + j, (ring + 1) * sides + i))  # fmt: skip
    faces += [tuple(range(sides)), tuple(range(3 * sides, 4 * sides))]
    solid = points.copy()
    solid[:, 1] *= 1 - 0.2 * cuts[:, 1]
    solid[:, [0, 2]] *= (1 - 0.2 * cuts[:, 0])[:, None]
    return points, cuts, _outwards(solid, faces)


_tubes: dict[int, tuple[np.ndarray, np.ndarray, list[tuple[int, ...]]]] = {}
_balls: dict[int, Template] = {}


def _ball(detail: int) -> Template:
    if detail not in _balls:
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=detail, radius=0.5)
        bm.verts.ensure_lookup_table()
        points = np.array([v.co[:] for v in bm.verts])
        _balls[detail] = (points, [tuple(v.index for v in f.verts) for f in bm.faces])
        bm.free()
    return _balls[detail]


def _sides(wide: float) -> int:
    return 8 if wide < 1.2 else 14 if wide < 6 else 24 if wide < 24 else 48


def _turns(angles: np.ndarray) -> np.ndarray:
    """Matrices for degrees around x, y and z: first z, then x, then y."""
    s, c = np.sin(np.radians(angles)).T, np.cos(np.radians(angles)).T
    one, none = np.ones_like(s[0]), np.zeros_like(s[0])

    def rows(*values: np.ndarray) -> np.ndarray:
        return np.stack(values, -1).reshape(-1, 3, 3)

    x = rows(one, none, none, none, c[0], -s[0], none, s[0], c[0])
    y = rows(c[1], none, s[1], none, one, none, -s[1], none, c[1])
    z = rows(c[2], -s[2], none, s[2], c[2], none, none, none, one)
    return y @ x @ z


# --- one mesh -------------------------------------------------------------------------------------


class Mesh:
    """Collects corners and faces, and which paint each face has."""

    def __init__(self) -> None:
        self._points: list[np.ndarray] = []
        self._faces: list[tuple[int, ...]] = []
        self._paints: list[int] = []
        self._smooth: list[bool] = []
        self._count = 0

    def add(self, points: np.ndarray, faces: list[tuple[int, ...]], paint: int, smooth: bool) -> None:  # fmt: skip
        n = self._count
        self._points.append(points)
        self._faces += [tuple(i + n for i in face) for face in faces]
        self._paints += [paint] * len(faces)
        self._smooth += [smooth and len(face) < 5 for face in faces]
        self._count += len(points)

    def parts(self, rows: list[list[float]]) -> None:
        table = np.array(rows, float)
        turns = _turns(table[:, 8:11])
        for row, turn in zip(table, turns, strict=True):
            shape, paint, size, at = int(row[0]), int(row[1]), row[2:5], row[5:8]
            bevel = min(0.3, 0.14 * float(size.min()))
            if shape == BLOCK:
                points, faces = SIGNS * (size / 2 - CUT * bevel), BLOCK_FACES
            elif shape == WEDGE:
                points, faces = _WEDGE * size, WEDGE_FACES
            elif shape == TUBE:
                sides = _sides(size[0])
                if sides not in _tubes:
                    _tubes[sides] = _tube(sides)
                circle, cuts, faces = _tubes[sides]
                points = circle.copy()
                points[:, [0, 2]] *= (size[0] / 2 - cuts[:, 0] * bevel)[:, None]
                points[:, 1] *= size[1] / 2 - cuts[:, 1] * bevel
            else:
                unit, faces = _ball(2 if size[0] < 5 else 3)
                points = unit * size
            self.add(points @ turn.T + at, faces, paint, shape in (TUBE, BALL))

    def write(self, name: str, materials: list[bpy.types.Material]) -> bpy.types.Mesh:
        mesh = bpy.data.meshes.new(name)
        points = np.concatenate(self._points) @ BLENDER.T * STUD
        sizes = np.array([len(f) for f in self._faces])
        used = sorted(set(self._paints))
        slots = {paint: i for i, paint in enumerate(used)}
        mesh.vertices.add(len(points))
        mesh.vertices.foreach_set("co", points.astype(np.float32).ravel())
        mesh.loops.add(int(sizes.sum()))
        mesh.loops.foreach_set("vertex_index", np.concatenate([np.array(f) for f in self._faces]))
        mesh.polygons.add(len(sizes))
        mesh.polygons.foreach_set("loop_start", np.concatenate([[0], np.cumsum(sizes)[:-1]]))
        for paint in used:
            mesh.materials.append(materials[paint])
        mesh.polygons.foreach_set("material_index", np.array([slots[p] for p in self._paints]))
        mesh.polygons.foreach_set("use_smooth", np.array(self._smooth))
        mesh.update(calc_edges=True)
        mesh.validate()
        return mesh


def _writing(mesh: Mesh, texts: list[list[Any]], font: bpy.types.VectorFont | None) -> None:
    """Letters on the front of a board, as large as they fit."""
    for text, paint, *numbers in texts:
        size, at, turn = np.array(numbers[:3]), np.array(numbers[3:6]), numbers[6:9]
        curve = bpy.data.curves.new("_forge_text", "FONT")
        curve.body, curve.align_x, curve.align_y = text, "CENTER", "CENTER"
        curve.resolution_u, curve.extrude = 2, 0.05
        if font is not None:
            curve.font = font
        holder = bpy.data.objects.new("_forge_text", curve)
        made = bpy.data.meshes.new_from_object(holder)
        points = np.array([v.co[:] for v in made.vertices])
        faces = [tuple(p.vertices) for p in made.polygons]
        bpy.data.objects.remove(holder)
        bpy.data.curves.remove(curve)
        bpy.data.meshes.remove(made)
        if not len(points):
            continue
        low, high = points.min(0), points.max(0)
        points -= (low + high) / 2
        fits = min(size[0] * 0.88 / (high[0] - low[0]), size[1] * 0.66 / (high[1] - low[1]))
        points[:, :2] *= fits
        points[:, 2] = points[:, 2] / (high[2] - low[2]) * 0.24  # studs that it stands out
        # Who reads it looks to +z, so their right is -x.
        placed = np.stack([-points[:, 0], points[:, 1], -size[2] / 2 - points[:, 2]], 1)
        mesh.add(placed @ _turns(np.array([turn], float))[0].T + at, faces, paint, False)


# --- the command ----------------------------------------------------------------------------------


def _material(color: str, finish: str) -> bpy.types.Material:
    rgb = [int(color[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    if finish == "matt":
        return get_or_create_simple_material([*rgb, 1.0], 0.62, 0.0)
    name = "Forge_%s_%s" % (color[1:].upper(), finish)
    if finish == "glass":
        return get_or_create_simple_material([*rgb, 0.55], 0.08, 0.0, name)
    known = name in bpy.data.materials
    # It shows its own colour, whatever light falls on it, as Neon does in Roblox.
    mat = get_or_create_simple_material([*(0.35 * c for c in rgb), 1.0], 0.5, 0.0, name)
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if not known and bsdf is not None:
        bsdf.inputs["Emission Color"].default_value = (*(srgb_to_linear(c) for c in rgb), 1.0)
        bsdf.inputs["Emission Strength"].default_value = 1.1
    return mat


@command(
    "world.parts",
    {
        "name": S.str(default="Map", max_len=40),
        "paints": S.list_of(S.list_of(S.str(max_len=12), length=2), required=True, max_items=400),
        "meshes": S.list_of(S.dict(), required=True, max_items=4000),
        "things": S.list_of(S.dict(), required=True, max_items=6000),
        "font": S.str(default=None, max_len=1024),
        "replace": S.bool(default=False),
        "max_objects": S.int(default=None, minimum=1),
        "max_tris": S.int(default=None, minimum=1),
    },
    mutating=True,
)
def world_parts(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    things, name = params["things"], params["name"]
    old = [o for o in bpy.context.scene.objects if o.get(MAP) == name]
    if old and not params["replace"]:
        raise InvalidParams(
            "there is a map called '%s' already: set replace to take its place, or give another "
            "name" % name
        )
    before = scene_tris() - sum(map(object_tris, old))
    _check_objects(len(things) - len(old), params["max_objects"])
    font = None
    if params["font"]:
        if not (params["font"].lower().endswith(".ttf") and os.path.isfile(params["font"])):
            raise InvalidParams("the font is not a .ttf file")
        font = bpy.data.fonts.load(params["font"])
    materials = [_material(*paint) for paint in params["paints"]]
    meshes: list[bpy.types.Mesh] = []
    users = [0] * len(params["meshes"])
    for thing in things:
        users[thing["mesh"]] += 1
    tris = 0
    try:
        for index, one in enumerate(params["meshes"]):
            if index % 40 == 0:
                ctx.check_cancelled()
                ctx.progress(0.05 + 0.7 * index / len(params["meshes"]), "shaping parts")
            mesh = Mesh()
            mesh.parts(one["parts"])
            _writing(mesh, one["texts"], font)
            meshes.append(mesh.write("%s_%d" % (name, index), materials))
            tris += users[index] * sum(len(p.vertices) - 2 for p in meshes[-1].polygons)
            check_tri_limit(before + tris, before, params["max_tris"], "This map")
    except BaseException:
        for mesh in meshes:
            bpy.data.meshes.remove(mesh)
        raise
    finally:
        if font is not None:  # the letters are meshes now
            bpy.data.fonts.remove(font)
    ctx.progress(0.8, "placing %d things" % len(things))
    for obj in old:
        remove_object_and_orphan_mesh(obj)
    collection = get_or_create_collection(name)
    made = []
    for thing in things:
        obj = bpy.data.objects.new("%s_%s" % (name, thing["name"]), meshes[thing["mesh"]])
        obj[MAP] = name
        if thing.get("backdrop"):
            obj[BACKDROP] = True
        obj.location = BLENDER @ np.array(thing["at"]) * STUD
        obj.rotation_euler.z = math.radians(thing["yaw"])
        obj.scale = [thing["scale"]] * 3
        collection.objects.link(obj)
        made.append(obj)
    depsgraph = update_depsgraph()
    bounds = [world_bounds(obj, depsgraph) for obj in made]
    size = [max(b[1][i] for b in bounds) - min(b[0][i] for b in bounds) for i in range(3)]
    return {
        "collection": collection.name, "objects": len(made), "tris": tris,
        "materials": len(materials), "size_m": [round(v, 2) for v in size],
    }  # fmt: skip
