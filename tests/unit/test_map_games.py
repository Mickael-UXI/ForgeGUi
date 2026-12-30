"""What each kind of game needs of its map, besides what is true for all of them."""

from __future__ import annotations

import itertools
from collections import Counter
from typing import Any

import pytest

from forge_studio.maps import THEMES, Wish, plan_map
from forge_studio.maps.builds import LASER
from forge_studio.maps.parts import Paint, Part, Place, Plan, Thing, Vec, block, turned
from forge_studio.maps.themes import LOOKS
from tests.map_checks import JUMP, Leaps, Walk, fights, made, meet, standing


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


# --- obby -----------------------------------------------------------------------------------------


def pads(*tops: tuple[float, float, float], walls: tuple[Part, ...] = ()) -> Plan:
    """Pads of 4 by 4 studs with their tops at x, y, z, and what stands between them."""
    paint = Paint("#808080")
    parts = [block(4, 1, 4, x, y - 1, z, paint) for x, y, z in tops]
    things = [Thing("Course", "Stages", [*parts, *walls])]
    spots = [Place(f"Pad{i}", "checkpoint", top) for i, top in enumerate(tops, 1)]
    return Plan("obby", "dragon", "day", things, spots, (-40, -40, 40, 40))


def test_the_test_of_jumps_knows_how_far_a_figure_jumps() -> None:
    """Pads of 4 studs, so the way over the gap is 4 less than from middle to middle."""

    def ways(plan: Plan) -> tuple[bool, ...]:
        leaps = Leaps(plan)
        first, second = plan.places[:2]
        return leaps.at(second) in leaps.jumps(first), leaps.at(first) in leaps.jumps(second)

    assert ways(pads((0, 0, 0), (12, 0, 0))) == (True, True)
    assert ways(pads((0, 0, 0), (14, 0, 0))) == (False, False)
    assert ways(pads((0, 0, 0), (8, 6, 0))) == (True, True)
    assert ways(pads((0, 0, 0), (6, 8, 0))) == (False, True)  # too high, but one can fall
    wall = block(1, 20, 30, 5, -4, 0, Paint("#101010"))
    assert ways(pads((0, 0, 0), (10, 0, 0), walls=(wall,))) == (False, False)


def stops(plan: Plan) -> list[Place]:
    """Where the stages of an obby begin, and where the last one ends."""
    return [*(p for p in plan.places if p.kind == "checkpoint"), plan.place("Goal")]


@pytest.mark.parametrize("places", [2, 3, 4, 7, 10, 12])
def test_an_obby_has_as_many_stages_as_wished_and_no_two_alike(places: int) -> None:
    plan = plan_map(Wish(game="obby", theme="meadow", places=places, slots=5))
    numbers = list(range(1, places + 1))
    assert [t.attributes["Stage"] for t in tagged(plan, "Checkpoint")] == numbers
    assert [t.attributes["Stage"] for t in tagged(plan, "Stage")] == numbers
    assert [s.name for s in stops(plan)] == [*(f"Checkpoint{i}" for i in numbers), "Goal"]
    assert len({t.attributes["Kind"] for t in tagged(plan, "Stage")}) == places
    assert {"Spawn", "Shop", "Title", "Goal"} <= {t.name for t in plan.walk()}


COURSES = [
    {}, {"places": 12, "slots": 12}, {"places": 12, "slots": 4, "roomy": 0.8}, {"places": 11, "slots": 7, "roomy": 1.35},
    {"places": 2, "slots": 4}, {"places": 3, "slots": 9, "roomy": 0.8}, {"places": 7, "slots": 12, "roomy": 1.35},
    {"places": 12, "slots": 5}, {"places": 12, "slots": 10, "roomy": 0.8}, {"places": 9, "slots": 6, "roomy": 1.35},
]  # fmt: skip


@pytest.mark.parametrize("wish", COURSES)
def test_every_jump_of_an_obby_can_be_done(wish: dict[str, Any]) -> None:
    plan = plan_map(Wish(game="obby", theme="candy", **wish))
    leaps = Leaps(plan, ease=0.92)
    for here, there in itertools.pairwise(stops(plan)):
        assert leaps.jumps(here).get(leaps.at(there)) == wish.get("slots", 8), here.name
    start = leaps.jumps(plan.place("Spawn"))
    assert {leaps.at(p) for p in plan.places} <= set(start)
    assert start[leaps.at(stops(plan)[0])] == 0  # one walks to the first of them


@pytest.mark.parametrize("wish", COURSES)
def test_no_jump_and_no_stage_of_an_obby_can_be_left_out(wish: dict[str, Any]) -> None:
    plan = plan_map(Wish(game="obby", theme="candy", **wish))
    leaps, spots = Leaps(plan, ease=1.12), stops(plan)
    for here, there in itertools.pairwise(spots):
        assert leaps.jumps(here).get(leaps.at(there)) == wish.get("slots", 8), here.name
    for i, spot in enumerate(spots[1:-1], 1):  # the first one lies where one begins
        seen = leaps.jumps(plan.place("Spawn"), closed={leaps.at(spot)})
        assert not {leaps.at(s) for s in spots[i + 1 :]} & set(seen), spot.name


@pytest.mark.parametrize("seed", range(45, 53))
def test_no_ledge_sticks_out_at_a_corner_of_an_island(seed: int) -> None:
    """One would jump to it, and leave out the last thing of a stage."""
    wish = Wish(game="obby", theme="neon", places=9, slots=4, roomy=0.8, density=0, seed=seed)
    things = {thing.name: thing for thing in plan_map(wish).walk()}
    lands = {
        "Edge" + n[4:]: t
        for n, t in things.items()
        if n.startswith("Isle") and t.folder == "Ground"
    }
    assert len(lands) > 9
    for name, isle in lands.items():
        floor = next(p for p in isle.placed() if p.name == "Floor")
        for i in (0, 2):
            out = max(abs(p.at[i] - floor.at[i]) + p.box[i] / 2 for p in things[name].placed())
            assert out - floor.box[i] / 2 < 4.6, (name, "xyz"[i])
    start = next(p for p in things["Floor"].placed() if p.name == "Floor")
    ledges = [p for p in things["EdgeStart"].placed() if p.name == "Ledge"]
    right = max(p.at[0] + p.box[0] / 2 for p in ledges)
    assert right - start.at[0] - start.box[0] / 2 < 5.3


@pytest.mark.parametrize("theme", THEMES)
def test_an_obby_climbs_to_its_goal(theme: str) -> None:
    heights = [s.at[1] for s in stops(made("obby", theme))]
    assert heights == sorted(heights) and heights[0] < 6
    assert 55 < heights[-1] < 110


def test_what_kills_in_an_obby_shines_red_and_nothing_else_does() -> None:
    plan = made("obby", "dragon")
    red = LASER.color
    deadly = [p for t in tagged(plan, "Kill") for p in t.parts]
    assert deadly and all(p.paint.color == red for p in deadly)
    others = [p for t in plan.walk() if "Kill" not in t.tags for p in t.parts]
    assert not [p for p in others if p.paint.color == red]


def test_scripts_know_what_moves_in_an_obby_and_how() -> None:
    plan = plan_map(Wish(game="obby", places=12))
    for mover in tagged(plan, "Mover"):
        way = [float(mover.attributes[f"Move{axis}"]) for axis in "XYZ"]
        assert way[0] == way[1] == 0 and 3 <= abs(way[2]) <= 8  # across the way, not along it
        assert 2 <= float(mover.attributes["Seconds"]) <= 8
    assert {t.attributes["Speed"] for t in tagged(plan, "Spinner")} <= {-90, 90}
    assert all(t.attributes["Seconds"] < t.attributes["Back"] for t in tagged(plan, "Vanish"))
    assert all(tagged(plan, tag) for tag in ("Mover", "Spinner", "Vanish"))


def test_what_moves_in_an_obby_has_its_origin_in_itself() -> None:
    """In Blender one turns and moves an object around its origin."""
    plan = plan_map(Wish(game="obby", places=12, roomy=0.8))
    moving = [t for tag in ("Mover", "Spinner", "Vanish") for t in tagged(plan, tag)]
    for thing in moving:
        middle = next(p.at for p in thing.placed())
        assert abs(middle[0] - thing.at[0]) + abs(middle[2] - thing.at[2]) < 0.1, thing.name


def test_the_name_and_the_number_of_a_stage_can_be_read() -> None:
    plan = plan_map(Wish(game="obby", places=5, language="pt", title="Torre do Dragão"))
    texts = Counter(p.text for _, p in standing(plan) if p.text)
    assert {"TORRE DO DRAGÃO", "LOJA", "CHEGADA", "MAIS RÁPIDOS"} <= set(texts)
    assert all(texts[str(number)] for number in range(1, 6))


# --- arena ----------------------------------------------------------------------------------------

FIGHTS = [
    {}, {"places": 2, "slots": 4, "roomy": 0.8}, {"places": 4, "slots": 12, "roomy": 0.8}, {"places": 5, "slots": 7},
    {"places": 7, "slots": 9, "roomy": 1.35}, {"places": 8, "slots": 6}, {"places": 12, "slots": 12, "roomy": 0.8},
    {"places": 12, "slots": 12, "roomy": 1.35},
]  # fmt: skip


@pytest.mark.parametrize("wish", FIGHTS)
def test_an_arena_has_two_castles_and_as_many_zones_and_covers_as_wished(wish: dict[str, Any]) -> None:  # fmt: skip
    plan = plan_map(Wish(game="arena", theme="meadow", **wish))
    zones = wish.get("places", 3)
    assert [t.attributes["Team"] for t in tagged(plan, "Castle")] == ["Red", "Blue"]
    assert [t.attributes["Team"] for t in tagged(plan, "Flag")] == ["Red", "Blue"]
    assert [t.attributes["Team"] for t in tagged(plan, "TeamDoor")] == ["Red", "Blue"]
    assert [t.attributes["Zone"] for t in tagged(plan, "CaptureZone")] == list(range(1, zones + 1))
    assert len(tagged(plan, "Cover")) == 2 * wish.get("slots", 8)
    kinds = Counter(p.kind for p in plan.places)
    assert (kinds["zone"], kinds["team"], kinds["gate"], kinds["spawn"]) == (zones, 2, 2, 1)
    assert {"Spawn", "Shop", "Title", "Scoreboard"} <= {t.name for t in plan.walk()}


@pytest.mark.parametrize("wish", FIGHTS)
def test_both_teams_of_an_arena_have_the_same_field(wish: dict[str, Any]) -> None:
    """Who stands in one castle finds the field as the others find it from theirs."""
    plan = plan_map(Wish(game="arena", theme="candy", **wish))
    red, blue = (plan.place(name).at for name in ("RedSpawn", "BlueSpawn"))
    assert red[0] == pytest.approx(-blue[0]) and red[2] == pytest.approx(-blue[2])
    zones = {(round(p.at[0], 2), round(p.at[2], 2)) for p in plan.places if p.kind == "zone"}
    assert zones == {(round(-x, 2) + 0, round(-z, 2) + 0) for x, z in zones}
    wide = max(abs(z) for _, z in zones) + 10
    inside = {
        (*(round(v, 2) + 0 for v in p.at), *(round(v, 2) for v in p.size), round(p.turn[1]) % 180)
        for t, p in standing(plan)
        if t.folder not in ("Landmarks", "Sky") and not p.ghost and p.high > 0.9
        and abs(p.at[0]) < blue[0] + 22 and abs(p.at[2]) < wide
    }  # fmt: skip
    turned_round = {(round(-x, 2) + 0, y, round(-z, 2) + 0, *more) for x, y, z, *more in inside}
    assert len(inside) > 300 and inside == turned_round


@pytest.mark.parametrize("wish", FIGHTS)
def test_nobody_gets_from_the_lobby_into_a_match_that_has_begun(wish: dict[str, Any]) -> None:
    plan = plan_map(Wish(game="arena", theme="desert", **wish))
    doors = {t.name: t.attributes["Team"] for t in tagged(plan, "TeamDoor")}
    inside = [p for p in plan.places if p.kind in ("zone", "team")]
    walk = Walk(plan, 1.5, doors)
    seen = walk.reached(plan.place("Spawn"))
    assert not [p.name for p in inside if walk.near(seen, p, 3)]
    assert walk.near(seen, plan.place("Shop"), 3)
    for shut in doors:  # either of them leads to the field
        walk = Walk(plan, 1.5, {shut})
        seen = walk.reached(plan.place("Spawn"))
        assert all(walk.near(seen, p, 3) for p in inside)
    lobby = plan.place("Spawn").at[1]
    assert lobby > JUMP + 1  # nor does one jump up into it
    panes = [p for t in plan.walk() if t.name == "Lookout" for p in t.placed() if p.paint.finish == "glass"]  # fmt: skip
    assert panes and all(p.high > lobby + JUMP and not p.ghost for p in panes)


@pytest.mark.parametrize("theme", THEMES)
def test_nobody_shoots_from_one_castle_into_the_other(theme: str) -> None:
    plan = made("arena", theme)
    solid = [p for t, p in standing(plan) if t.folder in ("Ground", "Cliffs", "Field") and p.shape == "block"]  # fmt: skip
    eyes = [[(p.at[0], 5.0, p.at[2] + aside) for aside in (-6, 0, 6)] for p in plan.places if p.kind == "team"]  # fmt: skip
    for a, b in itertools.product(*eyes):
        points = [tuple(q + (r - q) * i / 400 for q, r in zip(a, b, strict=True)) for i in range(1, 400)]  # fmt: skip
        assert any(all(abs(v - m) < w / 2 for v, m, w in zip(at, p.at, p.box, strict=True)) for p in solid if p.straight for at in points)  # fmt: skip


@pytest.mark.parametrize("wish", FIGHTS)
def test_a_zone_to_capture_is_flat_and_free(wish: dict[str, Any]) -> None:
    plan = plan_map(Wish(game="arena", theme="neon", **wish))
    walk = Walk(plan, 0)
    for zone in (p for p in plan.places if p.kind == "zone"):
        around = [(zone.at[0] + x, zone.at[2] + z) for x in range(-6, 7, 2) for z in range(-6, 7, 2) if x * x + z * z < 37]  # fmt: skip
        assert all(walk.free[walk.cell(x, z)] for x, z in around), zone.name
        heights = [walk.height(x, z) for x, z in around]
        assert max(heights) - min(heights) < 0.7


@pytest.mark.parametrize("places", [2, 4, 7, 12])
def test_no_two_parts_of_an_arena_share_a_face(places: int) -> None:
    found = fights(plan_map(Wish(game="arena", theme="haunted", places=places, slots=11)))
    assert not found, found[:12]


def test_the_signs_of_an_arena_can_be_read() -> None:
    plan = plan_map(Wish(game="arena", places=4, language="pt", title="Batalha dos Dragões"))
    texts = {p.text for _, p in standing(plan) if p.text}
    assert {"BATALHA DOS DRAGÕES", "LOJA", "VERMELHO", "AZUL", "A", "B", "C", "D"} <= texts


# --- lane -----------------------------------------------------------------------------------------

# The lands of the user's pictures: meadow, blossom, desert, jade, canyon and neon night.
LANDS = ("meadow", "blossom", "desert", "jade", "canyon", "neon")


def zones(plan: Plan) -> list[Place]:
    return [p for p in plan.places if p.kind == "zone"]


def land(plan: Plan, x: float, z: float) -> set[str]:
    return {t for t in THEMES if ground(plan, x, z) in {p.color for p in LOOKS[t].ground}}


def test_a_lane_runs_through_one_land_after_another() -> None:
    plan = made("lane", "meadow")
    assert [z.name for z in zones(plan)] == [f"Zone{i}" for i in range(1, 7)]
    assert [land(plan, 0, z.at[2]) for z in zones(plan)] == [{t} for t in LANDS]
    ways = [p.at[2] for p in (plan.place("Spawn"), *zones(plan), plan.place("Finish"))]
    assert ways == sorted(ways, reverse=True), "one runs from the front to the back"
    assert not Walk(plan, 1.5).lost(plan, 4)


def test_the_lands_of_a_lane_can_be_chosen_and_counted() -> None:
    plan = plan_map(Wish(game="lane", theme="neon", zones=("desert", "snow")))
    assert [land(plan, 0, z.at[2]) for z in zones(plan)] == [{"desert"}, {"snow"}]
    three = plan_map(Wish(game="lane", theme="desert", places=3))
    assert [land(three, 0, z.at[2]) for z in zones(three)] == [{"desert"}, {"meadow"}, {"blossom"}]


def test_a_lane_is_a_checkered_way_between_two_steps_of_cliffs() -> None:
    plan = made("lane", "meadow")
    walk = Walk(plan, 0, floors=("Cliffs",))
    for zone in zones(plan):
        z = zone.at[2]
        # A land with a river has water on the left, up to -17.
        tones = {ground(plan, x, z + dz) for x in range(-15, 25, 3) for dz in range(0, 24, 3)}
        assert len(tones) >= 2, "two tones side by side"
        for side in (-1, 1):
            step, higher = walk.height(side * 42, z), walk.height(side * 66, z)
            assert 14 <= step <= 22 and 24 <= higher <= 38, (zone.name, side, step, higher)


def test_nothing_blocks_the_run_of_a_lane() -> None:
    plan = made("lane", "meadow")
    half = 24.0
    end, start = plan.place("Finish").at[2], plan.place("Zone1").at[2]
    blocking = [
        (t.name, p.name) for t, p in standing(plan)
        if not p.ghost and t.folder != "Ground" and end + 4 < p.at[2] < start and abs(p.at[0]) < half
        and p.low < 5 and p.high > 2
    ]  # fmt: skip
    assert not blocking, blocking[:8]


def test_a_lane_has_its_bunting_posts_lines_clouds_and_mountains() -> None:
    plan = made("lane", "meadow")
    names = Counter(t.name for t in plan.walk())
    assert names["Bunting"] == len(zones(plan)) + 1, "before every land and at the end"
    assert names["Post"] >= 2 * len(zones(plan)) and names["Line"] >= len(zones(plan))
    assert names["Cloud"] >= 6 and names["Peak"] >= 2 * len(zones(plan))
    assert all(t.backdrop for t in plan.walk() if t.name in ("Cloud", "Peak"))


def test_a_lane_has_a_lobby_to_buy_and_sell_in_and_places_along_the_way() -> None:
    plan = made("lane", "meadow", slots=5)
    names = {t.name for t in plan.walk()}
    assert {"Spawn", "Shop", "Sell", "Farm", "Title", "Trophy"} <= names
    slots = [p for p in plan.places if p.kind == "slot"]
    assert len(slots) == 5 * len(zones(plan)) and {"Zone1Slot1", "Zone6Slot5"} <= {
        p.name for p in slots
    }
    assert {p.name for p in plan.places if p.kind == "gate"} == {f"Gate{i}" for i in range(1, 7)}
    checkpoints = [t for t in plan.walk() if "Checkpoint" in t.tags]
    assert [t.attributes["Zone"] for t in checkpoints] == list(range(1, 7))
    assert [t for t in plan.walk() if "Finish" in t.tags]


def test_every_land_of_a_lane_has_something_to_remember_it_by() -> None:
    plan = made("lane", "meadow")
    marks = [t for t in plan.walk() if t.folder == "Landmarks" and "Zone" in t.attributes]
    assert sorted(t.attributes["Zone"] for t in marks) == list(range(1, 7))
    shapes = {tuple(p.shape + str(p.size) for p in m.parts) for m in marks}
    assert len(shapes) == 6


def test_the_studs_of_toy_bricks_are_on_a_lane_and_only_when_wished_elsewhere() -> None:
    assert made("lane", "meadow").studs
    assert not made("steal", "dragon").studs
    assert plan_map(Wish(game="steal", studs=True)).studs
    assert not plan_map(Wish(game="lane", studs=False)).studs
