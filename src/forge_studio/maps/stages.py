"""The stages of an obby. In each of them one jumps from thing to thing in another way.

A stage goes from the edge of one island to the edge of the next one, along x. It has one thing less
than it has jumps. The jumps are measured: from edge to edge a figure of Roblox gets 8.7 studs far
on one level, and 7.2 studs up.

What moves, kills or vanishes is a thing of its own with a tag and attributes, for scripts:

* ``Kill``: whoever touches it begins again.
* ``Mover``: swings to both sides of its place by MoveX, MoveY and MoveZ, there and back in Seconds.
* ``Spinner``: turns by Speed degrees per second.
* ``Vanish``: is gone Seconds after one steps on it, and there again after Back seconds.
* ``Fake``: does not hold.
"""

from __future__ import annotations

import math
import random
from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

from forge_studio.maps import builds
from forge_studio.maps.forms import arc, shade
from forge_studio.maps.ground import SEA
from forge_studio.maps.parts import Paint, Part, Thing, ball, block, moved, tube

if TYPE_CHECKING:
    from forge_studio.maps.looks import Look

GAP, PAD = 5.4, 6.4  # studs, on average: they decide how long every stage is
EASY, HARD = 4.6, 6.1  # the gaps of the first and of the last stage
RISE = 0.45  # with each jump
SLIDE, PERIOD = 5.0, 3.6  # how far something slides, and seconds for there and back
SPEED = 90.0  # degrees per second
ARM = 14.6  # half of a bar that goes around
DOOR = 5.0  # an opening in a wall that kills


@dataclass(frozen=True)
class Pad:
    x: float
    y: float  # its top
    z: float
    long: float


@dataclass(frozen=True)
class Run:
    look: Look
    hue: Paint  # the colour of the stage
    rng: random.Random
    x: float  # the edge from which one comes
    y: float
    z: float
    way: int  # 1: to the right, -1: to the left
    jumps: int
    gap: float

    def pads(self, swing: float = 0.0, up: float = 0.0, level: int = 1) -> list[Pad]:
        """They swing to both sides, go up and down, and ``level`` of them in a row lie equally high."""
        size = (reach(self.jumps) - self.jumps * self.gap) / (self.jumps - 1)
        made = []
        for i in range(self.jumps - 1):
            s = 1 if i % 2 else -1
            along = self.gap * (i + 1) + size * (i + 0.5)
            high = self.y + RISE * (level * (i // level) + (level + 1) / 2)
            made.append(Pad(self.x + self.way * along, high + s * up, self.z + s * swing, size))
        return made


Made = tuple[list[Part], list[Thing]]  # what stays as it is, and what scripts have to find


def reach(jumps: int) -> float:
    """How long a stage is."""
    return jumps * GAP + (jumps - 1) * PAD


def _dot(run: Run, x: float, y: float, z: float) -> Part:
    """Everything that one may jump to shows the colour of the stage."""
    return tube(2.8, 0.3, x, y - 0.2, z, run.hue, name="Dot")


def _rock(run: Run, x: float, y: float, z: float, wide: float, deep: float, number: int = 0) -> list[Part]:  # fmt: skip
    """What hangs below something that floats, thinner and thinner. ``y`` is where it begins."""
    made, small, rng = [], min(wide, deep), run.rng
    for i, (size, high) in enumerate(((0.86, 0.42), (0.6, 0.46), (0.32, 0.44))):
        tall = small * high * rng.uniform(0.85, 1.2)
        at = (x + rng.uniform(-0.05, 0.05) * wide, y - tall, z + rng.uniform(-0.05, 0.05) * deep)
        turn = rng.uniform(4, 9) * (i + 1) * rng.choice((-1, 1))
        made.append(block(wide * size, tall + 0.4, deep * size, *at, run.look.earth[(number + i) % 3], (0, turn, 0), name="Rock"))  # fmt: skip
        y -= tall
    return made


def rocks(run: Run) -> Made:
    """Pieces of the land."""
    look, rng, parts = run.look, run.rng, []
    for i, pad in enumerate(run.pads(swing=1.4)):
        x, y, z, w, d = pad.x, pad.y, pad.z, pad.long, rng.uniform(6.8, 8.4)
        front = z + d / 2 + 0.4
        parts += [
            block(w, 1.3, d, x, y - 1.3, z, look.ground[i % 2], name="Top"),
            block(w + 0.7, 1.5, d + 0.7, x, y - 2.6, z, look.cap[0], name="Rim"),
            block(1.9, 1.8, 0.8, x - 1.5, y - 4.1, front, look.cap[1], name="Drip"),
            block(1.4, 1.1, 0.8, x + 1.2, y - 3.4, front, look.cap[1], name="Drip"),
            *_rock(run, x, y - 2.5, z, w, d, i), _dot(run, x, y, z),
        ]  # fmt: skip
    return parts, []


def crates(run: Run) -> Made:
    """A high one after every low one."""
    look, parts = run.look, []
    wood, plank = look.wood
    for i, pad in enumerate(run.pads(swing=0.8, up=1.5)):
        x, y, z, s = pad.x, pad.y, pad.z, pad.long
        turn = (0.0, 3.0 if i % 2 else -4.0, 0.0)
        crate = [
            block(s * 0.94, s * 0.94, s * 0.94, 0, s * 0.03, 0, plank, name="Crate"),
            block(s - 0.1, s * 0.16, s - 0.1, 0, s * 0.42, 0, run.hue, name="Band"),
            *(block(s, s * 0.15, s, 0, e, 0, wood, name="Board") for e in (0, s * 0.85)),
            *(block(s * 0.16, s * 0.9, s * 0.16, a * s * 0.45, 0.2, b * s * 0.45, wood, name="Post") for a in (-1, 1) for b in (-1, 1)),
        ]  # fmt: skip
        parts += moved(crate, (x, y - s, z), turn[1])
        parts += _rock(run, x, y - s + 0.2, z, s * 0.94, s * 0.94, i)
    return parts, []


def caps(run: Run) -> Made:
    """Round tops on stems, now higher and now lower."""
    parts, pale = [], shade(run.look.stone[0], 0.3)
    for i, pad in enumerate(run.pads(swing=2.2, up=0.6)):
        x, y, z, w = pad.x, pad.y, pad.z, pad.long
        parts += [
            tube(w * 0.8, 0.6, x, y - 0.6, z, run.hue, name="Cap"),
            tube(w, 1.5, x, y - 1.9, z, run.hue, name="Cap"),
            tube(w * 0.84, 0.6, x, y - 2.4, z, pale, name="Gill"),
            tube(2, 7.4, x, y - 9.6, z, pale, name="Stem"),
            tube(2.7, 1, x, y - 5.4, z, pale, name="Ring"),
            *_rock(run, x, y - 9.2, z, 6.4, 6.4, i),
        ]
        for k in range(5):
            a = math.radians(72 * k + 25 * i)
            parts.append(ball(1.3, x + 0.44 * w * math.sin(a), y - 0.75, z + 0.44 * w * math.cos(a), builds.WHITE, high=0.7, name="Spot"))  # fmt: skip
    return parts, []


def beams(run: Run) -> Made:
    """Narrow logs, with a lantern below each."""
    look, parts = run.look, []
    wood, plank = look.wood
    for pad in run.pads(swing=1.5):
        x, y, z, w = pad.x, pad.y, pad.z, pad.long
        parts += [
            block(w, 1.5, 2.2, x, y - 1.5, z, wood, name="Beam"),
            block(w - 2.2, 0.3, 0.9, x, y - 0.22, z, run.hue, name="Stripe"),
            *(block(0.9, 1.9, 2.6, x + s * (w / 2 - 0.8), y - 1.75, z, look.trim, name="Band") for s in (-1, 1)),
            block(0.4, 2.6, 0.4, x, y - 4, z, look.stone[2], name="Chain"),
            block(1.9, 0.5, 1.9, x, y - 4.2, z, plank, name="Lantern"),
            block(1.5, 1.8, 1.5, x, y - 5.9, z, look.glow[0], name="Lantern"),
            block(1.9, 0.5, 1.9, x, y - 6.3, z, plank, name="Lantern"),
        ]  # fmt: skip
    return parts, []


def lava(run: Run) -> Made:
    """Slabs of which one half kills."""
    light, _, dark = run.look.stone
    parts, things = [], []
    for i, pad in enumerate(run.pads()):
        x, y, z, w, s = pad.x, pad.y, pad.z, pad.long, 1 if i % 2 else -1
        parts += [
            block(w, 1.2, 10.4, x, y - 1.2, z, light, name="Slab"),
            block(w + 0.7, 1.2, 11.1, x, y - 2.1, z, dark, name="Rim"),
            block(w * 0.5, 2.6, 5, x, y - 4.6, z, dark, name="Foot"),
            _dot(run, x, y, z - 2.7 * s),
        ]
        pool = block(w - 1.2, 0.9, 4.3, 0, -0.1, 0, builds.LASER, name="Lava")
        things.append(Thing(f"Lava{i + 1}", "Stages", [pool], (x, y, z + 2.6 * s), tags=["Kill"]))
    return parts, things


def pillars(run: Run) -> Made:
    """Columns that stand in the sea."""
    light, middle, dark = run.look.stone
    parts: list[Part] = []
    for pad in run.pads(swing=1.9, up=0.7):
        x, y, z, w, low = pad.x, pad.y, pad.z, pad.long, SEA - 2
        parts += [
            tube(w, 1.2, x, y - 1.2, z, light, name="Top"), _dot(run, x, y, z),
            tube(w * 0.84, 1, x, y - 2.1, z, run.hue, name="Neck"),
            tube(w * 0.62, y - 2 - low, x, low, z, middle, name="Column"),
            tube(w * 1.05, 2.9, x, low, z, dark, name="Foot"),
        ]  # fmt: skip
        rings = max(1, round((y - SEA) / 13))
        parts += [tube(w * 0.72, 1.1, x, SEA + (y - SEA) * (k + 0.5) / rings, z, dark, name="Ring") for k in range(rings)]  # fmt: skip
    return parts, []


def hoops(run: Run) -> Made:
    """A ring around every jump."""
    look, parts = run.look, []
    pads = run.pads(swing=1.2, up=0.4)
    for pad in pads:
        x, y, z, w = pad.x, pad.y, pad.z, pad.long
        parts += [
            tube(w, 1, x, y - 1, z, look.stone[0], name="Top"),
            tube(w + 0.7, 0.8, x, y - 1.6, z, run.hue, name="Rim"),
            tube(w * 0.5, 1.4, x, y - 2.9, z, look.stone[2], name="Foot"), _dot(run, x, y, z),
        ]  # fmt: skip
    light = Paint(run.hue.color, "glow")
    for i in range(run.jumps):
        x = run.x + run.way * (i * (pads[0].long + run.gap) + run.gap / 2)
        ring = arc(14.6, 1.1, 1.2, 12, 0, 0, 0, (light, builds.WHITE), ghost=True, name="Hoop")
        parts += moved(ring, (x, run.y + RISE * (i + 0.5) + 5, run.z), 90)
    return parts, []


def vanish(run: Run) -> Made:
    """Plates of light that are gone soon after one steps on them."""
    things = []
    for i, pad in enumerate(run.pads()):
        w, light = pad.long, Paint(shade(run.hue, 0.25 * (i % 2)).color, "glow")
        plate = [
            block(w, 0.8, 7.4, 0, -0.8, 0, light, name="Plate"),
            block(w + 0.6, 0.7, 8, 0, -1.3, 0, builds.WHITE, name="Rim"),
            block(0.5, 0.3, 5, -0.6, -0.24, 0, builds.WHITE, (0, 24, 0), name="Crack"),
            block(0.5, 0.3, 2.8, 0.9, -0.22, 0.9, builds.WHITE, (0, -48, 0), name="Crack"),
        ]
        things.append(Thing(f"Plate{i + 1}", "Stages", plate, (pad.x, pad.y, pad.z), tags=["Vanish"],
                            attributes={"Seconds": 1.0, "Back": 3.0}))  # fmt: skip
    return [], things


def gates(run: Run) -> Made:
    """A fence of red light on every slab, open now on this side and now on the other."""
    light, middle, dark = run.look.stone
    parts, things = [], []
    wide = 12.0
    for i, pad in enumerate(run.pads()):
        x, y, z, w, s = pad.x, pad.y, pad.z, pad.long, 1 if i % 2 else -1
        at = x + run.way * w * 0.18  # there is more room before it than behind it
        side = z + s * (wide / 2 - DOOR - 1.1)  # where the opening begins
        far = z - s * (wide / 2 - 0.5)
        parts += [
            block(w, 1.2, wide, x, y - 1.2, z, light, name="Slab"),
            block(w + 0.7, 1.2, wide + 0.7, x, y - 2.1, z, dark, name="Rim"),
            block(w * 0.5, 2.6, 6, x, y - 4.6, z, dark, name="Foot"),
            _dot(run, x, y, z + s * (wide / 2 - DOOR / 2 - 0.4)),
        ]
        for end in (side, far):
            parts += [block(1.1, 9.6, 1.1, at, y - 0.2, end, middle, name="Post"),
                      block(1.5, 0.9, 1.5, at, y + 9.3, end, run.hue, name="PostTop")]  # fmt: skip
        bars = [block(0.4, 0.5, abs(side - far) - 1, 0, 1 + 2.1 * k, 0, builds.LASER, name="Laser") for k in range(4)]  # fmt: skip
        things.append(Thing(f"Laser{i + 1}", "Stages", bars, (at, y, (side + far) / 2), tags=["Kill"]))  # fmt: skip
    return parts, things


def movers(run: Run) -> Made:
    """Platforms that slide to both sides. A line of light shows how far."""
    look = run.look
    parts, things = [], []
    for i, pad in enumerate(run.pads()):
        x, y, z, w = pad.x, pad.y, pad.z, pad.long
        body = [
            block(w, 1.1, 7.2, 0, -1.1, 0, look.stone[0], name="Top"),
            block(w + 0.7, 0.8, 7.9, 0, -1.7, 0, run.hue, name="Rim"),
            block(w * 0.5, 1, 3.6, 0, -2.6, 0, look.stone[2], name="Slide"), _dot(run, 0, 0, 0),
        ]  # fmt: skip
        things.append(Thing(f"Mover{i + 1}", "Stages", body, (x, y, z), tags=["Mover"], attributes={
            "MoveX": 0.0, "MoveY": 0.0, "MoveZ": SLIDE if i % 2 else -SLIDE, "Seconds": PERIOD}))  # fmt: skip
        end = SLIDE + 3.2
        parts.append(block(0.8, 0.6, 2 * end, x, y - 3.1, z, look.glow[0], ghost=True, name="Rail"))
        parts += [ball(1.7, x, y - 3.6, z + s * end, look.trim, ghost=True, name="Stop") for s in (-1, 1)]  # fmt: skip
    return parts, things


def glass(run: Run) -> Made:
    """Two panes beside each other. Only one of them holds."""
    look = run.look
    pane = Paint(shade(run.hue, 0.35).color, "glass")
    parts, things = [], []
    for i, pad in enumerate(run.pads()):
        x, y, z, w, true = pad.x, pad.y, pad.z, pad.long, run.rng.choice((-1, 1))
        for s in (-1, 1):
            plate = block(w, 0.5, 4.8, 0, -0.5, 0, pane, name="Pane")
            tags = [] if s == true else ["Fake"]
            things.append(Thing(f"Pane{i + 1}{'AB'[s > 0]}", "Stages", [plate], (x, y, z + 3.1 * s), tags=tags))  # fmt: skip
            parts += [
                block(0.8, 0.8, 12.6, x + s * (w / 2 - 0.7), y - 1.35, z, look.stone[2], name="Bar"),
                block(w - 0.6, 0.8, 0.8, x, y - 1.3, z + 6.4 * s, run.hue, name="Bar"),
                ball(1.3, x, y - 1.5, z + 6.4 * s, look.glow[0], name="Light"),
            ]  # fmt: skip
    return parts, things


def spinners(run: Run) -> Made:
    """Round tops, over which a red bar comes around."""
    look, parts, things = run.look, [], []
    light, middle, dark = look.stone
    pads = run.pads(level=3)
    for i, pad in enumerate(pads):
        x, y, z, w = pad.x, pad.y, pad.z, pad.long
        parts += [
            tube(w, 1.2, x, y - 1.2, z, light, name="Top"),
            tube(w + 0.7, 0.9, x, y - 1.9, z, run.hue, name="Rim"),
            *_rock(run, x, y - 1.8, z, w, w, i), _dot(run, x, y, z),
        ]  # fmt: skip
    for i, pad in enumerate(pads[1:-1:3]):  # the bar of the last one would sweep over an island
        x, y, z = pad.x, pad.y, pad.z - 7.4  # behind the way, so that one sees the way
        parts += [
            tube(2.6, 7.2, x, y - 6.6, z, middle, name="Pole"), tube(3.8, 1.2, x, y - 7.4, z, dark, name="Pole"),
            tube(3.2, 0.7, x, y + 1.6, z, look.trim, name="Pole"), *_rock(run, x, y - 7.2, z, 6, 6, i),
        ]  # fmt: skip
        turn, speed = (58.0, SPEED) if i % 2 else (-58.0, -SPEED)
        bar = block(2 * ARM, 1, 1, 0, 0.65, 0, builds.LASER, name="Arm")
        things.append(Thing(f"Spinner{i + 1}", "Stages", [bar], (x, y, z), turn % 360,
                            tags=["Spinner", "Kill"], attributes={"Speed": speed}))  # fmt: skip
    return parts, things


# From the easiest one to the hardest.
STAGES: tuple[Callable[[Run], Made], ...] = (
    rocks, crates, caps, beams, lava, pillars, hoops, vanish, gates, movers, glass, spinners,
)  # fmt: skip
