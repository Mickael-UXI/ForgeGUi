"""What each kind of game needs of its map, besides what is true for all of them."""

from __future__ import annotations

import itertools
from collections import Counter

import pytest

from forge_studio.maps import THEMES, Wish, plan_map
from forge_studio.maps.parts import Part, Plan, Thing, Vec, turned
from forge_studio.maps.themes import LOOKS
from tests.map_checks import Walk, fights, made, meet, standing


def tagged(plan: Plan, tag: str) -> list[Thing]:
    return [thing for thing in plan.walk() if tag in thing.tags]


def ground(plan: Plan, x: float, z: float) -> str:
    """The colour of the floor under a place."""
    floors = [
        p for t, p in standing(plan)
        if t.folder == "Ground" and p.name == "Floor" and p.straight
        and abs(p.at[0] - x) < p.box[0] / 2 and abs(p.at[2] - z) < p.box[2] / 2
    ]  # fmt: skip
    return max(floors, key=lambda p: p.high).paint.color


# --- simulator ------------------------------------------------------------------------------------


def test_a_simulator_opens_zone_by_zone() -> None:
    """The gates are the only way on, so nobody gets into a zone that is not theirs yet."""
    plan = made("simulator", "meadow")
    assert {"Spawn", "Shop", "Sell", "Rebirth", "Title"} <= {t.name for t in plan.walk()}
    gates = tagged(plan, "ZoneGate")
    assert {g.attributes["Zone"] for g in gates} == {1, 2, 3, 4, 5}
    assert all(p.ghost for g in gates for p in g.parts)  # scripts decide for whom it is closed
    for mine in range(6):
        walk = Walk(plan, 1.5, {g.name for g in gates if int(g.attributes["Zone"]) > mine})
        seen = walk.reached(plan.place("Spawn"))
        zones = [p for p in plan.places if p.kind == "zone"]
        assert [z.name for z in zones if walk.near(seen, z, 3)] == [f"Zone{i + 1}" for i in range(mine)]  # fmt: skip


@pytest.mark.parametrize("places", [2, 3, 4, 7, 12])
def test_a_simulator_has_as_many_zones_as_wished(places: int) -> None:
    plan = plan_map(Wish(game="simulator", theme="snow", places=places, slots=6))
    kinds = Counter(p.kind for p in plan.places)
    assert kinds["zone"] == places and kinds["heap"] == 6 * places
    for zone in range(1, places + 1):
        assert any(t.attributes.get("Zone") == zone for t in tagged(plan, "EggStand"))
        assert sum(t.attributes.get("Zone") == zone for t in tagged(plan, "Breakable")) == 6
    assert not Walk(plan, 1.5).lost(plan, 4)


def test_every_zone_of_a_simulator_is_another_land() -> None:
    plan = made("simulator", "candy")
    spots = [plan.place("Spawn"), *(p for p in plan.places if p.kind == "zone")]
    grounds = [ground(plan, p.at[0], p.at[2]) for p in spots]
    assert len(set(grounds)) == 6
    assert grounds[0] in {p.color for p in LOOKS["candy"].ground}


def test_the_lands_of_a_simulator_can_be_chosen() -> None:
    plan = plan_map(Wish(game="simulator", theme="neon", zones=("snow", "dragon", "snow")))
    zones = [p for p in plan.places if p.kind == "zone"]
    looks = [{t for t in THEMES if ground(plan, z.at[0], z.at[2]) in {p.color for p in LOOKS[t].ground}} for z in zones]  # fmt: skip
    assert looks == [{"snow"}, {"dragon"}, {"snow"}]


def test_a_simulator_climbs() -> None:
    plan = made("simulator", "jungle")
    heights = [p.at[1] for p in plan.places if p.kind == "zone"]
    assert max(heights) - min(heights) >= 10
    assert plan.place("Spawn").at[1] < 3


@pytest.mark.parametrize("places", [2, 3, 4, 5, 6, 9, 12])
def test_nothing_stands_before_a_ramp(places: int) -> None:
    plan = plan_map(Wish(game="simulator", theme="haunted", places=places))
    ramps = [p for t, p in standing(plan) if p.name == "Ramp"]
    assert ramps
    solid = [(t, p) for t, p in standing(plan) if t.folder not in ("Ground", "Plants") and not p.ghost]  # fmt: skip
    for ramp in ramps:
        wide, _, long = ramp.size
        for thing, part in solid:
            beside = abs(part.at[0] - ramp.at[0]) - part.flat[0] / 2 > wide / 2 - 1
            beyond = abs(part.at[2] - ramp.at[2]) - part.flat[1] / 2 > long / 2 + 9
            above = part.low > ramp.high + 5 or part.high < ramp.low + 0.6
            assert beside or beyond or above, (thing.name, part.name, part.at)


@pytest.mark.parametrize("places", [2, 3, 4, 8])
def test_no_two_parts_of_a_simulator_share_a_face(places: int) -> None:
    """With other numbers of zones the ways cross in other places."""
    found = fights(plan_map(Wish(game="simulator", theme="haunted", places=places)))
    assert not found, found[:12]


# --- tycoon ---------------------------------------------------------------------------------------


def at_home(plot: Thing, part: Part) -> Vec:
    """Where a part of a plot stands when the plot is not turned: its gate at z 0, looking to -z."""
    x, y, z = (a - b for a, b in zip(part.at, plot.at, strict=True))
    return turned((x, y, z), -plot.yaw % 360)


def named(plot: Thing, name: str) -> list[Vec]:
    return [at_home(plot, p) for t in plot.walk() for p in t.placed() if p.name == name]


@pytest.mark.parametrize("places", [2, 3, 4, 5, 6, 7, 8, 12])
def test_a_tycoon_has_a_plot_for_everybody_that_looks_at_the_square(places: int) -> None:
    plan = plan_map(Wish(game="tycoon", places=places))
    plots = tagged(plan, "Plot")
    assert [(p.name, p.attributes["PlotId"]) for p in plots] == [(f"Plot{i}", i) for i in range(1, places + 1)]  # fmt: skip
    grounds = [next(p for p in plot.placed() if p.name == "Plinth") for plot in plots]
    assert not any(meet(p, q) for p, q in itertools.combinations(grounds, 2))
    start = plan.place("Spawn").at
    for plot in plots:
        x, _, z = turned((0.0, 0.0, -1.0), plot.yaw)
        ahead = -(plot.at[0] * x + plot.at[2] * z)  # where what it looks at is nearest to the prize
        assert ahead > 40
        assert abs(plot.at[0] + ahead * x) < 1
        assert -1 < plot.at[2] + ahead * z < start[2] + 30  # not behind who starts
    assert (
        len({sign.text for t in plan.walk() for sign in t.parts if t.name == "Sign" and sign.text})
        == places
    )


@pytest.mark.parametrize("slots", [4, 7, 8, 12])
def test_what_falls_from_a_dropper_comes_to_the_till(slots: int) -> None:
    plan = plan_map(Wish(game="tycoon", places=5, slots=slots))
    for plot in tagged(plan, "Plot"):
        belt = next(p for t in plot.walk() for p in t.placed() if p.name == "Carpet")
        x, top, z = at_home(plot, belt)
        wide, high, long = belt.size
        nozzles = named(plot, "Nozzle")
        assert nozzles
        for a, b, c in nozzles:
            assert abs(a - x) < wide / 2 - 1 and abs(c - z) < long / 2 - 1 and b > top + high / 2 + 2  # fmt: skip
        till = named(plot, "Till")[0]
        assert abs(till[0] - x) < 1 and -4 < z - long / 2 - till[2] < 4  # it ends there
        assert named(plot, "Upgrade")[0][2] < min(c for _, _, c in nozzles)  # it passes all of them


@pytest.mark.parametrize("slots", [4, 7, 8, 12])
def test_a_plot_tells_what_one_buys_and_in_which_order(slots: int) -> None:
    plan = plan_map(Wish(game="tycoon", slots=slots))
    for plot in tagged(plan, "Plot"):
        built = sorted((t for t in plot.children if "Machine" in t.tags), key=lambda t: t.attributes["Order"])  # fmt: skip
        assert [t.attributes["Order"] for t in built] == list(range(1, slots + 1))
        assert len({t.name for t in built}) == slots
        assert built[0].attributes["Kind"] == "Dropper"  # nothing else earns anything at first
        pads = [t for t in plot.children if "BuyPad" in t.tags]
        assert [(p.name, p.attributes["Buys"]) for p in pads] == [(f"Pad{i}", t.name) for i, t in enumerate(built, 1)]  # fmt: skip
        for pad, machine in zip(pads, built, strict=True):
            assert (pad.at[0] - machine.at[0]) ** 2 + (pad.at[2] - machine.at[2]) ** 2 < 17**2
        number = plot.attributes["PlotId"]
        spots = {p.name: p.kind for p in plan.places if p.name.startswith(f"Plot{number}P")}
        assert spots == {f"Plot{number}Pad{i}": "slot" for i in range(1, slots + 1)}
        assert plan.place(f"Plot{number}Cash").kind == "cash"


@pytest.mark.parametrize("slots", [4, 5, 8, 11, 12])
def test_no_machine_stands_in_another_or_on_a_pad(slots: int) -> None:
    plan = plan_map(Wish(game="tycoon", places=3, slots=slots))
    for plot in tagged(plan, "Plot"):
        solid = [(t, [p for p in t.placed() if not p.ghost and not (p.turn[0] or p.turn[2])]) for t in plot.children]  # fmt: skip
        for (a, parts), (b, others) in itertools.combinations(solid, 2):
            if {a.name, b.name} == {"Belt", "Till"}:  # it ends in there
                continue
            found = [(p, q) for p, q in itertools.product(parts, others) if meet(p, q)]
            assert not found, (a.name, b.name, found[0])


@pytest.mark.parametrize("places", [2, 3, 5, 7])
def test_no_two_parts_of_a_tycoon_share_a_face(places: int) -> None:
    found = fights(plan_map(Wish(game="tycoon", theme="candy", places=places, slots=12)))
    assert not found, found[:12]
