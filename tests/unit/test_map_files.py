"""A planned map as a file for Roblox Studio."""

from __future__ import annotations

import json
import math
import os
import re
import subprocess
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from forge_studio.catalog import all_tools
from forge_studio.maps import GAMES, Plan, Wish, plan_map
from forge_studio.maps.ground import SEA
from forge_studio.maps.parts import Paint, Part, Thing
from forge_studio.maps.roblox import model, place
from forge_studio.roblox.tree import Node, Value, to_xml

LUNE = os.environ.get("FORGE_TEST_LUNE")
PARTS = ("Part", "WedgePart", "SpawnLocation")
RED = Paint("#FF0000")


@pytest.fixture(scope="module")
def plan() -> Plan:
    return plan_map(Wish(theme="dragon", places=4, density=0.4, language="pt", title="Roube um Dragão"))  # fmt: skip


@pytest.fixture(scope="module")
def made(plan: Plan) -> Node:
    return model(plan, "Map")


def numbers(node: Node, name: str) -> tuple[float, ...]:
    value = node.props[name]
    assert isinstance(value, Value)
    return value.parts


def one(part: Part) -> Node:
    """The node of a single part."""
    alone = Plan("steal", "dragon", "day", [Thing("One", "Test", [part])], [], (-5, -5, 5, 5))
    return model(alone, "Map").at("Test/One").children[0]


def corners(node: Node) -> np.ndarray:
    """The corners of a node's box in the world, as Roblox places them."""
    numbers_ = numbers(node, "CFrame")
    at, turn = np.array(numbers_[:3]), np.array(numbers_[3:]).reshape(3, 3)
    signs = np.array([(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]) / 2
    return at + signs * np.array(numbers(node, "Size")) @ turn.T


def turned_box(part: Part) -> np.ndarray:
    """The same corners from the plan: turned around z, then x, then y."""
    signs = np.array([(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]) / 2
    points = signs * np.array(part.size)
    for axis in (2, 0, 1):
        a = np.radians(part.turn[axis])
        u, v = (axis + 1) % 3, (axis + 2) % 3
        points[:, [u, v]] = np.column_stack([
            points[:, u] * np.cos(a) - points[:, v] * np.sin(a),
            points[:, u] * np.sin(a) + points[:, v] * np.cos(a),
        ])  # fmt: skip
    return points + np.array(part.at)


def same_places(a: np.ndarray, b: np.ndarray) -> bool:
    """Whether two sets of points are the same, in any order."""
    away = np.abs(a[:, None] - b[None]).max(2)
    return bool((away.min(0) < 1e-4).all() and (away.min(1) < 1e-4).all())


@pytest.mark.parametrize("shape", ["block", "wedge", "tube", "ball"])
def test_a_part_stands_where_the_plan_says(shape: str) -> None:
    size = (3.0, 5.0, 3.0) if shape == "tube" else (4.0, 4.0, 4.0) if shape == "ball" else (2.0, 3.0, 5.0)  # fmt: skip
    part = Part(shape, size, (7, 8, 9), RED, (20, 35, -50))  # type: ignore[arg-type]
    node = one(part)
    assert same_places(corners(node), turned_box(part))
    assert node.kind == ("WedgePart" if shape == "wedge" else "Part")
    shown = node.props.get("Shape")
    assert shown == {
        "tube": Value("Enum", ("PartType", "Cylinder")),
        "ball": Value("Enum", ("PartType", "Ball")),
    }.get(shape)


def test_a_tube_lies_along_the_first_axis_of_its_part() -> None:
    """That is how cylinders are in Roblox, so one that stands is turned."""
    node = one(Part("tube", (3, 5, 3), (0, 0, 0), RED))
    assert numbers(node, "Size") == (5, 3, 3)
    turn = np.array(numbers(node, "CFrame")[3:]).reshape(3, 3)
    assert np.allclose(turn @ (1, 0, 0), (0, 1, 0)) and np.isclose(np.linalg.det(turn), 1)


def test_a_ball_that_is_flat_gets_a_mesh() -> None:
    node = one(Part("ball", (4, 2, 4), (0, 0, 0), RED))
    assert "Shape" not in node.props and numbers(node, "Size") == (4, 2, 4)
    mesh = node.children[0]
    assert (mesh.kind, mesh.props) == ("SpecialMesh", {"MeshType": Value("Enum", ("MeshType", "Sphere"))})  # fmt: skip


def test_what_one_walks_through_is_not_in_the_way() -> None:
    solid = one(Part("block", (4, 4, 4), (0, 0, 0), RED))
    ghost = one(Part("block", (4, 4, 4), (0, 0, 0), RED, ghost=True))
    assert not {"CanCollide", "CanTouch", "CanQuery"} & set(solid.props)
    assert [ghost.props[n] for n in ("CanCollide", "CanTouch", "CanQuery")] == [False] * 3


def test_paint_becomes_a_material() -> None:
    materials = {}
    for finish in ("matt", "glow", "glass"):
        node = one(Part("block", (4, 4, 4), (0, 0, 0), Paint("#102030", finish)))  # type: ignore[arg-type]
        assert numbers(node, "Color") == (16, 32, 48)
        materials[finish] = (numbers(node, "Material")[1], node.props.get("Transparency", 0))
    assert materials["matt"] == ("SmoothPlastic", 0) and materials["glow"] == ("Neon", 0)
    assert materials["glass"][0] == "Glass" and 0.2 < float(str(materials["glass"][1])) < 0.7


@pytest.mark.parametrize("game", GAMES)
def test_the_file_has_the_whole_plan(game: str) -> None:
    plan = plan_map(Wish(game=game, theme="meadow", places=4, density=0.4))
    made = model(plan, "Map")
    outside = {id(n) for f in ("Places", "Bounds") for n in made.at(f).walk()}
    nodes = [n for n in made.walk() if n.kind in PARTS and id(n) not in outside]
    assert len(nodes) == plan.count()
    assert all(n.props["Anchored"] is True for n in made.walk() if n.kind in PARTS)
    surfaces = {n.props.get("TopSurface") for n in nodes if n.kind == "Part"}
    kinds = {"Smooth", "Studs"} if plan.studs else {"Smooth"}
    assert surfaces == {Value("Enum", ("SurfaceType", kind)) for kind in kinds}


def test_toy_bricks_have_their_studs_on_every_face() -> None:
    plan = plan_map(Wish(game="lane", theme="neon", places=2, density=0.4))
    faces = [f"{side}Surface" for side in ("Top", "Bottom", "Front", "Back", "Left", "Right")]
    seen = Counter()
    for node in model(plan, "Map").walk():
        if node.kind not in PARTS or "Kind" in node.attributes or "Color" not in node.props:
            continue  # places and walls are not seen
        material = numbers(node, "Material")[1]
        flat = node.kind == "WedgePart" or ("Shape" not in node.props and not node.children)
        studs = {node.props.get(face) == Value("Enum", ("SurfaceType", "Studs")) for face in faces}
        seen[material, flat, studs == {True}] += 1
        if material == "Plastic":
            assert studs == {True}, node.name
        else:
            assert True not in studs, (node.name, material)
    assert seen["Plastic", True, True] > 500 and seen["Neon", True, False] > 0
    smooth = plan_map(Wish(game="lane", places=2, density=0.4, studs=False))
    assert {"Plastic"} & {numbers(n, "Material")[1] for n in model(smooth, "Map").walk() if "Material" in n.props} == set()  # fmt: skip


@pytest.mark.parametrize("game", GAMES)
def test_scripts_find_everything_by_its_name(game: str) -> None:
    """No two groups beside each other have one name, and every place of the plan is there."""
    plan = plan_map(Wish(game=game, theme="snow", places=5))
    made = model(plan, "Map")
    for node in made.walk():
        names = Counter(c.name for c in node.children if c.kind in ("Model", "Folder"))
        assert not [n for n, count in names.items() if count > 1], node.name
    marks = {n.name: n for n in made.at("Places").children}
    assert set(marks) == {p.name for p in plan.places}
    for spot in plan.places:
        mark = marks[spot.name]
        assert numbers(mark, "CFrame")[:3] == pytest.approx(spot.at)
        assert mark.attributes["Kind"] == spot.kind
        if mark.kind == "Part":
            assert (mark.props["Transparency"], mark.props["CanCollide"]) == (1, False)


def test_a_base_tells_its_number_and_has_its_slots(made: Node) -> None:
    bases = made.at("Bases").children
    assert [b.name for b in bases] == ["Base1", "Base2", "Base3", "Base4"]
    for number, base in enumerate(bases, 1):
        assert base.attributes == {"PlotId": number, "Slots": 8}
        assert [n for i in range(1, 9) if (n := base.find(f"Slot{i}")) and n.attributes == {"Slot": i}]  # fmt: skip
        gate, lock = base.find("Gate"), base.find("Lock")
        assert gate and gate.tags == ["BaseGate"] and lock and lock.tags == ["LockPad"]
        slot = base.find("Slot8")
        assert slot and slot.find("Collect") and slot.find("Top")
    belt = made.at("Belt").find("Belt")
    assert belt and belt.attributes["Speed"] == 8 and belt.tags == ["Belt"]


def test_signs_can_be_read_from_the_front(made: Node) -> None:
    board = made.at("Bases/Base3").find("Sign")
    assert board is not None
    face = next(n for n in board.children if n.children).children[0]
    label = face.children[0]
    assert (face.kind, label.kind) == ("SurfaceGui", "TextLabel")
    assert face.props["Face"] == Value("Enum", ("NormalId", "Front"))
    assert label.props["Text"] == "BASE 3"
    texts = [n.props["Text"] for n in made.walk() if n.kind == "TextLabel"]
    assert texts.count("ROUBE UM DRAGÃO") == 2 and "LOJA" in texts
    # A scaled text never gets larger than 100 pixels, so a high board must not have more of them.
    for node in made.walk():
        if node.kind in PARTS and (gui := next((c for c in node.children if c.kind == "SurfaceGui"), None)):  # fmt: skip
            density = gui.props["PixelsPerStud"]
            assert isinstance(density, float) and numbers(node, "Size")[1] * density <= 160


def test_one_starts_at_the_spawn_and_cannot_fall_off(made: Node, plan: Plan) -> None:
    spawns = [n for n in made.walk() if n.kind == "SpawnLocation"]
    assert len(spawns) == 1
    where = plan.place("Spawn").at
    assert numbers(spawns[0], "CFrame")[:3] == pytest.approx(where)
    assert spawns[0].props["Neutral"] is True and spawns[0].props["Transparency"] == 1
    walls = made.at("Bounds").children
    assert len(walls) == 4
    boxes = [corners(w) for w in walls]
    x0, z0, x1, z1 = plan.floor
    points = np.concatenate(boxes)
    assert points[:, 1].max() > 40 and points[:, 1].min() <= 0
    for step in np.linspace(0, 1, 40):  # nobody gets out anywhere along the edges
        for x, z in ((x0 + step * (x1 - x0), z0), (x0 + step * (x1 - x0), z1), (x0, z0 + step * (z1 - z0)), (x1, z0 + step * (z1 - z0))):  # fmt: skip
            assert any((b.min(0)[[0, 2]] <= (x, z)).all() and (b.max(0)[[0, 2]] >= (x, z)).all() for b in boxes)  # fmt: skip


@pytest.mark.parametrize("game", GAMES)
def test_only_in_an_obby_does_one_fall_to_ones_death(game: str) -> None:
    """The sea is only a picture, so something of its own has to notice who falls into it."""
    plan = plan_map(Wish(game=game, theme="meadow", places=3, density=0))
    bounds = model(plan, "Map").at("Bounds")
    falls = [n for n in bounds.children if "Kill" in n.tags]
    if game != "obby":
        assert not falls
        return
    box = corners(falls[0])
    assert falls[0].props["CanCollide"] is False and falls[0].props["Transparency"] == 1
    assert falls[0].props.get("CanTouch", True) is True
    x0, z0, x1, z1 = plan.floor
    assert (box.min(0)[[0, 2]] <= (x0, z0)).all() and (box.max(0)[[0, 2]] >= (x1, z1)).all()
    assert SEA <= box[:, 1].max() < min(p.at[1] for p in plan.places) - 8
    walls = [corners(n) for n in bounds.children if n is not falls[0]]
    assert len(walls) == 4  # and nobody jumps over them from the goal
    assert all(w[:, 1].min() <= SEA and w[:, 1].max() > plan.place("Goal").at[1] + 30 for w in walls)  # fmt: skip


def test_what_lies_behind_the_map_is_no_obstacle(made: Node) -> None:
    """The sea, the clouds and the mountain cannot be reached, so they cost nothing to walk by."""

    def solid(path: str) -> set[object]:
        return {n.props.get("CanCollide", True) for n in made.at(path).walk() if n.kind in PARTS}

    assert solid("Ground/Sea") == solid("Sky") == solid("Landmarks/Mountain") == {False}
    assert True in solid("Ground/Floor") and True in solid("Cliffs") and True in solid("Bases")


def test_small_and_shining_things_cast_no_shadow(made: Node) -> None:
    def shadow(node: Node) -> bool:
        return node.props.get("CastShadow", True) is True

    parts = [n for n in made.walk() if "Material" in n.props]  # the marks have none
    for node in parts:
        if max(numbers(node, "Size")) < 2 or numbers(node, "Material")[1] == "Neon":
            assert not shadow(node), node.name
    assert sum(map(shadow, parts)) > len(parts) / 4


def test_the_map_tells_what_it_is(made: Node, plan: Plan) -> None:
    assert (made.kind, made.name) == ("Model", "Map")
    assert made.attributes["Game"] == "steal" and made.attributes["Theme"] == "dragon"


@pytest.mark.parametrize("theme", ["dragon", "meadow", "haunted", "neon"])
def test_a_place_has_the_light_of_the_theme(theme: str) -> None:
    services = place(plan_map(Wish(theme=theme, places=2, density=0)), "Map")
    assert [s.kind for s in services] == ["Workspace", "Lighting"]
    world, light = services
    assert [n.name for n in world.children] == ["Map", "Camera"]
    assert light.find("Atmosphere") is not None
    clock = int(str(light.props["TimeOfDay"])[:2])  # ClockTime is not kept in files
    dark = clock < 6 or clock > 18
    assert dark == (theme in ("haunted", "neon"))


@pytest.mark.parametrize("asked", [{}, {"places": 2, "density": 0}, {"places": 12, "slots": 12}])
def test_a_place_opens_where_one_sees_the_whole_land(asked: dict[str, Any]) -> None:
    plan = plan_map(Wish(theme="meadow", **asked))
    world = place(plan, "Map")[0]
    camera = next(n for n in world.children if n.kind == "Camera")
    assert world.props["CurrentCamera"] == Value("Ref", (camera.id,))
    eye, turn = np.split(np.array(numbers(camera, "CFrame")), [3])
    turn = turn.reshape(3, 3)  # its columns are to the right, up, and back
    assert np.isclose(np.linalg.det(turn), 1) and turn[1][0] == 0 < turn[1][1]
    x0, z0, x1, z1 = plan.floor
    x, y, back = ((np.array([(x, 0, z) for x in (x0, x1) for z in (z0, z1)]) - eye) @ turn).T
    assert (back < 0).all()
    half = math.tan(math.radians(70 / 2))  # what Studio shows from the middle to the top
    assert np.abs(y / back).max() < half and half < np.abs(x / back).max() < 1.5 * half


@pytest.mark.parametrize("asked", [{}, {"places": 2, "slots": 4}, {"places": 12, "slots": 12}])
def test_an_obby_opens_where_one_sees_the_goal_too(asked: dict[str, Any]) -> None:
    plan = plan_map(Wish(game="obby", theme="meadow", density=0, **asked))
    camera = next(n for n in place(plan, "Map")[0].children if n.kind == "Camera")
    eye, turn = np.split(np.array(numbers(camera, "CFrame")), [3])
    x0, z0, x1, z1 = plan.floor
    spots = [*(p.at for p in plan.places), *((x, 0, z) for x in (x0, x1) for z in (z0, z1))]
    x, y, back = ((np.array(spots) - eye) @ turn.reshape(3, 3)).T
    assert (back < 0).all()
    fills = max(np.abs(x / back).max() / 1.35, np.abs(y / back).max() / 0.95)
    assert 0.9 < fills / math.tan(math.radians(70 / 2)) < 1  # all of it, and not from afar


def test_the_file_is_small_enough_to_open() -> None:
    for theme in ("dragon", "snow"):
        assert len(to_xml([model(plan_map(Wish(theme=theme)), "Map")])) < 7_000_000


@pytest.mark.skipif(LUNE is None, reason="needs FORGE_TEST_LUNE")
def test_another_program_opens_the_place(tmp_path: Path, plan: Plan) -> None:
    file = tmp_path / "steal.rbxlx"
    file.write_text(to_xml(place(plan, "Map")), encoding="utf-8")
    wanted = {
        ("Workspace.Map", "@Game"): "steal",
        ("Workspace.Map.Bases.Base2", "@PlotId"): "2",
        ("Workspace.Map.Bases.Base2.Gate", "@tags"): "BaseGate",
        ("Workspace.Map.Bases.Base2.Slot3.Collect", "Material"): "Enum.Material.Neon",
        ("Workspace.Map.Bases.Base2.Slot3.Collect", "Size"): "6, 0.5, 2.8",
        ("Workspace.Map.Bases.Base2.Sign.Board.SurfaceGui.TextLabel", "Text"): "BASE 2",
        ("Workspace.Map.Bases.Base2.Sign.Board.SurfaceGui", "SizingMode"): "Enum.SurfaceGuiSizingMode.PixelsPerStud",
        ("Workspace.Map.Places.Base2Slot3", "@Kind"): "slot",
        ("Workspace.Map.Places.Base2Slot3", "Transparency"): "1",
        ("Workspace.Map.Places.Spawn", "Neutral"): "true",
        ("Lighting", "TimeOfDay"): "17:36:00",
        ("Workspace", "CurrentCamera"): "Camera",
    }  # fmt: skip
    reader = Path(__file__).parents[1] / "luau/read_place.luau"
    command = [str(LUNE), "run", str(reader), str(file), json.dumps(list(wanted))]
    done = subprocess.run(command, capture_output=True, encoding="utf-8", timeout=60, check=False)
    assert done.returncode == 0, done.stderr
    assert dict(zip(wanted, json.loads(done.stdout), strict=True)) == wanted


def test_the_tool_names_the_tags_that_scripts_find() -> None:
    """What an agent reads there it writes into its scripts."""
    what = next(t.description for t in all_tools() if t.name == "forge_create_game_map")
    told = {game: set(re.findall(r"[A-Z]\w+", names)) for names, game in re.findall(r"((?:[A-Z]\w+(?:, | and |))+) \((\w+)\)", what)}  # fmt: skip
    everywhere = set(re.findall(r"[A-Z]\w+", what.split("(lane), and ")[1].split(" everywhere")[0]))  # fmt: skip
    assert tuple(told) == GAMES and len(everywhere) == 3
    for game in GAMES:
        plan = plan_map(Wish(game=game, theme="meadow", places=12 if game == "obby" else 4))
        assert told[game] | everywhere <= {tag for thing in plan.walk() for tag in thing.tags}
