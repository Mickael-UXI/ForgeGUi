"""What people built: bases with their slots, the belt, stalls, boards, arches and small things.

As everywhere, the front looks to -z. A base begins at its gate, at z 0, and goes to the back.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

from forge_studio.maps.forms import coins, shade, stairs
from forge_studio.maps.parts import Paint, Part, Thing, ball, block, moved, tube

if TYPE_CHECKING:
    from forge_studio.maps.looks import Look

WIDE = 38.0  # of a base
ROW = 9.0  # from one slot to the next
WHITE, INK = Paint("#FFFFFF"), Paint("#2A2233")
TEAMS = tuple(Paint(c) for c in (
    "#FF4D4D", "#3E97FF", "#3FCF62", "#FFC42E", "#B25BFF", "#FF8630",
    "#1FCFC0", "#FF6DB3", "#93D930", "#5E6BFF", "#E0A070", "#8FA3B8",
))  # fmt: skip
LASER, CASH = Paint("#FF3344", "glow"), Paint("#4BE06A", "glow")


def rows(slots: int) -> int:
    return math.ceil(slots / 2)


def depth(slots: int) -> float:
    return 14 + ROW * rows(slots)


def slot_at(index: int) -> tuple[float, float, float]:
    """x, z and yaw of a slot: in pairs from the gate to the back, looking at the aisle."""
    side = -1 if index % 2 == 0 else 1
    return side * 13.2, 12 + ROW * (index // 2), 270.0 if side < 0 else 90.0


def base(look: Look, number: int, slots: int) -> Thing:
    """A yard with low walls, so that one sees from outside what there is to steal."""
    team = TEAMS[(number - 1) % len(TEAMS)]
    deep, dusk = depth(slots), shade(team, -0.28)
    thing = Thing(f"Base{number}", "Bases", _yard(look, team, dusk, deep, slots),
                  attributes={"PlotId": number, "Slots": slots})  # fmt: skip
    sign = [
        block(15.4, 5.6, 1.2, 0, 13, 1.7, look.trim, name="Frame"),
        block(14.2, 4.4, 1.4, 0, 13.6, 1.3, dusk, name="Board", text=f"BASE {number}", ink=WHITE),
    ]
    beams = [block(14.6, 0.36, 0.36, 0, 2 + 1.7 * i, 2.9, LASER, ghost=True, name="Laser") for i in range(5)]  # fmt: skip
    lock = [
        tube(6.4, 0.7, 0, 0.9, 0, look.stone[2], name="Rim"),
        tube(5.2, 0.7, 0, 1.1, 0, CASH, name="Pad"),
        block(2.6, 2.1, 1.1, 0, 4, 0, look.trim, ghost=True, name="Body"),
        *(block(0.5, 1.5, 0.5, x, 6, 0, WHITE, ghost=True, name="Shackle") for x in (-0.8, 0.8)),
        block(2.1, 0.6, 0.6, 0, 7.3, 0, WHITE, ghost=True, name="Shackle"),
    ]
    model = [
        block(7.2, 1, 7.2, 0, 0.6, 0, look.stone[2], name="Foot"),
        block(6.4, 0.5, 6.4, 0, 1.3, 0, look.stone[0], name="Top"),
        block(4.8, 0.3, 4.8, 0, 1.62, 0, team, name="Mark"),
        block(6.8, 0.5, 3.6, 0, 0.62, -5.5, look.stone[2], name="Rim"),
        block(6, 0.5, 2.8, 0, 0.74, -5.5, CASH, name="Collect"),
    ]
    thing.children = [
        Thing("Sign", "BaseParts", sign),
        Thing("Gate", "BaseParts", beams, tags=["BaseGate"]),
        Thing("Lock", "BaseParts", lock, (0.0, 0.0, 9.4), tags=["LockPad"]),
    ]
    for i in range(slots):
        x, z, yaw = slot_at(i)
        thing.children.append(Thing(f"Slot{i + 1}", "BaseParts", model, (x, 0.0, z), yaw,
                                    model=f"Slot{team.color}", attributes={"Slot": i + 1}))  # fmt: skip
    return thing


def _yard(look: Look, team: Paint, dusk: Paint, deep: float, slots: int) -> list[Part]:
    light, middle, dark = look.stone
    parts = [
        block(WIDE + 2.4, 1.2, deep + 2.4, 0, -0.65, deep / 2, dark, name="Plinth"),
        block(WIDE, 0.6, deep, 0, 0.2, deep / 2, light, name="Floor"),
        block(14.2, 0.5, deep - 5, 0, 0.42, deep / 2 - 1.6, look.trim, name="Border"),
        block(12.8, 0.5, deep - 6.2, 0, 0.54, deep / 2 - 1.6, team, name="Carpet"),
        block(WIDE, 11, 1.8, 0, 0.7, deep - 0.9, middle, name="Back"),
        block(WIDE + 0.8, 1.2, 2.6, 0, 11.6, deep - 0.9, team, name="Coping"),
    ]
    parts += [block(WIDE - 3, 0.5, ROW * 0.5, 0, 0.36, 12 + ROW * r, middle, name="Stripe") for r in range(rows(slots))]  # fmt: skip
    parts += [block(4.6, 2.6, 2.2, x, 12.7, deep - 0.9, light, name="Merlon") for x in (-17, -8.5, 0, 8.5, 17)]  # fmt: skip
    # a banner inside, and the colour of the base outside too
    parts += [
        block(10.6, 9.2, 0.6, 0, 1.6, deep - 2, look.trim, name="Banner"),
        block(9.4, 8.2, 0.8, 0, 2.1, deep - 2.2, dusk, name="Banner"),
        block(3.6, 3.6, 0.6, 0, 4.4, deep - 2.6, look.trim, (0, 0, 45), name="Crest"),
        block(1.8, 1.8, 0.6, 0, 5.3, deep - 2.9, WHITE, (0, 0, 45), name="Crest"),
    ]
    for s in (-1, 1):
        parts += [
            block(8.4, 6.8, 0.6, s * 11.5, 2.4, deep + 0.1, dusk, name="Panel"),
            block(1.6, 4.4, deep - 6.6, s * (WIDE / 2 - 0.8), 0.7, deep / 2 + 1.9, middle, name="Wall"),
            block(2.4, 0.9, deep - 6.8, s * (WIDE / 2 - 0.8), 4.9, deep / 2 + 1.9, team, name="Coping"),
            block(6.2, 4.4, 1.6, s * 15.6, 0.72, 2.2, middle, name="Wall"),
            block(6.4, 0.9, 2.4, s * 15.6, 4.92, 2.2, team, name="Coping"),
            # the towers of the gate
            block(6.4, 2, 6.4, s * 10.4, 0.1, 2.9, dark, name="TowerFoot"),
            block(5.4, 12.4, 5.4, s * 10.4, 0.3, 2.9, light, name="Tower"),
            block(6.6, 1.3, 6.6, s * 10.4, 12.5, 2.9, look.trim, name="TowerRim"),
            block(5.8, 2.2, 5.8, s * 10.4, 13.7, 2.9, team, name="Roof"),
            block(3.8, 2, 3.8, s * 10.4, 15.8, 2.9, team, name="Roof"),
            block(1.9, 1.9, 1.9, s * 10.4, 17.7, 2.9, look.trim, (0, 45, 0), name="Tip"),
            block(1.9, 4.2, 0.5, s * 10.4, 5.4, 0, team, name="Window"),
        ]  # fmt: skip
        for z in (*(7.4 + ROW * r for r in range(1, rows(slots) + 1)), deep - 1.2):
            parts += [
                block(2.9, 6.6, 2.9, s * (WIDE / 2 - 0.8), 0.5, z, light, name="Pillar"),
                block(3.5, 0.9, 3.5, s * (WIDE / 2 - 0.8), 7, z, look.trim, name="PillarTop"),
                block(1.5, 1.5, 1.5, s * (WIDE / 2 - 0.8), 7.8, z, look.glow[0], (0, 45, 0), name="Light"),
            ]  # fmt: skip
    parts.append(block(15.6, 2, 3.2, 0, 11.2, 2.9, light, name="Lintel"))
    # some riches at the back wall
    for s in (-1, 1):
        parts += moved(coins(6, 5, look.trim, 3 + s), (s * 8.6, 0.8, deep - 4.4))
        parts += [
            block(4, 2.2, 2.8, s * 13.4, 0.8, deep - 3.8, look.wood[0], name="Chest"),
            block(4.3, 1.1, 3.1, s * 13.4, 3, deep - 3.8, look.wood[1], name="Chest"),
            block(0.9, 1.3, 0.5, s * 13.4, 2.4, deep - 5.4, look.trim, name="Chest"),
        ]
    return parts


# --- the belt -------------------------------------------------------------------------------------


def belt(look: Look, start: float, end: float, gap: float) -> list[Part]:
    """Along x, to the right. ``gap`` is half of the crossing at x 0, which has no rails."""
    carpet, arrow = look.belt[:2]
    _, middle, dark = look.stone
    long, center = end - start, (start + end) / 2
    parts = [
        block(long, 1.1, 13, center, -0.45, 0, carpet, name="Carpet"),
        *(block(long, 1.2, 1.1, center, -0.42, s * 7, look.trim, name="Border") for s in (-1, 1)),
    ]
    for a, b in ((start, -gap), (gap, end)):
        posts = max(2, round((b - a) / 14))
        for s in (-1, 1):
            parts.append(block(b - a, 1.7, 1.5, (a + b) / 2, -0.2, s * 8.4, dark, name="Rail"))
            parts += [
                block(2.1, 2.1, 2.1, a + (b - a) * i / posts, -0.18, s * 8.4, middle, name="Post")
                for i in range(posts + 1)
            ]
    count = round(long / 11)
    for i in range(count):
        x = start + (i + 0.5) * long / count
        parts += [block(5.6, 0.4, 1.5, x, 0.35 + 0.02 * s, s * 1.75, arrow, (0, s * 40, 0), ghost=True, name="Arrow") for s in (-1, 1)]  # fmt: skip
    return parts


def marker(look: Look) -> list[Part]:
    """A thin line of light across the belt, for scripts to measure from."""
    return [block(12, 0.3, 0.8, 0, 0.6, 0, look.glow[0], ghost=True, name="Line")]


# --- the square -----------------------------------------------------------------------------------


def stall(look: Look, awning: Paint, words: str, goods: list[Part]) -> list[Part]:
    """A shop with a striped roof. One stands before its counter, at z -9."""
    light, middle, dark = look.stone
    wood, plank = look.wood
    parts = [
        block(17, 1, 11, 0, 0, 0, dark, name="Foot"), block(16, 0.6, 10, 0, 0.7, 0, plank, name="Floor"),
        block(14.6, 9.4, 1.2, 0, 1, 4, middle, name="Back"),
        block(13, 3.2, 2.6, 0, 1.1, -2.4, wood, name="Counter"), block(14, 0.7, 3.6, 0, 4.3, -2.4, light, name="Counter"),
        block(12, 0.5, 1.8, 0, 6.6, 2.7, plank, name="Shelf"),
        block(15.6, 5, 1, 0, 14.9, -4.8, look.trim, name="Frame"),
        block(14.4, 3.8, 1.2, 0, 15.5, -5.1, shade(awning, -0.25), name="Board", text=words, ink=WHITE),
    ]  # fmt: skip
    for s in (-1, 1):
        parts += [block(1.3, 10.6, 1.3, s * 7.4, 0.9, z, wood, name="Post") for z in (-4.4, 4.6)]
        parts.append(block(1.1, 7.2, 1.1, s * 6, 10.6, -4.7, wood, name="Post"))
        parts.append(block(1, 5.6, 7.6, s * 7.4, 1.1, 0.2, middle, name="Side"))
    for i in range(7):  # the roof falls to the front, and its edge is cut in tongues
        x, paint = -7.8 + 2.6 * i, awning if i % 2 == 0 else WHITE
        parts.append(
            block(2.6, 0.8, 13.4, x, 11.3 + 0.01 * i, -0.8, paint, (-14, 0, 0), name="Awning")
        )
        parts.append(block(2.3, 1.7, 0.6, x, 8.7, -7.3, paint, name="Awning"))
    return parts + goods


def shop(look: Look, words: str, awning: Paint = TEAMS[1]) -> list[Part]:
    goods = [ball(2, x, 5, -2.6, p) for x, p in ((-4.4, look.bloom[2]), (-1.5, look.glow[1]))]
    goods += [ball(1.4, x, 6.5, -2.6, p) for x, p in ((-4.4, look.bloom[2]), (-1.5, look.glow[1]))]
    goods += [block(1.4, 2, 1.4, x, 7.1, 2.6, p) for x, p in ((-4, look.bloom[0]), (-1, look.leaf[0]), (2, look.trim), (4.6, look.bloom[2]))]  # fmt: skip
    goods += [block(2.2, 1.6, 2, 2.6, 5, -2.5, look.trim), block(2.5, 0.7, 2.3, 2.6, 6.6, -2.5, look.wood[1])]  # fmt: skip
    return stall(look, awning, words, goods)


def sell(look: Look, words: str) -> list[Part]:
    goods = moved(coins(12, 5, look.trim, 8), (3, 5, -2.5))
    goods += [
        block(0.6, 3, 0.6, -3, 5, -2.4, look.trim), block(5.2, 0.5, 0.5, -3, 7.8, -2.4, look.trim),
        tube(2, 0.4, -5.2, 6.1, -2.4, look.trim), tube(2, 0.4, -0.8, 6.5, -2.4, look.trim),
        tube(3, 3.4, 9.6, 0, -4.4, look.wood[0]), tube(3.3, 0.5, 9.6, 1.2, -4.4, look.stone[2]),
        *moved(coins(8, 3.4, look.trim, 2), (9.6, 3.2, -4.4)),
    ]  # fmt: skip
    return stall(look, TEAMS[2], words, goods)


def altar(look: Look, words: str) -> list[Part]:
    """Where one begins again, richer: a ring of light on steps."""
    light, middle, dark = look.stone
    parts = [tube(20, 1.2, 0, 0, 0, dark), tube(16.6, 1.1, 0, 1, 0, middle), tube(13, 0.8, 0, 1.6, 0, look.glow[1])]  # fmt: skip
    for i in range(12):  # a ring that stands
        a = math.radians(15 + 30 * i)
        x, y = 6.6 * math.sin(a), 9.6 + 6.6 * math.cos(a)
        parts.append(Part("block", (4, 1.7, 1.9), (x, y, 3.4), look.trim if i % 2 else light, (0, 0, -math.degrees(a))))  # fmt: skip
    parts += [
        Part("tube", (10.8, 0.5, 10.8), (0, 9.6, 3.5), look.glow[1], (90, 0, 0), ghost=True),
        block(12.6, 4.4, 1, 0, 18, 3.6, look.trim, name="Frame"),
        block(11.6, 3.4, 1.2, 0, 18.5, 3.4, shade(TEAMS[4], -0.3), name="Board", text=words, ink=WHITE),
    ]  # fmt: skip
    parts += [block(1.8, 12, 1.8, s * 8.6, 1, 4, dark, name="Post") for s in (-1, 1)]
    parts += [ball(2.4, s * 8.6, 13, 4, look.glow[1]) for s in (-1, 1)]
    return parts


def board(look: Look, words: str, paint: Paint) -> list[Part]:
    """A list of the best players, as scripts fill it."""
    light, _, dark = look.stone
    parts = [
        block(14, 1.4, 3.4, 0, 0, 0, dark), block(12.8, 15, 1.2, 0, 1.4, 0, look.wood[1]),
        block(11.4, 9.6, 0.6, 0, 2.2, -0.7, INK, name="List"), block(13.8, 3.4, 1.8, 0, 12.6, -0.1, paint, name="Board", text=words, ink=WHITE),
        *(block(1.4, 17, 1.8, s * 6.6, 0.8, 0.1, look.trim) for s in (-1, 1)),
    ]  # fmt: skip
    medals = (look.trim, light, look.wood[0])
    for i in range(5):
        y = 10 - 1.7 * i
        parts.append(block(1.1, 1.1, 0.3, -4.6, y, -1.1, medals[i] if i < 3 else dark, name="Row"))
        parts.append(block(7.4 - 0.7 * i, 0.7, 0.3, -3.5 + (7.4 - 0.7 * i) / 2, y + 0.2, -1.1, light, name="Row"))  # fmt: skip
    return parts


def title(look: Look, words: str) -> list[Part]:
    """The name of the game over the way in, to be read from both sides."""
    light, middle, dark = look.stone
    parts = [
        block(52, 10.5, 1.6, 0, 17, 0, look.trim, name="Frame"),
        block(50, 8.5, 2, 0, 18, 0, shade(look.belt[0], -0.2), name="Board"),
        block(46, 7.5, 0.4, 0, 18.5, -1.1, look.belt[0], name="Title", text=words, ink=WHITE),
        block(46, 7.5, 0.4, 0, 18.5, 1.1, look.belt[0], (0, 180, 0), name="Title", text=words, ink=WHITE),
    ]  # fmt: skip
    for s in (-1, 1):
        parts += [
            block(8, 2.4, 8, s * 25, 0, 0, dark), block(5.6, 24, 5.6, s * 25, 1, 0, middle),
            block(6.8, 1.4, 6.8, s * 25, 10, 0, look.trim), block(7.4, 2, 7.4, s * 25, 25, 0, light),
            ball(6, s * 25, 26.6, 0, look.glow[0]),
        ]  # fmt: skip
    return parts


def dais(look: Look, wide: float, high: float, deep: float) -> list[Part]:
    """Steps to something that everybody should see. The lowest step lies before z 0."""
    light, middle, dark = look.stone
    parts = [
        block(wide, high, deep, 0, 0, deep / 2, middle, name="Dais"),
        block(wide + 1.6, 1.2, deep + 1.6, 0, -0.2, deep / 2, dark, name="Dais"),
        block(wide - 1.4, 0.5, deep - 1.4, 0, high - 0.3, deep / 2, light, name="Dais"),
        block(wide + 0.8, 0.8, 0.8, 0, high - 0.9, 0, look.trim, name="Dais"),
    ]
    parts += stairs(14, high, 9, 5, 0, 0, -9, (light, middle), name="Step")
    parts += [block(1.6, 1.2, 9.4, s * 7.8, 0.1, -4.5, look.trim, name="Curb") for s in (-1, 1)]
    for s in (-1, 1):
        parts += [
            block(2.6, high + 2.4, 2.6, s * (wide / 2 - 1), 0.2, 1, light, name="Post"),
            block(1.8, 1.8, 1.8, s * (wide / 2 - 1), high + 2.6, 1, look.glow[0], (0, 45, 0), name="Light"),
        ]  # fmt: skip
    return parts


def burrow(look: Look) -> list[Part]:
    """A dark hole in the rock where the belt ends, 20 studs wide and 14 high."""
    dark = look.bone[2]
    parts = [block(20, 15, 1, 0, 0, 6, dark), block(26, 5, 13, 0, 14, 1, look.earth[1], (0, 3, 0))]
    for s in (-1, 1):
        parts += [
            block(8, 16, 13, s * 13.6, -0.6, 1, look.earth[0], (0, s * 6, 0)),
            block(5, 9, 7, s * 17.6, -0.6, -3.4, look.earth[2], (0, s * 16, 0)),
            block(2, 14.4, 2, s * 10, 0, -5.6, look.trim, name="Rim"),
        ]
    parts += [
        block(22, 2, 2, 0, 14.2, -5.6, look.trim, name="Rim"), block(31, 2.4, 15, 0, 18.8, 1, look.cap[0], (0, 2, 0)),
        *(block(3, 3 + i % 2 * 1.6, 1.4, -10.2 + 5 * i, 16 - i % 2 * 1.6, -6.3, look.cap[1]) for i in range(5)),
    ]  # fmt: skip
    return parts


def crate(look: Look, size: float = 3.4) -> list[Part]:
    wood, plank = look.wood
    s = size
    return [
        block(s * 0.92, s * 0.92, s * 0.92, 0, s * 0.04, 0, plank),
        *(block(s * 0.16, s, s * 0.16, x * s * 0.44, 0, z * s * 0.44, wood) for x in (-1, 1) for z in (-1, 1)),
        *(block(s * 0.8, s * 0.16, s * 0.98, 0, y * s * 0.84 + 0.01, 0, wood) for y in (0, 1)),
    ]  # fmt: skip


def barrel(look: Look) -> list[Part]:
    wood, plank = look.wood
    return [tube(2.6, 3.6, 0, 0, 0, wood), tube(3, 0.5, 0, 0.6, 0, look.stone[2]), tube(3, 0.5, 0, 2.6, 0, look.stone[2]), tube(2.2, 0.2, 0, 3.5, 0, plank)]  # fmt: skip


def bench(look: Look) -> list[Part]:
    return [
        block(6.4, 0.6, 2.2, 0, 1.4, 0, look.wood[0]), block(6.4, 1.8, 0.5, 0, 2.4, 1.2, look.wood[0], (-8, 0, 0)),
        *(block(0.9, 1.6, 2, s * 2.4, 0, 0, look.stone[2]) for s in (-1, 1)),
    ]  # fmt: skip


def spawn(look: Look) -> list[Part]:
    light, middle, dark = look.stone
    parts = [tube(22, 1, 0, -0.1, 0, dark), tube(20, 0.9, 0, 0.2, 0, light), tube(15, 0.7, 0, 0.55, 0, look.belt[0])]  # fmt: skip
    parts.append(tube(12.4, 0.6, 0, 0.8, 0, middle))
    for i in range(8):
        a = math.radians(45 * i)
        parts.append(block(1.5, 0.5, 1.5, 8.7 * math.sin(a), 0.88, 8.7 * math.cos(a), look.trim, (0, 45 * i + 45, 0)))  # fmt: skip
    # an arrow to the belt
    parts.append(block(1.9, 0.5, 5.4, 0, 1.05, 1.2, look.trim))
    parts += [block(1.9, 0.5, 5, s * 1.3, 1.08 + 0.02 * s, -1.6, look.trim, (0, -s * 45, 0)) for s in (-1, 1)]  # fmt: skip
    return parts
