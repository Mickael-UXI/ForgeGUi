"""The R15 clips of the skill ``roblox-animacao-pro``, for Forge's characters and for Roblox.

The skill's ``assets/clips/*.luau`` are the only source. A clip holds, for every joint of an R15
body, a position and a rotation vector per key. ``motion`` turns that into where the body's parts
are at each moment, in Blender's axes; ``rbxmx`` writes the KeyframeSequence that Studio imports.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

import numpy as np
from numpy.typing import NDArray

Array = NDArray[np.float64]
FOLDER = Path(__file__).parent / "skillpack" / "roblox-animacao-pro" / "assets" / "clips"
GREATSWORD = frozenset(
    ["costas_sacar", "costas_guardar", "espadao_idle", "espadao_golpe_1", "espadao_golpe_2"]
)
BARE_HANDS = frozenset(["conjurar_circulo", "dash", "pouso_heroico", "aura_flutuar"])
DRAWS = frozenset(["katana_sacar", "iai_corte", "costas_sacar", "pistola_sacar"])


# joint: (part, parent, offset in the parent, offset in the part), in studs. +X right, +Y up, -Z ahead.
JOINTS: dict[str, tuple[str, str, tuple[float, float, float], tuple[float, float, float]]] = {
    "Root": ("LowerTorso", "HumanoidRootPart", (0, -1, 0), (0, -0.2, 0)),
    "Waist": ("UpperTorso", "LowerTorso", (0, 0.2, 0), (0, -0.8, 0)),
    "Neck": ("Head", "UpperTorso", (0, 0.8, 0), (0, -0.6, 0)),
}
for _side, _s in (("Right", 1.0), ("Left", -1.0)):
    JOINTS |= {
        f"{_side}Shoulder": (f"{_side}UpperArm", "UpperTorso", (_s, 0.563, 0), (-0.5 * _s, 0.394, 0)),
        f"{_side}Elbow": (f"{_side}LowerArm", f"{_side}UpperArm", (0, -0.334, 0), (0, 0.259, 0)),
        f"{_side}Wrist": (f"{_side}Hand", f"{_side}LowerArm", (0, -0.501, 0), (0, 0.125, 0)),
        f"{_side}Hip": (f"{_side}UpperLeg", "LowerTorso", (0.5 * _s, -0.2, 0), (0, 0.421, 0)),
        f"{_side}Knee": (f"{_side}LowerLeg", f"{_side}UpperLeg", (0, -0.401, 0), (0, 0.379, 0)),
        f"{_side}Ankle": (f"{_side}Foot", f"{_side}LowerLeg", (0, -0.547, 0), (0, 0.1, 0)),
    }  # fmt: skip
PARTS = tuple(part for part, *_ in JOINTS.values())
PALM = np.array((0.0, -0.15, 0.0))
# The weapon at rest in the hand: its blade points ahead, its edge down.
HAND_TO_WEAPON = np.array(((1.0, 0, 0), (0, 0, 1), (0, -1, 0)))
# Where a weapon is before it is drawn: part, place, blade, edge.
STORED: dict[str, tuple[str, tuple[float, ...], tuple[float, ...], tuple[float, ...]]] = {
    "katana": ("LowerTorso", (-0.6, 0.24, -1.12), (-0.5, -0.22, 0.84), (0, 1, 0.26)),
    "greatsword": ("UpperTorso", (0.95, 1.25, 0.74), (-0.52, -0.85, 0.03), (0.85, -0.52, 0)),
    "pistol": ("LowerTorso", (1.18, 0.02, 0.0), (0, 0.1, -1), (0, -1, -0.1)),
}
TO_BLENDER = np.array(((-1.0, 0, 0), (0, 0, 1), (0, 1, 0)))  # x to the left, y back, z up


@dataclass(frozen=True)
class R15Clip:
    name: str
    length: float
    loop: bool
    markers: tuple[tuple[float, str], ...]
    tracks: dict[str, Array]  # joint -> rows of time, position, rotation vector

    @property
    def weapon(self) -> str | None:
        if self.name in BARE_HANDS:
            return None
        if self.name in GREATSWORD:
            return "greatsword"
        return "pistol" if self.name.startswith("pistola_") else "katana"

    def held(self, time: float) -> bool:
        """Whether the weapon is in the hand at this moment, or in its sheath."""
        inside = self.name not in DRAWS
        for when, name in sorted(self.markers):
            if when <= time + 1e-6 and name in ("Grab", "Store"):
                inside = name == "Grab"
        return inside


def parse(text: str) -> R15Clip:
    """Read one generated clip. Only numbers and names are taken from it; nothing is run."""

    def field(pattern: str) -> str:
        found = re.search(pattern, text)
        if found is None:
            raise ValueError("this is not a clip of the animation skill")
        return found.group(1)

    tracks: dict[str, Array] = {}
    for joint, numbers in re.findall(r"^\t\t(\w+) = \{([^{}]*)\},$", text, re.M):
        values = np.array([float(v) for v in numbers.split(",") if v.strip()])
        if (joint not in JOINTS and joint != "Grip") or len(values) % 7 or not len(values):
            raise ValueError(f"the track {joint} is damaged")
        tracks[joint] = values.reshape(-1, 7)
    return R15Clip(
        name=field(r'name = "(\w+)"'),
        length=float(field(r"length = ([\d.]+)")),
        loop=field(r"loop = (true|false)") == "true",
        markers=tuple(
            (float(t), n) for t, n in re.findall(r'time = ([\d.]+), name = "(\w+)"', text)
        ),
        tracks=tracks,
    )


@cache
def names() -> tuple[str, ...]:
    return tuple(sorted(path.stem for path in FOLDER.glob("*.luau")))


@cache
def load(name: str) -> R15Clip:
    if name not in names():
        raise KeyError(name)
    return parse((FOLDER / f"{name}.luau").read_text(encoding="utf-8"))


# --- maths --------------------------------------------------------------------------------------


def matrix(vector: Array) -> Array:
    """The rotation of a rotation vector (axis * angle)."""
    angle = float(np.linalg.norm(vector))
    if angle < 1e-9:
        return np.eye(3)
    x, y, z = vector / angle
    k = np.array(((0, -z, y), (z, 0, -x), (-y, x, 0)))
    turn: Array = np.eye(3) + math.sin(angle) * k + (1 - math.cos(angle)) * (k @ k)
    return turn


def quaternion(m: Array) -> list[float]:
    """w, x, y, z of a rotation matrix."""
    squares = np.array(
        (
            1 + m[0, 0] + m[1, 1] + m[2, 2], 1 + m[0, 0] - m[1, 1] - m[2, 2],
            1 - m[0, 0] + m[1, 1] - m[2, 2], 1 - m[0, 0] - m[1, 1] + m[2, 2],
        )
    )  # fmt: skip
    best = int(np.argmax(squares))
    w = float(squares[best])
    rows = (
        (w, m[2, 1] - m[1, 2], m[0, 2] - m[2, 0], m[1, 0] - m[0, 1]),
        (m[2, 1] - m[1, 2], w, m[0, 1] + m[1, 0], m[0, 2] + m[2, 0]),
        (m[0, 2] - m[2, 0], m[0, 1] + m[1, 0], w, m[1, 2] + m[2, 1]),
        (m[1, 0] - m[0, 1], m[0, 2] + m[2, 0], m[1, 2] + m[2, 1], w),
    )
    found = np.array(rows[best], dtype=float) / (2 * math.sqrt(w))
    return [round(float(v), 6) for v in found / np.linalg.norm(found)]


def _at(track: Array | None, time: float) -> tuple[Array, Array]:
    """Position and rotation of a joint between its keys, turning the short way."""
    if track is None:
        return np.zeros(3), np.eye(3)
    after = int(np.searchsorted(track[:, 0], time, side="right"))
    if after == 0 or after == len(track):
        row = track[min(after, len(track) - 1)]
        return row[1:4], matrix(row[4:7])
    a, b = track[after - 1], track[after]
    part = (time - a[0]) / max(b[0] - a[0], 1e-9)
    first = matrix(a[4:7])
    between = first.T @ matrix(b[4:7])
    cosine = min(1.0, max(-1.0, (np.trace(between) - 1) / 2))
    angle = math.acos(cosine)
    axis = np.array(
        (between[2, 1] - between[1, 2], between[0, 2] - between[2, 0], between[1, 0] - between[0, 1])
    )  # fmt: skip
    size = float(np.linalg.norm(axis))
    turn = matrix(axis / size * angle * part) if size > 1e-9 else np.eye(3)
    place: Array = a[1:4] + (b[1:4] - a[1:4]) * part
    return place, first @ turn


Place = tuple[Array, Array]  # rotation, position


def pose(clip: R15Clip, time: float) -> dict[str, Place]:
    """Every part of the body in the space of the HumanoidRootPart, and the weapon in the hand."""
    parts: dict[str, Place] = {"HumanoidRootPart": (np.eye(3), np.zeros(3))}
    for joint, (part, parent, there, here) in JOINTS.items():
        turn, place = parts[parent]
        move, local = _at(clip.tracks.get(joint), time)
        whole = turn @ local
        parts[part] = (whole, place + turn @ (np.array(there) + move) - whole @ np.array(here))
    turn, place = parts["RightHand"]
    move, local = _at(clip.tracks.get("Grip"), time)
    base = turn @ HAND_TO_WEAPON
    parts["Weapon"] = (base @ local, place + turn @ PALM + base @ move)
    return parts


def _frame(blade: tuple[float, ...], edge: tuple[float, ...]) -> Array:
    y = np.array(blade) / np.linalg.norm(blade)
    z = -(np.array(edge) - y * (y @ np.array(edge)))
    z /= np.linalg.norm(z)
    return np.stack([np.cross(y, z), y, z], 1)


def _foot_points(parts: dict[str, Place]) -> list[float]:
    found = []
    for side in ("Left", "Right"):
        turn, place = parts[f"{side}Foot"]
        found += [float((place + turn @ np.array(p))[1]) for p in ((0, 0.1, 0), (0, -0.1, -0.5))]
    return found


def _numbers(vector: Array) -> list[float]:
    return [round(float(v), 5) for v in TO_BLENDER @ vector]


def times_of(clip: R15Clip, speed: float = 1.0) -> list[float]:
    """Fine enough for a strike that lasts a tenth of a second; the end is always there."""
    rate = 60 if clip.length <= 1.6 else 30
    count = max(2, round(clip.length * rate))
    return [clip.length * i / count for i in range(count + 1)]


def motion(name: str) -> dict[str, Any]:
    """What Blender needs to play the clip on a skeleton of other measures."""
    clip = load(name)
    rest = min(_foot_points(pose(parse_rest(), 0.0)))
    frames: list[dict[str, Any]] = []
    axes = TO_BLENDER
    for time in times_of(clip):
        parts = pose(clip, time)
        torso, middle = parts["UpperTorso"]
        frame: dict[str, Any] = {
            "time": round(time, 5),
            "parts": {p: quaternion(axes @ parts[p][0] @ axes.T) for p in PARTS},
            "move": _numbers(parts["LowerTorso"][1] - np.array((0, -0.8, 0))),
            "lift": round(min(_foot_points(parts)) - rest, 5),
        }
        # Hands and elbows as seen from the chest: other proportions reach for the same place.
        for side in ("Left", "Right"):
            turn, place = parts[f"{side}Hand"]
            lower, at = parts[f"{side}LowerArm"]
            frame[f"{side}Palm"] = _numbers(torso.T @ (place + turn @ PALM - middle))
            frame[f"{side}Elbow"] = _numbers(torso.T @ (at + lower @ np.array((0, 0.259, 0)) - middle))  # fmt: skip
        if clip.weapon:
            held = clip.held(time)
            blade, grip = parts["Weapon"]
            if not held:
                part, spot, along, edge = STORED[clip.weapon]
                turn, place = parts[part]
                blade, grip = turn @ _frame(along, edge), np.array(spot)
                frame["stored"] = {"part": part, "place": _numbers(grip)}
            # In the item's own axes: z is the blade, y the back of it, x across.
            columns = np.stack([np.cross(blade[:, 2], blade[:, 1]), blade[:, 2], blade[:, 1]], 1)
            frame["weapon"] = quaternion(axes @ columns)
            if held:  # does the left hand hold it too?
                turn, place = parts["LeftHand"]
                offset = blade.T @ (place + turn @ PALM - grip)
                if abs(offset[1]) < 1.3 and math.hypot(offset[0], offset[2]) < 0.45:
                    frame["second"] = round(float(offset[1]), 5)
        frames.append(frame)
    return {"loop": clip.loop, "seconds": clip.length, "frames": frames, "weapon": clip.weapon}


def parse_rest() -> R15Clip:
    return R15Clip("rest", 0.0, False, (), {})


# --- for Roblox ---------------------------------------------------------------------------------

_PRIORITY = {"Idle": 0, "Movement": 1, "Action": 2}
_CHILDREN: dict[str, list[tuple[str, str]]] = {}
for _joint, (_part, _parent, _, _) in JOINTS.items():
    _CHILDREN.setdefault(_parent, []).append((_joint, _part))
_WEAPON_PART = {"katana": "Katana", "greatsword": "Greatsword", "pistol": "Pistol"}


def _num(value: float) -> str:
    text = f"{value:.4f}".rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text


def _cframe(place: Array, turn: Array) -> str:
    tags = [("X", place[0]), ("Y", place[1]), ("Z", place[2])]
    tags += [(f"R{i}{j}", turn[i, j]) for i in range(3) for j in range(3)]
    inner = "".join(f"<{k}>{_num(float(v))}</{k}>" for k, v in tags)
    return f'<CoordinateFrame name="CFrame">{inner}</CoordinateFrame>'


def rbxmx(name: str) -> str:
    """The clip as a KeyframeSequence model file: import it in Studio, then publish it yourself."""
    clip = load(name)
    times = sorted({round(float(t), 4) for track in clip.tracks.values() for t in track[:, 0]})
    times = sorted({*times, *(round(t, 4) for t, _ in clip.markers)})
    count = 0

    def item(kind: str, props: str, inner: str = "") -> str:
        nonlocal count
        count += 1
        return f'<Item class="{kind}" referent="R{count}"><Properties>{props}</Properties>{inner}</Item>'

    def one(joint: str, part: str, time: float, inner: str) -> str:
        track = clip.tracks.get(joint)
        # A joint that never leaves its rest is keyed at both ends, so that no other clip moves it.
        keys = np.array((0.0, clip.length)) if track is None else track[:, 0]
        used = bool(np.any(np.abs(keys - time) < 1e-4))
        if not used and not inner:
            return ""
        place, turn = _at(track, time) if used else (np.zeros(3), np.eye(3))
        return item(
            "Pose",
            f'<string name="Name">{part}</string>{_cframe(place, turn)}'
            f'<float name="Weight">{int(used)}</float><token name="EasingStyle">0</token>'
            '<token name="EasingDirection">0</token>',
            inner,
        )

    def tree(joint: str, part: str, time: float) -> str:
        inner = "".join(tree(j, p, time) for j, p in _CHILDREN.get(part, []))
        if part == "RightHand" and clip.weapon:
            inner += one("Grip", _WEAPON_PART[clip.weapon], time, "")
        return one(joint, part, time, inner)

    frames = []
    for time in times:
        inner = "".join(tree(j, p, time) for j, p in _CHILDREN["HumanoidRootPart"])
        body = item(
            "Pose",
            f'<string name="Name">HumanoidRootPart</string>{_cframe(np.zeros(3), np.eye(3))}'
            '<float name="Weight">0</float>',
            inner,
        )
        body += "".join(
            item(
                "KeyframeMarker",
                f'<string name="Name">{escape(n)}</string><string name="Value"></string>',
            )
            for when, n in clip.markers
            if abs(when - time) < 1e-4
        )
        frames.append(
            item(
                "Keyframe",
                f'<string name="Name">Keyframe</string><float name="Time">{_num(time)}</float>',
                body,
            )
        )
    kind = "Idle" if name.endswith("_idle") else "Action"
    if name.startswith("correr"):
        kind = "Movement"
    whole = item(
        "KeyframeSequence",
        f'<string name="Name">{clip.name}</string><bool name="Loop">{str(clip.loop).lower()}</bool>'
        f'<token name="Priority">{_PRIORITY[kind]}</token>'
        '<float name="AuthoredHipHeight">2</float>',
        "".join(frames),
    )
    return f'<roblox version="4">{whole}</roblox>'


def kit() -> dict[str, bytes]:
    """The Luau code that plays the clips without publishing them, and all clips it may ask for.

    ``luau/default.project.json`` is a Rojo project that points at ``clips`` beside it.
    """
    top = FOLDER.parent
    files = [p for part in ("luau", "clips") for p in sorted((top / part).rglob("*"))]
    return {p.relative_to(top).as_posix(): p.read_bytes() for p in files if p.is_file()}
