"""The workbench of a map: what was put where, what must stay free, and where something can grow."""

from __future__ import annotations

import random
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from typing import TYPE_CHECKING

from forge_studio.maps.parts import Part, Place, PlaceKind, Plan, Thing, Vec, turned
from forge_studio.maps.settle import settle

if TYPE_CHECKING:
    from forge_studio.maps.looks import Look

Rect = tuple[float, float, float, float]  # x0, z0, x1, z1
Maker = Callable[["Look", random.Random], list[Part]]
VARIANTS = 3  # models of each plant, so that a wood is no row of copies


@dataclass(frozen=True)
class Wish:
    game: str = "steal"
    theme: str = "dragon"
    places: int | None = None  # bases, zones or stages; None: as many as the game usually has
    slots: int = 8
    roomy: float = 1.0
    density: float = 1.0
    seed: int = 1
    language: str = "en"
    title: str = ""
    zones: tuple[str, ...] = ()  # the theme of each zone or land; none: all in turn
    studs: bool | None = None  # None: as the game usually has them


class Kit:
    def __init__(self, wish: Wish, look: Look) -> None:
        self.wish = wish
        self.look = self.main = look
        self.rng = random.Random(wish.seed)  # only for what grows and lies around
        self.density = wish.density  # a map with many zones takes less for each
        self.things: list[Thing] = []
        self.places: list[Place] = []
        self.levels: list[tuple[Rect, float]] = []
        self._kept: list[Rect] = []
        self._turned: list[tuple[tuple[float, float, float], Rect]] = []
        self._grown: list[tuple[float, float, float]] = []
        self._models: dict[tuple[str, Maker, int], list[Part]] = {}
        self._settled: set[int] = set()

    @contextmanager
    def dressed(self, look: Look) -> Iterator[None]:
        """What is made meanwhile belongs to another land."""
        before, self.look = self.look, look
        try:
            yield
        finally:
            self.look = before

    def named(self, model: str) -> str:
        """The name of a model that looks different in each land."""
        return model if self.look is self.main else f"{self.look.name.title()}{model}"

    def put(
        self, name: str, folder: str, parts: list[Part], at: Vec = (0.0, 0.0, 0.0), yaw: float = 0.0,
        scale: float = 1.0, *, model: str = "", tags: Sequence[str] = (),
        attributes: dict[str, str | float] | None = None, backdrop: bool = False,
    ) -> Thing:  # fmt: skip
        thing = Thing(name, folder, parts, at, yaw % 360, scale, model, attributes or {}, list(tags),
                      backdrop=backdrop)  # fmt: skip
        if id(parts) not in self._settled:  # things of one model share their parts
            settle([Thing(name, folder, parts)])
            self._settled.add(id(parts))
        self.things.append(thing)
        return thing

    def stand(self, yard: Thing, at: Vec, yaw: float) -> Thing:
        """A thing with others in it, made as if it stood in the middle and looked to -z. Faces in
        one plane are parted before it is turned: afterwards they do not lie along the axes."""
        for thing in yard.walk():
            settle([Thing(thing.name, thing.folder, thing.parts)])
        settle(yard.walk())
        placed = yard.moved(at, yaw)
        self.things.append(placed)
        return placed

    def spot(self, name: str, kind: PlaceKind, x: float, z: float, y: float = 0.0, yaw: float = 0.0) -> None:  # fmt: skip
        self.places.append(Place(name, kind, (x, y, z), yaw % 360))

    # --- room ---------------------------------------------------------------------------------

    def keep(self, x0: float, z0: float, x1: float, z1: float) -> None:
        """Nothing grows here: one walks or something stands there."""
        self._kept.append((min(x0, x1), min(z0, z1), max(x0, x1), max(z0, z1)))

    def keep_turned(self, at: tuple[float, float, float], rect: Rect) -> None:
        """The same for what stands turned: ``at`` is x, z and yaw, and the field is measured there."""
        self._turned.append((at, rect))

    def keep_round(self, x: float, z: float, out: float) -> None:
        self._grown.append((x, z, out))

    def level(self, x0: float, z0: float, x1: float, z1: float, y: float) -> None:
        """A floor that something can stand on. A later one lies on top of an earlier one."""
        self.levels.append(((min(x0, x1), min(z0, z1), max(x0, x1), max(z0, z1)), y))

    def height(self, x: float, z: float) -> float | None:
        for (x0, z0, x1, z1), y in reversed(self.levels):
            if x0 <= x <= x1 and z0 <= z <= z1:
                return y
        return None

    def free(self, x: float, z: float, room: float) -> bool:
        def within(rect: Rect, x: float, z: float) -> bool:
            x0, z0, x1, z1 = rect
            return x0 - room < x < x1 + room and z0 - room < z < z1 + room

        if any(within(rect, x, z) for rect in self._kept):
            return False
        for (a, b, yaw), rect in self._turned:
            px, _, pz = turned((x - a, 0.0, z - b), -yaw)
            if within(rect, px, pz):
                return False
        return all((x - a) ** 2 + (z - b) ** 2 > (room + r) ** 2 for a, b, r in self._grown)  # fmt: skip

    def covered(self, rect: Rect) -> bool:
        x0, z0, x1, z1 = rect
        return any(a <= x0 and b <= z0 and c >= x1 and d >= z1 for a, b, c, d in self._kept)

    # --- what grows -----------------------------------------------------------------------------

    def grow(self, make: Maker, x: float, z: float, room: float, scale: float = 1.0,
             y: float | None = None, yaw: float | None = None, folder: str = "Plants") -> bool:  # fmt: skip
        """One of a few models of a plant, when there is room and ground for it."""
        height = self.height(x, z) if y is None else y
        if height is None or not self.free(x, z, room * scale):
            return False
        kind = self.rng.randrange(VARIANTS)
        name = make.__name__.strip("_").title().replace("_", "")
        key = (self.look.name, make, kind)
        if key not in self._models:
            self._models[key] = make(self.look, random.Random(f"{self.look.name} {name} {kind}"))
        self._grown.append((x, z, room * scale))
        self.put(name, folder, self._models[key], (x, height, z),
                 self.rng.uniform(0, 360) if yaw is None else yaw, scale, model=self.named(f"{name}{kind}"))  # fmt: skip
        return True

    def tuft(self, x: float, z: float, wide: float = 9.0, tall: bool = True, side: int = 0) -> None:
        """One large thing, a few of medium size and small ones around: how plants stand together."""
        look, rng, dense = self.look, self.rng, self.density
        if dense <= 0:
            return
        if tall:
            self.grow(look.trees[side % len(look.trees)], x, z, 3.0, rng.uniform(0.85, 1.25))
        for _ in range(round(rng.uniform(0.5, 1.6) * dense)):
            self._around(rng.choice(look.bushes), x, z, wide * 0.55, 1.5, (0.8, 1.25))
        for _ in range(round(rng.uniform(0.9, 2.3) * dense)):
            self._around(rng.choice(look.herbs), x, z, wide, 0.6, (0.8, 1.3))

    def _around(self, make: Maker, x: float, z: float, wide: float, room: float, sizes: tuple[float, float]) -> None:  # fmt: skip
        for _ in range(6):
            px, pz = x + self.rng.gauss(0, wide / 2), z + self.rng.gauss(0, wide / 2)
            if self.grow(make, px, pz, room, self.rng.uniform(*sizes)):
                return

    def plan(self, floor: Rect) -> Plan:
        studs = self.wish.game == "lane" if self.wish.studs is None else self.wish.studs
        plan = Plan(
            self.wish.game, self.wish.theme, self.main.light, self.things, self.places, floor,
            studs=studs,
        )  # fmt: skip
        settle(plan.walk())
        return plan
