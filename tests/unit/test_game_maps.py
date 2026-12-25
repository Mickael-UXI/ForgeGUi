"""Maps for games, as plans: what is where, before Blender or Roblox make anything of it."""

from __future__ import annotations

from collections import Counter
from typing import Any, get_args

import numpy as np
import pytest

from forge_studio.maps import GAMES, THEMES, Wish, plan_map
from forge_studio.maps.kit import Kit
from forge_studio.maps.parts import block
from forge_studio.maps.themes import LOOKS
from forge_studio.models.maps import CreateGameMapInput
from forge_studio.services.game_map_service import ROOMY, wish_of
from tests.map_checks import NOTHING, Walk, fights, hanging, made, standing, stuck

EVERY = [(game, theme) for game in GAMES for theme in THEMES]


def test_a_map_to_steal_in_has_its_belt_its_bases_and_a_start() -> None:
    plan = made("steal", "dragon", places=8, slots=8)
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
    assert 500 < plan.count() < 12_000
    assert not fights(plan)
    if game == "obby":  # other tests measure its jumps, in these sizes too
        return
    assert not Walk(plan, room=1.5).lost(plan, 4)
    assert not Walk(plan, room=5).lost(plan, 8, "gate")


@pytest.mark.parametrize(("game", "theme"), EVERY)
def test_nothing_stands_in_something_else(game: str, theme: str) -> None:
    assert not stuck(made(game, theme))


@pytest.mark.parametrize(("game", "theme"), EVERY)
def test_not_even_when_the_map_is_small(game: str, theme: str) -> None:
    """What one sees behind a map comes forward onto it, in each land in another way."""
    assert not stuck(plan_map(Wish(game=game, theme=theme, roomy=ROOMY["compact"])))


@pytest.mark.parametrize("game", GAMES)
@pytest.mark.parametrize("slots", [4, 6, 9, 12])
@pytest.mark.parametrize("roomy", ROOMY.values())
def test_nor_in_any_other_size(game: str, slots: int, roomy: float) -> None:
    theme = THEMES[(slots + round(roomy * 100)) % len(THEMES)]
    wish = Wish(game=game, theme=theme, places=3 + slots % 5, slots=slots, roomy=roomy)
    assert not stuck(plan_map(wish))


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
    plan = made(game, theme)
    assert not Walk(plan, room=1.5).lost(plan, 4)


@pytest.mark.parametrize(("game", "theme"), EVERY)
def test_the_way_to_every_gate_is_ten_studs_wide(game: str, theme: str) -> None:
    if game == "obby":
        pytest.skip("it has no gates")
    plan = made(game, theme)
    assert any(p.kind == "gate" for p in plan.places)
    assert not Walk(plan, room=5).lost(plan, 8, "gate")


@pytest.mark.parametrize(("game", "theme"), EVERY)
def test_no_two_parts_fight_for_one_face(game: str, theme: str) -> None:
    found = fights(made(game, theme))
    assert not found, found[:12]


def test_two_rocks_of_one_size_in_one_place_are_pulled_apart() -> None:
    """Both of their ends lie in one plane, so moves away from each end must not cancel out."""
    kit = Kit(Wish(), LOOKS["dragon"])
    kit.put("Rocks", "Cliffs", [block(6, 9, 6, 0, 0, 0, kit.look.earth[0]), block(6, 9, 6, 2, 0, 0, kit.look.earth[1])])  # fmt: skip
    assert not fights(kit.plan((-20, -20, 20, 20)))


@pytest.mark.parametrize("seed", range(2, 14))
def test_nor_do_they_when_chance_puts_the_rocks_elsewhere(seed: int) -> None:
    wish = Wish(theme=THEMES[seed % 8], seed=seed, places=2 + seed % 11, slots=4 + seed % 9)
    found = fights(plan_map(wish))
    assert not found, found[:12]


@pytest.mark.parametrize(("game", "theme"), EVERY)
def test_the_land_stands_in_the_sea(game: str, theme: str) -> None:
    """Who turns the view in the app sees the map from behind and from the sides too."""
    if game == "obby":
        pytest.skip("its islands float")
    assert not hanging(made(game, theme))


@pytest.mark.parametrize(("game", "theme"), EVERY)
def test_a_map_is_full_but_not_too_heavy(game: str, theme: str) -> None:
    parts = [p for _, p in standing(made(game, theme))]
    assert 700 < len(parts) < 6000  # each has 12 triangles or more, and phones have to draw them
    assert len({p.paint for p in parts}) >= 14
    assert all(0.05 <= s <= 2048 for p in parts for s in p.size)


@pytest.mark.parametrize(("game", "theme"), EVERY)
def test_no_place_on_the_ground_is_bare(game: str, theme: str) -> None:
    """The furthest that one can be from everything that stands there."""
    if game == "obby":
        pytest.skip("its islands are full of what one jumps to")
    plan = made(game, theme)
    walk = Walk(plan, room=0)
    x0, z0, x1, z1 = plan.floor
    grid = np.array([(x, z) for x in np.arange(x0 + 6, x1 - 6, 6) for z in np.arange(z0 + 6, z1 - 6, 6)])  # fmt: skip
    grid = grid[[walk.height(x, z) > NOTHING for x, z in grid]]
    inside = [p for _, p in standing(plan) if x0 <= p.at[0] <= x1 and z0 <= p.at[2] <= z1]
    spots = np.array([p.at[::2] for p in inside if p.high > (h := walk.height(*p.at[::2])) + 0.9 and p.low < h + 6])  # fmt: skip
    far = np.array([np.hypot(*(spots - spot).T).min() for spot in grid])
    assert not (far >= 24).any(), grid[far >= 24][:8].tolist()


@pytest.mark.parametrize(("game", "theme"), EVERY)
def test_what_grows_stands_on_the_ground(game: str, theme: str) -> None:
    plan = made(game, theme)
    ground = [p for t, p in standing(plan) if t.folder in ("Ground", "Cliffs")]
    floors = [p for p in ground if p.straight or (p.shape == "tube" and p.turn == (0, 0, 0))]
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
        marks[theme] = [t for t in made("steal", theme).walk() if t.folder == "Landmarks"]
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
