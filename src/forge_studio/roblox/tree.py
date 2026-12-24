"""Instances of Roblox as plain data, for the plugin (JSON) and as files (XML).

The XML form is the one that Studio opens: ``.rbxmx`` for a model and ``.rbxlx`` for a place. It
is written from the public description at https://dom.rojo.space/xml.html. Text only ever becomes
text: nothing of it can end up as another tag or another property.
"""

from __future__ import annotations

import base64
import struct
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal
from xml.sax.saxutils import escape, quoteattr

Kind = Literal[
    "Vector3", "Vector2", "Color3", "CFrame", "UDim", "UDim2", "Enum", "Ref", "NumberRange",
    "NumberSequence", "ColorSequence", "Double",
]  # fmt: skip
SCRIPTS = frozenset(["Script", "LocalScript", "ModuleScript"])
# Text that names an asset is kept under another tag.
CONTENT = frozenset(
    ["SoundId", "MeshId", "TextureID", "TextureId", "Texture", "Image", "AnimationId", "Icon",
     "SkyboxBk", "SkyboxDn", "SkyboxFt", "SkyboxLf", "SkyboxRt", "SkyboxUp"]
)  # fmt: skip
# What a property is called in a file, where that is not its name.
_FILED = {"Size": "size", "Shape": "shape"}
_PARTS = frozenset(["Part", "MeshPart", "WedgePart", "CornerWedgePart", "TrussPart", "SpawnLocation", "Seat"])  # fmt: skip
# The numbers of the enum items that Forge uses, from the reference of the engine.
ENUMS: dict[str, dict[str, int]] = {
    "Material": {
        "Plastic": 256, "SmoothPlastic": 272, "Neon": 288, "Wood": 512, "WoodPlanks": 528,
        "Marble": 784, "Basalt": 788, "Slate": 800, "CrackedLava": 804, "Concrete": 816,
        "Limestone": 820, "Granite": 832, "Pavement": 836, "Brick": 848, "Cobblestone": 880,
        "Rock": 896, "Sandstone": 912, "CorrodedMetal": 1040, "DiamondPlate": 1056, "Foil": 1072,
        "Metal": 1088, "Grass": 1280, "LeafyGrass": 1284, "Sand": 1296, "Fabric": 1312,
        "Snow": 1328, "Mud": 1344, "Ground": 1360, "Asphalt": 1376, "Ice": 1536, "Glacier": 1552,
        "Glass": 1568, "ForceField": 1584,
    },
    "PartType": {"Ball": 0, "Block": 1, "Cylinder": 2, "Wedge": 3, "CornerWedge": 4},
    "MeshType": {"Head": 0, "Sphere": 3, "Cylinder": 4, "FileMesh": 5, "Brick": 6},
    "SurfaceType": {"Smooth": 0, "Studs": 3, "Inlet": 4},
    "EasingStyle": {
        "Linear": 0, "Sine": 1, "Back": 2, "Quad": 3, "Quart": 4, "Quint": 5, "Bounce": 6,
        "Elastic": 7, "Exponential": 8, "Circular": 9, "Cubic": 10,
    },
    "EasingDirection": {"In": 0, "Out": 1, "InOut": 2},
    "NormalId": {"Right": 0, "Top": 1, "Back": 2, "Left": 3, "Bottom": 4, "Front": 5},
    "ZIndexBehavior": {"Global": 0, "Sibling": 1},
    "SurfaceGuiSizingMode": {"FixedSize": 0, "PixelsPerStud": 1},
    "ScreenInsets": {"None": 0, "DeviceSafeInsets": 1, "CoreUISafeInsets": 2, "TopbarSafeInsets": 3},
    "TextXAlignment": {"Left": 0, "Right": 1, "Center": 2},
    "TextYAlignment": {"Top": 0, "Center": 1, "Bottom": 2},
    "Font": {"FredokaOne": 26, "LuckiestGuy": 32, "GothamBold": 19, "BuilderSansBold": 48},
    "RunContext": {"Legacy": 0, "Server": 1, "Client": 2, "Plugin": 3},
    "LightingStyle": {"Realistic": 0, "Soft": 1},
    "Technology": {"Legacy": 0, "Voxel": 1, "Compatibility": 2, "ShadowMap": 3, "Future": 4},
    "CollisionFidelity": {"Default": 0, "Hull": 1, "Box": 2, "PreciseConvexDecomposition": 3},
}  # fmt: skip


@dataclass(frozen=True)
class Value:
    """A value that is neither text, a number nor a switch."""

    kind: Kind
    parts: tuple[Any, ...]


Property = str | bool | int | float | Value


def vector3(x: float, y: float, z: float) -> Value:
    return Value("Vector3", (float(x), float(y), float(z)))


def color(red: int, green: int, blue: int) -> Value:
    """From 0 to 255 each."""
    return Value("Color3", tuple(max(0, min(255, round(v))) for v in (red, green, blue)))


def hex_color(text: str) -> Value:
    text = text.lstrip("#")
    return color(*(int(text[i : i + 2], 16) for i in (0, 2, 4)))


def cframe(position: Sequence[float], rows: Sequence[Sequence[float]] | None = None) -> Value:
    """A place and, row by row, a rotation matrix."""
    turn = [v for row in rows for v in row] if rows is not None else [1, 0, 0, 0, 1, 0, 0, 0, 1]
    return Value("CFrame", tuple(float(v) for v in (*position, *turn)))


def udim2(x: float, dx: int, y: float, dy: int) -> Value:
    return Value("UDim2", (float(x), int(dx), float(y), int(dy)))


def enum(name: str, item: str) -> Value:
    if item not in ENUMS.get(name, {}):
        raise ValueError(f"there is no number for {name}.{item}")
    return Value("Enum", (name, item))


def double(value: float) -> Value:
    """For the few properties that keep a longer number, such as NumberValue.Value."""
    return Value("Double", (float(value),))


@dataclass(eq=False)
class Node:
    kind: str
    name: str
    props: dict[str, Property] = field(default_factory=dict)
    children: list[Node] = field(default_factory=list)
    attributes: dict[str, str | bool | float | Value] = field(default_factory=dict)
    tags: list[str] = field(default_factory=list)
    id: str | None = None  # for a "Ref" of another node

    def add(self, *children: Node) -> Node:
        self.children.extend(children)
        return self

    def walk(self) -> Iterator[Node]:
        yield self
        for child in self.children:
            yield from child.walk()

    def find(self, name: str) -> Node | None:
        return next((c for c in self.children if c.name == name), None)

    def at(self, path: str, kind: str = "Folder") -> Node:
        """The node at a path such as ``Shared/Config``; folders that are missing are made."""
        here = self
        for name in filter(None, path.split("/")):
            found = here.find(name)
            if found is None:
                found = Node(kind, name)
                here.add(found)
            here = found
        return here


def script(kind: str, name: str, source: str, *children: Node) -> Node:
    return Node(kind, name, {"Source": source}, list(children))


# --- for the plugin -----------------------------------------------------------------------------


def as_json(value: Property) -> Any:
    return {"t": value.kind, "v": list(value.parts)} if isinstance(value, Value) else value


def to_json(node: Node) -> dict[str, Any]:
    """What the plugin builds. Empty lists are left out: Luau cannot tell them from tables."""
    out: dict[str, Any] = {"class": node.kind, "name": node.name}
    if node.id:
        out["id"] = node.id
    if node.props:
        out["props"] = {k: as_json(v) for k, v in node.props.items()}
    if node.attributes:
        out["attributes"] = {k: as_json(v) for k, v in node.attributes.items()}
    if node.tags:
        out["tags"] = node.tags
    if node.children:
        out["children"] = [to_json(child) for child in node.children]
    return out


# --- as a file ----------------------------------------------------------------------------------


def _number(value: float) -> str:
    text = f"{value:.6f}".rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text


def _fields(names: str, values: Sequence[float]) -> str:
    pairs = zip(names.split(), values, strict=True)
    return "".join(f"<{name}>{_number(value)}</{name}>" for name, value in pairs)


_TURN = "R00 R01 R02 R10 R11 R12 R20 R21 R22"


def _xml_value(value: Value, ids: dict[str, str]) -> tuple[str, str]:
    """The tag of a value and what stands in it."""
    parts = value.parts
    match value.kind:
        case "Vector3":
            return "Vector3", _fields("X Y Z", parts)
        case "Vector2":
            return "Vector2", _fields("X Y", parts)
        case "Color3":
            return "Color3", _fields("R G B", [v / 255 for v in parts])
        case "CFrame":
            return "CoordinateFrame", _fields(f"X Y Z {_TURN}", parts)
        case "UDim":
            return "UDim", _fields("S O", parts)
        case "UDim2":
            return "UDim2", _fields("XS XO YS YO", parts)
        case "Enum":
            return "token", str(ENUMS[parts[0]][parts[1]])
        case "Double":
            return "double", _number(parts[0])
        case "Ref":
            return "Ref", ids.get(parts[0], "null")
        case "NumberRange":
            return "NumberRange", " ".join(_number(v) for v in parts) + " "
        case "NumberSequence":  # time, value, and nothing for the spread
            return "NumberSequence", "".join(f"{_number(t)} {_number(v)} 0 " for t, v in parts)
        case "ColorSequence":
            return "ColorSequence", "".join(
                f"{_number(t)} " + " ".join(_number(c / 255) for c in rgb) + " 0 "
                for t, rgb in parts
            )


def _tag(tag: str, name: str, inner: str) -> str:
    return f"<{tag} name={quoteattr(name)}>{inner}</{tag}>"


def _text(value: str) -> str:
    """Without the signs that XML cannot hold at all."""
    return escape("".join(c for c in value if c in "\t\n\r" or ord(c) >= 32))


def _property(node: Node, name: str, value: Property, ids: dict[str, str]) -> str:
    filed = _FILED.get(name, name) if node.kind in _PARTS else name
    if isinstance(value, Value):
        if name == "Color" and node.kind in _PARTS:  # parts keep it as one number
            red, green, blue = value.parts
            return _tag(
                "Color3uint8", "Color3uint8", str(0xFF000000 | red << 16 | green << 8 | blue)
            )
        tag, inner = _xml_value(value, ids)
        return _tag(tag, filed, inner)
    if isinstance(value, bool):
        return _tag("bool", filed, "true" if value else "false")
    if isinstance(value, int):
        wide = node.kind == "IntValue"
        return _tag("int64" if wide else "int", filed, str(value))
    if isinstance(value, float):
        return _tag("float", filed, _number(value))
    if name == "Source":
        return _tag("ProtectedString", filed, _text(value))
    if name in CONTENT:
        return _tag("Content", filed, f"<url>{_text(value)}</url>" if value else "<null></null>")
    return _tag("string", filed, _text(value))


def attributes(values: dict[str, str | bool | float | Value]) -> bytes:
    """The binary form of attributes, which stands in a file as base64."""

    def text(value: str) -> bytes:
        data = value.encode()
        return struct.pack("<I", len(data)) + data

    out = struct.pack("<I", len(values))
    for name, value in values.items():
        out += text(name)
        if isinstance(value, Value):
            if value.kind == "Color3":
                out += b"\x0f" + struct.pack("<3f", *(v / 255 for v in value.parts))
            elif value.kind == "Vector3":
                out += b"\x11" + struct.pack("<3f", *value.parts)
            else:
                raise ValueError(f"an attribute cannot be a {value.kind} here")
        elif isinstance(value, bool):
            out += b"\x03" + bytes([value])
        elif isinstance(value, str):
            out += b"\x02" + text(value)
        else:
            out += b"\x06" + struct.pack("<d", value)
    return out


def _binary(name: str, data: bytes) -> str:
    return _tag("BinaryString", name, base64.b64encode(data).decode())


def to_xml(nodes: Sequence[Node]) -> str:
    """The text of an ``.rbxmx`` file, or of an ``.rbxlx`` file when the nodes are services."""
    numbers = {id(node): f"RBX{i}" for i, node in enumerate(n for top in nodes for n in top.walk())}
    ids = {node.id: numbers[id(node)] for top in nodes for node in top.walk() if node.id}

    def item(node: Node) -> str:
        inside = _tag("string", "Name", _text(node.name))
        inside += "".join(_property(node, k, v, ids) for k, v in node.props.items())
        if node.attributes:
            inside += _binary("AttributesSerialize", attributes(node.attributes))
        if node.tags:
            inside += _binary("Tags", "\0".join(node.tags).encode())
        children = "".join(map(item, node.children))
        return (
            f'<Item class={quoteattr(node.kind)} referent="{numbers[id(node)]}">'
            f"<Properties>{inside}</Properties>{children}</Item>"
        )

    return f'<roblox version="4">{"".join(map(item, nodes))}</roblox>'
