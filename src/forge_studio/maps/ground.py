"""The land under a map: the floor, the edge of the island, the sea, cliffs, paths and clouds."""

from __future__ import annotations

import math
import random

from forge_studio.maps.forms import between, cloud, shade
from forge_studio.maps.kit import Kit, Rect
from forge_studio.maps.parts import Part, block, moved, turned

TILE = 16.0
SEA = -15.0  # how far below the floor
WIDEST = 2000.0  # of the sea, so that nobody sees its end; a part of Roblox may have 2048
TIERS = ((13.0, 15.0, 0.0), (13.0, 28.0, 14.0), (16.0, 45.0, 28.0))  # depth, height, how far back


def floor(kit: Kit, rect: Rect) -> None:
    """Two near tones like a board, because one flat colour looks empty."""
    x0, z0, x1, z1 = rect
    light, dark = kit.look.ground
    parts = [block(x1 - x0, 8, z1 - z0, (x0 + x1) / 2, -8, (z0 + z1) / 2, light, name="Floor")]
    across, along = round((x1 - x0) / TILE), round((z1 - z0) / TILE)
    w, d = (x1 - x0) / across, (z1 - z0) / along
    for i in range(across):
        for j in range(along):
            x, z = x0 + (i + 0.5) * w, z0 + (j + 0.5) * d
            if (i + j) % 2 and not kit.covered((x - w / 2, z - d / 2, x + w / 2, z + d / 2)):
                parts.append(block(w - 0.1, 0.4, d - 0.1, x, -0.3, z, dark, name="Tile"))
    kit.put("Floor", "Ground", parts)


def edge(kit: Kit, rect: Rect) -> None:
    """The floor ends in uneven ledges with tufts that hang over them, and rock below."""
    x0, z0, x1, z1 = rect
    rng = random.Random(f"edge{kit.wish.seed}")
    sides = ((x1 - x0, ((x0 + x1) / 2, z0), 0), (x1 - x0, ((x0 + x1) / 2, z1), 180),
             (z1 - z0, (x0, (z0 + z1) / 2), 90), (z1 - z0, (x1, (z0 + z1) / 2), 270))  # fmt: skip
    parts: list[Part] = []
    for long, (cx, cz), yaw in sides:
        made, x, index = [], -long / 2 - 5, 0
        while x < long / 2 + 5:
            w, out = rng.uniform(11, 19), rng.uniform(5, 11)
            low, thick = 0.5 + 0.45 * (index % 3) + rng.uniform(0, 0.3), rng.uniform(2.2, 3.4)
            middle, deep = x + w / 2, rng.uniform(12, 18)
            made.append(block(w + 0.5, thick, out + 3, middle, -low - thick, -out / 2 + 1.5, kit.look.cap[0], name="Ledge"))  # fmt: skip
            made.append(block(w - 1.2, deep, out + 1, middle, -low - thick - deep, -out / 2 + 1.7, kit.look.earth[index % 3], name="Rock"))  # fmt: skip
            made += _drips(rng, middle, w, -low - thick, -out - 0.2, kit, 3.6)
            x, index = x + w, index + 1
        parts += moved(made, (cx, 0.0, cz), yaw)
    kit.put("Edge", "Ground", parts)


def _drips(rng: random.Random, x: float, w: float, y: float, z: float, kit: Kit, longest: float) -> list[Part]:  # fmt: skip
    """Pieces of the top that hang over an edge."""
    made, at = [], x - w / 2 + rng.uniform(0.5, 2)
    while at < x + w / 2 - 2:
        wide, long = rng.uniform(2.4, 5), rng.uniform(1.2, longest)
        made.append(block(wide, long + 0.8, 1.3, at + wide / 2, y - long, z + 0.5, kit.look.cap[1], name="Drip"))  # fmt: skip
        at += wide + rng.uniform(2, 5.4)
    return made


def sea(kit: Kit, rect: Rect) -> None:
    x0, z0, x1, z1 = rect
    w, d, x, z = x1 - x0, z1 - z0, (x0 + x1) / 2, (z0 + z1) / 2
    main, foam = kit.look.sea
    rng = random.Random(f"sea{kit.wish.seed}")
    parts = [block(WIDEST, 2, WIDEST, x, SEA - 2, z, main, name="Sea"),
             block(w + 27, 0.5, d + 27, x, SEA - 0.2, z, foam, name="Foam")]  # fmt: skip
    for out, like_foam, high in ((86, 0.4, 0.2), (190, 0.17, 0.1)):  # it gets deeper outwards
        parts.append(block(w + out, 0.4, d + out, x, SEA - 0.4 + high, z, between(main, foam, like_foam), name="Shallows"))  # fmt: skip
    for i in range(34):
        a, far = rng.uniform(0, 2 * math.pi), rng.uniform(1.12, 1.5)
        wide = rng.uniform(9, 30)
        parts.append(block(wide, 1.4, wide * rng.uniform(0.5, 0.9), x + w / 2 * far * 1.25 * math.cos(a), SEA - 0.7 + 0.02 * i,
                           z + d / 2 * far * 1.35 * math.sin(a), kit.look.earth[i % 3], (0, rng.uniform(0, 90), 0), name="Crust"))  # fmt: skip
    kit.put("Sea", "Ground", parts, backdrop=True)


def cliffs(kit: Kit, long: float, x: float, z: float, yaw: float, tiers: int = 3, tag: str = "") -> None:  # fmt: skip
    """Steps of rock with plants on top. They look to -z before they are turned by ``yaw``."""
    rng = random.Random(f"cliffs{tag}{kit.wish.seed}")
    look, parts, tops = kit.look, [], []
    for tier, (deep, high, back) in enumerate(TIERS[:tiers]):
        at, index = -long / 2 - rng.uniform(0, 4), 0
        while at < long / 2:
            w = min(rng.uniform(11, 18), long / 2 - at + rng.uniform(3, 7))
            face = back + 0.8 * (index % 3) + rng.uniform(0, 0.5)
            tall = high + 1.7 * ((index * 2 + tier) % 3) + rng.uniform(0, 1.2)
            middle, thick = at + w / 2, deep + 8.0
            parts.append(block(w + 0.7, tall + 2, thick, middle, -2, face + thick / 2, look.earth[(index + tier) % 3], name="Rock"))  # fmt: skip
            parts.append(block(w + 1.5, 2.1, thick + 1, middle, tall, face - 1 + (thick + 1) / 2, look.cap[0], name="Top"))  # fmt: skip
            parts += _drips(rng, middle, w, tall + 0.4, face - 1.5, kit, 5.2)
            if rng.random() < 0.55:
                s = rng.uniform(2.6, 5)
                parts.append(block(s, s * 0.75, 2.6, middle + rng.uniform(-w / 3, w / 3), back * 0.62 + rng.uniform(1.5, high * 0.4), face,
                                   look.earth[(index + tier + 1) % 3], (0, rng.uniform(-14, 14), rng.uniform(-9, 9)), name="Stone"))  # fmt: skip
            tops.append((middle, tall + 2.1, face + min(deep, thick) / 2 - 1.5))
            at, index = at + w, index + 1
    kit.put(f"Cliffs{tag}", "Cliffs", moved(parts, (x, 0.0, z), yaw))
    for px, py, pz in tops:
        if rng.random() < 0.72 * min(kit.wish.density, 1.3):
            gx, _, gz = turned((px + rng.uniform(-3, 3), 0.0, pz + rng.uniform(-1, 1)), yaw)
            make = rng.choice(look.trees) if rng.random() < 0.62 else rng.choice(look.bushes)
            kit.grow(make, x + gx, z + gz, 2.4, rng.uniform(0.9, 1.45), y=py)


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


def clouds(kit: Kit, rect: Rect) -> None:
    """Behind the map and beside it: in front of it they would hide it from a camera."""
    x0, z0, x1, z1 = rect
    rng = random.Random(f"clouds{kit.wish.seed}")
    for i in range(8):
        a = math.radians(-8 + 196 * i / 7)
        x = (x0 + x1) / 2 + (x1 - x0) * 0.68 * math.cos(a)
        z = (z0 + z1) / 2 - (z1 - z0) * 0.98 * math.sin(a)
        kit.put("Cloud", "Sky", cloud(kit.look.stone[0], rng.uniform(26, 46), i), (x, rng.uniform(40, 96), z), rng.uniform(0, 360), backdrop=True)  # fmt: skip
