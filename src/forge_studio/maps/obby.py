"""A way through the sky: islands, and between them stages full of things to jump on.

The way goes to and fro like a snake and climbs to the back, so from the start one sees all of it.
In front lies the land where everybody begins, and at the end of the last stage is the goal. Every
jump can be done, no stage can be left out, and who falls begins again at the last island. What one
jumps on is made in ``stages``.
"""

from __future__ import annotations

import math
import random
from collections.abc import Collection
from dataclasses import dataclass

from forge_studio.maps import builds, ground
from forge_studio.maps.forms import shade, stairs
from forge_studio.maps.kit import Kit, Rect
from forge_studio.maps.looks import Look
from forge_studio.maps.parts import Paint, Part, Plan, ball, bar, block, moved, tube
from forge_studio.maps.stages import EASY, HARD, RISE, STAGES, Run, reach
from forge_studio.maps.words import words

STAGE_COUNT = 10
HUES = tuple(Paint(c) for c in (
    "#3FCF62", "#93D930", "#FFD93B", "#FFB02E", "#FF8630", "#FF6DB3",
    "#D95BFF", "#9A5BFF", "#5E6BFF", "#3E97FF", "#2FC4F2", "#1FCFC0",
))  # fmt: skip  # a colour for each stage, without the red of what kills
ISLE, TURN, ROW = 24.0, 26.0, 40.0  # the width of islands, and from one row to the next
CLIMB = 8.0  # of an island at the end of a row
STEPS, STAIR = 12.0, 9.0  # how long and how wide its stairs are
START, GOAL = (112.0, 58.0, 17.0), (62.0, 13.0, 62.0)  # wide, before the way, and behind it
LEDGE = 2.0  # so far the edge of an island hangs over
MARGIN = 9.0  # from the outermost thing to the end of the map
ABYSS = -9.0  # who falls lower begins again
PITCH = 15.0  # between two tufts of plants


@dataclass(frozen=True)
class Course:
    """The way in rows of cells. The start, every stage and the goal take one cell each."""

    count: int  # stages
    long: float  # of each
    across: int  # cells in a row
    roomy: float

    @property
    def rows(self) -> int:
        return math.ceil((self.count + 2) / self.across)

    @property
    def half(self) -> float:
        """Of a row, without the islands at its ends."""
        return (self.across * self.long + (self.across - 1) * ISLE * self.roomy) / 2

    @property
    def size(self) -> tuple[float, float]:
        """How wide it is, and how high it looks to a camera above the front."""
        wide = 2 * (self.half + TURN * self.roomy)
        deep = (self.rows - 1) * ROW * self.roomy + 120
        return wide, 0.57 * deep + 0.82 * (self.rows * (CLIMB + 4) + 20)

    def row(self, cell: int) -> int:
        return cell // self.across

    def way(self, cell: int) -> int:
        return -1 if self.row(cell) % 2 else 1

    def x(self, cell: int) -> float:
        """The edge of a cell from which one comes."""
        pitch = self.long + ISLE * self.roomy
        return self.way(cell) * ((cell % self.across) * pitch - self.half)

    def z(self, cell: int) -> float:
        """The start lies before the first row, and the goal behind the last one."""
        middle = ((self.rows - 1) * ROW * self.roomy + GOAL[2] - START[1]) / 2
        return middle - self.row(cell) * ROW * self.roomy


def obby(kit: Kit) -> Plan:
    wish = kit.wish
    count = min(wish.places or STAGE_COUNT, len(STAGES))
    long = reach(wish.slots)
    course = min(
        (Course(count, long, across, wish.roomy) for across in (2, 3, 4)),
        key=lambda c: max(c.size[0] / 1.3, c.size[1]),
    )
    fields = [_start(kit, course)]
    y = 0.0
    for number in range(1, count + 1):
        _stage(kit, course, number, y)
        y += RISE * wish.slots
        turns = course.row(number) != course.row(number + 1)
        if turns:
            fields.append(_turn(kit, course, number, y))
            y += CLIMB
        elif number < count:
            fields.append(_isle(kit, course, number, y))
    fields.append(_goal(kit, course, y))
    x0, z0 = (min(f[i] for f in fields) - MARGIN for i in (0, 1))
    x1, z1 = (max(f[i] for f in fields) + MARGIN for i in (2, 3))
    land: Rect = (x0, z0, x1, z1)
    ground.sea(kit, land, fields[0])
    ground.mountain(kit, z0 - 52)
    ground.clouds(kit, land, (12, y + 44))
    _drift(kit, land, y)
    plan = kit.plan(land)
    plan.abyss = ABYSS
    return plan


def _stage(kit: Kit, course: Course, number: int, y: float) -> None:
    count = course.count
    kind = STAGES[round((number - 1) * (len(STAGES) - 1) / (count - 1))]
    gap = EASY + (HARD - EASY) * (number - 1) / (count - 1)
    rng = random.Random(f"stage{number}{kit.wish.seed}")
    x, z = course.x(number), course.z(number)
    parts, things = kind(Run(kit.look, HUES[number - 1], rng, x, y, z, course.way(number), kit.wish.slots, gap))  # fmt: skip
    thing = kit.put(f"Stage{number}", "Stages", parts, tags=["Stage"],
                    attributes={"Stage": number, "Kind": kind.__name__.title()})  # fmt: skip
    thing.children = things


# --- the islands ----------------------------------------------------------------------------------


def _between(a: float, b: float) -> tuple[float, float]:
    return min(a, b), max(a, b)


def _checkpoint(kit: Kit, number: int, x: float, y: float, z: float) -> None:
    kit.put(f"Checkpoint{number}", "Checkpoints", checkpoint(kit.look, number, HUES[number - 1]), (x, y, z), 180,
            tags=["Checkpoint"], attributes={"Stage": number})  # fmt: skip
    kit.spot(f"Checkpoint{number}", "checkpoint", x, z, y + 1)
    kit.keep(x - 9, z - 11, x + 9, z + 5)


def _green(kit: Kit, rect: Rect, pitch: float = PITCH) -> None:
    x0, z0, x1, z1 = rect
    ground.grove(kit, (x0 + 1.5, z0 + 1.5, x1 - 1.5, z1 - 1.5), x0, pitch)


def _isle(kit: Kit, course: Course, after: int, y: float) -> Rect:
    """An island in the middle of a row."""
    roomy, z = course.roomy, course.z(after)
    x0, x1 = _between(course.x(after) + course.way(after) * course.long, course.x(after + 1))
    rect: Rect = (x0 + LEDGE, z - 17 * roomy, x1 - LEDGE, z + 11 * roomy)
    kit.keep(x0, z - 5, x1, z + 5)
    _checkpoint(kit, after + 1, (x0 + x1) / 2, y, z)
    ground.isle(kit, rect, y, str(after + 1))
    ground.path(kit, (rect[0] + 0.6, z - 4, rect[2] - 0.6, z + 4), f"Way{after + 1}", y)
    _green(kit, rect, 11)
    return x0, rect[1], x1, rect[3]


def _turn(kit: Kit, course: Course, after: int, y: float) -> Rect:
    """The island at the end of a row: one lands below, and goes on from above."""
    roomy, look = course.roomy, kit.look
    way, z = course.way(after), course.z(after)
    inner, outer = way * course.half, way * (course.half + TURN * roomy)
    last = after == course.count  # then the goal is joined to it
    near = inner + way * LEDGE
    behind = z - ROW * roomy  # the next row
    middle, back, top = z - 0.65 * ROW * roomy, behind - 14 * roomy, y + CLIMB
    side, open_ = ("left", "right") if way > 0 else ("right", "left")
    x = outer - way * (STAIR / 2 + 1.5)  # of the stairs: at the outer edge

    x0, x1 = _between(near, outer)
    lower: Rect = (x0, middle, x1, z + 11 * roomy)
    kit.keep(x0, z - 5, x1, z + 5)
    kit.keep(x - STAIR / 2 - 1.6, middle, x + STAIR / 2 + 1.6, z + 4)
    ground.isle(kit, lower, y, f"{after + 1}A", ("front", "left", "right"))
    a, b = _between(near + 0.6 * way, x + 4 * way)
    ground.path(kit, (a, z - 4, b, z + 4), f"Way{after + 1}A", y)

    u0, u1 = _between(inner if last else near, outer)
    upper: Rect = (u0, back, u1, middle)
    kit.keep(*_between(inner, outer)[:1], behind - 5, _between(inner, outer)[1], behind + 5)
    kit.keep(x - STAIR / 2 - 1.6, behind, x + STAIR / 2 + 1.6, middle)
    if not last:
        _checkpoint(kit, after + 1, (near + x - way * STAIR / 2) / 2, top, behind)
    ground.isle(
        kit, upper, top, f"{after + 1}B", ("back", open_) if last else ("back", side, open_)
    )
    a, b = _between((inner if last else near + 0.6 * way), x + 4 * way)
    ground.path(kit, (a, behind - 4, b, behind + 4), f"Way{after + 1}B", top)
    ground.path(kit, (x - 4, behind + 4, x + 4, middle - 0.3), f"Way{after + 1}C", top)

    tones = (look.stone[0], look.stone[1])
    steps = moved(
        stairs(STAIR, CLIMB, STEPS, 5, 0, 0, 0, tones, name="Step"), (x, y, middle + STEPS), 180
    )
    for s in (-1, 1):
        at = x + s * (STAIR / 2 + 0.6)
        steps.append(bar((at, top + 0.3, middle), (at, y + 0.3, middle + STEPS), 1.4, 1.6, look.stone[2], 0.5, name="Curb"))  # fmt: skip
    kit.put(f"Steps{after + 1}", "Ground", steps)
    a, b = _between(near, x - way * (STAIR / 2 + 1.4))
    ground.bank(kit, a, b, middle, y, top, f"{after + 1}")
    kit.keep(a, middle - 2, b, middle + 7)
    for rect in (lower, upper):
        _green(kit, rect, 12)
    return min(inner, outer), back, max(inner, outer), lower[3]


def checkpoint(look: Look, number: int, hue: Paint) -> list[Part]:
    """A plate of light to step on, and behind it the number of the stage and a flag."""
    light, middle, dark = look.stone
    wood, plank = look.wood
    back = 8.6
    parts = [
        tube(10.4, 0.7, 0, -0.1, 0, dark, name="Rim"), tube(9.2, 0.6, 0, 0.3, 0, light, name="Rim"),
        tube(7, 0.5, 0, 0.6, 0, Paint(hue.color, "glow"), name="Pad"),
        block(11.4, 1, 3, 0, -0.1, back, dark, name="Foot"),
        block(9.8, 7.4, 1, 0, 4.4, back, look.trim, name="Frame"),
        block(8.6, 6.2, 1.2, 0, 5, back - 0.2, shade(hue, -0.28), name="Board", text=str(number), ink=builds.WHITE),
        block(12.4, 0.9, 3, 0, 12.4, back, plank, name="Roof"), block(10.4, 0.8, 2, 0, 13.2, back, hue, name="Roof"),
    ]  # fmt: skip
    parts += [block(1.2, 12, 1.2, s * 4.7, 0.6, back + 0.4, wood, name="Post") for s in (-1, 1)]
    # The flag waves to one side: three pieces of cloth, each a little lower and further back.
    parts += [tube(0.8, 17, 7.4, 0, back, middle, name="Pole"), ball(1.7, 7.4, 16.8, back, look.trim, name="Knob")]  # fmt: skip
    for i, (long, high) in enumerate(((2.4, 5), (2.2, 4.6), (1.8, 4))):
        x = 7.4 - 0.5 - sum((2.2, 2.0)[:i]) - long / 2
        parts.append(block(long, high, 0.5, x, 16.2 - high - 0.3 * i, back + 0.25 * i, shade(hue, 0.14 * (i % 2)), (0, 12.0 - 24 * (i % 2), 0), name="Flag"))  # fmt: skip
    return parts


# --- the start ------------------------------------------------------------------------------------


def _start(kit: Kit, course: Course) -> Rect:
    look, say = kit.look, words(kit.wish.language)
    s = min(max(course.roomy, 0.9), 1.2)
    right, z = course.x(1), course.z(0)
    x0, z0, z1 = right - START[0] * s, z - START[2], z + START[1] * s
    x, rect = (x0 + right) / 2, (x0, z0, right - LEDGE, z1)
    name = (kit.wish.title or say["obby"]).upper()

    kit.keep(x - 11, z - 8, right, z + 8)
    kit.keep(x - 11, z, x + 11, z1 - 6)
    ground.floor(kit, rect)
    kit.level(*rect, 0.0)
    ground.edge(kit, rect, ("back", "front", "left"), "Start", neat=True)
    _shore(kit, right - LEDGE, z0, z1)
    ground.path(kit, (x - 10, z - 7, right - LEDGE - 0.6, z + 7), "WayOut")
    ground.path(kit, (x - 10, z + 7, x + 10, z + 50 * s), "Square", 0.05)
    _checkpoint(kit, 1, right - 17, 0.3, z)

    kit.put("Spawn", "Square", builds.spawn(look), (x, 0.2, z + 36 * s), tags=["Spawn"])
    kit.spot("Spawn", "spawn", x, z + 36 * s, 1.4)
    kit.keep(x - 12, z + 36 * s - 12, x + 12, z + 36 * s + 12)
    kit.put("Title", "Square", builds.title(look, name), (x, 0, z + 15 * s))
    kit.keep(x - 31, z + 15 * s - 5, x + 31, z + 15 * s + 5)
    at = x - 41 * s
    kit.put("Shop", "Square", builds.shop(look, say["shop"]), (at, 0, z + 31 * s), 180, tags=["Shop"])  # fmt: skip
    kit.spot("Shop", "shop", at, z + 31 * s + 11, 0.3, 180)
    kit.keep(at - 10, z + 31 * s - 7, at + 10, z + 31 * s + 16)
    for i, (key, paint) in enumerate((("fastest", look.trim), ("wins", builds.TEAMS[4]))):
        bx, bz = x + (39 + 4 * i) * s, z + (26 + 17 * i) * s
        kit.put(f"Board{i + 1}", "Square", builds.board(look, say[key], shade(paint, -0.25)), (bx, 0, bz), 142 - 18 * i,
                tags=["Leaderboard"])  # fmt: skip
        kit.keep(bx - 9, bz - 7, bx + 7, bz + 9)
    for lx, lz in ((x - 15, z + 48 * s), (x + 15, z + 48 * s), (right - 30, z - 11), (x - 15, z - 6)):  # fmt: skip
        kit.put("Lamp", "Props", look.lamp(look), (lx, 0, lz), model=kit.named("Lamp"))
        kit.keep(lx - 3, lz - 3, lx + 3, lz + 3)
    for i, (cx, cz, size) in enumerate(((at + 13.5, z + 29 * s, 3.6), (at + 12.8, z + 33.4 * s, 2.6))):  # fmt: skip
        kit.put("Crate", "Props", builds.crate(look, size), (cx, 0, cz), 12.0 + 30 * i)
        kit.keep(cx - 3, cz - 3, cx + 3, cz + 3)
    _green(kit, (x0 + 3, z0 + 2, right - 5, z1 - 3))
    return x0 - 8, z0 - 8, right, z1 + 8


def _shore(kit: Kit, x: float, z0: float, z1: float) -> None:
    """The side of the start from which one jumps: its ledges are short, or they would be in the way."""
    ground.edge(kit, (x - 1, z0, x, z1), ("right",), "Jump", size=0.4, neat=True)
    rng, parts, z = random.Random(f"shore{kit.wish.seed}"), [], z0
    while z < z1:
        w = min(rng.uniform(8, 13), z1 - z + 2)
        out, high = rng.uniform(1, 3), rng.uniform(6.5, 9.5)
        parts.append(block(8, high, w + 0.4, x - 4 + out, ground.SEA - 1.5, z + w / 2, kit.look.earth[rng.randrange(3)], name="Rock"))  # fmt: skip
        z += w
    kit.put("Shore", "Cliffs", parts)


# --- the goal -------------------------------------------------------------------------------------


def _goal(kit: Kit, course: Course, y: float) -> Rect:
    look, cell = kit.look, course.count + 1
    way, z = course.way(cell), course.z(cell)
    joined = course.row(cell) != course.row(course.count)
    s = min(max(course.roomy, 0.95), 1.2)
    edge = course.x(cell) if joined else course.x(course.count) + way * course.long
    end = edge + way * GOAL[0] * s
    a, b = _between(edge if joined else edge + way * LEDGE, end)
    rect: Rect = (a, z - GOAL[2] * s, b, z + GOAL[1])
    x, gate, prize = (edge + end) / 2, z - 23 * s, z - 48 * s

    kit.keep(min(edge, x + 9 * way), z - 7, max(edge, x + 9 * way), z + 7)
    kit.keep(x - 10, prize, x + 10, z)
    sides: Collection[str] = ground.SIDES
    ground.isle(kit, rect, y, "Goal", sides)
    p, q = _between(edge if joined else edge + way * (LEDGE + 0.6), x + 9 * way)
    ground.path(kit, (p, z - 6, q, z + 6), "WayGoal", y)
    ground.path(kit, (x - 9, prize + 9, x + 9, z - 6), "WayPrize", y + 0.05)
    arch = look.arch(look)
    kit.put("Arch", "Landmarks", arch, (x, y, gate), 180, model=kit.named("Arch"))
    kit.keep(x - 25, gate - 15, x + 25, gate + 15)
    kit.put("Prize", "Landmarks", look.prize(look), (x, y, prize), 180)
    kit.keep(x - 24, prize - 11, x + 24, prize + 11)
    kit.put("Goal", "Checkpoints", finish(look, words(kit.wish.language)["goal"], arch), (x, y + 0.3, gate), 180, tags=["Goal"])  # fmt: skip
    kit.spot("Goal", "goal", x, gate, y + 1, 180)
    for lx in (x - 15 * way, x + 24 * way):
        kit.put("Lamp", "Props", look.lamp(look), (lx, y, z + 9.6), model=kit.named("Lamp"))
        kit.keep(lx - 3, z + 6, lx + 3, z + 13)
    _green(kit, rect, 12)
    return min(edge, end), rect[1], max(edge, end), rect[3]


def finish(look: Look, word: str, arch: list[Part]) -> list[Part]:
    """A line of black and white fields below an arch, and a banner on the arch."""
    front = min(p.at[2] - p.flat[1] / 2 for p in arch if abs(p.at[0]) < 9 and p.high > 14)
    parts = [block(20.4, 0.5, 8.4, 0, -0.2, 0, look.trim, name="Border")]
    for i in range(10):
        for j in range(4):
            paint = builds.INK if (i + j) % 2 else builds.WHITE
            parts.append(block(2, 0.5, 2, 2 * i - 9, 0, 2 * j - 3, paint, name="Field"))
    parts += [
        block(20.4, 6.4, 0.8, 0, 13.6, front - 0.6, look.trim, name="Frame"),
        block(19.2, 5.2, 1, 0, 14.2, front - 0.8, builds.INK, name="Board", text=word, ink=builds.WHITE),
    ]  # fmt: skip
    return parts


# --- around it ------------------------------------------------------------------------------------


def _drift(kit: Kit, land: Rect, top: float) -> None:
    """Small islands that hover beside the way, too far away to get there."""
    rng = random.Random(f"drift{kit.wish.seed}")
    look = kit.look
    x0, z0, x1, z1 = land
    for i in range(10):
        side = -1 if i % 2 else 1
        wide, tall = rng.uniform(7, 15), rng.uniform(5, 9)
        x = (x1 if side > 0 else x0) + side * rng.uniform(16, 58)
        z = z0 + (z1 - z0) * (i + rng.random()) / 11
        y = rng.uniform(4, max(top * 0.9, 24))
        parts = [
            block(wide, 1.8, wide * 0.8, 0, -1.8, 0, look.ground[0], name="Top"),
            block(wide * 0.92, 2.2, wide * 0.74, 0, -3.6, 0, look.cap[0], name="Rim"),
            block(wide * 0.72, tall, wide * 0.6, 0, -3.2 - tall, 0, look.earth[i % 3], (0, 9, 0), name="Rock"),
            block(wide * 0.42, tall * 0.8, wide * 0.36, 0.6, -3 - tall * 1.7, 0.4, look.earth[(i + 1) % 3], (0, 24, 0), name="Rock"),
        ]  # fmt: skip
        make = look.trees[i % len(look.trees)] if wide > 11 else rng.choice(look.bushes)
        parts += moved(make(look, random.Random(f"drift{i}")), (0, 0, 0), rng.uniform(0, 360), 0.8)
        kit.put("Islet", "Sky", parts, (x, y, z), rng.uniform(-20, 20), backdrop=True)
