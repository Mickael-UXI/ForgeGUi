"""What each kind of game needs of its map, besides what is true for all of them."""

from __future__ import annotations

from collections import Counter

import pytest

from forge_studio.maps import THEMES, Wish, plan_map
from forge_studio.maps.parts import Plan, Thing
from forge_studio.maps.themes import LOOKS
from tests.map_checks import Walk, fights, made, standing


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
