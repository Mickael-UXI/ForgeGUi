"""A lane to run along, land after land, between two steps of cliffs, as the maps of speed, race
and escape games are built.

From above, with the back at -z: the lobby is in front, with the start, the shops and two fields.
The lane goes to the back, where the trophy stands. Each land has a floor of two tones like a
board, cliffs with what grows there, and one thing to remember it by; bunting hangs where one
ends and the next begins. Its pieces are in ``lane_builds``.
"""

from __future__ import annotations

import random
from collections.abc import Callable
from dataclasses import dataclass

from forge_studio.maps import builds, ground
from forge_studio.maps import lane_builds as pieces
from forge_studio.maps.forms import shade
from forge_studio.maps.kit import Kit, Maker, Rect, Wish
from forge_studio.maps.looks import Look
from forge_studio.maps.parts import Paint, Part, Plan, block
from forge_studio.maps.themes import LOOKS
from forge_studio.maps.words import words

HALF = 26.0  # of the lane
STEP1, STEP2 = 18.0, 30.0  # how high the two steps are
BACK1, BACK2 = 50.0, 76.0  # where the first step ends, and the second
LAND = 112.0  # how long a land is
LOBBY, END = 96.0, 64.0
TILE = 5.2  # of the floor, ten across
DARK = 290  # a floor whose red, green and blue add up to less is a dark one
LONG = 8  # lands after which the squares of the floor grow, or the parts would be too many
RIVER = 9.0  # how much of the lane a river takes
LANDS = ("meadow", "blossom", "desert", "jade", "canyon", "neon")  # in turn, when none are chosen
USUAL = 6


@dataclass(frozen=True)
class Style:
    trees: tuple[Maker, ...]
    mark: Callable[[Look, random.Random], list[Part]]
    peaks: tuple[str, str, str]  # two tones of rock, and the cap
    river: bool = False
    foot: Maker = pieces.block_bush  # what grows where the cliffs meet the lane
    drips: tuple[str, ...] = ()  # colours that hang over the edge besides the cap's own
    walls: tuple[str, ...] = ()  # three tones of the cliffs, if not the theme's own


_MEADOW = Style((pieces.block_tree, pieces.birch_tree, pieces.block_tree), pieces.windmill, ("#8F7FC4", "#A898D6", "#FFFFFF"))  # fmt: skip
STYLES = {
    "meadow": _MEADOW,
    "blossom": Style((pieces.blossom_tree, pieces.block_tree), pieces.giant_blossom, ("#C79BD8", "#D9B3E6", "#FFF0FA"), foot=pieces.blossom_tree, drips=("#FF8FC4", "#FFD454")),
    "desert": Style((pieces.cactus_tree, pieces.cactus_tree, pieces.block_tree), pieces.watchtower, ("#C4532F", "#D66A3A", "#F6E6C4"), foot=pieces.cactus_tree),
    "jade": Style((pieces.pine_tree, pieces.block_tree), pieces.pagoda, ("#B8502F", "#63A79D", "#5FB04A"), river=True, drips=("#4FCB7A",)),
    "canyon": Style((pieces.pine_tree, pieces.block_tree), pieces.rock_arch, ("#B4472C", "#7E5FC4", "#A88BE0")),
    "neon": Style((pieces.glow_mushroom, pieces.pine_tree), pieces.great_mushroom, ("#2C2466", "#3A2F80", "#6E5BD6"), foot=pieces.glow_mushroom, walls=("#2C2260", "#372A72", "#231B50")),
    "dragon": Style((pieces.pine_tree, pieces.cactus_tree), pieces.rock_arch, ("#5B2A4A", "#73355C", "#FF8A5C")),
    "jungle": Style((pieces.block_tree, pieces.pine_tree), pieces.pagoda, ("#3E6B4A", "#4F835B", "#CDEFC9"), river=True),
    "candy": Style((pieces.blossom_tree, pieces.pine_tree), pieces.giant_blossom, ("#F2A7C8", "#F7BED6", "#FFFFFF")),
    "snow": Style((pieces.pine_tree,), pieces.watchtower, ("#9FB4CE", "#B8CBE0", "#FFFFFF")),
    "haunted": Style((pieces.pine_tree, pieces.glow_mushroom), pieces.great_mushroom, ("#3B3552", "#4A4266", "#9C93C9")),
}  # fmt: skip


@dataclass(frozen=True)
class Land:
    """A stretch of the lane: from ``front`` to ``back``, which is nearer to -z."""

    number: int  # 0 is the lobby, and after the last land comes the end
    theme: str
    front: float
    back: float

    @property
    def long(self) -> float:
        return self.front - self.back

    @property
    def middle(self) -> float:
        return (self.front + self.back) / 2


def themes_of(wish: Wish) -> list[str]:
    """Which lands come, in order: the chosen ones, or the wished theme first and then the rest."""
    order = wish.zones or (wish.theme, *(t for t in LANDS if t != wish.theme))
    count = wish.places or (len(wish.zones) if wish.zones else USUAL)
    return [order[i % len(order)] for i in range(count)]


def lane(kit: Kit) -> Plan:
    wish, say = kit.wish, words(kit.wish.language)
    themes = themes_of(wish)
    long = LAND * wish.roomy
    total = LOBBY + long * len(themes) + END
    front = total / 2
    lands = [Land(i + 1, t, front - LOBBY - long * i, front - LOBBY - long * (i + 1)) for i, t in enumerate(themes)]  # fmt: skip
    lobby = Land(0, themes[0], front, front - LOBBY)
    end = Land(len(themes) + 1, themes[-1], lands[-1].back, -front)
    kit.density /= max(1.0, long * len(themes) / (LAND * USUAL)) ** 0.6  # or it is too heavy
    tile = TILE * max(1.0, long * len(themes) / (LAND * LONG)) ** 0.5
    rect: Rect = (-BACK2 - 2, -front, BACK2 + 2, front)
    kit.level(-HALF, -front, HALF, front, 0.0)
    for side in (-1, 1):
        kit.level(side * HALF, -front, side * BACK1, front, STEP1)
        kit.level(side * BACK1, -front, side * BACK2, front, STEP2)

    for land in (lobby, *lands, end):
        with kit.dressed(LOOKS[land.theme]):
            _floor(kit, land, tile)
            for side in (-1, 1):
                _steps(kit, land, side)
                _peaks(kit, land, side)
            _sky(kit, land)
    with kit.dressed(LOOKS[lobby.theme]):
        _lobby(kit, lobby, say)
        _green(kit, lobby)
    for land in lands:
        with kit.dressed(LOOKS[land.theme]):
            _land(kit, land, say)
            _green(kit, land)
    with kit.dressed(LOOKS[end.theme]):
        _finish(kit, end, say)
        _green(kit, end)
    ground.sea(kit, rect)
    return kit.plan(rect)


# --- the lane and its cliffs ----------------------------------------------------------------------


def _check(paint: Paint) -> Paint:
    """The second tone of the board: lighter on a dark floor, darker on a light one."""
    dark = sum(int(paint.color[i : i + 2], 16) for i in (1, 3, 5)) < DARK
    return shade(paint, 0.14 if dark else -0.09)


def _floor(kit: Kit, land: Land, tile: float) -> None:
    """Two near tones like a board, with a few coloured squares that look like flowers from far."""
    look, style = kit.look, STYLES[land.theme]
    left = -HALF + (RIVER if style.river and land.number else 0.0)
    low = ground.SEA - 1
    parts = [block(HALF - left, -low, land.long, (HALF + left) / 2, low, land.middle, look.ground[0], name="Floor")]  # fmt: skip
    across, along = round(2 * HALF / tile), max(1, round(land.long / tile))
    w, d = 2 * HALF / across, land.long / along
    for i in range(across):
        x = -HALF + (i + 0.5) * w
        if x - w / 2 < left - 0.1:
            continue
        for j in range(along):
            if (i + j) % 2:
                parts.append(block(w - 0.1, 0.4, d - 0.1, x, -0.3, land.back + (j + 0.5) * d, _check(look.ground[0]), name="Floor"))  # fmt: skip
    rng = random.Random(f"specks{land.number}{kit.wish.seed}")
    for k in range(round(land.long / 14)):
        i, j = rng.randrange(across), rng.randrange(along)
        x = -HALF + (i + 0.5) * w
        if x - w / 2 >= left:
            parts.append(block(1.8, 0.3, 1.8, x, -0.12, land.back + (j + 0.5) * d, look.bloom[k % 3], name="Speck", ghost=True))  # fmt: skip
    if left > -HALF:
        water = look.sea[0]
        parts.append(block(RIVER, -low - 0.6, land.long, -HALF + RIVER / 2, low, land.middle, water, name="Water"))  # fmt: skip
        for k in range(round(land.long / 30)):
            z = land.back + 30 * k + rng.uniform(6, 20)
            parts.append(block(2.6, 0.7, 2.6, -HALF + rng.uniform(2.5, 6.5), -0.7, z, Paint("#FFB23F"), (0, rng.uniform(0, 90), 0), name="Ring", ghost=True))  # fmt: skip
    kit.put("Floor", "Ground", parts)


def _steps(kit: Kit, land: Land, side: int) -> None:
    """Two terraces of rock with their green on top, which hangs over the edge."""
    look, rng = kit.look, random.Random(f"steps{land.number}{side}{kit.wish.seed}")
    low = ground.SEA - 1
    style = STYLES[land.theme]
    drips = (look.cap[1], look.cap[1], *(Paint(c) for c in style.drips))
    earth = tuple(Paint(c) for c in style.walls) or look.earth
    parts: list[Part] = []
    for near, far, high, tone in ((HALF, BACK1, STEP1, 0), (BACK1, BACK2, STEP2, 1)):
        for z, w in ground._pieces(rng, land.back, land.front):
            face = near + (rng.uniform(0, 0.8) if near == HALF else 0.0)
            deep = far - face
            k = rng.randrange(3)
            parts.append(block(deep, high - 1.6 - low, w, side * (face + deep / 2), low, z, earth[(k + tone) % 3], name="Rock"))  # fmt: skip
            lip = far - near + 1.2
            parts.append(block(lip, 1.6, w, side * (near - 1.2 + lip / 2), high - 1.6, z, look.cap[0], name="Top"))  # fmt: skip
        z = land.back + rng.uniform(0.5, 2.5)
        apart = (1.3, 3.9) if near == HALF else (7.0, 12.0)  # the far edge is seen less
        while z < land.front - 4:
            wide, hang = rng.uniform(2.4, 4.0), rng.uniform(1.0, 4.6)
            parts.append(block(0.7, hang, wide, side * (near - 0.8), high - 1.6 - hang, z + wide / 2, rng.choice(drips), name="Drip"))  # fmt: skip
            z += wide + rng.uniform(*apart)
    for _ in range(round(land.long / 16)):
        s, y = rng.uniform(2.6, 4.8), rng.uniform(1.0, STEP1 - 9)
        z = rng.uniform(land.back + 3, land.front - 3)
        patch = shade(earth[rng.randrange(3)], rng.choice((-0.14, 0.12)))
        parts.append(block(0.5, s, s, side * (HALF - 0.1), y, z, patch, name="Patch", ghost=True))
    for _ in range(round(land.long / 36)):
        z = rng.uniform(land.back + 3, land.front - 3)
        parts.append(block(1.0, 1.4, 1.8, side * (HALF - 0.1), rng.uniform(1.5, 9), z, look.stone[2], name="Stone", ghost=True))  # fmt: skip
    kit.put("Cliffs", "Cliffs", parts)
    kit.put("Fence", "Props", pieces.fence(look, land.back, land.front, side * (HALF + 0.6), STEP1, rng))  # fmt: skip


def _peaks(kit: Kit, land: Land, side: int) -> None:
    rng = random.Random(f"peaks{land.number}{side}{kit.wish.seed}")
    rock, other, cap = STYLES[land.theme].peaks
    tones = (Paint(rock), Paint(other), Paint(cap))
    count = max(1, round(land.long / 56))
    for i in range(count):
        z = land.back + land.long * (i + 0.5) / count + rng.uniform(-6, 6)
        x = side * (BACK2 + 36 + rng.uniform(0, 20))
        number = 8 * land.number + 2 * i + (side > 0)  # or two tops could share a plane
        lift, foot = 0.29 * (number % 17), ground.SEA - 1 - 0.23 * (number % 7)
        size = 1.0 if (land.number + i + (side > 0)) % 2 else 0.72  # high and low in turns
        kit.put(
            "Peak",
            "Cliffs",
            pieces.peak(tones, foot - lift, rng, size),
            (x, lift, z),
            backdrop=True,
        )


def _sky(kit: Kit, land: Land) -> None:
    rng = random.Random(f"sky{land.number}{kit.wish.seed}")
    white = Paint("#FFFFFF") if land.theme not in ("neon", "haunted") else Paint("#9D8FD8")
    for side in (-1, 1):
        at = (side * rng.uniform(46, 90), rng.uniform(58, 84), rng.uniform(land.back, land.front))
        kit.put("Cloud", "Sky", pieces.cloud_blocks(white, rng), at, backdrop=True)
    # Some far above the way, which is what one sees of the sky from down there.
    at = (rng.uniform(-36, 36), rng.uniform(78, 104), rng.uniform(land.back, land.front))
    kit.put("Cloud", "Sky", pieces.cloud_blocks(white, rng), at, scale=1.2, backdrop=True)
    if land.number == 2:
        kit.put("Balloon", "Sky", pieces.balloon(), (-70.0, 66.0, land.middle), backdrop=True)


# --- what stands on it ----------------------------------------------------------------------------


def _lobby(kit: Kit, lobby: Land, say: dict[str, str]) -> None:
    look, wish = kit.look, kit.wish
    front = lobby.front
    spawn = front - 30
    kit.put("Spawn", "Square", builds.spawn(look), (0.0, 0.2, spawn), tags=["Spawn"])
    kit.spot("Spawn", "spawn", 0, spawn, 1.4)
    words_on_it = (wish.title or say["lane"]).upper()
    kit.put("Title", "Square", builds.title(look, words_on_it), (0.0, 0.0, front - 6), scale=0.9)
    for side, key, paint in ((-1, "fastest", look.trim), (1, "wins", builds.TEAMS[4])):
        kit.put("Board", "Square", builds.board(look, say[key], shade(paint, -0.25)),
                (side * 17.0, 0.2, front - 22), 180 - 70 * side, tags=["Leaderboard"])  # fmt: skip
    stalls = ((-1, "Shop", builds.shop(look, say["shop"], builds.TEAMS[0])), (1, "Sell", builds.sell(look, say["sell"])))  # fmt: skip
    for side, name, parts in stalls:
        yaw = 180 + 90 * side  # its counter looks to the middle
        kit.put(name, "Square", parts, (side * 17.0, 0.2, front - 50), yaw, tags=[name])
        kit.spot(name, "shop", side * 7.5, front - 50, 0.3, yaw)
    for side in (-1, 1):
        kit.put("Farm", "Square", pieces.farm(look), (side * 15.5, 0.2, front - 74))
    ground.path(kit, (-4.5, lobby.back + 2, 4.5, spawn - 9), "Way", 0.05)
    kit.keep(-HALF, lobby.back, HALF, front)


def _land(kit: Kit, land: Land, say: dict[str, str]) -> None:
    look, style, number = kit.look, STYLES[land.theme], land.number
    name = say.get(land.theme, land.theme).upper()
    kit.put("Bunting", "Props", pieces.bunting(f"{number} - {name}", shade(look.belt[0], -0.1), HALF), (0.0, 0.0, land.front))  # fmt: skip
    kit.spot(f"Gate{number}", "gate", 0, land.front, 0.1)
    kit.put(f"Checkpoint{number}", "Lines", [block(2 * HALF - 0.4, 0.24, 1.6, 0, 0, 0, pieces.WHITE, ghost=True)],
            (0.0, 0.0, land.front - 4), tags=["Checkpoint"], attributes={"Zone": number})  # fmt: skip
    kit.put("Line", "Lines", [block(2 * HALF - 0.4, 0.22, 1.0, 0, 0, 0, pieces.WHITE, ghost=True)], (0.0, 0.0, land.middle))  # fmt: skip
    kit.spot(f"Zone{number}", "zone", 0, land.front - 10, 0.1)
    for j in range(kit.wish.slots):
        x = (-1) ** j * (6.0 + 3.0 * (j % 4))
        z = land.front - 14 - (land.long - 24) * (j + 0.5) / kit.wish.slots
        kit.spot(f"Zone{number}Slot{j + 1}", "slot", x, z, 0.1)

    side = 1 if number % 2 else -1
    mark = style.mark(look, random.Random(f"mark{number}{kit.wish.seed}"))
    yaw = 90 if side > 0 else 270  # its front looks to the lane
    z = land.middle - land.long * 0.12
    kit.put("Landmark", "Landmarks", mark, (side * (HALF + 13), STEP1, z), yaw, attributes={"Zone": number})  # fmt: skip
    kit.keep(side * (HALF + 2), z - 11, side * BACK1, z + 11)
    house = -side
    z = land.middle + land.long * 0.18
    roof = pieces.ROOFS[number % 2]
    kit.put("House", "Props", pieces.block_house(look, roof), (house * (HALF + 14), STEP1, z), 90 if house > 0 else 270)  # fmt: skip
    kit.keep(house * (HALF + 3), z - 8, house * BACK1, z + 8)
    extra = (pieces.block_well(look), pieces.hay(look))[number % 2]
    z = land.middle - land.long * 0.3
    kit.put("Extra", "Props", extra, (house * (HALF + 10), STEP1, z))
    kit.keep(house * (HALF + 4), z - 5, house * (HALF + 16), z + 5)
    _posts(kit, land.front - 4)
    # Small things at the foot of the cliffs, where nobody has to run.
    foot = random.Random(f"foot{number}{kit.wish.seed}")
    z, turn = land.front - 18, number % 2
    while z > land.back + 8:
        side = 1 if style.river else (-1) ** turn  # a river takes the left edge
        kit.grow(style.foot, side * (HALF - 0.2), z, 0.5, foot.uniform(0.5, 0.6), y=0.0)
        z, turn = z - foot.uniform(30, 40), turn + 1


def _posts(kit: Kit, z: float) -> None:
    """The striped posts on both sides, high above the lane."""
    for wall in (-1, 1):
        kit.put("Post", "Props", pieces.striped_post(), (wall * (HALF + 3.6), STEP1, z), scale=1.45, model="Post")  # fmt: skip
        kit.keep(wall * (HALF + 0.5), z - 4, wall * (HALF + 7), z + 4)


def _finish(kit: Kit, end: Land, say: dict[str, str]) -> None:
    kit.put("Bunting", "Props", pieces.bunting(say["goal"], shade(pieces.RED, -0.1), HALF), (0.0, 0.0, end.front))  # fmt: skip
    squares = []
    for row in range(2):
        for i in range(13):
            paint = pieces.GOLD if (i + row) % 2 else pieces.WHITE
            squares.append(block(4.0, 0.26, 4.0, -24.0 + 4.0 * i, 0, -4.0 * row, paint, ghost=True))
    kit.put("FinishLine", "Lines", squares, (0.0, 0.0, end.front - 12), tags=["Finish"])
    trophy = end.back + 18
    kit.put("Trophy", "Landmarks", pieces.trophy(), (0.0, 0.0, trophy))
    kit.spot("Finish", "goal", 0, trophy + 16, 0.1)
    _posts(kit, end.front - 4)


# --- what grows -----------------------------------------------------------------------------------


def _green(kit: Kit, land: Land) -> None:
    """Large crowns on the upper step, a few things on the lower one, and flowers on the lane."""
    rng, style, dense = kit.rng, STYLES[land.theme], min(kit.density, 1.3)
    if dense <= 0:
        return
    trees = style.trees
    for side in (-1, 1):
        for i, x in enumerate((BACK1 + 6, BACK1 + 17)):
            z = land.back + 5 + 9 * i
            while z < land.front - 3:
                kit.grow(rng.choice(trees), side * (x + rng.uniform(-2, 2)), z, 2.6, rng.uniform(1.7, 2.2))  # fmt: skip
                z += rng.uniform(16, 20) / dense
        z = land.back + 8
        while z < land.front - 4:
            kit.grow(rng.choice(trees), side * rng.uniform(HALF + 9, HALF + 17), z, 2.4, rng.uniform(1.2, 1.6))  # fmt: skip
            make = pieces.flower_tuft if rng.random() < 0.6 else pieces.block_bush
            kit.grow(make, side * rng.uniform(HALF + 3, HALF + 9), z + rng.uniform(-6, 6), 1.2, rng.uniform(0.9, 1.3))  # fmt: skip
            z += rng.uniform(22, 28) / dense
    # A few flowers on the lane itself, so that no stretch of it is empty; never high enough to stop one.
    left = -HALF + (RIVER + 1.5 if style.river and land.number else 2.0)
    z, turn = land.back + 8, 0
    while z < land.front - 4:
        kit.grow(pieces.flower_tuft, rng.uniform(-6, 6), z + rng.uniform(-3, 3), 1.0, rng.uniform(0.9, 1.2), y=0.0)  # fmt: skip
        low, high = (left, -15.0) if turn % 2 else (15.0, HALF - 2)
        if rng.random() < 0.7 * dense:
            kit.grow(pieces.flower_tuft, rng.uniform(low, high), z + 11 + rng.uniform(-4, 4), 1.0, rng.uniform(0.8, 1.2), y=0.0)  # fmt: skip
        z, turn = z + 24, turn + 1
