"""A place where everybody builds a factory: plots with a line of machines around one square.

From above, with the back at -z: the plots lie like a horseshoe that is open to the front, where one
starts. All of them look to the square with the prize, so whoever starts sees at once what others
have built already. With many plots the square gets longer, not wider.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from itertools import pairwise

from forge_studio.maps import builds, ground
from forge_studio.maps.forms import coins, shade
from forge_studio.maps.kit import Kit, Rect
from forge_studio.maps.looks import Look
from forge_studio.maps.parts import (
    Paint,
    Part,
    PlaceKind,
    Plan,
    Thing,
    ball,
    bar,
    block,
    moved,
    tube,
    turned,
    wedge,
)
from forge_studio.maps.words import words

WIDE = 52.0  # of a plot
ROW = 7.0  # from one machine to the next
YARD = 11.0  # before the first of them
HALL = 16.0  # how deep the hall at the back of a plot is
GAP = 8.0  # between two plots
CLOSEST = 62.0  # from the middle of the square to the gates
GARDEN, BEHIND = 15.0, 18.0  # beside the plots, and at least at the back: a landmark comes forward
FRONT = 74.0  # the square needs so much before the prize for the start and the title
LINE = -14.0  # where the belt of a plot runs
LEFT, RIGHT = LINE - 6.9, 17.4  # where its machines stand
PADS = 5.4  # and what one steps on to buy them, on both sides of the way
TILL = 8.8  # how far behind the gate the belt ends
DAIS = 24.0  # half of the steps to the prize
WAY, WALK = 5.0, 7.0  # half of the ways to the gates, and of the one to the prize
Lot = tuple[float, float, float]  # x, z and yaw of a gate
Machine = Callable[[Look, Paint], list[Part]]


def depth(slots: int) -> float:
    return YARD + ROW * math.ceil(slots / 2) + 3 + HALL


def tycoon(kit: Kit) -> Plan:
    wish, say = kit.wish, words(kit.wish.language)
    roomy, deep = wish.roomy, depth(wish.slots)
    arc, sides, out = _lots(wish.places or 6, roomy)
    corners = [
        (x + a, z + c)
        for x, z, yaw in arc + sides
        for s in (-1, 1)
        for a, _, c in (turned((s * WIDE / 2, 0.0, back), yaw) for back in (0.0, deep))
    ]
    half = max(abs(x) for x, _ in corners) + GARDEN * roomy
    far = max(-z for _, z in corners) + max(GARDEN * roomy, BEHIND)
    front = max(FRONT, max((z for _, z, _ in sides), default=0.0) + WIDE / 2 + 16)
    land: Rect = (-half, -far, half, front)
    kit.density /= max(1.0, half * (far + front) / 22_000) ** 0.5  # or it would get too heavy
    kit.level(*land, 0.0)
    _square(kit, arc, sides, out, front)
    for x, z, yaw in arc + sides:
        kit.keep_turned((x, z, yaw), (-WIDE / 2 - 2, -11, WIDE / 2 + 2, deep + 2))
    _land(kit, land)
    left, right = [lot for lot in sides if lot[0] < 0], [lot for lot in sides if lot[0] > 0]
    for number, lot in enumerate((*reversed(left), *arc, *right), 1):  # as they lie side by side
        _plot(kit, number, lot, say["factory"])
        x, z, yaw = lot
        (a, _, b), (c, _, d) = turned((-12.0, 0.0, -10.0), yaw), turned((12.0, 0.0, -10.0), yaw)
        kit.put("Lamp", "Props", kit.look.lamp(kit.look), (x + a, 0.3, z + b), model="Lamp")
        kit.put("Bench", "Props", builds.bench(kit.look), (x + c, 0.3, z + d), yaw, model="Bench")
    _middle(kit, arc, front, say)
    for s in (-1, 1):
        ground.grove(kit, (0.0, -far + 9, s * (half - 8), front - 6), s, 13 * roomy)
    return kit.plan(land)


# --- the land -------------------------------------------------------------------------------------


def _lots(count: int, roomy: float) -> tuple[list[Lot], list[Lot], float]:
    """The gates around the middle, those along both sides of the square, and how far they are
    from its middle."""
    around = count if count <= 5 else 4 + count % 2
    pitch = WIDE + GAP * roomy
    step = 180 / (around - 1) if around > 2 else 120.0
    out = max(CLOSEST * roomy, pitch / 2 / math.tan(math.radians(step / 2)))
    arc = []
    for i in range(around):
        yaw = 180 - step * (i - (around - 1) / 2)
        x, _, z = turned((0.0, 0.0, out), yaw)
        arc.append((x, z, yaw % 360))
    rows = (count - around) // 2
    sides = [(s * out, pitch * (row + 1), 180.0 - 90 * s) for row in range(rows) for s in (-1, 1)]
    return arc, sides, out


def _land(kit: Kit, land: Rect) -> None:
    x0, z0, x1, z1 = land
    ground.sea(kit, land)
    ground.floor(kit, land)
    ground.edge(kit, land, ("front", "left", "right"))  # cliffs hide the back
    back, long = x1 - 52, z1 - z0 - 14
    for s, tag in ((-1, "BackLeft"), (1, "BackRight")):
        ground.cliffs(kit, back + 8, s * (52 + back / 2 + 4), z0 + 3, 180, tag=tag)
    ground.cliffs(kit, long, x0 + 3, (z0 + z1) / 2 - 7, 270, tag="Left")
    ground.cliffs(kit, long, x1 - 3, (z0 + z1) / 2 - 7, 90, tag="Right")
    ground.mountain(kit, z0 - 50)
    ground.clouds(kit, land)


def _square(kit: Kit, arc: list[Lot], sides: list[Lot], out: float, front: float) -> None:
    """Paving in rings around the prize, with a way to each gate."""
    look = kit.look
    main, other = look.path
    round_, side = out + 3, out if sides else 46.0
    start = math.sqrt(max(round_**2 - side**2, 0)) - 4
    ways = sorted({z for _, z, _ in sides})
    ends = [*(z - WAY - 2 for z in ways[1:]), front - 22]
    for i, (z0, z1) in enumerate(zip(ways, ends, strict=False)):
        for s in (-1, 1):
            _bed(kit, s, z0 + WAY + 2, z1, f"Bed{2 * i + (3 + s) // 2}")
            if out > 74:  # so wide that one more fits between the bed and the gates
                _planter(kit, s * (36 + out) / 2, (z0 + WAY + 2 + z1) / 2, 0)
    ring = max((DAIS + 7 + out) / 2, DAIS + 20)  # one walks around the dais
    for a, b in pairwise(sorted(yaw for _, _, yaw in arc)):  # between the ways to the gates
        count = max(1, round(math.radians(b - a) * ring / 36))
        for i in range(count):
            yaw = a + (b - a) * (i + 0.5) / count
            x, _, z = turned((0.0, 0.0, ring), yaw)
            _planter(kit, x, z, yaw)
    kit.keep(-side, start, side, front)
    kit.keep_round(0, 0, round_)
    ground.path(kit, (-side, start, side, front - 1), "Avenue", -0.06)
    rings = ((2 * round_, main), (2 * out - 17, other), (2 * out - 22, main), (68, other), (62, main))  # fmt: skip
    parts = [
        tube(wide, 1.0, 0, 0.34 + 0.04 * i - 1.0, 0, paint, name="Paving")
        for i, (wide, paint) in enumerate(rings)
    ]
    for x, z, yaw in arc:
        parts += moved(_way(look, out - DAIS + 2), (x, 0.0, z), yaw)
    for x, z, yaw in sides:
        parts += moved(_way(look, out - WALK), (x, 0.0, z), yaw)
    parts += moved(_way(look, front - 40 - DAIS + 2, WALK), (0.0, 0.05, front - 40))
    kit.put("Plaza", "Ground", parts)


def _way(look: Look, long: float, half: float = WAY) -> list[Part]:
    """From a gate, at z 0, to the middle of the square."""
    parts = [block(2 * half, 0.6, long, 0, -0.06, -long / 2, look.path[1], name="Way")]
    parts += [block(0.9, 0.6, long, s * half, 0.02, -long / 2, look.trim, name="Curb") for s in (-1, 1)]  # fmt: skip
    return parts


def _planter(kit: Kit, x: float, z: float, yaw: float) -> None:
    """A round bed with a tree."""
    look, number = kit.look, sum(thing.name.startswith("Planter") for thing in kit.things)
    kit.put(f"Planter{number + 1}", "Ground", [
        tube(9, 1.6, x, 0.1, z, look.stone[1], name="Curb"),
        tube(7.4, 1.6, x, 0.3, z, look.ground[0], name="Soil"),
    ])  # fmt: skip
    if kit.density > 0:
        kit.grow(look.trees[number % len(look.trees)], x, z, 2.0, 0.85, y=1.85)
        for turn in (40, 160, 280):
            dx, _, dz = turned((0.0, 0.0, 2.9), yaw + turn)
            kit.grow(kit.rng.choice(look.herbs), x + dx, z + dz, 0.4, 0.9, y=1.85)


def _bed(kit: Kit, side: int, z0: float, z1: float, name: str) -> None:
    """Trees, lamps and a bench beside the walk, where nothing hides the prize."""
    look, x, z, long = kit.look, side * 30.0, (z0 + z1) / 2, z1 - z0
    kit.put(name, "Ground", [
        block(11, 1.2, long, x, -0.2, z, look.stone[1], name="Curb"),
        block(9.2, 1.2, long - 1.8, x, 0.1, z, look.ground[0], name="Soil"),
    ])  # fmt: skip
    kit.level(x - 4.6, z0 + 0.9, x + 4.6, z1 - 0.9, 1.3)
    for i in range(count := max(1, round(long / 9))):
        kit.tuft(x, z0 + (i + 0.5) * long / count, 5, i % 2 == 0, i)
    for end in (z0 + 2, z1 - 2) if long > 20 else (z0 + 2,):
        kit.put("Lamp", "Props", look.lamp(look), (side * 21, 0.3, end), model="Lamp")
    kit.put("Bench", "Props", builds.bench(look), (side * 21, 0.3, z + 1), 90 * side, model="Bench")


def _middle(kit: Kit, arc: list[Lot], front: float, say: dict[str, str]) -> None:
    """The prize on round steps, the start before it, and the shops beside the start."""
    look, wish = kit.look, kit.wish
    light, middle, dark = look.stone
    steps: list[Part] = []
    for i, paint in enumerate((dark, middle, light)):
        wide, top = 2 * DAIS - 7 * i, 0.4 + 1.2 * (i + 1)
        steps += [tube(wide, 1.6, 0, top - 1.6, 0, paint, name="Step"),
                  tube(wide + 0.7, 0.5, 0, top - 0.7, 0, look.trim, name="Rim")]  # fmt: skip
    for i in range(8):
        a = math.radians(45 * i + 22.5)
        steps.append(block(1.7, 0.4, 1.7, 14.6 * math.sin(a), 3.82, 14.6 * math.cos(a), look.trim, (0, 45 * i + 67.5, 0), name="Mark"))  # fmt: skip
    kit.put("Dais", "Ground", steps)
    kit.put("Prize", "Landmarks", look.prize(look), (0, 3.95, 0), 180)
    yaws = sorted(yaw for _, _, yaw in arc)
    between = [(a + b) / 2 for a, b in pairwise(yaws)]
    lamps = [turned((0.0, 1.6, DAIS - 1.8), yaw) for yaw in between]  # on the lowest step
    lamps += [(s * (WALK + 3.5), 0.3, min(front - 46, 43)) for s in (-1, 1)]  # beside the walk
    for at in lamps:
        kit.put("Lamp", "Props", look.lamp(look), at, model="Lamp")

    kit.put("Spawn", "Square", builds.spawn(look), (0, 0.3, front - 30), tags=["Spawn"])
    kit.spot("Spawn", "spawn", 0, front - 30, 1.5)
    kit.put("Shop", "Square", builds.shop(look, say["shop"]), (-37, 0.3, 33), 225, tags=["Shop"])
    kit.spot("Shop", "shop", -29, 41, 0.4, 225)
    kit.put("Rebirth", "Square", builds.altar(look, say["rebirth"]), (37, 0.3, 33), 135, tags=["Rebirth"])  # fmt: skip
    kit.spot("Rebirth", "shop", 29, 41, 0.4, 135)
    for i, (key, paint) in enumerate((("richest", look.trim), ("rarest", builds.TEAMS[4]))):
        s = 2 * i - 1
        kit.put(f"Board{i + 1}", "Square", builds.board(look, say[key], shade(paint, -0.25)),
                (s * 38, 0.2, front - 13), s * 66, tags=["Leaderboard"])  # fmt: skip
    name = (wish.title or say["tycoon"]).upper()
    kit.put("Title", "Square", builds.title(look, name), (0, 0, front - 3))


# --- a plot ---------------------------------------------------------------------------------------
# It begins at its gate, at z 0, and goes to the back. The belt runs on the left from the hall to
# the till; the way with the pads is in the middle, and other machines stand on the right.


def _plot(kit: Kit, number: int, lot: Lot, word: str) -> None:
    look, slots = kit.look, kit.wish.slots
    team = builds.TEAMS[(number - 1) % len(builds.TEAMS)]
    dusk, deep, dark = shade(team, -0.3), depth(slots), look.stone[2]
    end = deep - HALL
    long = end - TILL - 1  # into the hall
    plot = Thing(f"Plot{number}", "Plots", _yard(look, team, end, deep) + _hall(look, team, dusk, deep),
                 attributes={"PlotId": number, "Machines": slots}, tags=["Plot"])  # fmt: skip
    sign = [
        block(17.4, 6, 1.2, 0, 13, 2.4, look.trim, name="Frame"),
        block(16.2, 4.7, 1.4, 0, 13.65, 2, dusk, name="Board", text=f"{word} {number}", ink=builds.WHITE),
        *cog(5.6, 1.1, 0, 21.4, 2.5, look.trim, team),
    ]  # fmt: skip
    claim = [tube(9, 0.8, 0, 0, 0, dark, name="Rim"), tube(7.6, 0.8, 0, 0.2, 0, Paint(team.color, "glow"), name="Pad")]  # fmt: skip
    cash = [
        tube(5.6, 0.5, 0, 0.6, 0, dark, name="Rim"), tube(4.6, 0.5, 0, 0.78, 0, builds.CASH, name="Pad"),
        Part("tube", (3, 0.7, 3), (0, 5, 0), look.trim, (90, 0, 0), "Coin", ghost=True),
        Part("tube", (2.1, 0.9, 2.1), (0, 5, 0), shade(look.trim, 0.35), (90, 0, 0), "Coin", ghost=True),
    ]  # fmt: skip
    plot.children = [
        Thing("Sign", "PlotParts", sign),
        Thing("Claim", "PlotParts", claim, (0.0, 0.1, -5.6), tags=["ClaimPad"]),
        Thing("Belt", "PlotParts", _line(look, long), (LINE, 0.0, TILL + 2.4), tags=["Belt"]),
        Thing("Cargo", "PlotParts", _cargo(look, long), (LINE, 0.0, TILL + 2.4)),
        Thing("Till", "PlotParts", _till(look, team), (LINE, 0.0, TILL), tags=["Till"]),
        Thing("Cash", "PlotParts", cash, (-5.6, 0.0, TILL), tags=["CashPad"]),
        Thing("Stock", "PlotParts", _stock(look), (19.6, 0.7, 6.4)),
    ]
    names: dict[str, int] = {}
    pad = [tube(4.6, 0.5, 0, 0.72, 0, dark, name="Rim"), tube(3.7, 0.5, 0, 0.88, 0, look.glow[1], name="Pad")]  # fmt: skip
    pads: list[Thing] = []
    spots: list[tuple[str, PlaceKind, float, float, float]] = [
        (f"Plot{number}", "gate", 0.0, -5.6, 180.0), (f"Plot{number}Cash", "cash", -5.6, TILL, 0.0),
    ]  # fmt: skip
    for order, (kind, side, row) in enumerate(_order(slots), 1):
        names[kind] = names.get(kind, 0) + 1
        z, name = YARD + ROW * (row + 0.5), f"{kind}{names[kind]}"
        x, yaw = (LINE if kind == "Upgrader" else LEFT, 0.0) if side < 0 else (RIGHT, 90.0)
        plot.children.append(Thing(name, "Machines", MACHINES[kind](look, team), (x, 0.0, z), yaw,
                                   model=f"{kind}{team.color}", attributes={"Order": order, "Kind": kind}, tags=["Machine"]))  # fmt: skip
        pads.append(Thing(f"Pad{order}", "PlotParts", pad, (side * PADS, 0.0, z), model="BuyPad",
                          attributes={"Order": order, "Buys": name}, tags=["BuyPad"]))  # fmt: skip
        spots.append((f"Plot{number}Pad{order}", "slot", side * PADS, z, 90.0 * side))
    plot.children += pads
    x, z, yaw = lot
    kit.stand(plot, (x, 0.0, z), yaw)
    for spot, use, a, c, look_to in spots:
        dx, _, dz = turned((a, 0.0, c), yaw)
        kit.spot(spot, use, x + dx, z + dz, 1.3, yaw + look_to)


def _order(slots: int) -> list[tuple[str, int, int]]:
    """What one buys: its kind, its side (-1: at the belt) and its row, counted from the gate.
    First what earns something, then what makes it worth more, then in turn."""
    rows = math.ceil(slots / 2)
    belt = ["Upgrader" if row % 3 == 0 else "Dropper" for row in range(rows)]
    others = list(MACHINES)[2:][:rows] if slots % 2 == 0 else list(MACHINES)[2:][: rows - 1]
    left = [(kind, -1, row) for row, kind in enumerate(belt)]
    right = [(kind, 1, row) for row, kind in enumerate(others)]
    found = [left.pop(1), left.pop(0)]
    while left or right:
        found += [line.pop(0) for line in (right, left) if line]
    return found


def _yard(look: Look, team: Paint, end: float, deep: float) -> list[Part]:
    light, middle, dark = look.stone
    parts = [
        block(WIDE + 2.4, 1.2, deep + 2.4, 0, -0.65, deep / 2, dark, name="Plinth"),
        block(WIDE, 0.6, deep, 0, 0.2, deep / 2, light, name="Floor"),
        block(18.4, 0.5, end, 0, 0.42, end / 2, look.trim, name="Border"),
        block(17.2, 0.5, end + 1, 0, 0.5, end / 2, middle, name="Aisle"),
    ]
    for s in (-1, 1):
        x, side = s * 10.4, s * (WIDE / 2 - 0.9)
        front, w = s * (12.4 + WIDE / 2) / 2, WIDE / 2 - 12.5
        parts += [
            block(5.8, 1.8, 6, x, 0.1, 2.8, dark, name="Foot"), block(4.6, 13.6, 4.6, x, 0.3, 2.8, light, name="Pillar"),
            *(block(5, 1.2, 5, x, 2.9 + 1.9 * i, 2.8, look.trim if i % 2 == 0 else builds.INK, name="Stripe") for i in range(3)),
            block(5.6, 1.3, 5.6, x, 13.6, 2.8, team, name="Cap"), tube(3.2, 0.9, x, 14.9, 2.8, dark, name="Lamp"),
            ball(3, x, 15.4, 2.8, look.glow[0], name="Light"),
            # low walls, so that one sees the machines from the square
            block(w, 3.6, 1.6, front, 0.7, 1.5, middle, name="Wall"), block(w + 0.2, 0.9, 2.4, front, 4.2, 1.5, team, name="Coping"),
            block(1.6, 3.6, end - 1, side, 0.7, end / 2 + 1, middle, name="Wall"), block(2.4, 0.9, end - 1, side, 4.2, end / 2 + 1, team, name="Coping"),
        ]  # fmt: skip
        for i in range(3):
            z = 1.8 + (end - 5) * i / 2
            parts += [block(3, 5.4, 3, side, 0.5, z, light, name="Post"), block(3.6, 0.8, 3.6, side, 5.8, z, look.trim, name="PostTop"),
                      block(1.5, 1.5, 1.5, side, 6.5, z, look.glow[0], (0, 45, 0), name="Light")]  # fmt: skip
    parts.append(block(16, 1.7, 3.2, 0, 11.5, 2.8, light, name="Lintel"))
    return parts


def cog(wide: float, deep: float, x: float, y: float, z: float, paint: Paint, hub: Paint) -> list[Part]:  # fmt: skip
    """A wheel with eight teeth that stands and looks to the front. ``y`` is its middle."""
    teeth = [Part("block", (wide, wide * 0.2, deep), (x, y, z), paint, (0, 0, 45 * i), "Tooth") for i in range(4)]  # fmt: skip
    discs = ((0.78, 0.3, paint), (0.46, 0.6, hub), (0.2, 0.9, paint))
    return teeth + [Part("tube", (wide * w, deep + more, wide * w), (x, y, z), p, (90, 0, 0), "Wheel") for w, more, p in discs]  # fmt: skip


def _hall(look: Look, team: Paint, dusk: Paint, deep: float) -> list[Part]:
    """The factory at the back: a roof like a saw, chimneys, and an opening for the belt."""
    light, middle, dark = look.stone
    face, d = deep - HALL, HALL - 0.6
    z, w = face + d / 2, WIDE - 2
    window = Paint(look.glow[0].color, "glow")
    parts = [
        block(w + 1, 1.8, d + 1, 0, 0.3, z, dark, name="Socle"), block(w, 13, d, 0, 0.5, z, middle, name="Hall"),
        block(w + 0.6, 1.5, d + 0.6, 0, 10.6, z, team, name="Band"), block(w + 1, 1, d + 1, 0, 13.2, z, look.trim, name="Eaves"),
        block(9.8, 8.4, 1.2, LINE, 0.6, face - 0.3, look.trim, name="Mouth"), block(8, 7.5, 1.4, LINE, 0.6, face - 0.4, builds.INK, name="Mouth"),
        block(11.6, 9.4, 1.2, 1.4, 0.6, face - 0.3, light, name="DoorFrame"),
        *(block(9.8, 1.62, 1.4 + 0.16 * (i % 2), 1.4, 0.75 + 1.62 * i, face - 0.3, team if i % 2 else dusk, name="Door") for i in range(5)),
    ]  # fmt: skip
    for x in (-22.0, 11.6, 16.6, 21.6):
        parts += [block(3.9, 3.4, 0.8, x, 6.4, face, dark, name="WindowFrame"), block(3.1, 2.6, 1.1, x, 6.8, face, window, name="Window")]  # fmt: skip
    tooth = w / 4
    for i in range(4):  # it rises to the right, and light falls through the steep sides
        x = -w / 2 + (i + 0.5) * tooth
        parts.append(wedge(d - 0.4 - 0.1 * (i % 2), 5.6, tooth, x, 14.1, z, team if i % 2 else dusk, (0, 90, 0), name="Roof"))  # fmt: skip
        parts.append(block(0.5, 3.4, d - 3, x + tooth / 2, 15.2, z, window, name="Skylight"))
    parts += cog(8.6, 1.3, 1.4, 17.4, face - 0.2, look.trim, team)
    back = deep - 4.4
    for x, high in ((-19.0, 30.0), (-10.0, 26.5)):
        parts += [
            tube(4.4, high - 12, x, 12, back, light, name="Chimney"), tube(4.9, 1.7, x, high - 7, back, team, name="Ring"),
            tube(4.9, 1.7, x, high - 3.6, back, look.trim, name="Ring"), tube(5.4, 1.3, x, high - 0.8, back, dark, name="Rim"),
            *(ball(wide, x + a, high + b, back + c, builds.WHITE, high=wide * 0.8, ghost=True, name="Smoke")
              for wide, a, b, c in ((4.6, 0.5, 0.6, 0), (6.4, 2.4, 3.6, 0.6), (4.8, 5, 8, 0))),
        ]  # fmt: skip
    for s in (-1, 1):
        parts += [
            block(0.8, 5.6, 5, s * w / 2, 3, z + t * 3.8, dusk, name="Panel") for t in (-1, 1)
        ]
    parts += [
        block(8.4, 6, 0.8, -18.6 + 12.4 * i, 3, face + d, dusk, name="Panel") for i in range(4)
    ]
    return parts


def _line(look: Look, long: float) -> list[Part]:
    """The belt, from the till at z 0 to the hall. What lies on it goes to the front."""
    carpet, arrow = look.belt[:2]
    parts = [
        block(7.6, 1.4, long, 0, 0.6, long / 2, look.stone[2], name="Frame"),
        block(5.6, 1.6, long - 0.2, 0, 0.7, long / 2, carpet, name="Carpet"),
        *(block(1, 0.9, long, s * 3.35, 1.8, long / 2, look.trim, name="Rail") for s in (-1, 1)),
    ]
    count = round(long / 5)
    for i in range(count):
        head = [block(2.6, 0.3, 0.8, 0, 0.012 * s, s * 0.82, arrow, (0, s * 40, 0), ghost=True, name="Arrow") for s in (-1, 1)]  # fmt: skip
        parts += moved(head, (0, 2.18, (i + 0.5) * long / count), 90)
    return parts


def _cargo(look: Look, long: float) -> list[Part]:
    """What lies on the belt in a picture. Scripts take it away and put real goods there."""
    count = round(long / 5)
    return [
        block(2, 2, 2, 0.5 * (i % 3 - 1), 2.5, (i + 0.95) * long / count, look.glow[1] if i % 2 else look.bloom[0],
              (0, 23 * i, 0), ghost=True, name="Ore")
        for i in range(count - 1)
    ]  # fmt: skip


def _till(look: Look, team: Paint) -> list[Part]:
    """The belt ends here, behind it, and what falls in becomes money."""
    _, middle, dark = look.stone
    return [
        block(10, 1, 5.6, 0, 0.5, 0, dark, name="Foot"), block(9.2, 6, 5, 0, 0.7, 0, middle, name="Till"),
        block(9.8, 1, 5.6, 0, 6.3, 0, team, name="Rim"), block(6.6, 3.6, 0.8, 0, 2.2, 2.4, builds.INK, name="Slot"),
        block(8.2, 5, 1.4, 0, 7.3, -0.6, look.trim, name="Screen"),
        block(7.2, 4, 1.6, 0, 7.8, -0.8, Paint("#14532D"), name="Screen", text="$$$", ink=builds.CASH),
        *(tube(1, 2.6, s * 3.6, 7.2, 1.6, look.glow[0], name="Light") for s in (-1, 1)),
    ]  # fmt: skip


def _stock(look: Look) -> list[Part]:
    """Crates and barrels in the corner beside the gate."""
    crate, barrel = builds.crate(look, 3.2), builds.barrel(look)
    return [*moved(crate, (0, 0, 0), 12), *moved(crate, (-1.2, 3.2, 0.2), 40), *moved(barrel, (3.1, 0, -0.6))]  # fmt: skip


# --- machines -------------------------------------------------------------------------------------
# Those at the belt stand to the left of it. The others look to the way, which is before them.


def _dropper(look: Look, team: Paint) -> list[Part]:
    light, middle, dark = look.stone
    over = LINE - LEFT
    return [
        block(5.2, 1.2, 5.2, 0, 0.5, 0, dark, name="Foot"), block(3.6, 8.4, 3.6, 0, 1.6, 0, middle, name="Column"),
        block(4.1, 1.3, 4.1, 0, 4, 0, team, name="Band"), block(over + 4, 2.4, 3, over / 2, 9.4, 0, light, name="Arm"),
        block(over + 4.2, 0.6, 3.4, over / 2, 9.9, 0, team, name="Stripe"),
        tube(2.6, 2.2, over, 7.7, 0, dark, name="Nozzle"), tube(3.3, 0.7, over, 7.3, 0, look.trim, name="Rim"),
        tube(3.2, 1.4, 0, 11.7, 0, dark, name="Hopper"), tube(4.6, 1.3, 0, 12.8, 0, team, name="Hopper"), tube(5.6, 0.8, 0, 13.9, 0, look.trim, name="Hopper"),
        *(block(1.7, 1.7, 1.7, x, 14, z, look.glow[1], (18, 50 * x, 0), name="Ore") for x, z in ((-0.9, 0.7), (1, 0.3), (-0.1, -1))),
        Part("tube", (2, 0.5, 2), (over, 10.6, -1.7), look.glow[0], (90, 0, 0), "Gauge"),
    ]  # fmt: skip


def _upgrader(look: Look, team: Paint) -> list[Part]:
    """An arch over the belt with a curtain of light: what passes is worth more."""
    _, middle, dark = look.stone
    veil = Paint(look.glow[0].color, "glass")
    parts = [
        block(12.6, 3.4, 4.2, 0, 8.6, 0, team, name="Head"), block(13.2, 0.9, 4.8, 0, 11.6, 0, look.trim, name="Head"),
        block(7.4, 6.4, 0.6, 0, 2.3, 0, veil, ghost=True, name="Upgrade"),
        *(ball(1.8, x, 12.3, 0, look.glow[1], name="Light") for x in (-4, 0, 4)),
    ]  # fmt: skip
    for s in (-1, 1):
        parts += [block(2, 8.2, 3.6, s * 5.1, 0.6, 0, middle, name="Leg"), block(2.5, 1.2, 4.2, s * 5.1, 0.5, 0, dark, name="Foot"),
                  block(2.3, 0.8, 3.9, s * 5.1, 5, 0, look.trim, name="Band")]  # fmt: skip
    for turn, s in ((0.0, -1), (180.0, 1)):  # an arrow that points up, on both sides
        arrow = [block(2.9, 0.8, 0.5, t * 0.82, 10.05, 0, builds.WHITE, (0, 0, -t * 42), name="Arrow") for t in (-1, 1)]  # fmt: skip
        parts += moved(arrow, (0, 0, s * 2.2), turn)
    return parts


def _vault(look: Look, team: Paint) -> list[Part]:
    light, middle, dark = look.stone
    return [
        block(6.2, 1, 7.4, 0, 0.5, 0, dark), block(5.8, 7.2, 6.6, 0, 1, 0, middle), block(6.2, 1.1, 7, 0, 8, 0, team),
        Part("tube", (5, 0.8, 5), (0, 4.6, -3.4), look.trim, (90, 0, 0)), Part("tube", (4.1, 1.1, 4.1), (0, 4.6, -3.4), light, (90, 0, 0)),
        *(Part("block", (2.9, 0.45, 0.5), (0, 4.6, -4.1), dark, (0, 0, 60 * i)) for i in range(3)), Part("tube", (1.1, 0.7, 1.1), (0, 4.6, -4.2), look.trim, (90, 0, 0)),
        *moved(coins(6, 3.4, look.trim, 3), (0.3, 0.8, -5.2)),
        *(block(2.6, 1, 1.4, x, 9.1 + y, 0.6, look.trim, (0, t, 0)) for x, y, t in ((-1.4, 0, 8), (1.5, 0, -6), (0, 1, 3))),
    ]  # fmt: skip


def _generator(look: Look, team: Paint) -> list[Part]:
    light, _, dark = look.stone
    parts = [block(6.2, 1.2, 10, 0, 0.5, 0.4, dark), block(5.2, 3.4, 3.4, 0, 1.6, 0.4, team), block(3, 1.6, 0.5, 0, 2.6, -1.4, look.glow[1])]  # fmt: skip
    for z in (-2.8, 3.6):
        parts += [tube(1.9, 7.4, 0, 1.6, z, light), ball(3, 0, 8.6, z, look.glow[1])]
        parts += [tube(3.4 - 0.3 * i, 0.7, 0, 2.6 + 1.9 * i, z, look.trim) for i in range(3)]
    way = ((0, 10.2, -1.7), (0, 11.4, -0.5), (0, 9.4, 1.2), (0, 10.2, 2.5))  # a flash between them
    parts += [bar(a, b, 0.5, 0.5, look.glow[0], 0.1, ghost=True) for a, b in pairwise(way)]  # fmt: skip
    return parts


def _furnace(look: Look, team: Paint) -> list[Part]:
    light, middle, dark = look.stone
    return [
        block(6.2, 1, 9, 0, 0.5, 0.2, dark), block(5.6, 5.4, 6.4, 0, 1, 1, middle), block(6.1, 0.9, 6.9, 0, 6, 1, look.trim), block(4.6, 2.2, 5.2, 0, 6.8, 1, middle),
        block(4.8, 4.2, 0.8, 0, 1.4, -2.2, dark), block(3.6, 3.2, 1, 0, 1.5, -2.3, look.glow[0]),
        tube(2.4, 5.4, 0, 8.8, 2, light), tube(2.8, 1, 0, 11, 2, team), tube(3.1, 0.8, 0, 13.8, 2, dark),
        *(block(1.5, 0.8, 2.4, x, 1.5 + y, -3.8 + 0.1 * x, look.trim, (0, 5 * x, 0)) for x, y in ((-1, 0), (1, 0), (0, 0.8))),
    ]  # fmt: skip


def _tank(look: Look, team: Paint) -> list[Part]:
    light, middle, dark = look.stone
    return [
        block(6.2, 1, 10.6, 0, 0.5, 0.6, dark),
        tube(5.4, 7.4, 0, 1.4, -1.8, light), ball(5.3, 0, 6.6, -1.8, light, high=4.4), tube(5.8, 0.9, 0, 2.2, -1.8, team), tube(5.8, 0.9, 0, 7.2, -1.8, team),
        block(1, 3.6, 0.6, 0, 3.4, -4.5, look.glow[1]),
        tube(3.6, 5, 0, 1.4, 3.8, middle), ball(3.5, 0, 5, 3.8, middle, high=2.8), tube(4, 0.8, 0, 3.4, 3.8, look.trim),
        bar((0, 10.6, -1.8), (0, 12, -1.8), 0.9, 0.9, look.trim), bar((0, 11.7, -1.8), (0, 11.7, 3.8), 0.9, 0.9, look.trim, 0.45), bar((0, 11.7, 3.8), (0, 7.4, 3.8), 0.9, 0.9, look.trim),
    ]  # fmt: skip


def _crane(look: Look, team: Paint) -> list[Part]:
    _, middle, dark = look.stone
    return [
        tube(5.8, 1.6, 0, 0.5, 1.6, dark), tube(4.4, 1, 0, 2, 1.6, look.trim), block(2.6, 7.4, 2.6, 0, 2.6, 1.6, team), block(3.4, 2.8, 3.4, 0, 9.4, 1.6, middle),
        bar((0, 11.4, 1.6), (0, 12.8, -4), 1.6, 1.6, look.trim, 0.4), block(2.8, 2.2, 2.4, 0, 9.8, 4.4, dark),
        bar((0, 12.4, -4), (0, 7.2, -4), 0.35, 0.35, builds.INK), block(2.8, 0.9, 2.8, 0, 6.4, -4, dark), block(2.4, 2.4, 2.4, 0, 4, -4, look.glow[1], (0, 14, 0)),
        *(block(0.5, 2.2, 0.8, s * 1.4, 4.8, -4, dark, (0, 0, s * 8)) for s in (-1, 1)),
    ]  # fmt: skip


def _radar(look: Look, team: Paint) -> list[Part]:
    light, middle, dark = look.stone
    return [
        block(5.8, 1, 8, 0, 0.5, 0.6, dark), block(5.2, 3.6, 6.4, 0, 1, 0.8, middle), block(5.7, 0.8, 6.9, 0, 4.4, 0.8, team),
        block(3.4, 1.8, 0.6, 0, 2, -2.5, look.glow[1]), tube(1.4, 4, 0, 5, 0.8, dark),
        Part("tube", (6, 0.9, 6), (0, 10, 0), light, (58, 0, 0)), Part("tube", (4.6, 1.1, 4.6), (0, 10.1, -0.1), look.trim, (58, 0, 0)), Part("tube", (3.4, 1.3, 3.4), (0, 10.2, -0.2), light, (58, 0, 0)),
        bar((0, 10, 0), (0, 11.7, -2.6), 0.5, 0.5, dark), ball(1.4, 0, 11, -2.7, look.glow[0]),
    ]  # fmt: skip


MACHINES: dict[str, Machine] = {
    "Dropper": _dropper, "Upgrader": _upgrader,
    "Vault": _vault, "Generator": _generator, "Furnace": _furnace, "Tank": _tank, "Crane": _crane, "Radar": _radar,
}  # fmt: skip
