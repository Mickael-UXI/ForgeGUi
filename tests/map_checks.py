"""What a figure of Roblox can do on a planned map, and what a player would see go wrong there."""

from __future__ import annotations

import itertools
import math
from collections import deque
from collections.abc import Collection, Iterator
from functools import cache
from typing import Any

import numpy as np

from forge_studio.maps import Wish, plan_map
from forge_studio.maps.ground import SEA
from forge_studio.maps.parts import Part, Place, Plan, Thing

STEP = 2.0  # studs that a figure walks up without a jump
TALL = 5.0  # a figure
JOINED = {"Belt", "Portal"}  # one comes out of the other
NOTHING = -99.0  # where there is no ground


@cache
def made(game: str = "steal", theme: str = "dragon", **more: Any) -> Plan:
    """The same plan for every test that only looks at it."""
    return plan_map(Wish(game=game, theme=theme, **more))


def standing(plan: Plan) -> Iterator[tuple[Thing, Part]]:
    """Each part where it stands in the world."""
    for thing in plan.walk():
        yield from ((thing, part) for part in thing.placed())


class Walk:
    """Where a figure can go, on a grid of one stud. ``room`` is half of how wide it is, and
    ``closed`` names things such as gates that stop it although one can walk through their parts.

    What is in the folder Ground is what one walks on: floors, paths, ramps and stairs. All the
    rest is in the way when it is higher than a step and lower than a head. ``floors`` are other
    folders of which this is true. What kills is in the way wherever one would touch it."""

    def __init__(self, plan: Plan, room: float, closed: Collection[str] = (),
                 floors: Collection[str] = ("Ground",)) -> None:  # fmt: skip
        self.half = plan.width / 2, plan.depth / 2
        self.floor = np.full((int(plan.width) + 1, int(plan.depth) + 1), NOTHING)
        solid = [(t, p) for t, p in standing(plan) if (not p.ghost or t.name in closed) and "Spinner" not in t.tags]  # fmt: skip
        for thing, part in solid:
            level = not (part.turn[0] or part.turn[2])
            if thing.folder in floors and level and "Kill" not in thing.tags:
                window, inside, high = self._over(part, 0)
                floor = self.floor[window]
                floor[inside] = np.maximum(floor, high)[inside]
        self.free = self.floor > NOTHING
        for thing, part in solid:
            window, inside, high = self._over(part, room)
            floor = self.floor[window]
            step = STEP + (room if thing.folder == "Ground" else 0)  # a ramp goes on to rise there
            if "Kill" in thing.tags:
                step = 0
            self.free[window] &= ~(inside & (part.low < floor + TALL) & (high > floor + step))

    def _over(self, part: Part, room: float) -> tuple[tuple[slice, slice], np.ndarray, Any]:
        """The part of the grid around it, which cells it covers, and how high it is there."""
        w, d = part.flat
        reach = math.hypot(w, d) / 2 + room + 1
        x0, z0 = (max(0, int(part.at[i] + h - reach)) for i, h in zip((0, 2), self.half, strict=True))  # fmt: skip
        x1, z1 = (max(0, int(part.at[i] + h + reach) + 1) for i, h in zip((0, 2), self.half, strict=True))  # fmt: skip
        window = slice(x0, x1), slice(z0, z1)
        nx, nz = self.floor[window].shape
        dx = (np.arange(x0, x0 + nx) - self.half[0] - part.at[0])[:, None]
        dz = (np.arange(z0, z0 + nz) - self.half[1] - part.at[2])[None]
        a, room = math.radians(part.turn[1]), room + 0.001  # two floors that touch leave no gap
        across = dx * math.cos(a) - dz * math.sin(a)
        along = dx * math.sin(a) + dz * math.cos(a)
        if part.shape == "tube" and not (part.turn[0] or part.turn[2]):
            inside = across**2 + along**2 < (w / 2 + room) ** 2
        else:
            inside = (abs(across) < w / 2 + room) & (abs(along) < d / 2 + room)
        high: Any = part.high
        if part.shape == "wedge" and not (part.turn[0] or part.turn[2]):
            high = part.low + part.size[1] * np.clip(along / d + 0.5, 0, 1)
        return window, inside, high

    def cell(self, x: float, z: float) -> tuple[int, int]:
        wide, deep = self.floor.shape
        return min(round(x + self.half[0]), wide - 1), min(round(z + self.half[1]), deep - 1)

    def height(self, x: float, z: float) -> float:
        return float(self.floor[self.cell(x, z)])

    def reached(self, start: Place) -> np.ndarray:
        """Everything that one can walk to from there, up and down."""
        free, floor = self.free.tolist(), self.floor.tolist()
        wide, deep = self.free.shape
        i, j = self.cell(start.at[0], start.at[2])
        assert free[i][j], "it starts inside of something"
        seen = [[False] * deep for _ in range(wide)]
        seen[i][j], rest = True, deque([(i, j)])
        while rest:
            i, j = rest.popleft()
            for k, m in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)):
                if not (0 <= k < wide and 0 <= m < deep) or seen[k][m] or not free[k][m]:
                    continue
                if abs(floor[k][m] - floor[i][j]) <= STEP:
                    seen[k][m] = True
                    rest.append((k, m))
        return np.array(seen)

    def near(self, seen: np.ndarray, spot: Place, reach: int) -> bool:
        """Whether one comes close to a spot, on its own level."""
        i, j = self.cell(spot.at[0], spot.at[2])
        window = slice(max(i - reach, 0), i + reach + 1), slice(max(j - reach, 0), j + reach + 1)
        return bool((seen[window] & (abs(self.floor[window] - spot.at[1]) < TALL)).any())

    def lost(self, plan: Plan, reach: int, kind: str = "") -> list[str]:
        """The places that one does not come to from the start. What one breaks is in the way of
        its own middle, so there it is enough to stand beside it."""
        seen = self.reached(plan.place("Spawn"))
        spots = [p for p in plan.places if not kind or p.kind == kind]
        return [p.name for p in spots if not self.near(seen, p, reach + 3 * (p.kind == "heap"))]


# --- jumps ----------------------------------------------------------------------------------------

SPEED, GRAVITY, JUMP = 16.0, 196.2, 7.2  # what every game of Roblox begins with
FAR = 24.0  # nobody gets further, not even from the goal down into the sea


def reach(up: float) -> float:
    """How far a figure jumps from edge to edge, to something that is ``up`` higher."""
    first = math.sqrt(2 * GRAVITY * JUMP)
    left = first**2 - 2 * GRAVITY * up
    return SPEED * (first + math.sqrt(left)) / GRAVITY if left >= 0 else -1.0


class Leaps:
    """The pieces of ground of a map, and between which of them one can jump. ``ease`` is how much
    of the longest jump is used: less than 1 for what everybody has to manage, more than 1 for what
    nobody may. What moves or comes and goes is where the plan has it."""

    def __init__(self, plan: Plan, ease: float = 1.0) -> None:
        self.walk = Walk(plan, 1.0, floors=("Ground", "Stages"))
        self.piece = np.full(self.walk.free.shape, -1)
        rims = self._pieces()
        tall = np.full(self.walk.floor.shape, NOTHING)  # what one flies into
        for thing, part in standing(plan):
            if thing.folder == "Stages" and not part.ghost and "Spinner" not in thing.tags:
                window, inside, high = self.walk._over(part, 0.5)
                top = tall[window]
                top[inside] = np.maximum(top, high)[inside]
        self.next: list[set[int]] = [set() for _ in rims]
        low, high = (np.array([edge(rim[:, :2], axis=0) for rim in rims]) for edge in (np.min, np.max))  # fmt: skip

        def near(rim: np.ndarray, other: int) -> np.ndarray:
            return rim[((rim[:, :2] >= low[other] - FAR) & (rim[:, :2] <= high[other] + FAR)).all(axis=1)]  # fmt: skip

        for a, rim in enumerate(rims):
            around = ((low <= high[a] + FAR) & (high >= low[a] - FAR)).all(axis=1)
            for b in map(int, np.flatnonzero(around)):
                one, other = near(rim, b), near(rims[b], a)
                if a != b and len(one) and len(other) and self._leaps(one, other, tall, ease):
                    self.next[a].add(b)

    def _pieces(self) -> list[np.ndarray]:
        """Numbers what hangs together, and gives the edge of each piece as x, z and height."""
        free, floor = self.walk.free.tolist(), self.walk.floor.tolist()
        wide, deep = self.walk.free.shape
        rims = []
        for start in map(tuple, np.argwhere(self.walk.free)):
            if self.piece[start] >= 0:
                continue
            number, rim = len(rims), []
            self.piece[start], rest = number, deque([start])
            while rest:
                i, j = rest.popleft()
                inner = 0
                for k, m in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)):
                    if not (0 <= k < wide and 0 <= m < deep) or not free[k][m]:
                        continue
                    if abs(floor[k][m] - floor[i][j]) <= STEP:
                        inner += 1
                        if self.piece[k, m] < 0:
                            self.piece[k, m] = number
                            rest.append((k, m))
                if inner < 4:
                    rim.append((i, j, floor[i][j]))
            rims.append(np.array(rim))
        return rims

    def _leaps(self, one: np.ndarray, other: np.ndarray, tall: np.ndarray, ease: float) -> bool:
        away = np.hypot(one[:, None, 0] - other[None, :, 0], one[:, None, 1] - other[None, :, 1])
        first = math.sqrt(2 * GRAVITY * JUMP)
        left = first**2 - 2 * GRAVITY * (other[None, :, 2] - one[:, None, 2])
        far = np.where(left >= 0, SPEED * (first + np.sqrt(np.maximum(left, 0))) / GRAVITY, -1.0)
        over = away - ease * far
        few = min(24, over.size)
        best = np.argpartition(over, few - 1, axis=None)[:few]
        for index in best[np.argsort(over.flat[best])]:
            i, j = np.unravel_index(index, over.shape)
            if over[i, j] > 0:
                return False
            way = np.linspace(one[i, :2], other[j, :2], 12)[1:-1].round().astype(int)
            over_it = max(one[i, 2] + TALL, other[j, 2] + 0.5)  # what one can fly over
            if (tall[way[:, 0], way[:, 1]] <= over_it).all():
                return True
        return False

    def at(self, spot: Place) -> int:
        """The piece of ground at a place."""
        i, j = self.walk.cell(spot.at[0], spot.at[2])
        near = self.piece[max(i - 2, 0) : i + 3, max(j - 2, 0) : j + 3]
        assert (near >= 0).any(), f"no ground at {spot.name}"
        return int(near[near >= 0].flat[0]) if self.piece[i, j] < 0 else int(self.piece[i, j])

    def jumps(self, start: Place, closed: Collection[int] = ()) -> dict[int, int]:
        """The pieces that one gets to without the closed ones, and with how many jumps."""
        begin = self.at(start)
        found, rest = {begin: 0}, deque([begin])
        while rest:
            piece = rest.popleft()
            for other in self.next[piece] - found.keys() - set(closed):
                found[other] = found[piece] + 1
                rest.append(other)
        return found


# --- what flickers, and what stands in something else ---------------------------------------------


def _corners(part: Part) -> np.ndarray:
    """Seen from above, a little smaller than it is: what only touches is not stuck."""
    a, (w, _, d) = math.radians(part.turn[1]), part.size
    out = np.array([(x * max(w / 2 - 0.25, 0), z * max(d / 2 - 0.25, 0)) for x, z in ((-1, -1), (1, -1), (1, 1), (-1, 1))])  # fmt: skip
    turn = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])
    return out @ turn + np.array(part.at)[[0, 2]]


def meet(p: Part, q: Part) -> bool:
    """Whether two upright blocks are in each other, however they are turned."""
    if abs(p.at[1] - q.at[1]) >= (p.size[1] + q.size[1]) / 2 - 0.5:
        return False
    one, other = _corners(p), _corners(q)
    for a, b in ((one, other), (other, one)):
        for edge in (a[1] - a[0], a[2] - a[1]):
            axis = np.array([-edge[1], edge[0]])
            if (a @ axis).max() <= (b @ axis).min() or (b @ axis).max() <= (a @ axis).min():
                return False
    return True


def stuck(plan: Plan) -> list[tuple[str, str]]:
    """Things that stand in each other, such as a lamp in a shop."""
    solid = [
        (thing, [p for p in thing.placed() if p.shape == "block" and not (p.turn[0] or p.turn[2] or p.ghost)])
        for thing in plan.walk()
        if thing.folder not in ("Ground", "Cliffs", "Plants", "Sky", "BaseParts", "PlotParts")
    ]  # fmt: skip
    solid = [(thing, parts) for thing, parts in solid if parts]

    def around(part: Part) -> np.ndarray:
        reach = math.hypot(*part.flat) / 2 if part.turn[1] % 90 else 0
        return np.array((reach, part.size[1] / 2, reach) if reach else part.box) / (1 if reach else 2)  # fmt: skip

    low = np.array([np.min([p.at - around(p) for p in ps], axis=0) for _, ps in solid])
    high = np.array([np.max([p.at + around(p) for p in ps], axis=0) for _, ps in solid])
    found = []
    for i, j in itertools.combinations(range(len(solid)), 2):
        if (np.minimum(high[i], high[j]) - np.maximum(low[i], low[j])).min() < 0.5:
            continue
        (a, parts), (b, others) = solid[i], solid[j]
        if {a.name, b.name} == JOINED or (a.backdrop and b.backdrop):
            continue
        for p, q in itertools.product(parts, others):
            if math.dist(p.at, q.at) < (math.hypot(*p.size) + math.hypot(*q.size)) / 2 and meet(
                p, q
            ):
                found.append((f"{a.name}/{p.name}", f"{b.name}/{q.name}"))
                break
    return found


def fights(plan: Plan) -> list[tuple[str, str, str]]:
    """Pairs of parts whose faces lie in one plane where one can see it. In two colours such a face
    flickers in every engine; in one colour a picture of Cycles shows it black."""
    straight = [(t, p) for t, p in standing(plan) if p.straight]
    low = np.array([[p.at[i] - p.box[i] / 2 for i in range(3)] for _, p in straight])
    high = np.array([[p.at[i] + p.box[i] / 2 for i in range(3)] for _, p in straight])
    solid = np.array([p.paint.finish != "glass" for _, p in straight])
    round_ = [p for _, p in standing(plan) if p.shape == "tube" and not (p.turn[0] or p.turn[2])]
    tubes = np.array([(*p.at, p.size[0] / 2, p.size[1] / 2) for p in round_ if p.paint.finish != "glass"])  # fmt: skip
    numbers = {paint: i for i, paint in enumerate({p.paint for _, p in straight})}
    paint = np.array([numbers[p.paint] for _, p in straight])
    found = []
    for axis, side in ((axis, side) for axis in range(3) for side in (-1, 1)):
        face = (low if side < 0 else high)[:, axis]
        others = [i for i in range(3) if i != axis]
        order = np.argsort(face)
        if axis == 1 and side < 0:  # only a fish sees the island from below
            order = order[low[order, 1] > STEP]
        for here, i in enumerate(order):
            until = here + 1 + int(np.searchsorted(face[order[here + 1 :]], face[i] + 0.012, side="right"))  # fmt: skip
            rest = order[here + 1 : until]
            a, b = np.maximum(low[i], low[rest]), np.minimum(high[i], high[rest])
            both = (b - a)[:, others]
            two = (paint[rest] != paint[i]) & (both.min(axis=1) > 0.1)
            one = (abs(face[rest] - face[i]) < 0.001) & (both.min(axis=1) > 0.2) & (both.prod(axis=1) > 0.4)  # fmt: skip
            for j in rest[two | one]:
                a, b = np.maximum(low[i], low[j]), np.minimum(high[i], high[j])
                spots = a + (b - a) * np.array(np.meshgrid(*[(0.1, 0.5, 0.9)] * 3)).T.reshape(-1, 3)
                spots[:, axis] = face[i] + side * 0.05  # just before it: is it covered there?
                inside = (low[solid] < spots[:, None]) & (spots[:, None] < high[solid])
                away = spots[:, None] - tubes[:, :3]
                within = (np.hypot(away[..., 0], away[..., 2]) < tubes[:, 3]) & (abs(away[..., 1]) < tubes[:, 4])  # fmt: skip
                if not (inside.all(axis=2).any(axis=1) | within.any(axis=1)).all():
                    (s, p), (t, q) = straight[i], straight[j]
                    found.append((f"{s.name}/{p.name}{p.size}", f"{t.name}/{q.name}{q.size}", "-+"[side > 0] + "xyz"[axis]))  # fmt: skip
    return found


def hanging(plan: Plan, ledge: float = 12.0) -> list[str]:
    """Land that hovers over the sea, further out than a ledge would. One sees it from outside."""
    cell, out = 2.0, 170.0
    shape = tuple(int((size + 2 * out) / cell) for size in (plan.width, plan.depth))
    low = np.full(shape, np.inf)
    names = np.full(shape, "", dtype=object)
    for thing in plan.walk():
        if thing.folder not in ("Ground", "Cliffs", "Landmarks") or not thing.at[1] < 12:
            continue
        for part in thing.placed():
            if part.ghost or part.low > 12 or part.name in ("Sea", "Foam", "Shallows", "Adrift"):
                continue
            w, d = part.box[::2] if part.straight else part.flat
            x0, x1, z0, z1 = (
                int((at + size / 2 + out + side * long / 2) / cell)
                for at, size, long in ((part.at[0], plan.width, w), (part.at[2], plan.depth, d))
                for side in (-1, 1)
            )
            window = slice(max(x0, 0), x1 + 1), slice(max(z0, 0), z1 + 1)
            lower = low[window] > part.low
            low[window][lower] = part.low
            names[window][lower] = f"{thing.name}/{part.name}"

    def wider(cells: np.ndarray, by: int) -> np.ndarray:
        for axis in (0, 1):
            cells = np.any([np.roll(cells, n, axis) for n in range(-by, by + 1)], axis=0)
        return cells

    # rock that stands in the sea hides what is behind it, such as the bottom of the floor
    grounded = low <= SEA + 0.6
    shore, seen, before = wider(grounded, 1), np.zeros(shape, dtype=bool), -1
    seen[0], seen[-1], seen[:, 0], seen[:, -1] = True, True, True, True
    while seen.sum() != before:
        before = seen.sum()
        seen = wider(seen, 1) & ~shore | seen
    return sorted(set(names[np.isfinite(low) & seen & ~wider(grounded, math.ceil(ledge / cell))]))
