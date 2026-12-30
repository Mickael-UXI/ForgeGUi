"""A world to be opened zone by zone: every zone is another land behind a gate that one pays for.

From above, with the back at -z: the start lies in front. From there one goes to the right, up a ramp
to a terrace, along it to the left, and down again, until the last zone lies beside the start. So
whoever starts sees at once where the way ends.
"""

from __future__ import annotations

import itertools
import math
import random
from dataclasses import dataclass

from forge_studio.maps import builds, ground
from forge_studio.maps.forms import coins, egg, shade
from forge_studio.maps.kit import Kit, Rect
from forge_studio.maps.looks import Look
from forge_studio.maps.parts import Paint, Part, Plan, Vec, ball, block, tube
from forge_studio.maps.themes import LOOKS
from forge_studio.maps.words import words

WIDE, DEEP = 104.0, 92.0  # of a zone
SMALLEST = 0.9  # of its usual size: all that the start needs has to fit into one
PITCH = 16.5  # between two tufts of plants
RISE = 14.0  # of the terrace
ROAD = 8.0  # half of the road
FRONT = 5.0  # the road lies so much before the middle of a zone
RAMP, SLOPE = 17.0, 31.0  # how wide and how long the ramps are
ASIDE = 21.0  # a ramp lies so far from the middle of its zone, on the side that one comes from
GATE = 12.8  # half of an opening in a wall
ORDER = ("meadow", "jungle", "desert", "snow", "candy", "haunted", "dragon", "neon")


@dataclass(frozen=True)
class Cell:
    number: int  # 0 is the start; what is left over has no number and is a wood
    column: int
    row: int  # 0 is in front
    look: Look
    x: float  # its middle
    z: float
    y: float

    @property
    def road(self) -> float:
        return self.z + FRONT


def simulator(kit: Kit) -> Plan:
    roomy = max(kit.wish.roomy, SMALLEST)
    wide, deep = WIDE * roomy, DEEP * roomy
    cells, wood, columns = _cells(kit, wide, deep)
    land: Rect = (-columns * wide / 2 - 4, -deep - 4, columns * wide / 2 + 4, deep + 6)
    everything = [*cells, *wood]
    crowd = max(1.0, len(everything) * roomy**2 / 6) ** 0.42  # or a large map would be too heavy
    kit.density /= crowd
    for cell in everything:
        with kit.dressed(cell.look):
            _land(kit, cell, _field(cell, land, wide, deep), columns)
    links = _links(cells)
    ramps = {(link[0].column, link[2]): link for link in links if link[0].column == link[1].column}
    _walls(kit, everything, wide, deep, land)
    for column in range(columns):
        upper = next(c for c in everything if (c.column, c.row) == (column, 1))
        lower = next(c for c in everything if (c.column, c.row) == (column, 0))
        ways = [link for link in ramps.values() if link[0].column == column]
        _step(kit, lower, upper, ways, columns, wide)
    for one, other, name in links:
        _gate(kit, one, other, name, wide, columns)
    for cell in cells:
        with kit.dressed(cell.look):
            ramp = any(cell in link[:2] for link in ramps.values())
            aside = _side(cell, columns) if ramp else 0
            (_zone if cell.number else _start)(kit, cell, aside, wide, deep)
    for cell in wood:
        with kit.dressed(cell.look):
            kit.put(
                "Bench", "Props", builds.bench(cell.look), (cell.x, cell.y, cell.road - 11), 180
            )
    for cell in everything:
        with kit.dressed(cell.look):
            x0, z0, x1, z1 = _field(cell, land, wide, deep)
            ground.grove(kit, (x0 + 6, z0 + 8, x1 - 6, z1 - 5), cell.x, PITCH * crowd)
    ground.sea(kit, land)
    ground.mountain(kit, -deep - 54, RISE - 4)
    ground.clouds(kit, land)
    return kit.plan(land)


# --- where everything lies ------------------------------------------------------------------------


def _cells(kit: Kit, wide: float, deep: float) -> tuple[list[Cell], list[Cell], int]:
    """The start and the zones on their way around, and a wood when one place is left over."""
    wish = kit.wish
    count = wish.places or len(wish.zones) or 5
    start = ORDER.index(wish.theme) if wish.theme in ORDER else 0
    others = [t for t in (*ORDER[start:], *ORDER) if t != wish.theme]
    lands = wish.zones or tuple(dict.fromkeys(others))
    columns = math.ceil((count + 1) / 2)
    home = (columns - 1) // 2
    way = [(c, 0) for c in range(home, columns)]
    way += [(c, 1) for c in reversed(range(columns))] + [(c, 0) for c in range(home)]
    cells = []
    for number, (column, row) in enumerate(way):
        look = LOOKS[lands[(number - 1) % len(lands)]] if 0 < number <= count else kit.main
        at = (column - (columns - 1) / 2) * wide
        cells.append(Cell(number, column, row, look, at, deep / 2 * (1 - 2 * row), RISE * row))
    return cells[: count + 1], cells[count + 1 :], columns


def _links(cells: list[Cell]) -> list[tuple[Cell, Cell, str]]:
    """From where one comes, to where one goes, and the name of the gate between them."""
    links = [(a, b, f"Gate{b.number}") for a, b in itertools.pairwise(cells)]
    start, last = cells[0], cells[-1]
    if abs(start.column - last.column) + abs(start.row - last.row) == 1:
        links.append((last, start, "Shortcut"))
    return links


def _field(cell: Cell, land: Rect, wide: float, deep: float) -> Rect:
    """A zone at the edge of the map goes on to the edge of the land."""
    x0, z0, x1, z1 = land
    left, right = cell.x - wide / 2, cell.x + wide / 2
    return (
        x0 if left - x0 < 5 else left,
        z0 if cell.row else 0.0,
        x1 if x1 - right < 5 else right,
        0.0 if cell.row else z1,
    )


def _side(cell: Cell, columns: int) -> int:
    """To which side the outer end of the map lies."""
    return 1 if cell.column == columns - 1 and columns > 1 else -1


def _land(kit: Kit, cell: Cell, field: Rect, columns: int) -> None:
    x0, z0, x1, z1 = field
    tag = f"{cell.column}{cell.row}"
    kit.level(*field, cell.y)
    kit.keep(x0, cell.road - ROAD - 1, x1, cell.road + ROAD + 1)
    ground.floor(kit, field, cell.y, f"Floor{tag}")
    ground.path(kit, (x0, cell.road - ROAD, x1, cell.road + ROAD), f"Road{tag}", cell.y)
    if not cell.row:  # cliffs hide the other sides
        ground.edge(kit, field, ("front",), tag)
    middle, long = (z0 + z1) / 2, z1 - z0
    tiers = 2 + cell.row
    if cell.row:
        ground.cliffs(kit, x1 - x0, (x0 + x1) / 2, z0 + 3, 180, 3, f"Back{tag}", cell.y)
    if cell.column == 0:
        ground.cliffs(kit, long - 4, x0 + 3, middle - 2, 270, tiers, f"Left{tag}", cell.y)
    if cell.column == columns - 1:
        ground.cliffs(kit, long - 4, x1 - 3, middle - 2, 90, tiers, f"Right{tag}", cell.y)


# --- between the zones ----------------------------------------------------------------------------


def _walls(kit: Kit, cells: list[Cell], wide: float, deep: float, land: Rect) -> None:
    """Rock between neighbours, with an opening where the road goes through. It ends where the land
    does, or one would walk around it without paying."""
    places = {(c.column, c.row): c for c in cells}
    for (column, row), left in places.items():
        right = places.get((column + 1, row))
        if right is None:
            continue
        x, back = left.x + wide / 2, left.z - deep / 2
        front = left.z + deep / 2 if row else land[3] + 1.6
        looks = (left.look, right.look)
        for part, (z0, z1) in enumerate(((back + 1, left.road - GATE), (left.road + GATE, front))):
            ground.wall(kit, looks, x, z0, z1, left.y, f"{column}{row}{part}")
            kit.keep(x - 6, z0, x + 6, z1)
        kit.keep(x - 16, left.road - 24, x + 16, left.road + 24)


def _step(kit: Kit, lower: Cell, upper: Cell, ways: list[tuple[Cell, Cell, str]], columns: int, wide: float) -> None:  # fmt: skip
    """The front of the terrace, and the ramp when one goes up or down here."""
    x0, x1 = lower.x - wide / 2, lower.x + wide / 2
    tag = str(lower.column)
    with kit.dressed(upper.look):
        if not ways:
            ground.bank(kit, x0, x1, 0, 0, RISE, tag)
            kit.keep(x0, -3, x1, 9)
            return
        x = lower.x - _side(lower, columns) * ASIDE
        half, shoulder = RAMP / 2 + 1.4, 13.0
        ground.bank(kit, x0, x - half - shoulder, 0, 0, RISE, f"{tag}A")
        ground.bank(kit, x + half + shoulder, x1, 0, 0, RISE, f"{tag}B")
        kit.keep(x0, -3, x1, 9)
        look, parts = upper.look, []
        for s in (-1, 1):  # the ramp goes through rock, so that nobody climbs around the gate
            at = x + s * (half + shoulder / 2)
            for i, (z, deep, high) in enumerate(((9.5, 11.0, 16.2), (0.6, 10.0, 19.4), (-7.0, 8.0, 17.4))):  # fmt: skip
                parts += [
                    block(shoulder - 0.3 * i, high + 1, deep + 0.6, at, -1, z, look.earth[i], name="Rock"),
                    block(shoulder + 1 - 0.2 * i, 1.8, deep + 1.6, at, high, z, look.cap[0], name="Top"),
                    block(4.4, 3.2, 1.2, at - 3 + 3 * i, high - 2.4, z + deep / 2 + 0.9, look.cap[1], name="Drip"),
                ]  # fmt: skip
        kit.put(f"Pass{tag}", "Cliffs", parts)
    with kit.dressed(lower.look):
        ground.ramp(kit, x, 0, 0, RISE, SLOPE, RAMP, tag)
        ground.path(kit, (x - ROAD, SLOPE - 1, x + ROAD, lower.road), f"Way{tag}0", 0.05)
    with kit.dressed(upper.look):
        ground.path(kit, (x - ROAD, upper.road, x + ROAD, -0.2), f"Way{tag}1", RISE + 0.05)
    kit.keep(x - 24, -18, x + 24, 17)
    kit.keep(x - 11, upper.road, x + 11, lower.road)


def _gate(kit: Kit, one: Cell, other: Cell, name: str, wide: float, columns: int) -> None:
    """The arch of the land to which it leads, closed by a curtain of light."""
    new = other if name != "Shortcut" else one  # the short way opens with the last zone
    if one.row == other.row:
        x, z = (one.x + other.x) / 2, one.road
        yaw = 90.0 if other.x > one.x else 270.0
    else:
        x, z = one.x - _side(one, columns) * ASIDE, -0.6
        yaw = 180.0 if other.row else 0.0
    y, say = max(one.y, other.y), words(kit.wish.language)
    with kit.dressed(new.look):
        kit.put("Arch", "Landmarks", new.look.arch(new.look), (x, y, z), yaw, model=kit.named("Arch"))  # fmt: skip
        kit.put(name, "Gates", curtain(new.look, f"{say['zone']} {new.number}", say[new.look.name]), (x, y, z), yaw,
                tags=["ZoneGate"], attributes={"Zone": new.number})  # fmt: skip
    if name != "Shortcut":
        kit.spot(name, "gate", x, z, y + 0.3, yaw)


def curtain(look: Look, number: str, land: str) -> list[Part]:
    """What keeps those out who did not pay. Scripts take all of it away for whoever may go on."""
    light = look.glow[0]
    veil, wide = Paint(light.color, "glass"), 2 * GATE - 0.4
    dusk = shade(look.belt[0], -0.35)
    parts = [block(wide, 13, 0.7, 0, 0.4, 0, veil, ghost=True, name="Curtain")]
    parts += [block(22.4, 0.5, 1, 0, y, 0, light, ghost=True, name="Line") for y in (0.9, 13.1)]
    parts += [block(16.4, 6.8, 1.2, 0, 6.3, 0, look.trim, ghost=True, name="Frame"),
              block(4.2, 3.4, 1.6, 0, 1.5, 0, look.trim, ghost=True, name="Lock"),
              block(2.8, 0.7, 0.9, 0, 5.6, 0, builds.WHITE, ghost=True, name="Shackle")]  # fmt: skip
    parts += [block(0.7, 1.6, 0.9, x, 4.6, 0, builds.WHITE, ghost=True, name="Shackle") for x in (-1.1, 1.1)]  # fmt: skip
    for turn in (0.0, 180.0):
        s = -1 if turn == 0 else 1
        parts += [
            block(15.2, 3.4, 0.5, 0, 6.9, s * 0.62, dusk, (0, turn, 0), ghost=True, name="Land", text=land, ink=builds.WHITE),
            block(15.2, 2, 0.5, 0, 10.6, s * 0.62, dusk, (0, turn, 0), ghost=True, name="Number", text=number, ink=look.trim),
            block(0.9, 1.5, 0.3, 0, 2.3, s * 0.85, builds.INK, ghost=True, name="Keyhole"),
        ]  # fmt: skip
    return parts


# --- what is in them ------------------------------------------------------------------------------


def _start(kit: Kit, cell: Cell, aside: int, wide: float, deep: float) -> None:
    """``aside`` tells on which side there is room beside a ramp; 0: there is no ramp."""
    look, wish, say = kit.look, kit.wish, words(kit.wish.language)
    x, y, z = cell.x, cell.y, cell.z
    side, back, front = wide / 2, z - deep / 2, z + deep / 2
    ground.path(kit, (x - 26, cell.road - 20, x + 26, cell.road + 28), "Square", 0.05)
    kit.keep(x - 27, cell.road - 21, x + 27, cell.road + 29)
    kit.put("Spawn", "Square", builds.spawn(look), (x, y + 0.2, cell.road + 13), tags=["Spawn"])
    kit.spot("Spawn", "spawn", x, cell.road + 13, 1.4)
    name = (wish.title or say["simulator"]).upper()
    kit.put("Title", "Square", builds.title(look, name), (x, y, front - 1))
    kit.keep(x - 32, front - 8, x + 32, front + 6)

    middle, apart = x + 18 * aside, 14.0 if aside else side - 15
    stalls = [("Shop", builds.shop, -1), ("Sell", builds.sell, 1)]
    for key, make, s in stalls:
        at = middle + s * apart
        kit.put(key, "Square", make(look, say[key.lower()]), (at, y, back + 19), 180, tags=[key])
        kit.spot(key, "shop", at, back + 30, y + 0.3, 180)
        kit.keep(at - 13, back + 11, at + 13, back + 34)
    if not aside:
        kit.put("Prize", "Landmarks", look.prize(look), (x, y, back + 21), 180)
        kit.keep(x - 24, back + 9, x + 24, back + 33)
    near = cell.road + ROAD
    kit.put("Rebirth", "Square", builds.altar(look, say["rebirth"]), (x - side + 18, y, near + 14), 225, tags=["Rebirth"])  # fmt: skip
    kit.spot("Rebirth", "shop", x - side + 26, near + 6, y + 0.3, 225)
    kit.keep(x - side + 5, near + 1, x - side + 31, near + 27)
    for i, (key, paint) in enumerate((("richest", look.trim), ("rarest", builds.TEAMS[4]))):
        kit.put(f"Board{i + 1}", "Square", builds.board(look, say[key], shade(paint, -0.25)),
                (x + side - 14, y, near + 9 + 17 * i), 90 + 16 * (1 - 2 * i), tags=["Leaderboard"])  # fmt: skip
    kit.keep(x + side - 22, near + 1, x + side - 6, near + 35)
    # between the shops, but not before the ramp
    behind = [(18.5 * s, -19.5) for s in (-1, 1) if s != -aside] if kit.wish.roomy >= 1 else []
    for sx, sz in (*behind, (-28, 24), (28, 24)):
        kit.put(
            "Lamp", "Props", look.lamp(look), (x + sx, y, cell.road + sz), model=kit.named("Lamp")
        )


def _zone(kit: Kit, cell: Cell, aside: int, wide: float, deep: float) -> None:
    look, slots, number = kit.look, kit.wish.slots, cell.number
    x, y = cell.x, cell.y
    side, back, front = wide / 2, cell.z - deep / 2, cell.z + deep / 2
    say, rng = words(kit.wish.language), random.Random(f"zone{number}")
    far = back + (19 if cell.row else 21)
    behind = aside and not cell.row  # a ramp lies behind the road of its lower zone
    middle = x + 18 * aside if behind else x
    kit.spot(f"Zone{number}", "zone", x, cell.road, y + 0.35)
    kit.put("Prize", "Landmarks", look.prize(look), (middle, y, far), 180, 0.92 if behind else 1.0)
    kit.keep(middle - 24, far - 11, middle + 24, far + 12)

    tones = (look.bloom[0], look.glow[1], look.bloom[2])
    for i, s in enumerate((-1, 1)):
        at = middle + s * (20 if behind else 31)
        kit.put("EggStand", "Eggs", egg_stand(look, say["egg"], tones[i]), (at, y, cell.road - ROAD - 7), 180,
                tags=["EggStand"], attributes={"Zone": number, "Egg": i + 1})  # fmt: skip
        kit.spot(f"Zone{number}Egg{i + 1}", "egg", at, cell.road - ROAD + 1, y + 0.35, 180)
        kit.keep(at - 6, cell.road - ROAD - 13, at + 6, cell.road)

    # what one breaks lies between the road and the front, and there is room to walk around it
    goods = _goods(look)
    first, last = cell.road + ROAD + 8, front - (9 if cell.row else 12)
    left, right = x - side + 15, x + side - 15  # beside the arches of the gates
    if aside and cell.row:  # and beside the one over the ramp
        left, right = (x - ASIDE + 24, right) if aside > 0 else (left, x + ASIDE - 24)
    lines = 2 if (right - left) / math.ceil(slots / 2) >= 8.5 else 3
    pitch, step = (right - left) / math.ceil(slots / lines), (last - first) / (lines - 1)
    size = min(1.0, (min(pitch, step) - 3.4) / 6.4)  # a figure fits between two of them
    for i in range(slots):
        column, line = divmod(i, lines)
        at = left + (column + 0.5 + 0.22 * (2 * (line % 2) - 1)) * pitch
        z = first + step * line + rng.uniform(-1.6, 1.6) * (3 - lines)
        name, parts = goods[(i + i // 4 + number) % len(goods)]
        yaw = rng.uniform(0, 360) if name == "Coins" else 180.0 + rng.uniform(-24, 24)
        kit.put(name, "Breakables", parts, (at, y, z), yaw, size, model=kit.named(name),
                tags=["Breakable"], attributes={"Zone": number})  # fmt: skip
        kit.spot(f"Zone{number}Heap{i + 1}", "heap", at, z, y + 0.1, 180)
        kit.keep(at - 4, z - 4, at + 4, z + 4)
    for s in (-1, 1):
        kit.put("Lamp", "Props", look.lamp(look), (x + s * (side - 21), y, cell.road + ROAD + 1.8), model=kit.named("Lamp"))  # fmt: skip


def egg_stand(look: Look, word: str, shell: Paint) -> list[Part]:
    """An egg on a cushion, and before it a desk that says what it is. One stands at z -8."""
    light, middle, dark = look.stone
    spot = look.trim if shell.color != look.trim.color else light
    parts = [
        tube(10.4, 0.9, 0, 0, 0, dark, name="Foot"), tube(8.8, 0.7, 0, 0.8, 0, light, name="Foot"),
        tube(5, 2.9, 0, 1.4, 0, middle, name="Column"), tube(6.8, 0.8, 0, 4.1, 0, look.trim, name="Rim"),
        tube(5.6, 0.7, 0, 4.6, 0, look.belt[0], name="Cushion"),
        egg(6.2, 8, 6.2, 0, 4.9, 0, shell, name="Egg"),
    ]  # fmt: skip
    for yaw, high, size in ((14, 9.6, 1.9), (-34, 7.6, 1.6), (62, 7.8, 1.7), (-78, 10.2, 1.5), (128, 8.8, 1.9), (196, 9.8, 1.7), (242, 7.4, 1.6)):  # fmt: skip
        out = 2.86 * math.sqrt(max(0.05, 1 - ((high - 8.9) / 4) ** 2))
        a = math.radians(yaw)
        at: Vec = (-out * math.sin(a), high - size / 2, -out * math.cos(a))
        parts.append(ball(size, *at, spot, name="Spot"))
    parts += [
        block(7.6, 2.9, 1.4, 0, 0.7, -5.3, look.trim, (-18, 0, 0), name="Desk"),
        block(6.8, 2.1, 1.4, 0, 1.2, -5.6, shade(look.belt[0], -0.35), (-18, 0, 0), name="Desk", text=word, ink=builds.WHITE),
    ]  # fmt: skip
    return parts


def _goods(look: Look) -> list[tuple[str, list[Part]]]:
    """What one breaks to get richer: in every land the same things in other colours."""
    wood, plank = look.wood
    dark = look.stone[2]
    gem, other = look.glow[1], look.bloom[2]
    heap = [tube(6.4, 0.5, 0, -0.1, 0, dark, name="Mat"), *coins(9, 6, look.trim, 5)]
    crates = [block(3.8, 3.8, 3.8, -1.6, 0, 0.4, plank), block(3.2, 3.2, 3.2, 2.3, 0, -0.5, wood, (0, 24, 0)),
              block(2.8, 2.8, 2.8, -0.7, 3.8, 0.3, wood, (0, 38, 0)), block(4.1, 0.6, 4.1, -1.6, 1.6, 0.4, wood),
              block(3.5, 0.6, 3.5, 2.3, 1.3, -0.5, plank, (0, 24, 0))]  # fmt: skip
    gems = [tube(5.6, 0.7, 0, -0.1, 0, dark, name="Mat")]
    for i, (x, z, high) in enumerate(((0, 0.3, 5.2), (1.6, -0.6, 3.6), (-1.6, -0.4, 3.2), (0.4, 1.7, 2.8))):  # fmt: skip
        paint = gem if i % 2 == 0 else other
        lean = (6.0 * z, 40.0 * i, -9.0 * x)
        parts = [block(1.7, high, 1.7, x, 0.2, z, paint, lean), block(1.05, 1.05, 1.05, x * 1.25, high - 0.1, z * 1.3, shade(paint, 0.3), (45, 40.0 * i, 0))]  # fmt: skip
        gems += parts
    chest = [block(5.6, 2.7, 3.8, 0, 0.1, 0, wood), block(6, 1.5, 4.2, 0, 2.8, 0, plank), block(5, 0.9, 3, 0, 4.2, 0, wood),
             block(1.4, 1.9, 0.6, 0, 1.9, -2.1, look.trim), *(block(0.9, 4.4, 4.4, x, 0, 0, look.trim) for x in (-2, 2))]  # fmt: skip
    return [("Coins", heap), ("Crates", crates), ("Coins", heap), ("Gems", gems), ("Coins", heap), ("Chest", chest), ("Crates", crates)]  # fmt: skip
