"""A map to steal in: creatures come along a belt, everybody has a base, and others break in.

From above, with the back at -z: the belt runs along x from its portal on the left to a hole on the
right. The bases stand on both sides with their gates to it. In the middle is the square, with the
start in front and the shops, the prize and the mountain behind the belt, so that whoever starts
sees all of them at once.
"""

from __future__ import annotations

import math

from forge_studio.maps import builds, ground
from forge_studio.maps.forms import shade
from forge_studio.maps.kit import Kit, Rect
from forge_studio.maps.parts import Plan
from forge_studio.maps.words import words

BELT = 9.2  # half of the belt, with its rails
WALK = 26.0  # where the bases begin
GAP = 9.0  # between two bases
SQUARE = 34.0  # half of the square
END = 48.0  # from the last base to the edge
GARDEN = 17.0  # behind the bases, never less: what stands behind the map comes forward to there
FAR = 90.0  # the square needs so much for its shops and the prize behind them
CROSSING = 13.0  # half of the part of the belt that has no rails


def steal(kit: Kit) -> Plan:
    wish, say = kit.wish, words(kit.wish.language)
    count, roomy = wish.places or 8, wish.roomy
    gap, square, garden = GAP * roomy, SQUARE * roomy, GARDEN * max(roomy, 1.0)
    deep, columns = builds.depth(wish.slots), math.ceil(count / 4)
    half = square + columns * (builds.WIDE + gap) + END
    far = max(WALK + deep + garden, FAR)
    land: Rect = (-half, -far, half, far + 6)

    lots = [
        (side * (square + gap / 2 + builds.WIDE / 2 + column * (builds.WIDE + gap)), row)
        for column in range(columns) for row in (-1, 1) for side in (-1, 1)
    ]  # fmt: skip
    kit.level(*land, 0.0)
    kit.keep(-half, -WALK - 1, half, WALK + 1)
    kit.keep(-square + 1, -far, square - 1, -WALK)
    kit.keep(-square + 7, WALK, square - 7, far + 6)
    for x, row in lots[:count]:
        kit.keep(
            x - builds.WIDE / 2 - 1.5,
            row * (WALK - 1),
            x + builds.WIDE / 2 + 1.5,
            row * (WALK + deep + 2),
        )

    _land(kit, land, square, half, far)
    _bases(kit, lots[:count], deep)
    _belt(kit, half)
    _square(kit, square, far, say)
    _lamps(kit, half, square, gap)
    _gardens(kit, lots, count, land, square, deep, gap)
    return kit.plan(land)


def _land(kit: Kit, land: Rect, square: float, half: float, far: float) -> None:
    ground.sea(kit, land)
    ground.floor(kit, land)
    ground.edge(kit, land, ("front", "left", "right"))  # cliffs hide the back
    ground.path(kit, (-half + 20, -WALK, half - 14, -BELT + 0.6), "WalkBack")
    ground.path(kit, (-half + 20, BELT - 0.6, half - 14, WALK), "WalkFront")
    ground.path(kit, (-square, -far + 5, square, -WALK), "SquareBack", 0.05)
    ground.path(kit, (-square + 6, WALK, square - 6, far + 3), "SquareFront", 0.05)
    back = half - 52
    for side, tag in ((-1, "BackLeft"), (1, "BackRight")):
        ground.cliffs(kit, back + 8, side * (52 + back / 2 + 4), -far + 3, 180, tag=tag)
    ground.cliffs(kit, 2 * far - 8, -half + 3, -4, 270, tag="Left")
    ground.cliffs(kit, 2 * far - 8, half - 3, -4, 90, tag="Right")
    ground.mountain(kit, -far - 50)
    ground.clouds(kit, land)


def _bases(kit: Kit, lots: list[tuple[float, int]], deep: float) -> None:
    for number, (x, row) in enumerate(lots, 1):
        yaw = 0.0 if row > 0 else 180.0
        thing = builds.base(kit.look, number, kit.wish.slots).moved((x, 0.0, row * WALK), yaw)
        kit.things.append(thing)
        kit.spot(f"Base{number}", "gate", x, row * (WALK - 4), 0.3, yaw)
        for i, child in enumerate(c for c in thing.children if c.name.startswith("Slot")):
            kit.spot(f"Base{number}Slot{i + 1}", "slot", child.at[0], child.at[2], 1.92, child.yaw)


def _belt(kit: Kit, half: float) -> None:
    look = kit.look
    start, end = -half + 34, half - 12
    # The crossing lies in the middle of the map, so both halves are measured from there.
    kit.put("Belt", "Belt", builds.belt(look, start, end, CROSSING), tags=["Belt"],
            attributes={"Speed": 8.0, "Length": round(end - start, 1)})  # fmt: skip
    kit.put("BeltStart", "Belt", builds.marker(look), (start + 2, 0.0, 0.0), 270)
    kit.put("BeltEnd", "Belt", builds.marker(look), (end - 3, 0.0, 0.0), 270)
    kit.spot("BeltStart", "belt", start + 14, 0, 0.7, 270)
    kit.spot("BeltEnd", "belt", end - 14, 0, 0.7, 270)
    kit.put("Portal", "Landmarks", look.portal(look), (-half + 24, 0.0, 0.0), 270)
    kit.put("Burrow", "Landmarks", builds.burrow(look), (half - 7, 0.0, 0.0), 90)


def _square(kit: Kit, square: float, far: float, say: dict[str, str]) -> None:
    look, wish = kit.look, kit.wish
    front = (WALK + far) / 2 + 2
    kit.put("Spawn", "Square", builds.spawn(look), (0.0, 0.2, front), tags=["Spawn"])
    kit.spot("Spawn", "spawn", 0, front, 1.4)
    kit.put(
        "Rebirth",
        "Square",
        builds.altar(look, say["rebirth"]),
        (-square + 14, 0.2, front + 6),
        235,
        tags=["Rebirth"],
    )
    kit.spot("Rebirth", "shop", -square + 20, front + 1, 0.4, 235)
    for i, (key, paint) in enumerate((("richest", look.trim), ("rarest", builds.TEAMS[4]))):
        kit.put(f"Board{i + 1}", "Square", builds.board(look, say[key], shade(paint, -0.25)),
                (square - 11, 0.2, front - 8 + 17 * i), 90 + 16 * (1 - 2 * i), tags=["Leaderboard"])  # fmt: skip
    kit.put(
        "Title",
        "Square",
        builds.title(look, (wish.title or say["steal"]).upper()),
        (0.0, 0.0, far - 3),
    )
    kit.put(
        "Shop",
        "Square",
        builds.shop(look, say["shop"]),
        (-square + 10.5, 0.2, -WALK - 13),
        180,
        tags=["Shop"],
    )
    kit.put(
        "Sell",
        "Square",
        builds.sell(look, say["sell"]),
        (square - 10.5, 0.2, -WALK - 13),
        180,
        tags=["Sell"],
    )
    kit.spot("Shop", "shop", -square + 10.5, -WALK - 2, 0.35, 180)
    kit.spot("Sell", "shop", square - 10.5, -WALK - 2, 0.35, 180)
    # the prize on its steps, before the mountain
    kit.put("Dais", "Square", builds.dais(look, 30, 4, 26), (0.0, 0.2, -far + 40), 180)
    for x, z in ((-19, 41), (19, 41), (-21, 18), (21, 18)):
        kit.put("Lamp", "Props", look.lamp(look), (x, 0.2, -far + z), 0, model="Lamp")
    kit.put("Prize", "Landmarks", look.prize(look), (0.0, 4.4, -far + 26), 180)


def _lamps(kit: Kit, half: float, square: float, gap: float) -> None:
    look = kit.look
    step = builds.WIDE + gap
    lamp = look.lamp(look)
    for row in (-1, 1):
        x = square - 1.0
        while x < half - 30:
            for side in (-1, 1):
                kit.put("Lamp", "Props", lamp, (side * x, 0.2, row * (WALK - 2.2)), 0, model="Lamp")
            x += step
    arches = [square + step - 0.5] if half - square > 130 else []
    for x in [side * x for x in arches for side in (-1, 1)]:
        kit.put("Arch", "Landmarks", look.arch(look), (x, 0.0, 0.0), 90, model="Arch")


def _gardens(
    kit: Kit,
    lots: list[tuple[float, int]],
    count: int,
    land: Rect,
    square: float,
    deep: float,
    gap: float,
) -> None:
    look, rng = kit.look, kit.rng
    x0, z0, x1, z1 = land
    # in front of what is left free
    for x, row in lots[count:]:
        ground.grove(kit, (x - 19, row * (WALK + 4), x + 19, row * (WALK + deep)), x, 12)
    for side in (-1, 1):
        edge = side * (max(abs(x) for x, _ in lots) + builds.WIDE / 2 + 3)
        for row in (-1, 1):
            ground.grove(
                kit, (edge, row * (WALK + 5), side * (x1 - 8), row * (WALK + deep + 10)), side, 13
            )
    # behind the bases, and between them
    near = WALK + deep + 5
    for row, end, tall in ((-1, z0, True), (1, z1, False)):
        wide = max(abs(end) - 6 - near, 1)
        lines = math.ceil(wide / 19)
        for line in range(lines):
            x = x0 + 14 + 6 * line
            while x < x1 - 12:
                if abs(x) > square:
                    z = near + wide * (line + rng.random()) / lines
                    kit.tuft(x + rng.uniform(-2, 2), row * z, 11, tall or rng.random() < 0.3, int(x > 0))  # fmt: skip
                x += 12
    for x, row in lots[:count]:
        side = 1 if x > 0 else -1
        for z in (WALK + 9, WALK + deep * 0.5, WALK + deep - 8):
            kit.tuft(x + side * (builds.WIDE / 2 + gap / 2), row * z, 4, False, int(x > 0))
    goods = [("Crate", builds.crate(look)), ("Barrel", builds.barrel(look))]
    for x, z in ((-square + 3.5, z0 + 36), (square - 3.5, z0 + 36)):
        for i in range(5):
            name, parts = goods[(i + (x > 0)) % 2]
            kit.put(
                name,
                "Props",
                parts,
                (x + 3.6 * (i % 2) * (1 if x < 0 else -1), 0.3, z - 4.1 * (i // 2)),
                17 * i,
                model=name,
            )
    for x in (-square + 12, square - 12):
        kit.put("Bench", "Props", builds.bench(look), (x, 0.3, WALK + 5), 180, model="Bench")
