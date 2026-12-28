"""The land under a map: the floor, the edge of the island, the sea, cliffs, paths and clouds."""

from __future__ import annotations

import itertools
import math
import random
from collections.abc import Collection, Iterator
from typing import TYPE_CHECKING

from forge_studio.maps.forms import between, cloud, shade
from forge_studio.maps.kit import Kit, Rect
from forge_studio.maps.parts import Part, bar, block, moved, tube, turned, wedge

if TYPE_CHECKING:
    from forge_studio.maps.looks import Look

TILE = 16.0
SEA = -15.0  # how far below the floor
WIDEST = 2000.0  # of the sea, so that nobody sees its end; a part of Roblox may have 2048
HANG = 13.0  # how far rock hangs down below the middle of an island that floats
TIERS = ((13.0, 15.0, 0.0), (13.0, 28.0, 14.0), (16.0, 45.0, 28.0))  # depth, height, how far back


def floor(kit: Kit, rect: Rect, y: float = 0.0, name: str = "Floor") -> None:
    """Two near tones like a board, because one flat colour looks empty."""
    x0, z0, x1, z1 = rect
    light, dark = kit.look.ground
    parts = [block(x1 - x0, 8 + y, z1 - z0, (x0 + x1) / 2, -8, (z0 + z1) / 2, light, name="Floor")]
    across, along = round((x1 - x0) / TILE), round((z1 - z0) / TILE)
    w, d = (x1 - x0) / across, (z1 - z0) / along
    for i in range(across):
        for j in range(along):
            x, z = x0 + (i + 0.5) * w, z0 + (j + 0.5) * d
            if (i + j) % 2 and not kit.covered((x - w / 2, z - d / 2, x + w / 2, z + d / 2)):
                parts.append(block(w - 0.1, 0.4, d - 0.1, x, y - 0.3, z, dark, name="Tile"))
    kit.put(name, "Ground", parts)


SIDES = ("back", "front", "left", "right")


def edge(kit: Kit, rect: Rect, only: Collection[str] = SIDES, tag: str = "", y: float = 0.0, size: float = 1.0, neat: bool = False) -> None:  # fmt: skip
    """The floor ends in uneven ledges with tufts that hang over them, and rock below. ``neat``: none
    of them sticks out past a corner, where it would shorten a jump."""
    x0, z0, x1, z1 = rect
    rng = random.Random(f"edge{tag}{kit.wish.seed}")
    sides = {"back": (x1 - x0, ((x0 + x1) / 2, z0), 0), "front": (x1 - x0, ((x0 + x1) / 2, z1), 180),
             "left": (z1 - z0, (x0, (z0 + z1) / 2), 90), "right": (z1 - z0, (x1, (z0 + z1) / 2), 270)}  # fmt: skip
    parts: list[Part] = []
    for whole, (cx, cz), yaw in (sides[side] for side in SIDES if side in only):
        end = whole / size / 2 + 5
        made, x, index = [], -end, 0
        while x < end:
            w, out = rng.uniform(11, 19), rng.uniform(5, 11)
            if neat and x + w > end - 4:
                w = end - x
            low, thick = 0.5 + 0.45 * (index % 3) + rng.uniform(0, 0.3), rng.uniform(2.2, 3.4)
            middle, deep = x + w / 2, rng.uniform(12, 18)
            made.append(block(w + 0.5, thick, out + 3, middle, -low - thick, -out / 2 + 1.5, kit.look.cap[0], name="Ledge"))  # fmt: skip
            made.append(block(w - 1.2, deep, out + 1, middle, -low - thick - deep, -out / 2 + 1.7, kit.look.earth[index % 3], name="Rock"))  # fmt: skip
            made += _drips(rng, middle, w, -low - thick, -out - 0.2, kit, 3.6)
            x, index = x + w, index + 1
        parts += moved(made, (cx, y, cz), yaw, size)
    kit.put(f"Edge{tag}", "Ground", parts)


def isle(kit: Kit, rect: Rect, y: float, tag: str, only: Collection[str] = SIDES) -> None:
    """A piece of land that floats: below it the rock gets thinner, and longer to the middle."""
    x0, z0, x1, z1 = rect
    x, z, w, d = (x0 + x1) / 2, (z0 + z1) / 2, x1 - x0, z1 - z0
    rng, look = random.Random(f"isle{tag}{kit.wish.seed}"), kit.look
    light, dark = look.ground
    parts = [block(w, 3, d, x, y - 3, z, light, name="Floor")]
    for i, j, cx, cz, cw, cd in _cells(rect, 6.5):
        if (i + j) % 2 and not kit.covered((cx - cw / 2, cz - cd / 2, cx + cw / 2, cz + cd / 2)):
            parts.append(block(cw - 0.1, 0.4, cd - 0.1, cx, y - 0.3, cz, dark, name="Tile"))
    for i, j, cx, cz, cw, cd in _cells(rect, 10):
        outside = max(abs(cx - x) / w, abs(cz - z) / d) * 2  # 0 in the middle, 1 at the edge
        long, turn = HANG * (1.2 - outside) * rng.uniform(0.85, 1.2), rng.uniform(3, 8)
        aside = rng.uniform(-0.12, 0.12)
        parts += [block(cw + 1, long + 2, cd + 1, cx, y - 2.5 - long, cz, look.earth[(i + 2 * j) % 3], (0, turn - 5, 0), name="Rock"),
                  block(cw * 0.6, long * 0.8, cd * 0.6, cx + aside * cw, y - 2.5 - long * 1.7, cz - aside * cd,
                        look.earth[(i + 2 * j + 1) % 3], (0, 3 * turn, 0), name="Rock")]  # fmt: skip
    kit.put(f"Isle{tag}", "Ground", parts)
    kit.level(*rect, y)
    edge(kit, rect, only, tag, y, 0.4, neat=True)


def _cells(rect: Rect, wide: float) -> Iterator[tuple[int, int, float, float, float, float]]:
    """A field in cells of about this width: number, middle and size of each."""
    x0, z0, x1, z1 = rect
    across, along = max(2, round((x1 - x0) / wide)), max(2, round((z1 - z0) / wide))
    w, d = (x1 - x0) / across, (z1 - z0) / along
    for i, j in itertools.product(range(across), range(along)):
        yield i, j, x0 + (i + 0.5) * w, z0 + (j + 0.5) * d, w, d


def _drips(rng: random.Random, x: float, w: float, y: float, z: float, kit: Kit, longest: float) -> list[Part]:  # fmt: skip
    """Pieces of the top that hang over an edge."""
    made, at = [], x - w / 2 + rng.uniform(0.5, 2)
    while at < x + w / 2 - 2:
        wide, long = rng.uniform(2.4, 5), rng.uniform(1.2, longest)
        made.append(block(wide, long + 0.8, 1.3, at + wide / 2, y - long, z + 0.5, kit.look.cap[1], name="Drip"))  # fmt: skip
        at += wide + rng.uniform(2, 5.4)
    return made


def sea(kit: Kit, rect: Rect, shore: Rect | None = None) -> None:
    """``shore`` is the land that stands in it, when that is not all of the map."""
    main, foam = kit.look.sea
    rng = random.Random(f"sea{kit.wish.seed}")
    x0, z0, x1, z1 = shore or rect
    w, d, x, z = x1 - x0, z1 - z0, (x0 + x1) / 2, (z0 + z1) / 2
    parts = [block(WIDEST, 2, WIDEST, x, SEA - 2, z, main, name="Sea"),
             block(w + 27, 0.5, d + 27, x, SEA - 0.2, z, foam, name="Foam")]  # fmt: skip
    for out, like_foam, high in ((86, 0.4, 0.2), (190, 0.17, 0.1)):  # it gets deeper outwards
        parts.append(block(w + out, 0.4, d + out, x, SEA - 0.4 + high, z, between(main, foam, like_foam), name="Shallows"))  # fmt: skip
    x0, z0, x1, z1 = rect
    w, d, x, z = x1 - x0, z1 - z0, (x0 + x1) / 2, (z0 + z1) / 2
    for i in range(26):
        a, far = 2 * math.pi * (i + rng.uniform(-0.4, 0.4)) / 26, rng.uniform(1.12, 1.5)
        at = (x + w / 2 * far * 1.25 * math.cos(a), SEA, z + d / 2 * far * 1.35 * math.sin(a))
        parts += moved(_adrift(kit.look, rng, i), at, rng.uniform(0, 360))
    kit.put("Sea", "Ground", parts, backdrop=True)


def _adrift(look: Look, rng: random.Random, number: int) -> list[Part]:
    """What lies in the sea, around the middle of its surface."""
    wide, high = rng.uniform(8, 21), 0.45 + 0.014 * number  # no two in one plane
    if look.adrift == "plates":  # what has set on lava, or ice: flat, and broken into pieces
        parts, at = [], 0.0
        for i, size in enumerate((1.0, rng.uniform(0.5, 0.7), rng.uniform(0.25, 0.4))):
            w = wide * size
            parts.append(block(w, 1.6, w * rng.uniform(0.6, 0.95), at, high - 1.6 + 0.3 * i, rng.uniform(-2, 2),
                               look.cap[0] if i == 1 else look.earth[(number + i) % 3], (0, rng.uniform(-20, 20), 0), name="Adrift"))  # fmt: skip
            at += w / 2 + wide * 0.36
        return parts
    parts = [tube(wide * 1.5, 0.6, 0, high - 0.6, 0, look.sea[1], name="Adrift")]
    for i, (size, x, z) in enumerate(((0.95, 0.0, 0.0), (0.6, 0.55, 0.2), (0.45, -0.5, -0.3))):
        w, tall = wide * size, wide * size * rng.uniform(0.35, 0.75)
        lean = (rng.uniform(-9, 9), rng.uniform(0, 90), rng.uniform(-9, 9))
        parts.append(block(w, tall + 3, w * rng.uniform(0.7, 0.95), wide * x, -3, wide * z, look.earth[(number + i) % 3], lean, name="Adrift"))  # fmt: skip
    return parts


def mountain(kit: Kit, z: float, y: float = -2.0) -> None:
    """What one sees behind the map, on rock that goes down to the bottom of the sea."""
    model = kit.look.mountain(kit.look)
    kit.put("Mountain", "Landmarks", model, (0, y, z), 180, backdrop=True)
    foot, bottom = [], SEA - 2 - y
    for part in model:
        w, h, d = part.size
        if part.low > 1 or part.turn[0] or part.turn[2] or min(w, d) < 30:
            continue
        x, _, along = part.at
        for wider, top, paint in ((-1.4, part.low + 1, shade(part.paint, -0.14)),
                                  (9, SEA + 4 - y, shade(part.paint, -0.32)), (26, SEA + 0.44 - y, kit.look.sea[1])):  # fmt: skip
            f = 1 + wider / max(w, d)
            foot.append(block(w * f, top - bottom + h * 0.004, d * f, x, bottom, along, paint, part.turn, name="Foot"))  # fmt: skip
    kit.put("Foot", "Landmarks", foot, (0, y, z), 180, backdrop=True)


def cliffs(kit: Kit, long: float, x: float, z: float, yaw: float, tiers: int = 3, tag: str = "", y: float = 0.0) -> None:  # fmt: skip
    """Steps of rock with plants on top. They look to -z before they are turned by ``yaw``. They
    stand in the sea, because one sees them from outside too."""
    rng = random.Random(f"cliffs{tag}{kit.wish.seed}")
    look, parts, tops = kit.look, [], []
    for tier, (deep, high, back) in enumerate(TIERS[:tiers]):
        at, index = -long / 2 - rng.uniform(0, 4), 0
        while at < long / 2:
            w = min(rng.uniform(11, 18), long / 2 - at + rng.uniform(3, 7))
            face = back + 0.8 * (index % 3) + rng.uniform(0, 0.5)
            tall = high + 1.7 * ((index * 2 + tier) % 3) + rng.uniform(0, 1.2)
            middle, thick = at + w / 2, deep + 8.0
            low = SEA - 1 - y
            parts.append(block(w + 0.7, tall - low, thick, middle, low, face + thick / 2, look.earth[(index + tier) % 3], name="Rock"))  # fmt: skip
            parts.append(block(w + 1.5, 2.1, thick + 1, middle, tall, face - 1 + (thick + 1) / 2, look.cap[0], name="Top"))  # fmt: skip
            parts += _drips(rng, middle, w, tall + 0.4, face - 1.5, kit, 5.2)
            if rng.random() < 0.55:
                s = rng.uniform(2.6, 5)
                parts.append(block(s, s * 0.75, 2.6, middle + rng.uniform(-w / 3, w / 3), back * 0.62 + rng.uniform(1.5, high * 0.4), face,
                                   look.earth[(index + tier + 1) % 3], (0, rng.uniform(-14, 14), rng.uniform(-9, 9)), name="Stone"))  # fmt: skip
            tops.append((middle, tall + 2.1, face + min(deep, thick) / 2 - 1.5))
            at, index = at + w, index + 1
    kit.put(f"Cliffs{tag}", "Cliffs", moved(parts, (x, y, z), yaw))
    for px, py, pz in tops:
        if rng.random() < 0.72 * min(kit.density, 1.3):
            gx, _, gz = turned((px + rng.uniform(-3, 3), 0.0, pz + rng.uniform(-1, 1)), yaw)
            make = rng.choice(look.trees) if rng.random() < 0.62 else rng.choice(look.bushes)
            kit.grow(make, x + gx, z + gz, 2.4, rng.uniform(0.9, 1.45), y=y + py)


def wall(kit: Kit, looks: tuple[Look, Look], x: float, z0: float, z1: float, y: float, tag: str) -> None:  # fmt: skip
    """Rock along z between two lands, too high to jump over. Each side is of the land it looks to:
    the first one lies to the left."""
    rng = random.Random(f"wall{tag}{kit.wish.seed}")
    parts: list[Part] = []
    for side, look in zip((-1, 1), looks, strict=True):
        with kit.dressed(look):
            for at, w in _pieces(rng, z0, z1):
                parts += moved(_rock(kit, rng, w), (x, y, at), 90 if side < 0 else 270)
    kit.put(f"Wall{tag}", "Cliffs", parts)


def ridge(kit: Kit, long: float, tag: str) -> list[Part]:
    """The same rock along x, around the middle, for whoever puts it somewhere."""
    rng, parts = random.Random(f"ridge{tag}{kit.wish.seed}"), []
    for yaw in (0, 180):
        for at, w in _pieces(rng, -long / 2, long / 2):
            parts += moved(_rock(kit, rng, w), (at, 0, 0), yaw)
    return parts


def _rock(kit: Kit, rng: random.Random, w: float) -> list[Part]:
    """One side of a wall of rock, too high to jump over."""
    look, deep, high = kit.look, rng.uniform(3.2, 5), rng.uniform(9.4, 12.6)
    return [block(w + 0.4, high + 1, deep + 0.5, 0, -1, -deep / 2 + 0.5, look.earth[rng.randrange(3)], name="Rock"),
            block(w + 1.1, 1.9, deep + 1.4, 0, high, -deep / 2 + 0.6, look.cap[0], name="Top"),
            *_drips(rng, 0, w, high + 0.3, -deep - 0.1, kit, 4)]  # fmt: skip


def bank(kit: Kit, x0: float, x1: float, z: float, low: float, high: float, tag: str) -> None:
    """The front of a terrace that ends at ``z``: rock from the lower floor to the upper one."""
    rng, look = random.Random(f"bank{tag}{kit.wish.seed}"), kit.look
    parts: list[Part] = []
    for at, w in _pieces(rng, x0, x1):
        deep, lip = rng.uniform(3.4, 6.4), high + rng.uniform(0.3, 1.1)
        parts += [block(w + 0.3, lip - 1.4 - low + 1, deep, at, low - 1, z + deep / 2 - 0.3, look.earth[rng.randrange(3)], name="Rock"),
                  block(w + 0.9, 1.9, deep + 2.6, at, lip - 1.9, z + deep / 2 - 0.6, look.cap[0], name="Top")]  # fmt: skip
        parts += moved(_drips(rng, 0, w, lip - 1.6, -0.3, kit, 5), (at, 0, z + deep + 0.7), 180)
        if rng.random() < 0.6:
            s = rng.uniform(2.4, 4.6)
            parts.append(block(s * 1.3, s, s, at + rng.uniform(-w / 3, w / 3), low - 0.4, z + deep + s * 0.3, look.earth[rng.randrange(3)],
                               (0, rng.uniform(5, 40), 0), name="Stone"))  # fmt: skip
    kit.put(f"Bank{tag}", "Cliffs", parts)


def _pieces(rng: random.Random, start: float, end: float) -> Iterator[tuple[float, float]]:
    """The middle and the width of pieces of uneven width that fill a line exactly."""
    count = max(1, round((end - start) / 13))
    cuts = [start + (end - start) * i / count for i in range(count + 1)]
    cuts[1:-1] = [cut + rng.uniform(-2.4, 2.4) for cut in cuts[1:-1]]
    for a, b in itertools.pairwise(cuts):
        yield (a + b) / 2, b - a


def ramp(kit: Kit, x: float, z: float, low: float, high: float, long: float, wide: float, tag: str, yaw: float = 0.0) -> None:  # fmt: skip
    """A way up to the back that ends at ``z``, with a curb on both sides. ``yaw`` turns it around
    its upper end."""
    look, rise = kit.look, high - low
    slope, main, other = math.degrees(math.atan2(rise, long)), *look.path[:2]
    parts = [wedge(wide, rise, long, x, low, z + long / 2, main, (0, 180, 0), name="Ramp")]
    for i in range(6):  # treads
        part = (i + 0.5) / 6
        parts.append(block(wide - 1.6, 0.5, 1.7, x, high - rise * part - 0.33, z + long * part, other, (slope, 0, 0), name="Tread"))  # fmt: skip
    for s in (-1, 1):
        at = x + s * (wide / 2 + 0.6)
        parts.append(bar((at, high + 0.2, z), (at, low + 0.2, z + long), 1.6, 1.6, look.stone[1], 0.6, name="Curb"))  # fmt: skip
    if yaw:
        parts = moved(moved(parts, (-x, 0, -z)), (x, 0, z), yaw)
    kit.put(f"Ramp{tag}", "Ground", parts)


def path(kit: Kit, rect: Rect, name: str = "Path", up: float = 0.0) -> None:
    """Paving with some stones of the other tone. ``up`` keeps ways that cross apart."""
    x0, z0, x1, z1 = rect
    w, d, x, z = x1 - x0, z1 - z0, (x0 + x1) / 2, (z0 + z1) / 2
    main, other = kit.look.path
    rng = random.Random(f"{name}{x0:.0f}{z0:.0f}")
    parts = [block(w, 1.1, d, x, -0.8 + up, z, main, name="Paving")]
    pale, cell = shade(main, 0.22), 4.0
    for i in range(int(w / cell)):
        for j in range(int(d / cell)):
            if rng.random() < 0.2:
                tone = other if rng.random() < 0.6 else pale
                parts.append(block(cell - 0.5, 0.2, cell - 0.5, x0 + (i + 0.5) * w / int(w / cell), 0.18 + up, z0 + (j + 0.5) * d / int(d / cell), tone, name="Stone"))  # fmt: skip
    kit.put(name, "Ground", parts)


def grove(kit: Kit, rect: Rect, side: float, pitch: float) -> None:
    """Tufts of plants all over a field, with free ground between them."""
    x0, x1 = sorted(rect[::2])
    z0, z1 = sorted(rect[1::2])
    across, along = max(1, round((x1 - x0) / pitch)), max(1, round((z1 - z0) / pitch))
    w, d = (x1 - x0) / across, (z1 - z0) / along
    for i in range(across):
        for j in range(along):
            x = x0 + (i + 0.5 + kit.rng.uniform(-0.28, 0.28)) * w
            z = z0 + (j + 0.5 + kit.rng.uniform(-0.28, 0.28)) * d
            kit.tuft(x, z, pitch * 0.8, (i + j) % 2 == 0 or kit.rng.random() < 0.35, int(side > 0))


def clouds(kit: Kit, rect: Rect, heights: tuple[float, float] = (40.0, 96.0)) -> None:
    """Behind the map and beside it: in front of it they would hide it from a camera."""
    x0, z0, x1, z1 = rect
    rng = random.Random(f"clouds{kit.wish.seed}")
    for i in range(8):
        a = math.radians(-8 + 196 * i / 7)
        x = (x0 + x1) / 2 + (x1 - x0) * 0.68 * math.cos(a)
        z = (z0 + z1) / 2 - (z1 - z0) * 0.98 * math.sin(a)
        kit.put("Cloud", "Sky", cloud(kit.look.stone[0], rng.uniform(26, 46), i), (x, rng.uniform(*heights), z), rng.uniform(0, 360), backdrop=True)  # fmt: skip
