"""Two castles at the ends of a walled field, and between them zones to capture.

From above, with the back at -z: the red castle lies to the left and the blue one to the right.
Everything on the field is there twice, the second time turned by half around the middle, so that no
team has it easier. Behind the field sit those who watch; before it, higher up and behind glass, wait
those who come too late.
"""

from __future__ import annotations

import itertools
import math
import random
from dataclasses import dataclass
from typing import Any

from forge_studio.maps import builds, ground
from forge_studio.maps.forms import cone, shade, star
from forge_studio.maps.kit import Kit, Rect, Wish
from forge_studio.maps.looks import Look
from forge_studio.maps.parts import Paint, Part, Plan, Thing, Vec, ball, block, tube, wedge
from forge_studio.maps.words import words

TEAMS = (("Red", builds.TEAMS[0]), ("Blue", builds.TEAMS[1]))
WIDE, DEEP = 46.0, 38.0  # of a castle
GATE = 15.0  # how wide its gates are
ROUND = 17.0  # how wide a zone is
HILL, UP, RAMP = (
    12.0,
    6.0,
    14.0,
)  # half of the hill in the middle, its height, and how long its ramps are
RISE, SLOPE, WAY = 9.0, 24.0, 16.0  # of the lobby, and how long and wide the ramps down from it are
WALL = 3.0  # how thick the walls around the field are
ROWS, SEAT, STEP = 5, 4.0, 2.5  # of the stands: rows, how deep each is, and how much higher
SKIN = tuple(Paint(c) for c in ("#F2C79B", "#C98F62", "#8A5A3B"))


@dataclass(frozen=True)
class Field:
    """Half of how large everything is, measured from the middle of the map."""

    long: float  # to the gate of a castle
    lane: float  # to the middle of a lane at the side
    deep: float  # to the walls
    middle: tuple[float, ...]  # x of the zones in the middle lane
    sides: tuple[float, ...]  # and of those in each lane at the side

    @property
    def door(self) -> float:
        """Here a team comes out of the lobby, and out of the side of its castle."""
        return self.long + DEEP / 2

    @property
    def out(self) -> float:
        return self.long + DEEP + 9

    @property
    def ridges(self) -> list[tuple[float, float, float]]:
        """x, z and length of the rocks in the left half: beside the hill and beside a castle one
        gets from lane to lane, and in long fields between them too."""
        start, end, gap = -self.long + 9, -HILL - 6, 13.0
        count = max(1, round((end - start) / 34))
        long = (end - start - gap * (count - 1)) / count
        z = (HILL + self.lane - 9) / 2
        return [(start + long / 2 + i * (long + gap), s * z, long) for i in range(count) for s in (-1, 1)]  # fmt: skip

    @property
    def zones(self) -> list[tuple[float, float]]:
        lanes = ((-self.lane, self.sides), (0.0, self.middle), (self.lane, self.sides))
        return sorted((x, z) for z, row in lanes for x in row)


def arena(kit: Kit) -> Plan:
    field, hideouts = _field(kit.wish)
    look = kit.look
    front = field.deep + WALL + SLOPE + 34
    land: Rect = (-field.out, -field.deep - WALL - ROWS * SEAT - 8, field.out, front)
    kit.level(land[0], land[1], land[2], field.deep + WALL, 0)
    _keep(kit, field)
    _lanes(kit, field)
    _hill(kit, field)
    _ridges(kit, field)
    for number, (x, z) in enumerate(field.zones, 1):
        letter = chr(ord("A") + number - 1)
        y = UP if (x, z) == (0, 0) else 0.0
        kit.put(f"Zone{number}", "Zones", zone(look, letter), (x, y, z), tags=["CaptureZone"], attributes={"Zone": number})  # fmt: skip
        kit.spot(f"Zone{number}", "zone", x, z, y + 0.7)
    _covers(kit, hideouts)
    for (team, paint), s in zip(TEAMS, (-1, 1), strict=True):
        name = words(kit.wish.language)[team.lower()]
        yaw = 270.0 if s < 0 else 90.0
        kit.stand(castle(look, team, paint, name), (s * field.long, 0, 0), yaw)
        kit.spot(f"{team}Spawn", "team", s * (field.long + 13), 0, 1.3, yaw)
    _plants(kit, field)
    _stands(kit, field)
    _lobby(kit, field, land)
    ground.floor(kit, (land[0], land[1], land[2], field.deep + WALL))
    ground.edge(kit, land, ("front",), "Low")
    ground.edge(kit, land, ("front",), "High", RISE)
    _, z0, x1, z1 = land
    back = x1 - 52
    for s, side in ((-1, "Left"), (1, "Right")):
        ground.cliffs(kit, back + 8, s * (52 + back / 2 + 4), z0 + 3, 180, tag=f"Back{side}")
        ground.cliffs(kit, z1 - z0 - 6, s * (x1 - 3), (z0 + z1) / 2 - 3, 180 - 90 * s, tag=side)
    ground.sea(kit, land)
    ground.floor(kit, (-52, z0 - 14, 52, z0), 0, "Behind")  # the stands need more room than others
    ground.mountain(kit, z0 - 62)
    ground.clouds(kit, land)
    return kit.plan(land)


# --- where everything lies ------------------------------------------------------------------------


def _field(wish: Wish) -> tuple[Field, list[tuple[float, float]]]:
    """With all that one hides behind. When there is no room for it the field gets longer."""
    for longer in itertools.count(step=5.0):
        field = _measured(wish.places or 3, wish.roomy, longer)
        if len(spots := _spots(field, wish.slots)) == wish.slots:
            return field, spots
    raise AssertionError


def _measured(count: int, roomy: float, longer: float) -> Field:
    """A third of the zones lies in each lane; what is left over lies in the middle one."""
    beside = (count + 1) // 3
    inner = count - 2 * beside
    first, pitch = max(38.0, 40 * roomy), max(27.0, 36 * roomy)
    pairs = [first + pitch * i for i in range(inner // 2)]
    middle = sorted([*(-x for x in pairs), *([0.0] if inner % 2 else []), *pairs])
    long = max(56 * roomy, 14.0 * beside, (pairs[-1] if pairs else 0) + 20) + longer
    sides = tuple(2 * long * ((i + 0.5) / beside - 0.5) for i in range(beside))
    lane = max(32.0, 36 * roomy)
    return Field(long, lane, lane + max(13.0, 14 * roomy), tuple(middle), sides)


def _keep(kit: Kit, field: Field) -> None:
    kit.keep(-field.long - DEEP - 5, -WIDE / 2 - 4, field.long + DEEP + 5, WIDE / 2 + 4)
    for s in (-1, 1):
        kit.keep(-field.door - 8, s * field.lane - 9, field.door + 8, s * field.lane + 9)
        for end in (-1, 1):
            kit.keep(end * field.door - 9, 0, end * field.door + 9, s * (field.deep + WALL))
    kit.keep(-HILL - 4, -field.lane, HILL + 4, field.lane)


def _twice(kit: Kit, name: str, folder: str, parts: list[Part], at: Vec, yaw: float = 0.0, **more: Any) -> None:  # fmt: skip
    """Here, and where the other team finds it."""
    for s, turn in ((1, 0), (-1, 180)):
        kit.put(name, folder, parts, (s * at[0], at[1], s * at[2]), yaw + turn, model=kit.named(more.get("model", name)), tags=more.get("tags", ()))  # fmt: skip


# --- the field ------------------------------------------------------------------------------------


def _lanes(kit: Kit, field: Field) -> None:
    for s, side in ((-1, "Back"), (1, "Front")):
        z = s * field.lane
        ground.path(kit, (-field.door - 6, z - 6, field.door + 6, z + 6), f"Lane{side}")
        for end, name in ((-1, "Red"), (1, "Blue")):
            x, inner = end * field.door, s * (WIDE / 2 + 0.5)
            near, far = sorted((inner, s * (field.deep if s > 0 else field.lane - 6)))
            ground.path(kit, (x - 6, near, x + 6, far), f"Way{name}{side}", 0.05)
    for end, name in ((-1, "Red"), (1, "Blue")):
        x0, x1 = sorted((end * (HILL + RAMP - 1), end * (field.long - 0.5)))
        ground.path(kit, (x0, -7, x1, 7), f"Middle{name}")


def _hill(kit: Kit, field: Field) -> None:
    """Neither castle can be seen from the other one, because this lies between them."""
    look = kit.look
    light, middle, dark = look.stone
    size = 2 * HILL
    parts = [
        block(size, UP - 0.4, size, 0, 0, 0, middle, name="Hill"),
        block(size + 1.6, 1.2, size + 1.6, 0, -0.2, 0, dark, name="Foot"),
        block(size + 0.8, 0.8, size + 0.8, 0, UP - 1, 0, look.trim, name="Rim"),
        block(size - 1.2, 0.5, size - 1.2, 0, UP - 0.44, 0, light, name="Top"),
    ]
    for s, t in itertools.product((-1, 1), repeat=2):
        parts += [
            block(3, UP + 2.2, 3, s * (HILL - 0.6), 0, t * (HILL - 0.6), light, name="Post"),
            block(1.8, 1.8, 1.8, s * (HILL - 0.6), UP + 2.4, t * (HILL - 0.6), look.glow[0], (0, 45, 0), name="Light"),
        ]  # fmt: skip
    kit.put("Hill", "Ground", parts)
    kit.level(-HILL, -HILL, HILL, HILL, UP)
    for s, name in ((-1, "Red"), (1, "Blue")):
        ground.ramp(kit, s * HILL, 0, 0, UP, RAMP, 12, name, 90 if s > 0 else 270)
    kit.put("Arch", "Landmarks", look.arch(look), (0, 0, 0), 90, model=kit.named("Arch"))
    if 0.0 not in field.middle:
        glow, other = look.glow[1], look.bloom[2]
        boost = [tube(9, 0.6, 0, 0, 0, dark, name="Rim"), tube(7.6, 0.6, 0, 0.14, 0, glow, name="Pad"),
                 *star(5, 1.4, 0, 5.4, 0, look.trim, ghost=True, name="Star"), ball(1.4, 0, 1.2, 0, other, ghost=True, name="Spark")]  # fmt: skip
        kit.put("Boost", "Zones", boost, (0, UP + 0.06, 0), tags=["Boost"])


def _ridges(kit: Kit, field: Field) -> None:
    """Rock between the lanes, with openings."""
    for i, (x, z, long) in enumerate(field.ridges):
        _twice(kit, f"Ridge{i + 1}", "Cliffs", ground.ridge(kit, long, str(i)), (x, 0, z))
        for s in (-1, 1):
            kit.keep(s * x - long / 2 - 1, s * z - 6, s * x + long / 2 + 1, s * z + 6)


def zone(look: Look, letter: str) -> list[Part]:
    """What a team stands on to capture it. Its colour is what scripts change."""
    light, _, dark = look.stone
    parts = [
        tube(ROUND, 0.5, 0, 0, 0, dark, name="Rim"), tube(ROUND - 1.4, 0.5, 0, 0.12, 0, builds.WHITE, name="Color"),
        tube(ROUND - 3.4, 0.5, 0, 0.24, 0, light, name="Floor"), tube(5.6, 0.5, 0, 0.34, 0, look.glow[0], name="Core"),
        *(block(0.5, 11, 0.5, s * 2.6, 0.9, 0, look.trim, ghost=True, name="Pole") for s in (-1, 1)),
        block(6.8, 6.8, 1, 0, 8.6, 0, look.trim, ghost=True, name="Frame"),
    ]  # fmt: skip
    for turn in (0.0, 180.0):
        s = -1 if turn == 0 else 1
        parts.append(block(5.8, 5.8, 0.4, 0, 9.1, s * 0.6, shade(look.belt[0], -0.35), (0, turn, 0), ghost=True, name="Letter", text=letter, ink=builds.WHITE))  # fmt: skip
    for i in range(4):
        a = math.radians(45 + 90 * i)
        x, z = (ROUND / 2 + 0.4) * math.sin(a), (ROUND / 2 + 0.4) * math.cos(a)
        parts += [block(1.5, 2.4, 1.5, x, 0, z, dark, (0, 45, 0), name="Post"), ball(1.5, x, 2.3, z, look.glow[0], name="Light")]  # fmt: skip
    return parts


# --- what one hides behind ------------------------------------------------------------------------


def _covers(kit: Kit, spots: list[tuple[float, float]]) -> None:
    kinds, rng = _hideouts(kit.look), random.Random("covers")
    for i, (x, z) in enumerate(spots):
        name, parts = kinds[i % len(kinds)]
        _twice(kit, name, "Field", parts, (x, 0, z), 90 + rng.uniform(-16, 16), tags=["Cover"])
        for s in (-1, 1):
            kit.keep(s * x - 6, s * z - 6, s * x + 6, s * z + 6)


def _spots(field: Field, count: int) -> list[tuple[float, float]]:
    """In the left half, each as far as can be from all others and from the zones. It stops when
    they would come too close to each other."""
    half, room = 4.8, 4.2  # of what stands there, and for a figure to walk around it
    busy: list[Rect] = [
        *((x - w / 2, z - 5, x + w / 2, z + 5) for x, z, w in field.ridges),
        (-HILL - RAMP - 1, -HILL, 0, HILL), (-HILL - 1, -24, 0, 24),  # the arch
        (-field.out, -WIDE / 2, -field.long, WIDE / 2), (-field.long, -9, -field.long + 9, 9),
        *((-field.door - 7, s * field.deep, -field.door + 7, s * WIDE / 2) for s in (-1, 1)),
    ]  # fmt: skip

    def free(x: float, z: float) -> bool:
        if any(math.hypot(x - a, z - b) < ROUND / 2 + half + 0.6 for a, b in field.zones):
            return False
        out = half + room - 1.4
        return not any(min(a, c) - out < x < max(a, c) + out and min(b, d) - out < z < max(b, d) + out for a, b, c, d in busy)  # fmt: skip

    across, along = int((field.out - 14) / 2), int((field.deep - half - 1) / 1.5)
    places = [(-2.0 * i - 1, 1.5 * j) for i in range(across) for j in range(-along, along + 1) if free(-2.0 * i - 1, 1.5 * j)]  # fmt: skip
    chosen: list[tuple[float, float]] = []

    def away(spot: tuple[float, float]) -> float:
        """From the next cover, on both halves; a zone may be a little nearer."""
        x, z = spot
        others = [(-x, -z), *((s * a, s * b) for a, b in chosen for s in (-1, 1))]
        nearest = min(math.hypot(x - a, z - b) for a, b in others)
        return min(nearest, *(1.3 * math.hypot(x - a, z - b) for a, b in field.zones))

    for _ in range(count):
        spot = max(places, key=away)
        if away(spot) < 2 * half:
            break
        chosen.append(spot)
    return chosen


def _hideouts(look: Look) -> list[tuple[str, list[Part]]]:
    """Up to nine studs wide and four deep, looking to -z."""
    light, middle, dark = look.stone
    wood, plank = look.wood
    wall = [block(9, 4.4, 2.2, 0, 0, 0, middle), block(9.6, 0.9, 3, 0, -0.1, 0, dark), block(9.5, 0.8, 2.9, 0, 4.3, 0, look.trim),
            *(block(2, 1.7, 2.1, x, 5, 0, light) for x in (-3.6, 0, 3.6)), *(block(1.7, 2, 2.6, x, 1.4, 0, light) for x in (-2.6, 2.6))]  # fmt: skip
    crates = [p.moved(at, yaw) for size, at, yaw in ((4.2, (-2.3, 0, 0), 4), (3.8, (2.2, 0, 0.2), -7), (3.4, (-0.6, 4.2, 0), 22)) for p in builds.crate(look, size)]  # fmt: skip
    barrels = [p.moved(at, 0) for at in ((-3, 0, 0), (0.2, 0, 0.5), (3.2, 0, -0.2), (-1.4, 3.6, 0.2)) for p in builds.barrel(look)]  # fmt: skip
    column = [block(5.6, 1.4, 5.6, -1.4, -0.1, 0, dark), tube(4.4, 7.4, -1.4, 1.2, 0, light), tube(5, 0.8, -1.4, 2.2, 0, look.trim), tube(5, 0.8, -1.4, 7.8, 0, middle),
              Part("tube", (3.6, 3.6, 3.6), (3.4, 1.6, 0.2), light, (0, 24, 90)), Part("tube", (4, 0.7, 4), (3.2, 1.7, 0.2), look.trim, (0, 24, 90))]  # fmt: skip
    stakes = [block(9.4, 0.8, 0.8, 0, y, 0.7, wood) for y in (1.5, 3.9)]
    for i in range(6):
        x, high = -3.9 + 1.56 * i, 5.4 + 0.8 * (i % 2)
        stakes += [block(1.4, high, 1.3, x, 0, 0, plank if i % 2 else wood), wedge(1.4, 1.5, 1.3, x, high - 0.02, 0, look.wood[1])]  # fmt: skip
    return [("Barricade", wall), ("Crates", crates), ("Column", column), ("Barrels", barrels), ("Stakes", stakes)]  # fmt: skip


# --- the castles ----------------------------------------------------------------------------------


def castle(look: Look, team: str, paint: Paint, name: str) -> Thing:
    """Its gate at z 0 looks to -z; on both sides is another one."""
    light, middle, dark = look.stone
    dusk = shade(paint, -0.3)
    side, half = WIDE / 2 - 1.5, GATE / 2
    parts = [
        block(WIDE + 3, 1.2, DEEP + 3, 0, -0.65, DEEP / 2, dark, name="Plinth"),
        block(WIDE, 0.6, DEEP, 0, 0.2, DEEP / 2, light, name="Floor"),
        block(11.6, 0.5, DEEP - 9, 0, 0.42, DEEP / 2 - 4, look.trim, name="Border"),
        block(10.2, 0.5, DEEP - 9.8, 0, 0.54, DEEP / 2 - 4, paint, name="Carpet"),
        block(WIDE - 6, 18, 3, 0, 0.7, DEEP - 1.5, middle, name="Back"),
        block(WIDE - 6, 1.2, 4, 0, 18.6, DEEP - 1.5, paint, name="Coping"),
        block(GATE + 1, 4.6, 3.2, 0, 12.4, 1.5, middle, name="Lintel"),
        block(GATE + 3.4, 6.4, 1.2, 0, 11.7, -0.5, look.trim, name="Frame"),
        block(GATE + 2, 5, 1.2, 0, 12.4, -0.9, dusk, name="Board", text=name, ink=builds.WHITE),
        block(14, 12.6, 0.6, 0, 3, DEEP - 3.2, look.trim, name="Banner"),
        block(12.6, 11.4, 0.8, 0, 3.6, DEEP - 3.4, dusk, name="Banner"),
        *star(7.4, 0.9, 0, 9.4, DEEP - 3.9, builds.WHITE, name="Crest"),
    ]  # fmt: skip
    for s in (-1, 1):
        long = WIDE / 2 - half - 3
        parts += [
            block(long, 14, 3, s * (half + long / 2), 0.7, 1.5, middle, name="Wall"),
            block(long + 0.4, 1.1, 4, s * (half + long / 2), 14.5, 1.5, paint, name="Coping"),
            block(2.6, 12, 4.4, s * (half + 1.2), 0.5, 1.5, light, name="Jamb"),
            block(1.2, 5.6, 0.7, s * (half + 7.2), 4.6, -0.2, look.glow[0], name="Slit"),
            *(block(2.6, 2.2, 2.4, s * (half + x), 15.5, 1.5, light, name="Merlon") for x in (4.6, 9.4)),
        ]  # fmt: skip
        for z0, z1 in ((3.0, DEEP / 2 - half), (DEEP / 2 + half, DEEP - 3.0)):
            parts += [
                block(3, 12, z1 - z0, s * side, 0.7, (z0 + z1) / 2, middle, name="Wall"),
                block(4, 1.1, z1 - z0 + 0.3, s * side, 12.5, (z0 + z1) / 2, paint, name="Coping"),
            ]
        parts += [
            block(3.2, 3.4, GATE + 1, s * side, 10.2, DEEP / 2, middle, name="Lintel"),
            block(4.2, 1, GATE + 1.4, s * side, 13.55, DEEP / 2, look.trim, name="Coping"),
            *(block(2.4, 2.2, 2.6, s * side, 14.4, DEEP / 2 + z, light, name="Merlon") for z in (-5.4, 0, 5.4)),
        ]  # fmt: skip
        for z, high in ((1.5, 19.0), (DEEP - 1.5, 25.0)):
            parts += _tower(look, paint, s * (WIDE / 2 - 1.5), z, high, s)
    pad = [tube(15, 0.6, 0, 0.7, 13, look.trim, name="Rim"), tube(13.6, 0.6, 0, 0.82, 13, dusk, name="Pad"),
           *(block(1.6, 0.4, 5.4, s * 1.7, 1.2 + 0.03 * s, 13, builds.WHITE, (0, -s * 42, 0), name="Arrow") for s in (-1, 1))]  # fmt: skip
    flag = [
        tube(8.4, 1.2, 0, 0.7, 0, dark, name="Foot"), tube(6.6, 1.1, 0, 1.8, 0, light, name="Foot"), tube(3, 0.7, 0, 2.8, 0, look.trim, name="Foot"),
        tube(0.7, 11, 0, 3.3, 0, look.wood[0], name="Pole"), ball(1.5, 0, 14, 0, look.trim, name="Knob"),
        block(6, 3.8, 0.4, 3.2, 9.8, 0, paint, ghost=True, name="Cloth"), block(2, 3, 0.4, 6.9, 10.4, 0, paint, (0, 0, 8), ghost=True, name="Cloth"),
    ]  # fmt: skip
    yard = [Thing(f"{team}Pad", "BaseParts", pad, tags=["TeamSpawn"], attributes={"Team": team}),
            Thing(f"{team}Flag", "BaseParts", flag, (0, 0, DEEP - 10), tags=["Flag"], attributes={"Team": team})]  # fmt: skip
    for s in (-1, 1):
        at = (s * (WIDE / 2 - 7), 0.8, DEEP - 6.5)
        yard.append(Thing("Crate" if s < 0 else "Barrel", "BaseParts", builds.crate(look, 4) if s < 0 else builds.barrel(look), at))  # fmt: skip
        yard.append(Thing("Rack", "BaseParts", _rack(look, paint), (s * (WIDE / 2 - 7), 0.8, 5), 0))
    return Thing(f"{team}Castle", "Castles", parts, tags=["Castle"], attributes={"Team": team}, children=yard)  # fmt: skip


def _tower(look: Look, paint: Paint, x: float, z: float, high: float, side: int) -> list[Part]:
    light, middle, dark = look.stone
    parts = [
        tube(11, 1.6, x, -0.6, z, dark, name="Tower"), tube(9.4, high, x, 0.6, z, light, name="Tower"),
        tube(9.9, 0.9, x, high * 0.45, z, middle, name="Tower"), tube(11, 1.4, x, high, z, look.trim, name="Tower"),
        *cone(12, 9, x, high + 1.3, z, paint, 4, name="Roof"),
        tube(0.5, 5, x, high + 9.8, z, look.wood[0], name="Pole"),
        block(3.8, 2.2, 0.3, x + 2.1 * side, high + 12.2, z, builds.WHITE if side < 0 else paint, ghost=True, name="Pennant"),
    ]  # fmt: skip
    for turn in (0, 90):  # a cross of light: a window to all four sides
        parts.append(
            block(1.6, 4, 9.7, x, high * 0.66, z, look.glow[0], (0, turn, 0), name="Window")
        )
    return parts


def _rack(look: Look, paint: Paint) -> list[Part]:
    """Swords and a shield, ready to be taken."""
    wood, _ = look.wood
    light, _, dark = look.stone
    parts = [block(7.4, 0.7, 1, 0, y, 0, wood) for y in (1.2, 4.2)]
    parts += [block(0.9, 6, 1.1, s * 3.4, 0, 0, wood) for s in (-1, 1)]
    for x in (-2.1, 2.1):
        parts += [block(0.8, 5, 0.3, x, 1.7, -0.8, light), block(2, 0.5, 0.6, x, 1.5, -0.8, look.trim), block(0.5, 1.4, 0.5, x, 0.2, -0.8, dark)]  # fmt: skip
    return [*parts, Part("tube", (3, 0.5, 3), (0, 3.4, -0.9), paint, (90, 0, 0)), Part("tube", (1.2, 0.5, 1.2), (0, 3.4, -1.2), look.trim, (90, 0, 0))]  # fmt: skip


# --- what grows on the field ----------------------------------------------------------------------


def _plants(kit: Kit, field: Field) -> None:
    """Whoever hides behind a tree should not have more of them than the others."""
    before = len(kit.things)
    ground.grove(kit, (-field.out + 7, -field.deep + 3, -HILL - 4, field.deep - 3), -1, 13)
    for plant in kit.things[before:]:
        x, y, z = plant.at
        kit.put(plant.name, plant.folder, plant.parts, (-x, y, -z), plant.yaw + 180, plant.scale, model=plant.model)  # fmt: skip


# --- who watches ----------------------------------------------------------------------------------


def _stands(kit: Kit, field: Field) -> None:
    look, rng = kit.look, random.Random("crowd")
    light, middle, dark = look.stone
    z, end, inner = -field.deep, field.out - 5, 27.0
    wall = [
        block(2 * end, 9.4, WALL, 0, -0.1, z - WALL / 2, middle, name="Wall"),
        block(2 * end, 1.4, WALL + 0.8, 0, -0.2, z - WALL / 2, dark, name="Wall"),
        block(2 * end, 1, WALL + 1, 0, 9.2, z - WALL / 2, look.trim, name="Coping"),
    ]
    for s, (_, paint) in zip((-1, 1), TEAMS, strict=True):
        count = max(1, round((end - 24) / 18))
        for i in range(count):
            x = s * (24 + (end - 24) * (i + 0.5) / count)
            wall += [
                block(5.6, 6.4, 0.5, x, 2.2, z + 0.1, look.trim, name="Banner"),
                block(4.6, 5.6, 0.6, x, 2.6, z + 0.2, shade(paint, -0.12), name="Banner"),
                block(2, 2, 0.5, x, 4.6, z + 0.5, builds.WHITE, (0, 0, 45), name="Crest"),
            ]
    kit.put("BackWall", "Field", wall)
    kit.put("Scoreboard", "Field", scoreboard(look), (0, 0, z + 0.1), 180, tags=["Scoreboard"])

    pitch = 3.5 * max(1.0, end / 110)  # as many people in a long row as in a short one
    for s, (team, paint) in zip((-1, 1), TEAMS, strict=True):
        x, long = s * (inner + end) / 2, end - inner
        steps, people = [], []
        for row in range(ROWS):
            top, at = 9.6 + STEP * row, z - WALL - SEAT * (row + 0.5)
            steps += [
                block(long, top + 0.4, SEAT, x, -0.4, at, middle if row % 2 else light, name="Row"),
                block(long - 1, 0.5, 1.5, x, top - 0.1, at - 1, shade(paint, -0.3), name="Seat"),
            ]
            for seat in range(int(long / pitch)):
                if rng.random() < 0.74:
                    px = x + s * (pitch * (seat + 0.5 + 0.5 * (row % 2)) - long / 2) + rng.uniform(-0.3, 0.3)  # fmt: skip
                    if abs(px - x) < long / 2 - 1:
                        people += _fan(look, paint, rng, px, top, at + 0.2)
        back = z - WALL - SEAT * ROWS
        steps.append(
            block(long, 9.6 + STEP * ROWS + 2.4, 1.6, x, -0.4, back - 0.7, dark, name="Row")
        )
        for i in range(max(2, round(long / 20))):
            px = x - long / 2 + long * (i + 0.5) / max(2, round(long / 20))
            high = 9.6 + STEP * ROWS + 2
            steps += [tube(0.7, 11, px, high, back - 0.7, look.wood[0], name="Pole"),
                      block(5.4, 3.4, 0.3, px + 2.9, high + 7, back - 0.7, paint if i % 2 else builds.WHITE, ghost=True, name="Pennant")]  # fmt: skip
        kit.put(f"{team}Stand", "Stands", steps)
        kit.put(f"{team}Fans", "Stands", people)

    deep = ROWS * SEAT + 1
    stage = [
        block(2 * inner - 1, 10.4, deep, 0, -0.4, z - WALL - deep / 2, middle, name="Stage"),
        block(2 * inner - 3, 0.6, deep - 1.6, 0, 9.8, z - WALL - deep / 2, light, name="Stage"),
    ]
    for s, (_, paint) in zip((-1, 1), TEAMS, strict=True):
        for back in (2.2, deep - 2.2):
            at = z - WALL - back
            stage += [
                block(3.4, 15, 3.4, s * (inner - 2.6), -0.3, at, light, name="Post"),
                block(4.2, 1, 4.2, s * (inner - 2.6), 14.6, at, look.trim, name="Post"),
                block(2.6, 2.6, 2.6, s * (inner - 2.6), 15.5, at, look.glow[0], (0, 45, 0), name="Light"),
            ]  # fmt: skip
        stage.append(block(0.5, 7, 11, s * (inner - 0.3), 3, z - WALL - deep / 2, shade(paint, -0.12), name="Banner"))  # fmt: skip
    kit.put("Stage", "Stands", stage)
    kit.put("Prize", "Landmarks", look.prize(look), (0, 10.4, z - WALL - deep / 2), 180)


def _fan(look: Look, paint: Paint, rng: random.Random, x: float, y: float, z: float) -> list[Part]:
    """Somebody small who looks at the field."""
    shirt = paint if rng.random() < 0.6 else rng.choice((*look.bloom, builds.WHITE))
    lift = rng.choice((0.0, 0.0, 0.5))  # who jumps for joy
    parts = [block(1.7, 2, 1.1, x, y + lift, z, shirt, name="Fan"), ball(1.5, x, y + 1.9 + lift, z, rng.choice(SKIN), name="Fan")]  # fmt: skip
    if lift:
        parts += [block(0.5, 1.9, 0.5, x + 1.1 * s, y + 1.9, z, shirt, (0, 0, -16 * s), name="Fan") for s in (-1, 1)]  # fmt: skip
    return parts


def scoreboard(look: Look) -> list[Part]:
    """What scripts write the score and the time on. It hangs on a wall at z 0."""
    parts = [block(38, 7.8, 0.9, 0, 0.9, -0.4, look.trim, name="Frame"), block(36.8, 6.8, 0.9, 0, 1.4, -0.7, builds.INK, name="Board")]  # fmt: skip
    for s, (team, paint) in zip((1, -1), TEAMS, strict=True):  # red stays on the side of its castle
        parts.append(block(11, 5.4, 0.6, s * 12, 2.1, -1.1, shade(paint, -0.15), name=f"{team}Score", text="0", ink=builds.WHITE))  # fmt: skip
    parts.append(block(11, 4.4, 0.6, 0, 2.6, -1.1, shade(builds.INK, 0.1), name="Time", text="5:00", ink=look.trim))  # fmt: skip
    return parts


# --- who waits ------------------------------------------------------------------------------------


def _lobby(kit: Kit, field: Field, land: Rect) -> None:
    look, wish, say = kit.look, kit.wish, words(kit.wish.language)
    x0, _, x1, front = land
    z = field.deep + WALL  # here the lobby begins
    back, side = z + SLOPE, WAY / 2 + 1.4
    floors: list[tuple[str, Rect, float]] = [
        ("Lobby", (x0, back, x1, front), RISE), ("Terrace", (-field.door + side, z, field.door - side, back), RISE),
    ]  # fmt: skip
    for s, team in ((-1, "Red"), (1, "Blue")):
        edge, inner, outer = sorted((s * x1, s * (field.door + side))), field.door - side, field.door + side  # fmt: skip
        floors += [(f"Corner{team}", (edge[0], z, edge[1], back), RISE),
                   (f"Pit{team}", (min(s * inner, s * outer), z, max(s * inner, s * outer), back), 0.0)]  # fmt: skip
    kit.keep(-field.door - 9, back - 1, field.door + 9, back + 18)
    kit.keep(-28, z, 28, front)
    for s in (-1, 1):
        kit.keep(s * field.door - 11, z, s * field.door + 11, back + 1)
    for name, rect, y in floors:
        kit.level(*rect, y)
        ground.floor(kit, rect, y, name)
    ground.path(kit, (-field.door - 8, back + 1, field.door + 8, back + 15), "Walk", RISE)
    ground.path(kit, (-24, back - 8, 24, back + 20), "Square", RISE + 0.05)

    kit.put("Lookout", "Square", _lookout(look, field, x1 - 5), (0, 0, z - WALL / 2))
    for s, (team, paint) in zip((-1, 1), TEAMS, strict=True):
        x = s * field.door
        ground.ramp(kit, x, back, 0, RISE, SLOPE, WAY, f"Door{team}", 180)
        rails = [block(1.3, 3.4, SLOPE - 1, x + t * (side + 0.7), RISE - 0.2, z + SLOPE / 2, look.stone[1], name="Rail") for t in (-1, 1)]  # fmt: skip
        rails += [block(1.9, 0.7, SLOPE - 0.6, x + t * (side + 0.7), RISE + 3.1, z + SLOPE / 2, paint, name="Rail") for t in (-1, 1)]  # fmt: skip
        kit.put(f"Rails{team}", "Square", rails)
        kit.put(f"Door{team}", "Gates", _door(paint), (x, 0, z - WALL / 2), tags=["TeamDoor"], attributes={"Team": team})  # fmt: skip
        kit.put(f"Portal{team}", "Square", _doorway(look, paint, say[team.lower()]), (x, 0, z - WALL / 2))  # fmt: skip
        kit.spot(f"Gate{team}", "gate", x, back + 2, RISE + 0.3)

    kit.put("Spawn", "Square", builds.spawn(look), (0, RISE + 0.2, back + 7), tags=["Spawn"])
    kit.spot("Spawn", "spawn", 0, back + 7, RISE + 1.4)
    name = (wish.title or say["arena"]).upper()
    kit.put("Title", "Square", builds.title(look, name), (0, RISE, front - 5))
    kit.put("Shop", "Square", builds.shop(look, say["shop"]), (-37, RISE, z + 12), 180, tags=["Shop"])  # fmt: skip
    kit.spot("Shop", "shop", -37, z + 22, RISE + 0.3, 180)
    kit.keep(-48, z + 3, -26, back + 2)
    kit.keep(26, z + 3, 52, back + 2)
    for i, (key, paint) in enumerate((("wins", look.trim), ("fighters", builds.TEAMS[4]))):
        kit.put(f"Board{i + 1}", "Square", builds.board(look, say[key], shade(paint, -0.25)), (30.5 + 14.6 * i, RISE, z + 13), 180, tags=["Leaderboard"])  # fmt: skip
    for s in (-1, 1):
        kit.put("Bench", "Props", builds.bench(look), (s * 10, RISE + 0.1, z + 8), model=kit.named("Bench"))  # fmt: skip
        for x, lz in ((26, back + 19), (22, z + 4.4)):
            kit.put("Lamp", "Props", look.lamp(look), (s * x, RISE, lz), model=kit.named("Lamp"))
    ground.grove(kit, (x0 + 7, z + 4, x1 - 7, front - 6), 1, 14)


def _spans(field: Field, end: float) -> list[tuple[float, float]]:
    """The wall before the lobby is open where the teams go through."""
    half = WAY / 2 + 2.9
    return [(-end, -field.door - half), (-field.door + half, field.door - half), (field.door + half, end)]  # fmt: skip


def _lookout(look: Look, field: Field, end: float) -> list[Part]:
    light, middle, dark = look.stone
    pane, parts = Paint(shade(look.glow[1], 0.72).color, "glass"), []
    for a, b in _spans(field, end):
        x, w = (a + b) / 2, b - a
        parts += [
            block(w, RISE + 1, WALL, x, -0.1, 0, middle, name="Wall"), block(w, 1.4, WALL + 0.8, x, -0.2, 0, dark, name="Wall"),
            block(w, 0.9, WALL + 0.8, x, RISE + 0.7, 0, look.trim, name="Sill"), block(w, 0.9, 1.8, x, RISE + 9.2, 0, look.trim, name="Rail"),
        ]  # fmt: skip
        count = max(1, round(w / 15))
        for i in range(count):
            at = a + w * (i + 0.5) / count
            parts.append(block(w / count - 1.4, 7.8, 0.6, at, RISE + 1.5, 0, pane, name="Pane"))
        parts += [block(1.6, 9.4, 1.6, min(max(a + w * i / count, a + 0.8), b - 0.8), RISE + 1.4, 0, light, name="Post") for i in range(count + 1)]  # fmt: skip
    return parts


def _doorway(look: Look, paint: Paint, name: str) -> list[Part]:
    light, middle, dark = look.stone
    half = WAY / 2 + 1.4
    parts = [block(2 * half + 3, 5, WALL + 0.4, 0, 14.6, 0, middle, name="Lintel"), block(2 * half + 5, 1.2, WALL + 1.6, 0, 19.5, 0, paint, name="Coping")]  # fmt: skip
    for s in (-1, 1):
        parts += [block(2.6, 20, WALL + 1.2, s * (half + 0.2), 0, 0, light, name="Jamb"), block(3.4, 1.4, WALL + 2, s * (half + 0.2), -0.1, 0, dark, name="Jamb"),
                  ball(3, s * (half + 0.2), 20.6, 0, look.glow[0], name="Light")]  # fmt: skip
        turn = 0.0 if s < 0 else 180.0
        parts += [block(15.6, 3.8, 0.7, 0, 15.2, s * (WALL / 2 + 0.4), shade(paint, -0.3), (0, turn, 0), name="Board", text=name, ink=builds.WHITE)]  # fmt: skip
    return parts


def _door(paint: Paint) -> list[Part]:
    """Closed while a match runs. Scripts take it away before the next one."""
    veil, light = Paint(paint.color, "glass"), Paint(paint.color, "glow")
    parts = [block(WAY + 0.4, 14, 0.6, 0, 0.3, 0, veil, ghost=True, name="Curtain")]
    parts += [block(WAY + 0.3, 0.5, 0.9, 0, y, 0, light, ghost=True, name="Line") for y in (0.7, 7.2, 13.6)]  # fmt: skip
    return parts
