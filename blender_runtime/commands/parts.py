"""One model out of many shaped parts: turned, bent, cut from an outline, bevelled and mirrored."""

from __future__ import annotations

import itertools
import math
from typing import Any, NamedTuple

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

from blender_runtime.commands._common import (
    get_or_create_collection,
    object_summary,
    update_depsgraph,
)
from blender_runtime.commands._meshutil import (
    check_tri_limit,
    remove_object_and_orphan_mesh,
    scene_tris,
)
from blender_runtime.commands._shapes import Builder
from blender_runtime.registry import CommandContext, InvalidParams, S, command

MADE_HERE = "forge_model"
MAX_PIECES = 600
POINT = 1e-5  # metres; a ring this small is one corner
HARD = math.radians(38)  # edges that bend more stay hard on a smooth part


class Piece(NamedTuple):
    part: int
    tree: BVHTree
    low: Vector
    high: Vector
    corners: list[Vector]
    flats: list[
        tuple[Vector, float, list[Vector], float, int]
    ]  # normal, distance, spots, area, colour


# --- shapes, each around its own origin ------------------------------------------------------------


def _strip(b: Builder, rings: list[list[Any]], look: dict[str, Any], *, caps: bool) -> None:
    """Skin between rings of corners. A ring with one corner is a point."""
    faces = []
    for low, high in itertools.pairwise(rings):
        sides = max(len(low), len(high))
        for side in range(sides):
            after = (side + 1) % sides
            corners = [low[side % len(low)], low[after % len(low)], high[after % len(high)],
                       high[side % len(high)]]  # fmt: skip
            corners = list(dict.fromkeys(corners))
            if len(corners) > 2:
                faces.append(b.bm.faces.new(corners))
    if caps:
        faces += [b.bm.faces.new(r) for r in (rings[0], rings[-1]) if len(r) > 2]
    b.paint(faces, **look)


def _ring(b: Builder, places: list[Vector], tiny: bool) -> list[Any]:
    if tiny:
        return [b.bm.verts.new(sum(places, Vector()) / len(places))]
    return [b.bm.verts.new(p) for p in places]


def _lathe(b: Builder, part: dict[str, Any], look: dict[str, Any]) -> None:
    sides, rings = part["sides"], []
    for radius, height in part["profile"]:
        around = [2 * math.pi * (i + 0.5) / sides for i in range(sides)]
        places = [Vector((math.cos(a) * radius, math.sin(a) * radius, height)) for a in around]
        rings.append(_ring(b, places, radius < POINT))
    closed = part["profile"][0] == part["profile"][-1]
    if closed:  # a ring such as a tyre: the last corner is the first
        for vert in rings.pop():
            b.bm.verts.remove(vert)
        rings.append(rings[0])
    _strip(b, rings, look, caps=not closed)


def _bent(path: list[Vector], widths: list[list[float]], steps: int) -> tuple[list[Any], list[Any]]:
    """A soft line through the points (Catmull-Rom), with the widths in between."""
    if steps < 2 or len(path) < 3:
        return path, widths
    points, sizes = [], []
    for i in range(len(path) - 1):
        a, b, c, d = (path[max(i - 1, 0)], path[i], path[i + 1], path[min(i + 2, len(path) - 1)])
        for step in range(steps):
            t = step / steps
            points.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t**2
                                 + (3 * b - a - 3 * c + d) * t**3))  # fmt: skip
            sizes.append([u + (v - u) * t for u, v in zip(widths[i], widths[i + 1], strict=True)])
    return [*points, path[-1]], [*sizes, widths[-1]]


def _tube(b: Builder, part: dict[str, Any], look: dict[str, Any]) -> None:
    path = [Vector(p) for p in part["path"]]
    widths = part["widths"] if len(part["widths"]) > 1 else part["widths"] * len(path)
    path, widths = _bent(path, widths, part["smooth_steps"])
    if any((q - p).length < POINT for p, q in itertools.pairwise(path)):
        raise InvalidParams("two points of the path are at the same place")
    sides, rings = part["sides"], []
    along = (path[1] - path[0]).normalized()
    across = Vector((0, 1, 0)) if abs(along.y) < 0.9 else Vector((0, 0, 1))
    for i, (at, (wide, deep)) in enumerate(zip(path, widths, strict=True)):
        ahead = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
        across = along.rotation_difference(ahead) @ across  # carried along, so it does not twist
        across = (across - ahead * across.dot(ahead)).normalized()
        along, side = ahead, across.cross(ahead)
        around = [2 * math.pi * (k + 0.5) / sides for k in range(sides)]
        # Corners of a square bar lie on the width that was asked for, not inside of it.
        grow = 1 / math.cos(math.pi / sides) if sides < 6 else 1.0
        places = [at + side * math.cos(a) * wide / 2 * grow + across * math.sin(a) * deep / 2 * grow
                  for a in around]  # fmt: skip
        rings.append(_ring(b, places, max(wide, deep) < POINT))
    _strip(b, rings, look, caps=True)


def _inside(outline: list[Vector], by: float) -> list[Vector]:
    """The outline moved inwards. The outline runs counterclockwise."""
    moved = []
    for i, at in enumerate(outline):
        before = (at - outline[i - 1]).normalized()
        after = (outline[(i + 1) % len(outline)] - at).normalized()
        middle = Vector((-before.y - after.y, before.x + after.x))
        spread = middle.length_squared / 2
        # Along the bisector, at a sharp point no further than four times the edge.
        moved.append(at + (middle / max(spread, 0.25) * by if spread > 1e-9 else Vector((0, 0))))
    for i, at in enumerate(moved):
        k = (i + 1) % len(moved)
        if (moved[k] - at).dot(outline[k] - outline[i]) <= 0:
            raise InvalidParams(
                "the edge of %g m is too wide for this outline near [%.3g, %.3g]"
                % (by, *outline[i]),
                {"hint": "Make `edge` smaller, or take out points that lie close together."},
            )
    return moved


def _plate(b: Builder, part: dict[str, Any], look: dict[str, Any]) -> None:
    outline = [Vector(p) for p in part["outline"]]
    area = sum(p.cross(q) for p, q in zip(outline, outline[1:] + outline[:1], strict=True)) / 2
    if abs(area) < POINT**2:
        raise InvalidParams("the outline of a plate has no area")
    if area < 0:
        outline.reverse()
    thick, edge = part["thickness"] / 2, part["edge"]
    inner = _inside(outline, edge) if edge else outline
    back = [b.bm.verts.new((p.x, thick, p.y)) for p in inner]
    front = [b.bm.verts.new((p.x, -thick, p.y)) for p in inner]
    rings = [back, front]
    if edge:  # thin at the border, like a blade
        rings.insert(1, [b.bm.verts.new((p.x, 0.0, p.y)) for p in outline])
    _strip(b, rings, look, caps=True)
    flat = [f for f in b.bm.faces if len(f.verts) > 4]
    bmesh.ops.triangulate(b.bm, faces=flat, ngon_method="EAR_CLIP")


def _rounding(part: dict[str, Any]) -> float:
    """How far the hard edges are rounded when nothing is said: enough to be seen from far."""
    if part["bevel"] is not None:
        return part["bevel"]
    kind = part["shape"]
    if kind == "box":
        return 0.2 * min(part["size"])
    if kind == "plate":
        return 0.0 if part["edge"] else 0.35 * part["thickness"]
    if kind == "lathe":
        radii = [r for r, _ in part["profile"]]
        heights = [h for _, h in part["profile"]]
        return 0.12 * min(max(radii), max(heights) - min(heights))
    wide = [min(pair) for pair in part["widths"] if min(pair) > 0]
    return 0.3 * min(wide) if wide else 0.0


def _shape(slots: list[Any], part: dict[str, Any]) -> Builder:
    b = Builder()
    b._materials = slots  # one list of colours for the whole model
    look = {k: part[k] for k in ("color", "smooth", "roughness", "metallic")}
    kind = part["shape"]
    if kind == "box":
        smooth = look.pop("smooth")
        b.box((0, 0, 0), part["size"], look.pop("color"), taper=part["taper"], **look)
        for face in b.bm.faces:
            face.smooth = smooth
    elif kind == "ball":
        b.ball((0, 0, 0), [s / 2 for s in part["size"]], look.pop("color"), detail=part["detail"],
               **look)  # fmt: skip
    else:
        {"lathe": _lathe, "tube": _tube, "plate": _plate}[kind](b, part, look)
    bmesh.ops.recalc_face_normals(b.bm, faces=b.bm.faces)
    rounding = 0.0 if kind == "ball" else _rounding(part)
    if rounding:
        hard = [e for e in b.bm.edges if e.is_manifold and e.calc_face_angle(0.0) > HARD]
        bmesh.ops.bevel(
            b.bm, geom=hard, offset=rounding, offset_type="OFFSET", affect="EDGES",
            segments=part["bevel_steps"], profile=0.5, clamp_overlap=True, material=-1,
        )  # fmt: skip
        bmesh.ops.dissolve_degenerate(b.bm, dist=POINT, edges=b.bm.edges)
    for one in b.bm.edges:
        one.smooth = not one.is_manifold or one.calc_face_angle(0.0) < HARD
    return b


# --- where the copies of a part stand -----------------------------------------------------------


def _copies(part: dict[str, Any]) -> list[Matrix]:
    turn = Euler([math.radians(a) for a in part["turn"]], "XYZ").to_matrix().to_4x4()
    step, around = Vector(part["step"]), part["around"]
    places = [
        Matrix.Rotation(2 * math.pi * k / around, 4, "Z")
        @ Matrix.Translation(Vector(part["at"]) + step * n)
        @ turn
        for n in range(part["repeat"])
        for k in range(around)
    ]
    if part["mirror"]:
        places += [Matrix.Scale(-1, 4, Vector((1, 0, 0))) @ m for m in places]
    return places


def _piece(part: int, mesh: bpy.types.Mesh, place: Matrix) -> Piece:
    corners = [place @ v.co for v in mesh.vertices]
    faces = [tuple(p.vertices) for p in mesh.polygons]
    turn = place.to_3x3().inverted_safe().transposed()
    flats = []
    for face in mesh.polygons:
        if face.area > 1e-6:
            normal, middle = (turn @ face.normal).normalized(), place @ face.center
            spots = [middle, *(middle.lerp(corners[v], 0.6) for v in face.vertices)]
            flats.append((normal, normal.dot(middle), spots, face.area, face.material_index))
    low = Vector([min(c[i] for c in corners) for i in range(3)])
    high = Vector([max(c[i] for c in corners) for i in range(3)])
    return Piece(part, BVHTree.FromPolygons(corners, faces), low, high, corners, flats)


# --- what usually goes wrong ----------------------------------------------------------------------


def _touch(a: Piece, b: Piece, gap: float) -> bool:
    if any(a.low[i] > b.high[i] + gap or b.low[i] > a.high[i] + gap for i in range(3)):
        return False
    if a.tree.overlap(b.tree):
        return True
    for one, other in ((a, b), (b, a)):
        for corner in one.corners[:: max(1, len(one.corners) // 60)]:
            spot, normal, _, far = other.tree.find_nearest(corner)
            if spot is not None and (far <= gap or (corner - spot).dot(normal) < 0):
                return True
    return False


def _loose(pieces: list[Piece], size: float) -> list[int]:
    """The parts of the pieces that hang in the air, apart from the largest group."""
    group = list(range(len(pieces)))

    def head(i: int) -> int:
        while group[i] != i:
            i = group[i]
        return i

    for i, j in itertools.combinations(range(len(pieces)), 2):
        if head(i) != head(j) and _touch(pieces[i], pieces[j], size * 0.002):
            group[head(i)] = head(j)
    groups: dict[int, list[int]] = {}
    for i in range(len(pieces)):
        groups.setdefault(head(i), []).append(i)
    main = max(
        groups.values(), key=lambda g: sum((pieces[i].high - pieces[i].low).length for i in g)
    )
    return sorted({pieces[i].part for g in groups.values() if g is not main for i in g})


def _flicker(pieces: list[Piece], size: float) -> list[tuple[int, int]]:
    """Parts with faces of two colours in one plane, one on top of the other."""
    planes: dict[tuple[int, ...], list[tuple[int, list[Vector], float, int]]] = {}
    for index, piece in enumerate(pieces):
        for normal, far, spots, area, color in piece.flats:
            key = (*(round(n * 50) for n in normal), round(far / size * 2000))
            planes.setdefault(key, []).append((index, spots, area, color))
    found = set()
    for same in planes.values():
        for (i, at, area, color), (j, there, other, second) in itertools.combinations(same[:80], 2):
            if i == j or color == second:
                continue
            small, big = (at, pieces[j]) if area < other else (there, pieces[i])
            nearest = [big.tree.find_nearest(spot)[3] for spot in small]
            if any(away is not None and away < size * 0.0003 for away in nearest):
                found.add(
                    (min(pieces[i].part, pieces[j].part), max(pieces[i].part, pieces[j].part))
                )
    return sorted(found)


def _boxes(parts: list[dict[str, Any]], pieces: list[Piece]) -> list[int]:
    """The box parts, when boxes make up most of what is seen: it reads as stacked cubes."""
    area = {True: 0.0, False: 0.0}
    for piece in pieces:
        area[parts[piece.part]["shape"] == "box"] += sum(flat[3] for flat in piece.flats)
    found = [p.part for p in pieces if parts[p.part]["shape"] == "box"]
    if len(found) < 3 or area[True] < 0.6 * (area[True] + area[False]):
        return []
    return sorted(set(found))


# --- the command ------------------------------------------------------------------------------------


@command(
    "parts.build",
    {
        "name": S.str(required=True, max_len=50),
        "parts": S.list_of(S.dict(), required=True, max_items=200),
        "location": S.vec(3, default=None),
        "height": S.num(default=None, minimum=0.001, maximum=1000),
        "on_ground": S.bool(default=True),
        "replace": S.bool(default=False),
        "max_tris": S.int(default=None, minimum=1),
    },
    mutating=True,
)
def build(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    old = bpy.data.objects.get(params["name"]) if params["replace"] else None
    if old is not None and not old.get(MADE_HERE):
        raise InvalidParams("'%s' was not built with this tool, so it is not replaced" % old.name)
    parts = params["parts"]
    places = [_copies(p) for p in parts]
    if sum(map(len, places)) > MAX_PIECES:
        raise InvalidParams("a model has at most %d pieces with all copies" % MAX_PIECES)
    before = scene_tris()
    whole = Builder()
    pieces: list[Piece] = []
    facts = []
    for index, part in enumerate(parts):
        ctx.check_cancelled()
        ctx.progress(index / len(parts), "part %d of %d" % (index + 1, len(parts)))
        try:
            made = _shape(whole._materials, part)
        except InvalidParams as exc:
            raise InvalidParams("part %s: %s" % (part["name"], exc), exc.data) from exc
        mesh = bpy.data.meshes.new("part")
        made.bm.to_mesh(mesh)
        made.bm.free()
        mesh.calc_loop_triangles()
        tris = len(mesh.loop_triangles) * len(places[index])
        facts.append({"name": part["name"], "pieces": len(places[index]), "tris": tris})
        for place in places[index]:
            pieces.append(_piece(index, mesh, place))
            copy = mesh.copy()
            copy.transform(place)
            whole.bm.from_mesh(copy)
            bpy.data.meshes.remove(copy)
        bpy.data.meshes.remove(mesh)
    low = Vector([min(p.low[i] for p in pieces) for i in range(3)])
    high = Vector([max(p.high[i] for p in pieces) for i in range(3)])
    size = max((high - low).length, 1e-6)
    names = [p["name"] for p in parts]
    findings = {
        "boxes": [names[i] for i in _boxes(parts, pieces)],
        "loose": [names[i] for i in _loose(pieces, size)],
        "flicker": [[names[i], names[j]] for i, j in _flicker(pieces, size)],
    }
    obj = whole.finish(params["name"], get_or_create_collection(None))
    if hasattr(obj.data, "use_auto_smooth"):  # Blender 4.0: hard edges need it
        obj.data.use_auto_smooth, obj.data.auto_smooth_angle = True, math.pi
    try:
        check_tri_limit(scene_tris(), before, params["max_tris"], "This model")
    except Exception:
        remove_object_and_orphan_mesh(obj)
        raise
    factor = params["height"] / max(high.z - low.z, 1e-6) if params["height"] else 1.0
    lift = -low.z if params["on_ground"] else 0.0
    obj.data.transform(Matrix.Scale(factor, 4) @ Matrix.Translation((0, 0, lift)))
    obj.location = params["location"] or (0, 0, 0)
    obj[MADE_HERE] = True
    if old is not None:
        obj.location = params["location"] or old.location
        obj.rotation_euler = old.rotation_euler
        remove_object_and_orphan_mesh(old)
        obj.name = obj.data.name = params["name"]
    return {"object": object_summary(obj, update_depsgraph(), detail=True), "parts": facts,
            "findings": findings}  # fmt: skip
