"""Maps for games, as plans: what is where, before Blender or Roblox make anything of it."""

from __future__ import annotations

import itertools
import math
from collections import Counter, deque
from collections.abc import Iterator
from typing import Any, get_args

import numpy as np
import pytest

from forge_studio.maps import GAMES, THEMES, Wish, plan_map
from forge_studio.maps.parts import Part, Plan, Thing
from forge_studio.models.maps import CreateGameMapInput
from forge_studio.services.game_map_service import ROOMY, wish_of

STEP = 2.0  # studs that a figure walks up without a jump
EVERY = [(game, theme) for game in GAMES for theme in THEMES]


def standing(plan: Plan) -> Iterator[tuple[Thing, Part]]:
    """Each part where it stands in the world."""
    for thing in plan.walk():
        yield from ((thing, part) for part in thing.placed())


def corners(part: Part) -> np.ndarray:
    """The outline seen from above, for a part that stands upright."""
    a, (w, _, d), (x, _, z) = math.radians(part.turn[1]), part.size, part.at
    turn = np.array([[math.cos(a), math.sin(a)], [-math.sin(a), math.cos(a)]])
    return np.array([(w, d), (-w, d), (-w, -d), (w, -d)]) / 2 @ turn.T + (x, z)


class Walk:
    """Where a figure can go, on a grid of one stud."""

    def __init__(self, plan: Plan, room: float) -> None:
        self.half = np.array([plan.width / 2, plan.depth / 2])
        self.free = np.ones((int(plan.width) + 1, int(plan.depth) + 1), bool)
        x, z = np.meshgrid(*(np.arange(n) - h for n, h in zip(self.free.shape, self.half, strict=True)), indexing="ij")  # fmt: skip
        for _, part in standing(plan):
            low, high = part.low, part.high
            if part.ghost or low >= 5 or high <= STEP:
                continue
            a = math.radians(part.turn[1])
            dx, dz = x - part.at[0], z - part.at[2]
            across = dx * math.cos(a) - dz * math.sin(a)
            along = dx * math.sin(a) + dz * math.cos(a)
            w, d = part.flat
            self.free &= ~((abs(across) < w / 2 + room) & (abs(along) < d / 2 + room))

    def cell(self, x: float, z: float) -> tuple[int, int]:
        return round(x + self.half[0]), round(z + self.half[1])

    def reached(self, x: float, z: float) -> np.ndarray:
        seen = np.zeros_like(self.free)
        start = self.cell(x, z)
        assert self.free[start], "it starts inside of something"
        seen[start], rest = True, deque([start])
        while rest:
            i, j = rest.popleft()
            for k, m in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)):
                inside = 0 <= k < seen.shape[0] and 0 <= m < seen.shape[1]
                if inside and self.free[k, m] and not seen[k, m]:
                    seen[k, m] = True
                    rest.append((k, m))
        return seen


def near(walk: Walk, seen: np.ndarray, x: float, z: float, reach: int) -> bool:
    i, j = walk.cell(x, z)
    return bool(seen[max(i - reach, 0) : i + reach + 1, max(j - reach, 0) : j + reach + 1].any())


def test_a_map_to_steal_in_has_its_belt_its_bases_and_a_start() -> None:
    plan = plan_map(Wish(game="steal", theme="dragon", places=8, slots=8))
    names = {thing.name for thing in plan.walk()}
    assert {"Belt", "BeltStart", "BeltEnd", "Spawn", "Shop", "Sell", "Rebirth"} <= names
    bases = [t for t in plan.walk() if t.folder == "Bases"]
    assert [b.name for b in bases] == [f"Base{i}" for i in range(1, 9)]
    for number, base in enumerate(bases, 1):
        assert base.attributes == {"PlotId": number, "Slots": 8}
        inside = Counter(child.name for child in base.children)
        assert all(inside[f"Slot{i}"] == 1 for i in range(1, 9))
        assert inside["Gate"] == inside["Lock"] == inside["Sign"] == 1


@pytest.mark.parametrize("places", [2, 5, 6, 8, 12])
@pytest.mark.parametrize("slots", [4, 7, 12])
def test_as_many_bases_and_slots_as_wished(places: int, slots: int) -> None:
    plan = plan_map(Wish(game="steal", places=places, slots=slots))
    bases = [t for t in plan.walk() if t.folder == "Bases"]
    assert len(bases) == places
    assert all(sum(c.name.startswith("Slot") for c in b.children) == slots for b in bases)


WISHES = [
    {"size": "compact", "places": 12, "slots": 12, "density": 1.5},
    {"size": "compact", "places": 2, "slots": 4, "density": 0},
    {"size": "large", "places": 12, "slots": 8, "density": 1.5},
    {"size": "large", "places": 5, "slots": 4, "density": 0.5},
]


@pytest.mark.parametrize("game", GAMES)
@pytest.mark.parametrize("asked", WISHES)
def test_the_ends_of_what_one_can_wish_for_still_make_a_good_map(
    game: str, asked: dict[str, Any]
) -> None:
    wish = wish_of(CreateGameMapInput.model_validate({"game": game, "theme": "jungle", **asked}))
    plan = plan_map(wish)
    assert 500 < plan.count() < 10_000
    walk = Walk(plan, room=1.5)
    spawn = plan.place("Spawn")
    seen = walk.reached(spawn.at[0], spawn.at[2])
    assert not [p.name for p in plan.places if not near(walk, seen, p.at[0], p.at[2], 4)]
    assert not [(a[0].name, b[0].name) for a, b, _ in fights(plan)]


def stuck(plan: Plan) -> list[tuple[str, str]]:
    """Things that stand in each other, such as a lamp in a shop."""
    solid = [
        (thing, [p for p in thing.placed() if p.straight and not p.ghost])
        for thing in plan.walk()
        if thing.folder in ("Square", "Props", "Bases", "Belt", "Landmarks") and not thing.backdrop
    ]
    found = []
    for (a, parts), (b, others) in itertools.combinations(solid, 2):
        for p, q in itertools.product(parts, others):
            if all(abs(p.at[n] - q.at[n]) < (p.box[n] + q.box[n]) / 2 - 0.5 for n in range(3)):
                found.append((f"{a.name}/{p.name}", f"{b.name}/{q.name}"))
                break
    return found


@pytest.mark.parametrize(("game", "theme"), EVERY)
def test_nothing_stands_in_something_else(game: str, theme: str) -> None:
    assert not stuck(plan_map(Wish(game=game, theme=theme)))


@pytest.mark.parametrize("slots", [4, 6, 9, 12])
@pytest.mark.parametrize("roomy", ROOMY.values())
def test_not_even_when_the_map_is_small(slots: int, roomy: float) -> None:
    assert not stuck(plan_map(Wish(places=3 + slots % 5, slots=slots, roomy=roomy)))


def test_what_can_be_wished_for_is_what_there_is() -> None:
    fields = CreateGameMapInput.model_fields
    assert get_args(fields["game"].annotation) == GAMES
    assert get_args(fields["theme"].annotation) == THEMES


def test_the_same_wish_gives_the_same_map_and_another_seed_only_other_plants() -> None:
    one, two, other = (plan_map(Wish(seed=s)) for s in (4, 4, 5))
    assert one.as_json() == two.as_json() != other.as_json()
    assert one.places == other.places


@pytest.mark.parametrize(("game", "theme"), EVERY)
def test_every_place_can_be_walked_to(game: str, theme: str) -> None:
    if game == "obby":
        pytest.skip("its places are jumped to; another test measures the jumps")
    plan = plan_map(Wish(game=game, theme=theme))
    walk = Walk(plan, room=1.5)
    spawn = plan.place("Spawn")
    seen = walk.reached(spawn.at[0], spawn.at[2])
    lost = [p.name for p in plan.places if not near(walk, seen, p.at[0], p.at[2], 4)]
    assert not lost


@pytest.mark.parametrize(("game", "theme"), EVERY)
def test_the_way_to_every_gate_is_ten_studs_wide(game: str, theme: str) -> None:
    if game == "obby":
        pytest.skip("it has no gates")
    plan = plan_map(Wish(game=game, theme=theme))
    walk = Walk(plan, room=5)
    spawn = plan.place("Spawn")
    seen = walk.reached(spawn.at[0], spawn.at[2])
    gates = [p for p in plan.places if p.kind == "gate"]
    assert gates
    assert not [p.name for p in gates if not near(walk, seen, p.at[0], p.at[2], 8)]


def fights(plan: Plan) -> Iterator[tuple[tuple[Thing, Part], tuple[Thing, Part], str]]:
    """Pairs of parts whose faces lie in one plane, in two colours, where one can see it. Such a
    face flickers in every engine."""
    straight = [(t, p) for t, p in standing(plan) if p.straight]
    low = np.array([[p.at[i] - p.box[i] / 2 for i in range(3)] for _, p in straight])
    high = np.array([[p.at[i] + p.box[i] / 2 for i in range(3)] for _, p in straight])
    solid = np.array([p.paint.finish != "glass" for _, p in straight])
    for axis, side in ((axis, side) for axis in range(3) for side in (-1, 1)):
        face = low if side < 0 else high
        others = [i for i in range(3) if i != axis]
        order = np.argsort(face[:, axis])
        if axis == 1 and side < 0:  # only a fish sees the island from below
            order = order[low[order, 1] > STEP]
        for here, i in enumerate(order):
            for j in order[here + 1 :]:
                if face[j, axis] - face[i, axis] > 0.012:
                    break
                a, b = np.maximum(low[i], low[j]), np.minimum(high[i], high[j])
                if straight[i][1].paint == straight[j][1].paint or not (b - a)[others].min() > 0.1:
                    continue
                spots = a + (b - a) * np.array(np.meshgrid(*[(0.1, 0.5, 0.9)] * 3)).T.reshape(-1, 3)
                spots[:, axis] = face[i, axis] + side * 0.05  # just before it: is it covered there?
                inside = (low[solid] < spots[:, None]) & (spots[:, None] < high[solid])
                if not inside.all(axis=2).any(axis=1).all():
                    yield straight[i], straight[j], ("-" if side < 0 else "+") + "xyz"[axis]


@pytest.mark.parametrize(("game", "theme"), EVERY)
def test_no_two_colours_fight_for_one_face(game: str, theme: str) -> None:
    found = [
        (f"{a.name}/{p.name}{p.size}", f"{b.name}/{q.name}{q.size}", where)
        for (a, p), (b, q), where in fights(plan_map(Wish(game=game, theme=theme)))
    ]
    assert not found, found[:12]


@pytest.mark.parametrize("seed", range(2, 14))
def test_nor_do_they_when_chance_puts_the_rocks_elsewhere(seed: int) -> None:
    wish = Wish(theme=THEMES[seed % 8], seed=seed, places=2 + seed % 11, slots=4 + seed % 9)
    found = [
        (f"{a.name}/{p.name}{p.size}", f"{b.name}/{q.name}{q.size}", where)
        for (a, p), (b, q), where in fights(plan_map(wish))
    ]
    assert not found, found[:12]


@pytest.mark.parametrize(("game", "theme"), EVERY)
def test_a_map_is_full_but_not_too_heavy(game: str, theme: str) -> None:
    plan = plan_map(Wish(game=game, theme=theme))
    parts = [p for _, p in standing(plan)]
    assert 700 < len(parts) < 6000  # each has 12 triangles or more, and phones have to draw them
    assert len({p.paint for p in parts}) >= 14
    assert all(0.05 <= s <= 2048 for p in parts for s in p.size)


@pytest.mark.parametrize("theme", THEMES)
def test_no_place_on_the_ground_is_bare(theme: str) -> None:
    """The furthest that one can be from everything that stands there."""
    plan = plan_map(Wish(game="steal", theme=theme))
    x0, z0, x1, z1 = plan.floor
    spots = np.array([p.at[::2] for _, p in standing(plan) if p.high > 0.9 and p.low < 6])
    for x in np.arange(x0 + 6, x1 - 6, 6):
        for z in np.arange(z0 + 6, z1 - 6, 6):
            assert np.hypot(*(spots - (x, z)).T).min() < 24, (x, z)


@pytest.mark.parametrize(("game", "theme"), EVERY)
def test_what_grows_stands_on_the_ground(game: str, theme: str) -> None:
    plan = plan_map(Wish(game=game, theme=theme))
    floors = [p for t, p in standing(plan) if t.folder in ("Ground", "Cliffs") and p.straight]
    x = np.array([[p.at[0] - p.box[0] / 2, p.at[0] + p.box[0] / 2] for p in floors])
    z = np.array([[p.at[2] - p.box[2] / 2, p.at[2] + p.box[2] / 2] for p in floors])
    top = np.array([p.high for p in floors])
    for thing in plan.walk():
        if thing.folder != "Plants":
            continue
        px, py, pz = thing.at
        under = (x[:, 0] <= px) & (px <= x[:, 1]) & (z[:, 0] <= pz) & (pz <= z[:, 1])
        assert under.any(), thing.name
        assert abs(top[under] - py).min() < 0.5, (thing.name, thing.at)


def test_each_theme_has_a_landmark_of_its_own() -> None:
    marks = {}
    for theme in THEMES:
        plan = plan_map(Wish(game="steal", theme=theme))
        marks[theme] = [t for t in plan.walk() if t.folder == "Landmarks"]
        assert marks[theme], theme
    shapes = {t: tuple(p.shape + str(p.size) for m in ms for p in m.parts) for t, ms in marks.items()}  # fmt: skip
    assert len(set(shapes.values())) == len(THEMES)


def test_the_signs_speak_the_language_of_the_wish() -> None:
    def signs(language: str) -> set[str]:
        plan = plan_map(Wish(game="steal", language=language, title="Steal a Dragon"))
        return {p.text for _, p in standing(plan) if p.text}

    english, portuguese = signs("en"), signs("pt")
    assert {"SHOP", "SELL"} <= english and {"LOJA", "VENDER"} <= portuguese
    assert "STEAL A DRAGON" in english & portuguese
