"""A planned map as instances for Roblox Studio: parts under names that scripts can rely on.

Nothing of it has to be uploaded, because every game may have such parts. On the first level are
folders such as Bases and Plants. ``Places`` has an invisible mark for every spot of the plan: where
a creature stands, where one buys, where the belt begins.
"""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Iterator, Sequence
from dataclasses import dataclass

from forge_studio.maps.parts import Part, Place, Plan, Thing, Vec
from forge_studio.roblox.tree import (
    Node,
    Property,
    Value,
    cframe,
    enum,
    hex_color,
    udim2,
    vector3,
)

Rows = tuple[Vec, Vec, Vec]
MATERIALS = {"matt": "SmoothPlastic", "glow": "Neon", "glass": "Glass"}
CLEAR = 0.45  # how much one sees through glass
SMALL = 2.4  # studs; what is smaller than this casts no shadow
SCALED = 125.0  # pixels of a sign from top to bottom: a scaled text is at most 100 high
DENSEST = 50.0  # pixels per stud
WALL_THICK, WALL_BELOW, WALL_ABOVE = (
    4.0,
    10.0,
    80.0,
)  # around the land, from below it to above the highest place
FALL = 8.0  # so thick that nobody falls through it between two steps of the physics
PITCH = math.radians(35)  # how steeply the camera looks down at a map
HALF = math.tan(math.radians(70 / 2))  # what a camera of Roblox shows from the middle to the top
WIDER = 1.3  # and to the side, in a window that is a little wider than high
SMOOTH = enum("SurfaceType", "Smooth")
STUDS = enum("SurfaceType", "Studs")
FACES = ("Top", "Bottom", "Front", "Back", "Left", "Right")
UNTOUCHED: dict[str, Property] = {"CanCollide": False, "CanTouch": False, "CanQuery": False}
UNSEEN: dict[str, Property] = {"Transparency": 1.0, "CastShadow": False}


@dataclass(frozen=True)
class Light:
    clock: str
    brightness: float
    ambient: str
    outdoor: str
    exposure: float
    air: tuple[float, float, str, str, float, float]  # density, offset, color, decay, glare, haze
    colors: tuple[float, float, str]  # contrast, saturation, tint
    bloom: tuple[float, float]  # strength, and how bright something has to be
    rays: float


# By the look of the picture that Forge makes of a theme.
LIGHTS = {
    "day": Light("13:30:00", 2.6, "#7D86B8", "#9AA6D6", 0.1, (0.22, 0.2, "#CFE6FF", "#7FB2E8", 0, 0.6),
                 (0.1, 0.18, "#FFFFFF"), (0.7, 1.6), 0.04),
    "sunset": Light("17:36:00", 2.3, "#8F6F86", "#B98A8C", 0.15, (0.3, 0.15, "#FFC79A", "#C9606A", 0.3, 1.4),
                    (0.12, 0.16, "#FFF0E2"), (0.9, 1.3), 0.1),
    "night": Light("23:20:00", 1.4, "#5A4C96", "#6E60B4", 0.3, (0.3, 0, "#6A5CC0", "#1C1440", 0, 1.4),
                   (0.12, 0.16, "#F0EAFF"), (1.1, 1.0), 0),
    "neon": Light("00:00:00", 1.0, "#5B3F9E", "#5A3AA0", 0.25, (0.26, 0, "#7A4BD8", "#1A0B3C", 0, 1.2),
                  (0.14, 0.22, "#F6EEFF"), (1.3, 0.95), 0),
}  # fmt: skip


def model(plan: Plan, name: str) -> Node:
    """Everything of the map in one model, which stands around the middle of the world."""
    root = Node("Model", name, attributes={"Game": plan.game, "Theme": plan.theme})
    folders: dict[str, list[Thing]] = {}
    for thing in plan.things:
        folders.setdefault(thing.folder, []).append(thing)
    for folder, things in folders.items():
        root.at(folder).add(*(_thing(thing, name, plan.studs) for name, thing in _named(things)))
    root.at("Places").add(*map(_mark, plan.places))
    root.at("Bounds").add(*_walls(plan))
    if plan.abyss is not None:
        root.at("Bounds").add(_fall(plan.floor, plan.abyss))
    return root


def place(plan: Plan, name: str) -> list[Node]:
    """A whole place to try the map in: Studio opens it with a double click."""
    eye, focus = view(plan)
    camera = Node("Camera", "Camera", {"CFrame": eye, "Focus": focus}, id="camera")
    world = Node("Workspace", "Workspace", {"CurrentCamera": Value("Ref", ("camera",))})
    return [world.add(model(plan, name), camera), light(plan.light)]


def view(plan: Plan) -> tuple[Value, Value]:
    """The camera in front of the map from where one sees all of the land and every place, and what
    it looks at."""
    x0, z0, x1, z1 = plan.floor
    x, y, z = (x0 + x1) / 2, plan.top / 2, (z0 + z1) / 2
    sin, cos = math.sin(PITCH), math.cos(PITCH)
    away = 0.0
    corners = [(side, 0.0, end) for side in (x0, x1) for end in (z0, z1)]
    for px, py, pz in (*corners, *(p.at for p in plan.places)):
        nearer = (py - y) * sin + (pz - z) * cos  # than what the camera looks at
        up = (py - y) * cos - (pz - z) * sin
        away = max(away, nearer + max(abs(px - x) / WIDER, abs(up) / 0.9) / HALF)
    rows = ((1, 0, 0), (0, cos, sin), (0, -sin, cos))
    return cframe((x, y + away * sin, z + away * cos), rows), cframe((x, y, z))


def light(look: str) -> Node:
    """What the service Lighting has to be like."""
    one = LIGHTS[look]
    density, offset, near, far, glare, haze = one.air
    contrast, saturation, tint = one.colors
    made = Node("Lighting", "Lighting", {
        "TimeOfDay": one.clock, "Brightness": one.brightness, "Ambient": hex_color(one.ambient),
        "OutdoorAmbient": hex_color(one.outdoor), "ExposureCompensation": one.exposure,
        "EnvironmentDiffuseScale": 1.0, "EnvironmentSpecularScale": 0.5, "GeographicLatitude": 32.0,
        "GlobalShadows": True, "ShadowSoftness": 0.25, "LightingStyle": enum("LightingStyle", "Soft"),
        "PrioritizeLightingQuality": True,
    })  # fmt: skip
    made.add(
        Node("Atmosphere", "Atmosphere", {
            "Density": density, "Offset": offset, "Color": hex_color(near), "Decay": hex_color(far),
            "Glare": glare, "Haze": haze,
        }),
        Node("BloomEffect", "Bloom", {"Intensity": one.bloom[0], "Size": 28.0, "Threshold": one.bloom[1]}),
        Node("ColorCorrectionEffect", "Colors", {
            "Contrast": contrast, "Saturation": saturation, "TintColor": hex_color(tint),
        }),
    )  # fmt: skip
    if one.rays:
        made.add(Node("SunRaysEffect", "Rays", {"Intensity": one.rays, "Spread": 0.6}))
    return made


# --- things ---------------------------------------------------------------------------------------


def _named(things: Sequence[Thing]) -> Iterator[tuple[str, Thing]]:
    """What is there once keeps its name; three lamps are Lamp1, Lamp2 and Lamp3."""
    count = Counter(thing.name for thing in things)
    numbers: Counter[str] = Counter()
    for thing in things:
        name = thing.name
        while count[thing.name] > 1 and name in count:
            numbers[thing.name] += 1
            name = f"{thing.name}{numbers[thing.name]}"
        yield name, thing


def _thing(thing: Thing, name: str, studs: bool) -> Node:
    node = Node("Model", name, attributes=dict(thing.attributes), tags=list(thing.tags))
    flat = thing.backdrop and thing.folder != "Landmarks"  # the sea and the clouds
    for part in thing.placed():
        made = _part(part, studs)
        if thing.backdrop:
            made.props.update(UNTOUCHED)
        if flat:
            made.props["CastShadow"] = False
        node.add(made)
    return node.add(*(_thing(child, name, studs) for name, child in _named(thing.children)))


def _part(part: Part, studs: bool) -> Node:
    size, rows, kind = part.size, _rows(part.turn), "Part"
    more: dict[str, Property] = {}
    children = []
    if part.shape == "wedge":
        kind = "WedgePart"
    elif part.shape == "tube":  # in Roblox its axis is the first one
        size = (size[1], size[0], size[2])
        rows = tuple((b, -a, c) for a, b, c in rows)  # type: ignore[assignment]
        more["Shape"] = enum("PartType", "Cylinder")
    elif part.shape == "ball":
        if size[0] == size[1] == size[2]:
            more["Shape"] = enum("PartType", "Ball")
        else:  # a part that is a ball has one size; a mesh fills any box
            children.append(Node("SpecialMesh", "Mesh", {"MeshType": enum("MeshType", "Sphere")}))
    if part.ghost:
        more |= UNTOUCHED
    if part.ghost or part.paint.finish != "matt" or max(part.size) < SMALL:
        more["CastShadow"] = False
    if part.paint.finish == "glass":
        more["Transparency"] = CLEAR
    if part.text:
        children.append(_sign(part))
    material = MATERIALS[part.paint.finish]
    surfaces: dict[str, Property] = {"TopSurface": SMOOTH, "BottomSurface": SMOOTH}
    # Toy bricks: only plastic shows its studs well, and only flat faces can carry them.
    if studs and part.paint.finish == "matt" and part.shape in ("block", "wedge"):
        material = "Plastic"
        surfaces = {f"{face}Surface": STUDS for face in FACES}
    return Node(kind, part.name, {
        "Anchored": True, "Size": vector3(*size), "CFrame": cframe(part.at, rows),
        "Color": hex_color(part.paint.color), "Material": enum("Material", material),
        **surfaces, **more,
    }, children)  # fmt: skip


def _rows(turn: Vec) -> Rows:
    """The matrix of an ``Orientation``: around z, then x, then y."""
    (sx, cx), (sy, cy), (sz, cz) = ((math.sin(a), math.cos(a)) for a in map(math.radians, turn))
    return (
        (cy * cz + sy * sx * sz, sy * sx * cz - cy * sz, sy * cx),
        (cx * sz, cx * cz, -sx),
        (cy * sx * sz - sy * cz, sy * sz + cy * sx * cz, cy * cx),
    )


def _sign(part: Part) -> Node:
    label = Node("TextLabel", "TextLabel", {
        "AnchorPoint": Value("Vector2", (0.5, 0.5)), "Position": udim2(0.5, 0, 0.5, 0),
        "Size": udim2(0.92, 0, 0.8, 0), "BackgroundTransparency": 1.0, "Text": part.text,
        "TextColor3": hex_color((part.ink or part.paint).color), "TextScaled": True,
        "Font": enum("Font", "LuckiestGuy"),
    }).add(Node("UIStroke", "UIStroke", {"Color": hex_color("#241A30"), "Thickness": 4.0}))  # fmt: skip
    return Node("SurfaceGui", "SurfaceGui", {
        "Face": enum("NormalId", "Front"), "LightInfluence": 0.0,
        "SizingMode": enum("SurfaceGuiSizingMode", "PixelsPerStud"),
        "PixelsPerStud": min(DENSEST, SCALED / part.size[1]),
    }).add(label)  # fmt: skip


# --- what one does not see ------------------------------------------------------------------------


def _mark(spot: Place) -> Node:
    props: dict[str, Property] = {
        "Anchored": True, "Size": vector3(1, 1, 1), "CFrame": cframe(spot.at, _rows((0, spot.yaw, 0))),
        **UNTOUCHED, **UNSEEN,
    }  # fmt: skip
    kind = "Part"
    if spot.kind == "spawn":
        kind = "SpawnLocation"
        props |= {"Size": vector3(12, 1, 12), "Neutral": True, "Duration": 0}
    return Node(kind, spot.name, props, attributes={"Kind": spot.kind})


def _walls(plan: Plan) -> list[Node]:
    """Around the land, so that nobody falls off. They stop players, but no camera and no ray."""
    x0, z0, x1, z1 = plan.floor
    x, z, wide, deep = (x0 + x1) / 2, (z0 + z1) / 2, x1 - x0 + WALL_THICK, z1 - z0 + WALL_THICK
    low = min(0.0, plan.abyss or 0.0) - WALL_BELOW
    top = plan.top + WALL_ABOVE
    high, y = top - low, (top + low) / 2
    boxes = (((wide, high, WALL_THICK), (x, y, z0)), ((wide, high, WALL_THICK), (x, y, z1)),
             ((WALL_THICK, high, deep), (x0, y, z)), ((WALL_THICK, high, deep), (x1, y, z)))  # fmt: skip
    return [
        Node("Part", f"Wall{i}", {
            "Anchored": True, "Size": vector3(*size), "CFrame": cframe(at), **UNTOUCHED,
            "CanCollide": True, **UNSEEN,
        })
        for i, (size, at) in enumerate(boxes, 1)
    ]  # fmt: skip


def _fall(floor: tuple[float, float, float, float], top: float) -> Node:
    """What scripts do to somebody who touches lava they do here too."""
    x0, z0, x1, z1 = floor
    return Node("Part", "Fall", {
        "Anchored": True, "Size": vector3(x1 - x0, FALL, z1 - z0),
        "CFrame": cframe(((x0 + x1) / 2, top - FALL / 2, (z0 + z1) / 2)),
        "CanCollide": False, "CanQuery": False, **UNSEEN,
    }, tags=["Kill"])  # fmt: skip
