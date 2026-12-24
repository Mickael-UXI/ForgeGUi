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
    rest is in the way when it is higher than a step and lower than a head."""

    def __init__(self, plan: Plan, room: float, closed: Collection[str] = ()) -> None:
        self.half = plan.width / 2, plan.depth / 2
        self.floor = np.full((int(plan.width) + 1, int(plan.depth) + 1), NOTHING)
        solid = [(t, p) for t, p in standing(plan) if not p.ghost or t.name in closed]
        for thing, part in solid:
            if thing.folder == "Ground" and not (part.turn[0] or part.turn[2]):
                window, inside, high = self._over(part, 0)
                floor = self.floor[window]
                floor[inside] = np.maximum(floor, high)[inside]
        self.free = self.floor > NOTHING
        for thing, part in solid:
            window, inside, high = self._over(part, room)
            floor = self.floor[window]
            step = STEP + (room if thing.folder == "Ground" else 0)  # a ramp goes on to rise there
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


def reach(up: float) -> float:
    """How far a figure jumps from edge to edge, to something that is ``up`` higher."""
    first = math.sqrt(2 * GRAVITY * JUMP)
    left = first**2 - 2 * GRAVITY * up
    return SPEED * (first + math.sqrt(left)) / GRAVITY if left >= 0 else -1.0


# --- what flickers, and what stands in something else ---------------------------------------------


def stuck(plan: Plan) -> list[tuple[str, str]]:
    """Things that stand in each other, such as a lamp in a shop."""
    solid = [
        (thing, [p for p in thing.placed() if p.straight and not p.ghost])
        for thing in plan.walk()
        if thing.folder not in ("Ground", "Cliffs", "Plants", "Sky", "BaseParts") and not thing.backdrop
    ]  # fmt: skip
    solid = [(thing, parts) for thing, parts in solid if parts]
    low = np.array([np.min([np.subtract(p.at, np.array(p.box) / 2) for p in ps], axis=0) for _, ps in solid])  # fmt: skip
    high = np.array([np.max([np.add(p.at, np.array(p.box) / 2) for p in ps], axis=0) for _, ps in solid])  # fmt: skip
    found = []
    for i, j in itertools.combinations(range(len(solid)), 2):
        if (np.minimum(high[i], high[j]) - np.maximum(low[i], low[j])).min() < 0.5:
            continue
        (a, parts), (b, others) = solid[i], solid[j]
        for p, q in itertools.product(parts, others):
            if all(abs(p.at[n] - q.at[n]) < (p.box[n] + q.box[n]) / 2 - 0.5 for n in range(3)):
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
                if not inside.all(axis=2).any(axis=1).all():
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
