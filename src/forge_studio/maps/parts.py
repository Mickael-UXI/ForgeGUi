"""What a map is made of: simple parts in studs, as Roblox has them. Nothing here knows Blender.

x goes to the right, y goes up, z comes to the front, and the front of a thing looks to -z. Angles
are degrees as in the ``Orientation`` of a part: around z, then x, then y. So a whole thing turns on
the ground when the same angle is added to the y of each of its parts.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field, replace
from functools import cached_property
from typing import Any, Literal

STUD = 0.28  # metres
Vec = tuple[float, float, float]
Shape = Literal["block", "wedge", "tube", "ball"]
Finish = Literal["matt", "glow", "glass"]
SHAPES: tuple[Shape, ...] = ("block", "wedge", "tube", "ball")


@dataclass(frozen=True)
class Paint:
    color: str  # "#RRGGBB"
    finish: Finish = "matt"


@dataclass(frozen=True)
class Part:
    """``at`` is its middle. A wedge rises to the back (+z), a tube stands upright. A ball may be
    higher than wide."""

    shape: Shape
    size: Vec
    at: Vec
    paint: Paint
    turn: Vec = (0.0, 0.0, 0.0)
    name: str = "Part"
    ghost: bool = False  # one walks through it
    text: str = ""  # on its front
    ink: Paint | None = None

    @cached_property
    def _reach(self) -> Vec:
        """Its size along the axes, before it is turned around y."""
        a, c = (math.radians(self.turn[i]) for i in (0, 2))
        (w, h, d), sx, cx, sz, cz = self.size, math.sin(a), math.cos(a), math.sin(c), math.cos(c)
        rows = ((cz, sz, 0.0), (cx * sz, cx * cz, sx), (sx * sz, sx * cz, cx))
        return tuple(abs(r[0]) * w + abs(r[1]) * h + abs(r[2]) * d for r in rows)  # type: ignore[return-value]

    @property
    def low(self) -> float:
        return self.at[1] - self._reach[1] / 2

    @property
    def high(self) -> float:
        return self.at[1] + self._reach[1] / 2

    @property
    def flat(self) -> tuple[float, float]:
        """Width and depth of what it covers, before it is turned around y."""
        return self._reach[0], self._reach[2]

    @property
    def straight(self) -> bool:
        """A block whose faces look along the axes."""
        return self.shape == "block" and not (self.turn[0] or self.turn[2] or self.turn[1] % 90)

    @property
    def box(self) -> Vec:
        """The size of a straight part along the axes of the world."""
        w, h, d = self.size
        return (d, h, w) if self.turn[1] % 180 else self.size

    def moved(self, at: Vec, yaw: float = 0.0, scale: float = 1.0) -> Part:
        x, y, z = turned(self.at, yaw)
        return replace(
            self,
            size=(self.size[0] * scale, self.size[1] * scale, self.size[2] * scale),
            at=(at[0] + x * scale, at[1] + y * scale, at[2] + z * scale),
            turn=(self.turn[0], (self.turn[1] + yaw) % 360, self.turn[2]),
        )


def turned(at: Vec, yaw: float) -> Vec:
    """A place after a turn around y. Quarters stay exact."""
    x, y, z = at
    quarter = round(yaw / 90)
    if yaw == quarter * 90:
        for _ in range(quarter % 4):
            x, z = z, -x
        return (x, y, z)
    a = math.radians(yaw)
    return (x * math.cos(a) + z * math.sin(a), y, z * math.cos(a) - x * math.sin(a))


@dataclass(eq=False)
class Thing:
    """Parts that belong together, and where they stand in the world."""

    name: str  # stays the same in every version: scripts look for it
    folder: str
    parts: list[Part] = field(default_factory=list)
    at: Vec = (0.0, 0.0, 0.0)
    yaw: float = 0.0
    scale: float = 1.0
    model: str = ""  # things of one model have the same parts
    attributes: dict[str, str | float] = field(default_factory=dict)
    tags: list[str] = field(default_factory=list)
    children: list[Thing] = field(default_factory=list)
    backdrop: bool = False  # only to be looked at from afar

    def placed(self) -> list[Part]:
        return [part.moved(self.at, self.yaw, self.scale) for part in self.parts]

    def walk(self) -> Iterator[Thing]:
        yield self
        for child in self.children:
            yield from child.walk()

    def moved(self, at: Vec, yaw: float = 0.0) -> Thing:
        x, y, z = turned(self.at, yaw)
        return replace(
            self, at=(at[0] + x, at[1] + y, at[2] + z), yaw=(self.yaw + yaw) % 360,
            children=[child.moved(at, yaw) for child in self.children],
        )  # fmt: skip


PlaceKind = Literal[
    "spawn", "gate", "slot", "cash", "shop", "belt", "zone", "egg", "heap", "checkpoint", "goal",
    "team",
]  # fmt: skip


@dataclass(frozen=True)
class Place:
    """A spot that scripts, or whoever puts creatures there, have to find."""

    name: str
    kind: PlaceKind
    at: Vec  # on the floor
    yaw: float = 0.0  # where it looks: 0 is -z


@dataclass(eq=False)
class Plan:
    game: str
    theme: str
    light: str  # the look of forge_render_preview that fits
    things: list[Thing]
    places: list[Place]
    floor: tuple[float, float, float, float]  # x0, z0, x1, z1 of where one plays
    abyss: float | None = None  # who falls lower than this begins again
    studs: bool = False  # the bumps of toy bricks on every matt block and wedge

    @property
    def width(self) -> float:
        return 2 * max(abs(self.floor[0]), abs(self.floor[2]))

    @property
    def depth(self) -> float:
        return 2 * max(abs(self.floor[1]), abs(self.floor[3]))

    @property
    def top(self) -> float:
        """How high its highest place lies."""
        return max((p.at[1] for p in self.places), default=0.0)

    def walk(self) -> Iterator[Thing]:
        for thing in self.things:
            yield from thing.walk()

    def place(self, name: str) -> Place:
        return next(p for p in self.places if p.name == name)

    def count(self) -> int:
        return sum(len(thing.parts) for thing in self.walk())

    def as_json(self) -> dict[str, Any]:
        """For the worker in Blender. Things of one model name the same list of parts."""
        paints: dict[Paint, int] = {}
        models: dict[str, int] = {}
        meshes: list[dict[str, Any]] = []
        things: list[dict[str, Any]] = []

        def paint(one: Paint) -> int:
            return paints.setdefault(one, len(paints))

        def mesh(parts: Iterable[Part]) -> int:
            rows, texts = [], []
            for p in parts:
                numbers = [round(v, 4) for v in (*p.size, *p.at, *p.turn)]
                rows.append([SHAPES.index(p.shape), paint(p.paint), *numbers])
                if p.text:
                    texts.append([p.text, paint(p.ink or p.paint), *numbers])
            meshes.append({"parts": rows, "texts": texts})
            return len(meshes) - 1

        def tell(thing: Thing, before: str) -> None:
            name = f"{before}_{thing.name}" if before else thing.name
            if thing.parts:
                key = thing.model or f"\0{len(meshes)}"
                if key not in models:
                    models[key] = mesh(thing.parts)
                things.append({
                    "name": name, "mesh": models[key], "at": [round(v, 4) for v in thing.at],
                    "yaw": round(thing.yaw, 3), "scale": round(thing.scale, 4),
                    "backdrop": thing.backdrop,
                })  # fmt: skip
            for child in thing.children:
                tell(child, name)

        for thing in self.things:
            tell(thing, "")
        return {
            "paints": [[p.color, p.finish] for p in paints],
            "meshes": meshes,
            "things": things,
            "studs": self.studs,
        }


# --- making parts ---------------------------------------------------------------------------------
# Here ``y`` is what a part stands on, which is easier to build with than its middle.


def block(w: float, h: float, d: float, x: float, y: float, z: float, paint: Paint,
          turn: Vec = (0.0, 0.0, 0.0), **more: Any) -> Part:  # fmt: skip
    return Part("block", (w, h, d), (x, y + h / 2, z), paint, turn, **more)


def wedge(w: float, h: float, d: float, x: float, y: float, z: float, paint: Paint,
          turn: Vec = (0.0, 0.0, 0.0), **more: Any) -> Part:  # fmt: skip
    return Part("wedge", (w, h, d), (x, y + h / 2, z), paint, turn, **more)


def tube(wide: float, h: float, x: float, y: float, z: float, paint: Paint,
         turn: Vec = (0.0, 0.0, 0.0), **more: Any) -> Part:  # fmt: skip
    return Part("tube", (wide, h, wide), (x, y + h / 2, z), paint, turn, **more)


def ball(wide: float, x: float, y: float, z: float, paint: Paint, high: float = 0.0, **more: Any) -> Part:  # fmt: skip
    high = high or wide
    return Part("ball", (wide, high, wide), (x, y + high / 2, z), paint, **more)


def bar(a: Vec, b: Vec, w: float, d: float, paint: Paint, over: float = 0.0, **more: Any) -> Part:
    """A block from one point to another, ``over`` longer at both ends."""
    x, y, z = (q - p for p, q in zip(a, b, strict=True))
    long, flat = math.sqrt(x * x + y * y + z * z), math.hypot(x, z)
    middle = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2)
    turn = (math.degrees(math.atan2(flat, y)), math.degrees(math.atan2(x, z)), 0.0)
    return Part("block", (w, long + 2 * over, d), middle, paint, turn, **more)


def moved(parts: Iterable[Part], at: Vec, yaw: float = 0.0, scale: float = 1.0) -> list[Part]:
    return [part.moved(at, yaw, scale) for part in parts]
