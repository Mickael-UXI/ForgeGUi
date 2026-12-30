"""Nothing comes out boxy or made of little blocks unless that look is asked for."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import pytest

from forge_studio.context import AppContext
from tests.blender.test_creatures import CHICK
from tests.helpers import call

pytestmark = pytest.mark.blender

Point = tuple[float, float, float]


async def flat_and_square(app: AppContext, name: str) -> float:
    """How much of the surface looks exactly along an axis, as the sides of cubes do (0 to 1)."""
    done = await call(app, "forge_export_asset", objects=[name], format="obj", name=name.lower())
    assert done.ok, done.summary
    points: list[Point] = []
    square = total = 0.0
    mesh = next(f.path for f in done.data.files if f.path.endswith(".obj"))
    for line in Path(mesh).read_text().splitlines():
        kind, _, rest = line.partition(" ")
        if kind == "v":
            x, y, z = (float(n) for n in rest.split()[:3])
            points.append((x, y, z))
        elif kind == "f":
            corners = [points[int(c.split("/")[0]) - 1] for c in rest.split()]
            normal = [0.0, 0.0, 0.0]
            for a, b in zip(corners, corners[1:] + corners[:1], strict=True):  # Newell
                for i, (j, k) in enumerate(((1, 2), (2, 0), (0, 1))):
                    normal[i] += (a[j] - b[j]) * (a[k] + b[k])
            area = math.hypot(*normal)
            total += area
            if area and max(abs(n) for n in normal) / area > 0.999:
                square += area
    return square / total


def one_box(**more: Any) -> list[dict[str, Any]]:
    return [{"name": "body", "shape": "box", "size": [1, 1, 1], **more}]


async def test_a_box_comes_out_rounded(app: AppContext) -> None:
    made = await call(app, "forge_build_model", name="Soft", parts=one_box())
    assert made.ok, made.summary
    assert made.data.findings == []
    assert await flat_and_square(app, "Soft") < 0.7


async def test_sharp_corners_stay_when_they_are_asked_for(app: AppContext) -> None:
    made = await call(app, "forge_build_model", name="Crate", parts=one_box(bevel=0))
    assert made.ok, made.summary
    assert "No bevel" in " ".join(made.data.findings)
    assert await flat_and_square(app, "Crate") > 0.99


async def test_a_model_that_is_mostly_boxes_is_named(app: AppContext) -> None:
    parts = [
        {"name": f"block{i}", "shape": "box", "size": [1, 1, 1], "at": [0, 0, 0.9 * i]}
        for i in range(3)
    ]
    made = await call(app, "forge_build_model", name="Stack", parts=parts)
    assert made.ok, made.summary
    assert "stacked boxes" in " ".join(made.data.findings)


@pytest.mark.parametrize("kind", ["maned_wolf", "armadillo"])
async def test_a_ready_creature_of_blocks_is_rounded(app: AppContext, kind: str) -> None:
    made = await call(app, "forge_create_creature", kind=kind, name="Pet", height=1)
    assert made.ok, made.summary
    assert await flat_and_square(app, "Pet") < 0.4
    assert [c.name for c in made.data.clips]  # it still moves


async def test_the_block_look_is_there_for_who_wants_it(app: AppContext) -> None:
    made = await call(
        app, "forge_create_creature", kind="maned_wolf", name="Pet", height=1, look="blocks"
    )
    assert made.ok, made.summary
    assert await flat_and_square(app, "Pet") > 0.9


async def test_a_ready_prop_has_soft_corners(app: AppContext) -> None:
    for name, look in (("Soft", None), ("Hard", "faceted")):
        more = {"look": look} if look else {}
        made = await call(app, "forge_create_prop", kind="crate", name=name, **more)
        assert made.ok, made.summary
    assert await flat_and_square(app, "Soft") < 0.75
    assert await flat_and_square(app, "Hard") > 0.9


async def test_an_own_creature_of_blocks_is_rounded_too(app: AppContext) -> None:
    made = await call(app, "forge_build_creature", **CHICK)
    assert made.ok, made.summary
    assert await flat_and_square(app, "Chick") < 0.4
    assert made.data.object.tris <= 12_000


async def turns(app: AppContext, clip: str, bone: str, axis: int) -> list[float]:
    """How far one bone is turned around one axis, frame by frame."""
    read = await call(app, "forge_list_animations", keyframes_of=clip)
    assert read.ok, read.summary
    keys = [k for k in read.data.keys.keyframes if k.bone == bone]
    return [k.rotation_deg[axis] for k in sorted(keys, key=lambda k: k.time)]


async def test_the_body_moves_one_part_after_the_other(app: AppContext) -> None:
    assert (await call(app, "forge_create_character", name="Hero")).ok
    assert (await call(app, "forge_animate_character", target="Hero", clips=["walk"])).ok
    hips = await turns(app, "Hero_Walk", "Hips", 2)
    head = await turns(app, "Hero_Walk", "Head", 2)
    assert head.index(max(head)) > hips.index(max(hips))  # the head follows the hips
    assert head[0] == pytest.approx(head[-1], abs=0.5)  # and the clip still loops


async def test_a_tail_swings_later_at_its_end(app: AppContext) -> None:
    made = await call(app, "forge_create_character", kind="quadruped", animal="fox", name="Fox")
    assert made.ok, made.summary
    assert (await call(app, "forge_animate_character", target="Fox", clips=["idle"])).ok
    base = await turns(app, "Fox_Idle", "Tail1", 2)
    tip = await turns(app, "Fox_Idle", "Tail2", 2)
    assert tip.index(max(tip)) > base.index(max(base))


async def square_borders(app: AppContext, name: str) -> float:
    """The share of colour borders that run exactly along the two ground axes, as on a checkerboard."""
    done = await call(app, "forge_export_asset", objects=[name], format="obj", name=name.lower())
    assert done.ok, done.summary
    mesh = next(f.path for f in done.data.files if f.path.endswith(".obj"))
    points: list[Point] = []
    colours: dict[tuple[int, int], set[str]] = {}
    colour = ""
    for line in Path(mesh).read_text().splitlines():
        kind, _, rest = line.partition(" ")
        if kind == "v":
            x, y, z = (float(n) for n in rest.split()[:3])
            points.append((x, y, z))
        elif kind == "usemtl":
            colour = rest
        elif kind == "f":
            corners = [int(c.split("/")[0]) - 1 for c in rest.split()]
            for a, b in zip(corners, corners[1:] + corners[:1], strict=True):
                colours.setdefault((min(a, b), max(a, b)), set()).add(colour)
    spans = [max(p[i] for p in points) - min(p[i] for p in points) for i in range(3)]
    ground = [i for i in range(3) if i != spans.index(min(spans))]
    borders = [edge for edge, seen in colours.items() if len(seen) > 1]
    along = 0
    for a, b in borders:
        steps = sorted(abs(points[a][i] - points[b][i]) for i in ground)
        along += steps[0] <= steps[1] * 0.01
    assert borders, "one colour only"
    return along / len(borders)


@pytest.mark.parametrize("kind", ["canyon", "mountains", "island"])
async def test_the_ground_is_not_a_checkerboard(app: AppContext, kind: str) -> None:
    made = await call(app, "forge_create_terrain", kind=kind, name="Ground")
    assert made.ok, made.summary
    assert await square_borders(app, "Ground") < 0.2


@pytest.mark.parametrize("animal", ["dog", "cat", "fox", "wolf"])
async def test_an_animal_is_not_a_sausage_on_sticks(app: AppContext, animal: str) -> None:
    made = await call(
        app, "forge_create_character", kind="quadruped", animal=animal, name="Pal", height=1
    )
    assert made.ok, made.summary
    width, length, height = made.data.object.dimensions_m
    assert length / height <= 1.6  # a compact body
    assert width / height >= 0.38  # a big head and sturdy legs
    assert height == pytest.approx(1.0, abs=0.12)  # as tall as asked


def shape_of(path: str) -> list[list[tuple[int, ...]]]:
    """The faces of an OBJ file, each as the places of its corners."""
    places: list[tuple[int, ...]] = []
    faces: list[list[tuple[int, ...]]] = []
    for line in Path(path).read_text().splitlines():
        kind, _, rest = line.partition(" ")
        if kind == "v":  # by position, since flat faces are written with their own corners
            places.append(tuple(round(float(n) * 10_000) for n in rest.split()[:3]))
        elif kind == "f":
            faces.append([places[int(c.split("/")[0]) - 1] for c in rest.split()])
    return faces


def shells(faces: list[list[tuple[int, ...]]]) -> int:
    """How many separate shells a mesh is made of: every one can show a seam."""
    parent: dict[tuple[int, ...], tuple[int, ...]] = {}

    def top(p: tuple[int, ...]) -> tuple[int, ...]:
        while parent.setdefault(p, p) != p:
            parent[p] = parent[parent[p]]
            p = parent[p]
        return p

    for first, *others in faces:
        for other in others:
            parent[top(other)] = top(first)
    return len({top(p) for p in parent})


async def test_an_animal_has_no_seams_at_knees_and_neck(app: AppContext) -> None:
    made = await call(app, "forge_create_character", kind="quadruped", animal="dog", name="Pal")
    assert made.ok, made.summary
    done = await call(app, "forge_export_asset", objects=["Pal"], format="obj", name="pal")
    faces = shape_of(next(f.path for f in done.data.files if f.path.endswith(".obj")))
    assert len({frozenset(face) for face in faces}) == len(faces)  # no faces on top of each other
    assert shells(faces) <= 19  # the neck grows out of the body


@pytest.mark.parametrize("role", [None, "knight"])
async def test_a_person_has_no_seams_at_elbows_and_knees(app: AppContext, role: str | None) -> None:
    more = {"role": role} if role else {}
    made = await call(app, "forge_create_character", name="Pal", **more)
    assert made.ok, made.summary
    done = await call(app, "forge_export_asset", objects=["Pal"], format="obj", name="pal")
    faces = shape_of(next(f.path for f in done.data.files if f.path.endswith(".obj")))
    assert len({frozenset(face) for face in faces}) == len(faces)  # no faces on top of each other
