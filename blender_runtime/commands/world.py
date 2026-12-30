"""Terrain, objects scattered over a surface, and whole small maps."""

from __future__ import annotations

import math
import random
from typing import Any

import bmesh
import bpy
from mathutils import Matrix, Vector, noise
from mathutils.bvhtree import BVHTree

from blender_runtime.commands import props
from blender_runtime.commands._common import (
    get_or_create_collection,
    get_or_create_simple_material,
    object_summary,
    update_depsgraph,
)
from blender_runtime.commands._meshutil import (
    check_tri_limit,
    mesh_object,
    mesh_objects,
    scene_tris,
)
from blender_runtime.registry import (
    CommandContext,
    CommandError,
    InvalidParams,
    LimitExceeded,
    S,
    command,
)

Color = tuple[float, ...]
GRASS, SAND, STONE, SNOW, DIRT = (
    (0.36, 0.56, 0.24, 1), (0.86, 0.76, 0.52, 1), (0.48, 0.47, 0.46, 1), (0.93, 0.95, 0.98, 1),
    (0.55, 0.41, 0.27, 1),
)  # fmt: skip
MEADOW = (0.42, 0.61, 0.26, 1)
WATER = (0.16, 0.46, 0.62, 1)
TERRAINS = ("hills", "mountains", "island", "canyon", "plains")


# --- terrain ------------------------------------------------------------------------------------


def _fractal(x: float, y: float, shift: Vector, scale: float, octaves: int = 5) -> float:
    """About -1 to 1."""
    total, size, whole = 0.0, 1.0, 0.0
    for octave in range(octaves):
        f = 2**octave / scale
        total += noise.noise(Vector((x * f, y * f, octave * 9.1)) + shift) * size
        whole += size
        size *= 0.5
    return total / whole * 1.7


def _height(kind: str, x: float, y: float, size: float, shift: Vector) -> float:
    """From 0 (lowest) to about 1."""
    base = _fractal(x, y, shift, size * 0.42)
    out = min(1.0, math.hypot(x, y) / (size * 0.5))
    if kind == "plains":
        return 0.5 + base * 0.08
    if kind == "mountains":
        ridge = 1 - abs(_fractal(x, y, shift + Vector((40, 0, 0)), size * 0.5))
        return max(0.0, min(1.0, (ridge**3) * 0.85 + base * 0.18 + 0.04))
    if kind == "island":
        land = 0.62 + base * 0.42 - (out**2.4) * 0.95
        return max(-0.18, land)
    if kind == "canyon":
        river = abs(y - math.sin(x / size * 5) * size * 0.10 - base * size * 0.05) / (size * 0.5)
        step = min(1.0, max(0.0, (river - 0.12) / 0.14))
        return step * step * (3 - 2 * step) * 0.85 + 0.05 + base * 0.10
    return max(0.0, 0.42 + base * 0.52)


# Where _color_at changes its mind, so that the ground can be cut there: (which value, at what).
HEIGHT, STEEP, GREEN, WAY = range(4)
CUTS: dict[str, tuple[tuple[int, float], ...]] = {
    "hills": ((HEIGHT, 0.60), (STEEP, 0.52), (GREEN, 0.25)),
    "plains": ((HEIGHT, 0.60), (STEEP, 0.52), (GREEN, 0.25)),
    "mountains": ((HEIGHT, 0.60), (STEEP, 0.52), (STEEP, 1.3), (GREEN, 0.25)),
    "island": ((HEIGHT, 0.10), (HEIGHT, 0.60), (STEEP, 0.62), (GREEN, 0.25)),
    "canyon": ((STEEP, 0.45),),
}


def _cut(
    grid: bmesh.types.BMesh,
    values: dict[bmesh.types.BMVert, list[float]],
    which: int,
    level: float,
) -> None:
    """Splits the faces along the line where one value crosses ``level``, so that the border between
    two colours follows the land and not the grid."""
    made = []
    for edge in list(grid.edges):
        a, b = edge.verts
        low, high = values[a][which] - level, values[b][which] - level
        if low * high < 0:
            part = low / (low - high)
            vert = bmesh.utils.edge_split(edge, a, part)[1]
            values[vert] = [u + (w - u) * part for u, w in zip(values[a], values[b], strict=True)]
            made.append(vert)
    if made:
        bmesh.ops.connect_verts(grid, verts=made)


def _color_at(kind: str, height: float, slope: float) -> Color:
    if kind == "canyon":
        return (0.74, 0.44, 0.27, 1) if slope > 0.45 else (0.83, 0.63, 0.40, 1)
    if kind == "island" and height < 0.10:
        return SAND
    if kind == "mountains" and height > 0.60 and slope < 1.3:
        return SNOW
    if slope > (0.62 if kind == "island" else 0.52):
        return STONE
    return GRASS if height < 0.60 else (*tuple(c * 0.86 for c in GRASS[:3]), 1)


def _outside(point: Vector, start: Vector, end: Vector, half: float) -> float:
    """How far a point is outside a path: below zero it is on it."""
    line = (end - start).to_2d()
    along = (point - start).to_2d().dot(line) / max(line.length_squared, 1e-9)
    return float(((point - start).to_2d() - line * max(0.0, min(1.0, along))).length - half)


def make_terrain(
    name: str, kind: str, size: float, height: float, detail: int, seed: int,
    collection: bpy.types.Collection, flat: list[tuple[Vector, float]] | None = None,
    paths: list[tuple[Vector, Vector, float]] | None = None,
) -> bpy.types.Object:  # fmt: skip
    """A coloured height field. ``flat`` are places to level: (middle, radius); ``paths`` are
    trodden lines: (from, to, half width)."""
    shift = Vector((seed * 13.7 % 997, seed * 5.3 % 991, seed * 2.9 % 983))
    grid = bmesh.new()
    bmesh.ops.create_grid(grid, x_segments=detail, y_segments=detail, size=size / 2)
    levels = [(m, r, _height(kind, m.x, m.y, size, shift)) for m, r in flat or []]
    for vert in grid.verts:
        z = _height(kind, vert.co.x, vert.co.y, size, shift)
        for middle, radius, level in levels:
            far = math.hypot(vert.co.x - middle.x, vert.co.y - middle.y) / radius
            if far < 1.6:
                part = min(1.0, max(0.0, (far - 1) / 0.6))
                z = level + (z - level) * part * part * (3 - 2 * part)
        vert.co.z = z * height
    grid.normal_update()
    values = {
        v: [
            v.co.z / height,
            (1 - abs(v.normal.z)) * 2.2,
            _fractal(v.co.x, v.co.y, shift, 14, 2),
            min((_outside(v.co, *path) for path in paths or []), default=1.0),
        ]
        for v in grid.verts
    }
    for which, level in CUTS[kind] + (((WAY, 0.0),) if paths else ()):
        _cut(grid, values, which, level)
    colors: list[Color] = []
    for face in grid.faces:
        here = [sum(values[v][i] for v in face.verts) / len(face.verts) for i in range(4)]
        color = _color_at(kind, here[HEIGHT], here[STEEP])
        if here[WAY] < 0:
            color = DIRT
        elif color == GRASS and here[GREEN] > 0.25:
            color = MEADOW
        if color not in colors:
            colors.append(color)
        face.material_index = colors.index(color)
        face.smooth = True
    mesh = bpy.data.meshes.new(name)
    grid.to_mesh(mesh)
    grid.free()
    for color in colors:
        mesh.materials.append(get_or_create_simple_material(list(color), 0.95, 0.0))
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    return obj


def make_water(
    name: str, size: float, level: float, collection: bpy.types.Collection
) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(name)
    half = size / 2
    mesh.from_pydata(
        [(-half, -half, 0), (half, -half, 0), (half, half, 0), (-half, half, 0)], [], [(0, 1, 2, 3)]
    )
    mesh.materials.append(get_or_create_simple_material(list(WATER), 0.12, 0.0))
    obj = bpy.data.objects.new(name, mesh)
    obj.location.z = level
    collection.objects.link(obj)
    return obj


@command(
    "world.terrain",
    {
        "name": S.str(default="Terrain", max_len=60),
        "kind": S.str(default="hills", choices=TERRAINS),
        "size": S.num(default=60.0, minimum=1, maximum=5000),
        "height": S.num(default=8.0, minimum=0.01, maximum=1000),
        "detail": S.int(default=80, minimum=4, maximum=400),
        "seed": S.int(default=1, minimum=0, maximum=2**31 - 1),
        "water": S.bool(default=False),
        "max_tris": S.int(default=None, minimum=1),
    },
    mutating=True,
)  # fmt: skip
def terrain(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    before = scene_tris()
    check_tri_limit(before + params["detail"] ** 2 * 2, before, params["max_tris"], "This terrain")
    collection = get_or_create_collection(None)
    made = [make_terrain(params["name"], params["kind"], params["size"], params["height"], params["detail"],
                         params["seed"], collection)]  # fmt: skip
    try:  # cutting along the colour borders adds some triangles to the grid
        check_tri_limit(scene_tris(), before, params["max_tris"], "This terrain")
    except CommandError:
        bpy.data.meshes.remove(made[0].data)
        raise
    if params["water"]:
        level = params["height"] * {"island": 0.03, "canyon": 0.07}.get(params["kind"], 0.18)
        reach = params["size"] * (2 if params["kind"] == "island" else 1)
        made.append(make_water(params["name"] + "_Water", reach, level, collection))
    depsgraph = update_depsgraph()
    return {"objects": [object_summary(o, depsgraph, detail=True) for o in made]}


# --- scattering ---------------------------------------------------------------------------------


class Surface:
    """Answers where the ground is and how steep, in world space."""

    def __init__(self, obj: bpy.types.Object) -> None:
        depsgraph = update_depsgraph()
        evaluated = obj.evaluated_get(depsgraph)
        mesh = evaluated.to_mesh()
        world = obj.matrix_world
        points = [world @ v.co for v in mesh.vertices]
        self._tree = BVHTree.FromPolygons(points, [tuple(p.vertices) for p in mesh.polygons])
        evaluated.to_mesh_clear()
        self.low = Vector(min(p[i] for p in points) for i in range(3))
        self.high = Vector(max(p[i] for p in points) for i in range(3))

    def at(self, x: float, y: float) -> tuple[Vector, Vector] | None:
        place, normal, _, _ = self._tree.ray_cast(
            Vector((x, y, self.high.z + 1)), Vector((0, 0, -1))
        )
        return None if place is None else (place, normal)


def scatter_over(
    ctx: CommandContext, surface: Surface, sources: list[bpy.types.Object], count: int,
    rng: random.Random, collection: bpy.types.Collection, *, gap: float, max_slope: float,
    sizes: tuple[float, float], tilt: float = 0.0, lowest: float = -math.inf,
    highest: float = math.inf, avoid: list[tuple[Vector, float]] | None = None,
    taken: dict[tuple[int, int], list[Vector]] | None = None,
) -> list[bpy.types.Object]:  # fmt: skip
    """Copies that share their mesh. Fewer than ``count`` when there is no more room."""
    taken = {} if taken is None else taken
    cell = max(gap, 0.01)
    upright = math.cos(math.radians(max_slope))
    made: list[bpy.types.Object] = []
    for attempt in range(count * 25):
        if len(made) >= count:
            break
        if attempt % 200 == 0:
            ctx.check_cancelled()
        x, y = (rng.uniform(surface.low[i], surface.high[i]) for i in (0, 1))
        found = surface.at(x, y)
        if found is None:
            continue
        place, normal = found
        if normal.z < upright or not lowest <= place.z <= highest:
            continue
        if any(math.hypot(x - m.x, y - m.y) < r for m, r in avoid or []):
            continue
        key = (math.floor(x / cell), math.floor(y / cell))
        near = [
            p
            for i in (-1, 0, 1)
            for j in (-1, 0, 1)
            for p in taken.get((key[0] + i, key[1] + j), [])
        ]
        if any(math.hypot(x - p.x, y - p.y) < gap for p in near):
            continue
        taken.setdefault(key, []).append(place)
        source = rng.choice(sources)
        copy = bpy.data.objects.new(source.name, source.data)
        size = rng.uniform(*sizes)
        turn = Matrix.Rotation(rng.uniform(0, 2 * math.pi), 4, "Z")
        if tilt:
            lean = Vector((0, 0, 1)).lerp(normal, tilt).normalized()
            turn = Vector((0, 0, 1)).rotation_difference(lean).to_matrix().to_4x4() @ turn
        copy.matrix_world = (
            Matrix.Translation(place - Vector((0, 0, 0.04 * size))) @ turn @ Matrix.Scale(size, 4)
        )
        collection.objects.link(copy)
        made.append(copy)
    return made


def _check_objects(more: int, limit: int | None) -> None:
    after = len(bpy.context.scene.objects) + more
    if limit is not None and after > limit:
        raise LimitExceeded(
            "this would make %d objects (limit %d)" % (after, limit),
            {"objects_after": after, "limit": limit},
        )


@command(
    "world.scatter",
    {
        "sources": S.list_of(S.str(max_len=63), required=True, max_items=20),
        "surface": S.str(required=True, max_len=63),
        "count": S.int(default=50, minimum=1, maximum=5000),
        "seed": S.int(default=1, minimum=0, maximum=2**31 - 1),
        "gap": S.num(default=1.0, minimum=0, maximum=1000),
        "max_slope": S.num(default=35.0, minimum=0, maximum=90),
        "scale_min": S.num(default=0.8, minimum=0.01, maximum=100),
        "scale_max": S.num(default=1.2, minimum=0.01, maximum=100),
        "tilt": S.num(default=0.0, minimum=0, maximum=1),
        "lowest": S.num(default=None),
        "highest": S.num(default=None),
        "max_objects": S.int(default=None, minimum=1),
        "max_tris": S.int(default=None, minimum=1),
    },
    mutating=True,
)  # fmt: skip
def scatter(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    sources = mesh_objects(params["sources"])
    ground = mesh_object(params["surface"])
    if ground in sources:
        raise InvalidParams("the surface cannot be one of the scattered objects")
    if params["scale_min"] > params["scale_max"]:
        raise InvalidParams("scale_min is larger than scale_max")
    _check_objects(params["count"], params["max_objects"])
    before = scene_tris()
    most = max(len(o.data.polygons) for o in sources) * 2 * params["count"]
    check_tri_limit(before + most, before, params["max_tris"], "Scattering")
    collection = get_or_create_collection("%s_Scatter" % ground.name)
    made = scatter_over(
        ctx, Surface(ground), sources, params["count"], random.Random(params["seed"]), collection,
        gap=params["gap"], max_slope=params["max_slope"], sizes=(params["scale_min"], params["scale_max"]),
        tilt=params["tilt"], lowest=-math.inf if params["lowest"] is None else params["lowest"],
        highest=math.inf if params["highest"] is None else params["highest"],
    )  # fmt: skip
    if len(made) < params["count"]:
        ctx.warn(
            "Only %d of %d fit with this gap, slope and height." % (len(made), params["count"])
        )
    return {
        "placed": len(made),
        "collection": collection.name,
        "names": [o.name for o in made[:100]],
    }


# --- maps ---------------------------------------------------------------------------------------

# kind -> terrain, height part of the size, buildings, and what grows: (props, per 1000 m2, gap, sizes)
Plant = tuple[tuple[str, ...], float, float, tuple[float, float]]
MAPS: dict[str, tuple[str, float, tuple[str, ...], tuple[Plant, ...]]] = {
    "island": ("island", 0.16, (), (
        (("palm",), 16, 3.0, (0.9, 1.4)), (("rock",), 9, 2.0, (0.6, 1.7)), (("bush",), 18, 1.4, (0.8, 1.3)))),
    "forest": ("hills", 0.10, (), (
        (("tree", "pine", "pine"), 62, 2.4, (0.9, 1.8)), (("bush",), 34, 1.2, (0.7, 1.3)),
        (("rock",), 12, 1.6, (0.5, 1.5)), (("mushroom",), 26, 0.8, (0.7, 1.6)))),
    "village": ("plains", 0.09, ("house", "house", "house", "house", "house", "tower"), (
        (("tree",), 14, 3.0, (0.9, 1.4)), (("bush",), 16, 1.4, (0.7, 1.2)), (("rock",), 5, 2.0, (0.4, 0.9)),
        (("barrel", "crate"), 7, 1.6, (0.8, 1.0)), (("lamp",), 4, 5.0, (1.0, 1.0)))),
    "mountains": ("mountains", 0.21, (), (
        (("pine",), 42, 2.4, (0.8, 1.5)), (("rock",), 22, 1.8, (0.8, 2.6)))),
    "canyon": ("canyon", 0.20, ("tower",), (
        (("rock",), 26, 2.0, (0.6, 2.4)), (("bush",), 12, 1.8, (0.6, 1.1)), (("crystal",), 5, 3.0, (0.8, 1.7)))),
}  # fmt: skip


@command(
    "world.map",
    {
        "name": S.str(default="Map", max_len=40),
        "kind": S.str(required=True, choices=tuple(MAPS)),
        "size": S.num(default=60.0, minimum=20, maximum=400),
        "seed": S.int(default=1, minimum=0, maximum=2**31 - 1),
        "density": S.num(default=1.0, minimum=0, maximum=3),
        "max_objects": S.int(default=None, minimum=1),
        "max_tris": S.int(default=None, minimum=1),
    },
    mutating=True,
)  # fmt: skip
def world_map(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    kind, size, seed = params["kind"], params["size"], params["seed"]
    ground_kind, part, buildings, plants = MAPS[kind]
    rng, area = random.Random(seed), size * size / 1000
    wanted = [round(rate * area * params["density"]) for _, rate, _, _ in plants]
    _check_objects(sum(wanted) + len(buildings) + 2, params["max_objects"])
    before = scene_tris()
    collection = get_or_create_collection(params["name"])
    height = size * part
    ring = [
        (Vector((math.cos(a) * size * 0.20, math.sin(a) * size * 0.20, 0)), 3.6)
        for a in (2 * math.pi * (i + 0.5) / max(len(buildings), 1) + rng.uniform(-0.12, 0.12)
                  for i in range(len(buildings)))
    ]  # fmt: skip
    square = [(Vector((0, 0, 0)), size * 0.13)] if len(buildings) > 1 else []
    middle = Vector((0, 0, 0))
    paths = [(middle, m, 1.1) for m, _ in ring] if square else []
    if square:
        out = Vector((size, rng.uniform(-0.3, 0.3) * size, 0))
        paths += [(middle, middle, size * 0.075), (middle, out, 1.4)]
    made = [make_terrain("%s_Ground" % params["name"], ground_kind, size, height,
                         max(24, min(140, round(size * 1.4))), seed, collection, ring + square, paths)]  # fmt: skip
    ctx.progress(0.3, "placing objects")
    shore = -math.inf
    if ground_kind in ("island", "canyon"):
        shore = height * (0.03 if ground_kind == "island" else 0.07)
        reach = size * (2 if ground_kind == "island" else 1)
        made.append(make_water("%s_Water" % params["name"], reach, shore, collection))
        shore += height * 0.02
    surface = Surface(made[0])
    counts: dict[str, int] = {}
    for (place, _), building in zip(ring, buildings, strict=False):
        found = surface.at(place.x, place.y)
        obj = props.make(building, building.capitalize(), rng.randrange(999), collection)
        obj.location = found[0] if found else place
        obj.rotation_euler.z = (
            math.atan2(place.y, place.x) - math.pi / 2
        )  # the door looks to the middle
        counts[building] = counts.get(building, 0) + 1
    avoid = [(m, r * 1.15) for m, r in ring] + [(m, r * 0.7) for m, r in square]
    for index, ((kinds, _, gap, sizes), count) in enumerate(zip(plants, wanted, strict=False)):
        ctx.progress(0.35 + 0.6 * index / len(plants), "placing %s" % kinds[0])
        if not count:
            continue
        sources = [props.make(k, "%s_%s%d" % (params["name"], k.capitalize(), i), rng.randrange(999), collection)
                   for k in dict.fromkeys(kinds) for i in (1, 2)]  # fmt: skip
        placed = scatter_over(ctx, surface, sources, count, rng, collection, gap=gap, sizes=sizes,
                              max_slope=32 if kinds[0] != "rock" else 60, lowest=shore, avoid=avoid,
                              tilt=0.8 if kinds[0] == "rock" else 0.0,
                              highest=height * 0.62 if ground_kind == "mountains" and kinds[0] != "rock"
                              else math.inf)  # fmt: skip
        for obj in placed:
            what = obj.name.split("_")[-1].split(".")[0].rstrip("0123456789").lower()
            counts[what] = counts.get(what, 0) + 1
        for source in sources:  # the patterns themselves stood in the middle
            bpy.data.objects.remove(source)
    for mesh in [
        m for m in bpy.data.meshes if m.users == 0 and m.name.startswith(params["name"] + "_")
    ]:
        bpy.data.meshes.remove(mesh)
    after = scene_tris()
    try:
        check_tri_limit(after, before, params["max_tris"], "This map")
    except LimitExceeded:
        for obj in list(collection.objects):
            bpy.data.objects.remove(obj)
        bpy.data.collections.remove(collection)
        raise
    depsgraph = update_depsgraph()
    return {
        "collection": collection.name, "ground": object_summary(made[0], depsgraph, detail=True),
        "counts": counts, "objects": len(collection.objects), "tris": after - before,
    }  # fmt: skip
