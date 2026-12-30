"""A small builder for stylised meshes made of coloured parts, with bone weights when wanted."""

from __future__ import annotations

import itertools
import math
import random
from typing import Any

import bmesh
import bpy
from mathutils import Matrix, Vector, noise

from blender_runtime.commands._common import get_or_create_simple_material

Weights = dict[str, float]


class Builder:
    """Collects parts in one mesh. Every colour becomes one material slot.

    ``soft`` rounds the corners of boxes and shades everything softly, for things that should not
    look like stacked cubes.
    """

    soft = False

    def __init__(self) -> None:
        self.bm = bmesh.new()
        self._layer = self.bm.verts.layers.deform.verify()
        self._materials: list[tuple[Any, ...]] = []
        self.groups: list[str] = []

    # --- bookkeeping -----------------------------------------------------------------------

    def _slot(self, color: Any, roughness: float, metallic: float) -> int:
        key = (*color, roughness, metallic)
        if key not in self._materials:
            self._materials.append(key)
        return self._materials.index(key)

    def weigh(self, vert: bmesh.types.BMVert, weights: Weights | None) -> None:
        for name, weight in (weights or {}).items():
            if weight <= 0:
                continue
            if name not in self.groups:
                self.groups.append(name)
            vert[self._layer][self.groups.index(name)] = weight

    def paint(
        self, faces: Any, color: Any, smooth: bool, roughness: float = 0.7, metallic: float = 0.0
    ) -> None:
        slot = self._slot(color, roughness, metallic)
        for face in faces:
            face.material_index = slot
            face.smooth = smooth

    # --- parts -----------------------------------------------------------------------------

    def box(
        self, center: Any, size: Any, color: Any, *, turn: Matrix | None = None,
        taper: float = 1.0, weights: Weights | None = None, **look: Any,
    ) -> list[bmesh.types.BMVert]:  # fmt: skip
        """``taper`` scales the upper side."""
        before = set(self.bm.verts) if self.soft else set()
        made = bmesh.ops.create_cube(self.bm, size=1.0)["verts"]
        place = Matrix.Translation(Vector(center)) @ (turn.to_4x4() if turn else Matrix())
        for vert in made:
            wide = taper if vert.co.z > 0 else 1.0
            vert.co = place @ Vector(
                (vert.co.x * size[0] * wide, vert.co.y * size[1] * wide, vert.co.z * size[2])
            )
            self.weigh(vert, weights)
        if self.soft:
            edges = list({e for v in made for e in v.link_edges})
            bmesh.ops.bevel(
                self.bm, geom=edges, offset=0.18 * min(size), offset_type="OFFSET", segments=2,
                profile=0.5, affect="EDGES", clamp_overlap=True,
            )  # fmt: skip
            made = [v for v in self.bm.verts if v not in before]
        self.paint({f for v in made for f in v.link_faces}, color, self.soft, **look)
        return made

    def ball(
        self, center: Any, radii: Any, color: Any, *, detail: int = 2, rough: float = 0.0,
        seed: int = 0, smooth: bool = True, weights: Weights | None = None, **look: Any,
    ) -> list[bmesh.types.BMVert]:  # fmt: skip
        """``rough`` moves the surface with noise, for rocks and leaves."""
        if self.soft:
            detail, rough, smooth = max(detail + 1, 3) if detail > 1 else 2, rough * 0.6, True
        made = bmesh.ops.create_icosphere(self.bm, subdivisions=detail, radius=1.0)["verts"]
        shift = Vector((seed * 7.31, seed * 3.17, seed * 1.93))
        for vert in made:
            co = vert.co.copy()
            if rough:
                co *= 1.0 + rough * noise.noise(co * 1.7 + shift)
            vert.co = Vector(center) + Vector((co.x * radii[0], co.y * radii[1], co.z * radii[2]))
            self.weigh(vert, weights)
        self.paint({f for v in made for f in v.link_faces}, color, smooth, **look)
        return made

    def tube(
        self, rings: list[tuple[Any, float, float, Weights | None]], color: Any, *,
        sides: int = 10, up: Any = (0.0, 1.0, 0.0), smooth: bool = True, caps: bool = True,
        turn: float = 0.0, **look: Any,
    ) -> list[bmesh.types.BMVert]:  # fmt: skip
        """A closed tube through ``rings`` of (centre, half width, half depth, weights).

        ``turn`` moves the corners around, in radians: 4 sides and pi / 4 make a square bar.
        """
        if self.soft:
            sides, smooth = max(sides, min(2 * sides, 16)), True
        centers = [Vector(r[0]) for r in rings]
        made: list[list[bmesh.types.BMVert]] = []
        for index, (_, wide, deep, weights) in enumerate(rings):
            along = centers[min(index + 1, len(rings) - 1)] - centers[max(index - 1, 0)]
            along.normalize()
            depth = Vector(up) - along * along.dot(Vector(up))
            depth.normalize()
            width = depth.cross(along)
            ring = []
            for side in range(sides):
                angle = turn + 2 * math.pi * side / sides
                vert = self.bm.verts.new(
                    centers[index] + width * math.cos(angle) * wide + depth * math.sin(angle) * deep
                )
                self.weigh(vert, weights)
                ring.append(vert)
            made.append(ring)
        faces = []
        for low, high in itertools.pairwise(made):
            for side in range(sides):
                after = (side + 1) % sides
                faces.append(self.bm.faces.new((low[side], low[after], high[after], high[side])))
        if caps:
            faces.append(self.bm.faces.new(tuple(reversed(made[0]))))
            faces.append(self.bm.faces.new(tuple(made[-1])))
        self.paint(faces, color, smooth, **look)
        return [v for ring in made for v in ring]

    def cone(
        self, base: Any, low: float, high: float, height: float, color: Any, *, sides: int = 10,
        smooth: bool = False, weights: Weights | None = None, **look: Any,
    ) -> list[bmesh.types.BMVert]:  # fmt: skip
        """Upright, from ``base``. ``high`` may be tiny for a point."""
        foot = Vector(base)
        return self.tube(
            [(foot, low, low, weights), (foot + Vector((0, 0, height)), high, high, weights)],
            color, sides=sides, smooth=smooth, **look,
        )  # fmt: skip

    # --- the end ---------------------------------------------------------------------------

    def finish(self, name: str, collection: bpy.types.Collection) -> bpy.types.Object:
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        if self.soft:  # what bends sharply keeps its edge, the rest is shaded as one surface
            for edge in self.bm.edges:
                edge.smooth = not edge.is_manifold or edge.calc_face_angle(0.0) < math.radians(40)
        mesh = bpy.data.meshes.new(name)
        self.bm.to_mesh(mesh)
        self.bm.free()
        for *color, roughness, metallic in self._materials:
            mesh.materials.append(get_or_create_simple_material(color, roughness, metallic))
        obj = bpy.data.objects.new(name, mesh)
        for group in self.groups:
            obj.vertex_groups.new(name=group)
        collection.objects.link(obj)
        return obj


def shade(color: Any, amount: float) -> tuple[float, float, float, float]:
    """Lighter (amount > 0) or darker."""
    r, g, b, a = (*color, 1.0)[:4]
    goal = 1.0 if amount > 0 else 0.0
    r, g, b = (c + (goal - c) * abs(amount) for c in (r, g, b))
    return (r, g, b, a)


def vary(color: Any, rng: random.Random, amount: float = 0.08) -> tuple[float, ...]:
    return shade(color, rng.uniform(-amount, amount))
