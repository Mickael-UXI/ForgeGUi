"""Bodies of the ready-made animals: one builder, and a table with what makes each kind itself."""

from __future__ import annotations

import math
from typing import Any

from mathutils import Vector

from blender_runtime.commands import _skeletons
from blender_runtime.commands._faces import INK, WHITE, horns, line, spike
from blender_runtime.commands._shapes import Builder, Weights, shade

ON_HEAD: Weights = {"Head": 1.0}
PINK = (0.80, 0.40, 0.38, 1)

# back: height of the back. body: its half width. long: chest to hips, in back heights. leg and foot:
# thickness of the legs. neck: reach forward and lift. head: size. nose: width, length and depth of the muzzle.
# Compact bodies, sturdy legs and large heads: a soft toy reads well, a long body on thin legs does not.
ORDINARY: dict[str, Any] = {
    "back": 0.66, "long": 0.95, "body": 0.27, "deep": 1.0, "leg": 1.40, "neck": (0.14, 0.22), "thick": 1.25,
    "head": 1.35, "nose": (0.50, 0.62, 0.44), "ears": "pointy", "tail": "dog", "feet": "paw", "mane": "",
    "pattern": "", "wings": False, "belly": False,
}  # fmt: skip
KINDS: dict[str, dict[str, Any]] = {
    "dog": {"ears": "floppy"},
    "cat": {"long": 0.92, "body": 0.245, "leg": 1.20, "head": 1.45, "nose": (0.42, 0.30, 0.30), "tail": "cat", "neck": (0.12, 0.18)},
    "fox": {"body": 0.26, "leg": 1.25, "head": 1.40, "nose": (0.36, 0.64, 0.32), "ears": "tall", "tail": "fox", "belly": True},
    "wolf": {"body": 0.29, "leg": 1.45, "nose": (0.44, 0.70, 0.42), "tail": "wolf", "mane": "ruff", "belly": True, "thick": 1.35},
    "bear": {"back": 0.74, "body": 0.36, "deep": 1.05, "leg": 1.55, "head": 1.40, "neck": (0.10, 0.12), "nose": (0.46, 0.48, 0.40), "ears": "round", "tail": "stub", "thick": 1.30},
    "lion": {"body": 0.29, "leg": 1.45, "head": 1.30, "nose": (0.52, 0.48, 0.44), "ears": "round", "tail": "tuft", "mane": "lion"},
    "horse": {"back": 0.62, "body": 0.24, "deep": 1.05, "leg": 1.15, "neck": (0.18, 0.36), "head": 0.95, "nose": (0.62, 1.0, 0.62), "tail": "horse", "feet": "hoof", "mane": "horse"},
    "cow": {"back": 0.72, "long": 1.05, "body": 0.33, "deep": 1.15, "leg": 1.15, "neck": (0.12, 0.08), "thick": 1.30, "head": 1.20, "nose": (0.72, 0.70, 0.62), "ears": "side", "tail": "tuft", "feet": "hoof", "pattern": "patches"},
    "pig": {"back": 0.70, "long": 1.0, "body": 0.37, "leg": 0.95, "neck": (0.08, 0.04), "thick": 1.30, "head": 1.45, "nose": (0.42, 0.42, 0.38), "ears": "folded", "tail": "curl", "feet": "hoof"},
    "rabbit": {"back": 0.48, "long": 0.90, "body": 0.31, "leg": 1.0, "neck": (0.08, 0.22), "nose": (0.44, 0.34, 0.32), "ears": "long", "tail": "puff"},
    "deer": {"back": 0.58, "long": 0.92, "body": 0.21, "leg": 0.95, "neck": (0.18, 0.40), "thick": 1.15, "head": 1.10, "nose": (0.44, 0.70, 0.40), "ears": "side", "tail": "puff", "feet": "hoof", "pattern": "spots", "belly": True},
    "dragon": {"back": 0.60, "long": 1.05, "body": 0.28, "leg": 1.45, "neck": (0.20, 0.40), "thick": 1.2, "head": 1.20, "nose": (0.58, 0.70, 0.46), "ears": "none", "tail": "dragon", "mane": "spikes", "wings": True, "belly": True},
}  # fmt: skip


def _mix(a: str, b: str, part: float) -> Weights:
    return {a: 1 - part, b: part}


def animal(b: Builder, p: dict[str, Any]) -> _skeletons.Bones:
    look = {**ORDINARY, **KINDS[p["animal"]]}
    colors, h = p["colors"], p["height"] * look["back"]
    length, half = h * look["long"], h * look["body"] * (0.75 + 0.5 * p["build"])
    reach, lift = look["neck"]
    bones = _skeletons.quadruped(h, length, half, reach=reach, lift=lift)
    blocky = p["style"] != "rounded"
    sides = 8 if blocky else 14
    body, dark, belly = colors["top"], colors["bottom"], colors["skin"]
    front, back, deep = -length / 2, length / 2, look["deep"]

    trunk = (
        (back * 1.18, 0.82, 0.45, 0.45, {"Hips": 1.0}), (back, 0.80, 1.0, 1.05, {"Hips": 1.0}),
        (back * 0.4, 0.78, 1.0, 1.05, _mix("Hips", "Spine", 0.5)), (0, 0.77, 0.98, 1.0, {"Spine": 1.0}),
        (front * 0.4, 0.78, 1.06, 1.12, _mix("Spine", "Chest", 0.5)),
        (front * 0.9, 0.82, 1.08, 1.18, {"Chest": 1.0}), (front * 1.14, 0.88, 0.62, 0.7, {"Chest": 1.0}),
    )  # fmt: skip
    neck, nape, thick = Vector(bones["Neck"][1]), Vector(bones["Neck"][2]), look["thick"]
    along = nape - neck
    big = h * 0.172 * look["head"] * p["head_scale"] * (0.9 + 0.2 * p["build"])
    # One skin from the rump to the nape: a neck of its own would leave a ring where it meets the chest.
    # It never gets thicker than the body or the head, or it would stand around the face like a collar.
    base, mid, top = (min(half * 0.88 * thick, half), min(half * 0.64 * thick, big * 0.90),
                      min(half * 0.52 * thick, big * 0.76))  # fmt: skip
    rise = [
        (neck.lerp(nape, 0.34), base, base * 1.05, _mix("Chest", "Neck", 0.5)),
        (neck.lerp(nape, 0.66), mid, mid * 1.06, {"Neck": 1.0}),
        (nape, top, top * 1.04, _mix("Neck", "Head", 0.6)),
    ]  # fmt: skip
    b.tube([(Vector((0, y, h * z)), half * x, half * d * deep, w) for y, z, x, d, w in trunk[:-1]] + rise,
           body, sides=sides, up=(0, 0, 1), smooth=not blocky)  # fmt: skip
    if look["belly"]:
        b.tube([(Vector((0, y, h * z - half * d * deep * 0.24)), half * x * 0.80, half * d * deep * 0.82, w)
                for y, z, x, d, w in trunk[1:-1]], belly, sides=sides, up=(0, 0, 1))  # fmt: skip

    skull = nape + Vector((0, -h * 0.10, h * 0.03))
    _head(b, p, look, skull, big, blocky)
    _legs(b, p, look, bones, h, half, sides, blocky)
    _tail(b, p, look, bones, h, half)
    _mane(b, p, look, bones, h, half, skull, big, neck, along, length)
    if look["wings"]:
        _wings(b, bones, h, half, dark, belly)
    if look["pattern"]:
        _pattern(b, look["pattern"], h, half * deep, half, length, belly if look["pattern"] == "spots" else dark)  # fmt: skip
    if p["horns"] != "none":
        size = Vector((big, big * 1.05, big * 0.95))
        horns(b, p["horns"], skull, size, big * 2.0, colors["horns"])
    return bones


def _head(b: Builder, p: dict[str, Any], look: dict[str, Any], skull: Vector, big: float, blocky: bool) -> None:  # fmt: skip
    colors, kind = p["colors"], p["animal"]
    body, dark, belly = colors["top"], colors["bottom"], colors["skin"]
    if blocky:
        b.box(skull, (big * 1.8, big * 1.8, big * 1.65), body, weights=ON_HEAD)
    else:
        b.ball(skull, (big, big * 1.05, big * 0.95), body, detail=3, weights=ON_HEAD)
    wide, far, high = look["nose"]
    muzzle = skull + Vector((0, -big * 1.02, -big * 0.28))
    snout = body if kind == "horse" else belly
    if blocky:
        b.box(muzzle, (big * wide * 1.8, big * far * 1.8, big * high * 1.7), snout, weights=ON_HEAD)
    elif far > 0.8:  # a long face tapers from the skull
        tip = muzzle + Vector((0, -big * far * 0.62, -big * 0.10))
        b.tube([(skull + Vector((0, -big * 0.35, -big * 0.10)), big * 0.80, big * 0.74, ON_HEAD),
                (skull.lerp(tip, 0.55), big * (wide + 0.16), big * (high + 0.18), ON_HEAD),
                (tip, big * wide * 0.72, big * high * 0.78, ON_HEAD)], body, sides=14, up=(0, 0, 1))  # fmt: skip
        b.ball(tip + Vector((0, 0, -big * 0.02)), (big * wide * 0.80, big * 0.30, big * high * 0.80), snout, detail=3, weights=ON_HEAD)  # fmt: skip
        muzzle = tip + Vector((0, big * 0.20, 0))
    else:
        b.ball(muzzle, (big * wide, big * far, big * high), snout, detail=3, weights=ON_HEAD)
    end = muzzle + Vector((0, -big * far * 0.95, big * high * 0.36))
    if far > 0.8 and not blocky:
        end = muzzle + Vector((0, -big * 0.48, big * high * 0.36))
    if kind == "pig":
        end = muzzle + Vector((0, -big * far * 0.92, big * 0.06))
        b.tube([(end + Vector((0, big * 0.12, 0)), big * 0.32, big * 0.28, ON_HEAD), (end - Vector((0, big * 0.06, 0)), big * 0.34, big * 0.30, ON_HEAD)], shade(belly, -0.1), sides=14, up=(0, 0, 1))  # fmt: skip
        for sign in (1, -1):
            b.ball(end + Vector((sign * big * 0.12, -big * 0.07, 0)), (big * 0.05, big * 0.03, big * 0.09), INK, detail=1, weights=ON_HEAD)  # fmt: skip
    elif kind in ("horse", "cow", "dragon"):
        for sign in (1, -1):
            b.ball(end + Vector((sign * big * wide * 0.36, big * 0.08, 0)), (big * 0.07, big * 0.05, big * 0.06), INK, detail=1, weights=ON_HEAD)  # fmt: skip
    else:
        small = 0.6 if kind in ("cat", "rabbit") else 1.0
        b.ball(end, (big * 0.17 * small, big * 0.12 * small, big * 0.12 * small), PINK if small < 1 else INK, weights=ON_HEAD, roughness=0.3)  # fmt: skip
    if kind in ("cat", "fox", "rabbit"):  # whiskers
        for sign in (1, -1):
            for up in (0.02, -0.08):
                root = muzzle + Vector((sign * big * wide * 0.7, -big * far * 0.35, 0))
                line(b, [root, root + Vector((sign * 0.55, 0.05, up)) * big], [big * 0.012, big * 0.004], WHITE, ON_HEAD, sides=4)  # fmt: skip
    if kind == "rabbit":
        b.box(muzzle + Vector((0, -big * far * 0.80, -big * high * 0.72)), (big * 0.16, big * 0.06, big * 0.18), WHITE, weights=ON_HEAD)  # fmt: skip
    if kind == "dragon":
        for sign in (1, -1):
            top = muzzle + Vector((sign * big * wide * 0.52, -big * far * 0.55, -big * high * 0.45))
            spike(b, top, top - Vector((0, 0, big * 0.22)), big * 0.06, WHITE, ON_HEAD)
    for sign in (1, -1):
        eye = skull + Vector((sign * big * 0.50, -big * (0.90 if blocky else 0.80), big * 0.20))
        if kind in ("horse", "cow", "deer"):  # they see to the sides
            eye = skull + Vector((sign * big * 0.74, -big * 0.66, big * 0.18))
        b.ball(eye, (big * 0.15, big * 0.11, big * 0.19), INK, weights=ON_HEAD, roughness=0.2)
        if colors["eyes"] is not None:
            b.ball(eye + Vector((sign * 0.012, -0.045, 0)) * big, (big * 0.115, big * 0.085, big * 0.150), colors["eyes"], weights=ON_HEAD, roughness=0.2)  # fmt: skip
            b.ball(eye + Vector((sign * 0.020, -0.105, 0)) * big, (big * (0.035 if kind in ("cat", "fox", "dragon") else 0.065), big * 0.04, big * 0.10), INK, weights=ON_HEAD, roughness=0.2)  # fmt: skip
        b.ball(eye + Vector((sign * 0.05, -0.13, 0.07)) * big, (big * 0.035,) * 3, WHITE, detail=1, weights=ON_HEAD, roughness=0.2)  # fmt: skip
        _ear(b, look["ears"], skull, big, sign, body, dark)


def _ear(b: Builder, kind: str, skull: Vector, big: float, sign: int, body: Any, dark: Any) -> None:
    if kind == "none":
        return
    root = skull + Vector((sign * big * 0.58, big * 0.05, big * 0.66))
    if kind == "round":
        b.ball(root + Vector((sign * 0.10, 0, 0.14)) * big, (big * 0.30, big * 0.14, big * 0.30), body, detail=3, weights=ON_HEAD)  # fmt: skip
        b.ball(root + Vector((sign * 0.10, -0.08, 0.12)) * big, (big * 0.19, big * 0.10, big * 0.19), dark, weights=ON_HEAD)  # fmt: skip
        return
    tip, wide, bend, paint = {
        "pointy": ((sign * 0.14, 0, 0.66), 0.30, (0, 0, 0), body),
        "tall": ((sign * 0.22, 0, 0.86), 0.34, (0, 0, 0), body),
        "long": ((sign * 0.16, 0.34, 1.55), 0.22, (0, -0.06, 0), body),
        "floppy": ((sign * 0.46, -0.05, -0.62), 0.27, (sign * 0.26, 0, 0.22), dark),
        "side": ((sign * 0.86, 0.10, -0.12), 0.21, (0, 0, 0.12), body),
        "folded": ((sign * 0.24, -0.42, 0.10), 0.28, (0, -0.02, 0.24), dark),
    }[kind]
    end, middle = root + Vector(tip) * big, None
    middle = root.lerp(end, 0.55) + Vector(bend) * big
    last = 0.40 if kind in ("long", "floppy") else 0.06
    line(b, [root, middle, end], [wide * big, wide * 0.80 * big, wide * last * big], paint, ON_HEAD, flat=0.42, sides=8)  # fmt: skip
    if kind in ("pointy", "tall", "long"):
        shift = Vector((0, -wide * 0.32 * big, 0))
        inner = [root.lerp(middle, 0.35) + shift, middle + shift * 0.9, middle.lerp(end, 0.75) + shift * 0.5]  # fmt: skip
        line(b, inner, [wide * 0.55 * big, wide * 0.44 * big, wide * 0.05 * big], PINK, ON_HEAD, flat=0.25, sides=8)  # fmt: skip


def _legs(b: Builder, p: dict[str, Any], look: dict[str, Any], bones: _skeletons.Bones, h: float, half: float, sides: int, blocky: bool) -> None:  # fmt: skip
    colors, body = p["colors"], p["colors"]["top"]
    size = h * 0.20 * look["leg"] * (0.80 + 0.4 * p["build"])
    low = colors["bottom"] if p["animal"] not in ("cow", "pig", "rabbit", "deer") else body
    for side, _sign in _skeletons.SIDES:
        for end in ("Front", "Back"):
            leg = f"{end}{side}"
            thigh, shin = bones[f"{leg}UpperLeg"], bones[f"{leg}LowerLeg"]
            hip, knee, ankle = Vector(thigh[1]), Vector(thigh[2]), Vector(shin[2])
            upper, lower = f"{leg}UpperLeg", f"{leg}LowerLeg"
            back = 1.30 if end == "Back" else 1.05
            start = hip + Vector((0, 0, h * 0.03))
            rings = [
                (start, size * 0.52, size * 0.62 * back, _mix("Chest" if end == "Front" else "Hips", upper, 0.6)),
                (hip.lerp(knee, 0.4), size * 0.50, size * 0.56 * back, {upper: 1.0}),
                (hip.lerp(knee, 0.85), size * 0.35, size * 0.36, _mix(upper, lower, 0.2)),
                (knee, size * 0.31, size * 0.32, _mix(upper, lower, 0.5)),
                (knee.lerp(ankle, 0.15), size * 0.29, size * 0.30, {lower: 1.0}),
                (knee.lerp(ankle, 0.8), size * 0.235, size * 0.25, {lower: 1.0}),
                (ankle, size * 0.25, size * 0.26, _mix(lower, f"{leg}Foot", 0.5)),
            ]  # fmt: skip
            # One tube from hip to ankle: two would hide faces on top of each other in the knee.
            verts = b.tube(rings, body, sides=sides, smooth=not blocky)
            shin_verts = set(verts[3 * len(verts) // len(rings) :])
            b.paint({f for v in shin_verts for f in v.link_faces if all(o in shin_verts for o in f.verts)},
                    low, not blocky)  # fmt: skip
            on: Weights = {f"{leg}Foot": 1.0}
            foot = Vector(bones[f"{leg}Foot"][1])
            if look["feet"] == "hoof":
                b.tube([(Vector((foot.x, foot.y, h * 0.115)), size * 0.26, size * 0.27, on),
                        (Vector((foot.x, foot.y - size * 0.10, 0.0)), size * 0.34, size * 0.40, on)], colors["shoes"], sides=10, roughness=0.4)  # fmt: skip
            elif blocky:
                b.box((foot.x, foot.y - h * 0.035, h * 0.045), (size * 0.62, size * 0.90, h * 0.09), colors["shoes"], weights=on)  # fmt: skip
            else:
                b.ball((foot.x, foot.y - h * 0.035, h * 0.05), (size * 0.33, size * 0.46, h * 0.05), colors["shoes"], weights=on)  # fmt: skip
                if p["animal"] == "dragon" or p["animal"] == "bear":
                    for x in (-0.20, 0, 0.20):
                        claw = Vector(
                            (foot.x + x * size, foot.y - h * 0.035 - size * 0.38, h * 0.035)
                        )
                        spike(b, claw, claw + Vector((0, -size * 0.22, -h * 0.025)), size * 0.065, WHITE, on)  # fmt: skip


def _tail(b: Builder, p: dict[str, Any], look: dict[str, Any], bones: _skeletons.Bones, h: float, half: float) -> None:  # fmt: skip
    kind, colors = look["tail"], p["colors"]
    root, bend = Vector(bones["Tail1"][1]), Vector(bones["Tail2"][1])
    tip = Vector(bones["Tail2"][2])
    one: Weights = {"Tail1": 1.0}
    two: Weights = {"Tail2": 1.0}
    joint = _mix("Tail1", "Tail2", 0.5)
    first: Weights = {"Hips": 0.5, "Tail1": 0.5}

    def rope(places: list[Vector], sizes: list[float], color: Any, sides: int = 10) -> None:
        weights = [first, one, joint, two, two, two]
        end = (
            places[-1] + (places[-1] - places[-2]).normalized() * half * sizes[-1] * 0.7
        )  # a round tip
        places, sizes = [*places, end], [*sizes, sizes[-1] * 0.45]
        b.tube([(q, s * half, s * half, w) for q, s, w in zip(places, sizes, weights, strict=True)], color, sides=sides, up=(1, 0, 0))  # fmt: skip

    along = [root, root.lerp(bend, 0.5), bend, bend.lerp(tip, 0.6), tip]
    if kind == "stub":
        b.ball(root + Vector((0, half * 0.12, -h * 0.02)), (half * 0.28,) * 3, colors["top"], weights=first)  # fmt: skip
    elif kind == "puff":
        b.ball(root + Vector((0, half * 0.20, 0)), (half * 0.42, half * 0.38, half * 0.46), colors["skin"], detail=3, rough=0.15, weights=first)  # fmt: skip
    elif kind == "curl":
        points = [root + Vector((math.sin(a * 0.017453) * half * 0.22, half * (0.05 + a / 900), math.cos(a * 0.017453) * half * 0.22)) for a in range(0, 601, 60)]  # fmt: skip
        line(b, points, [half * (0.10 - 0.007 * i) for i in range(11)], colors["top"], first, up=(0, 1, 0))  # fmt: skip
    elif kind == "dog":
        up = [v + Vector((0, -abs(i) * h * 0.02, i * i * h * 0.045)) for i, v in enumerate(along)]
        rope(up, [0.34, 0.33, 0.30, 0.25, 0.17], colors["bottom"])
    elif kind == "cat":
        up = [v + Vector((0, 0, h * z)) for v, z in zip(along, (0, 0.02, 0.10, 0.32, 0.62), strict=True)]  # fmt: skip
        rope(up, [0.26, 0.24, 0.23, 0.22, 0.18], colors["bottom"])
    elif kind in ("fox", "wolf"):
        fat = 1.0 if kind == "fox" else 0.72
        rope(along, [0.24, 0.50 * fat, 0.64 * fat, 0.52 * fat, 0.30 * fat], colors["top"], 12)
        end = tip + (tip - bend).normalized() * h * 0.16
        b.tube([(bend.lerp(tip, 0.92), half * 0.40 * fat, half * 0.40 * fat, two), (tip.lerp(end, 0.3), half * 0.34 * fat, half * 0.34 * fat, two), (end, half * 0.03, half * 0.03, two)], colors["skin"], sides=12, up=(1, 0, 0))  # fmt: skip
    elif kind == "tuft":
        down = [v + Vector((0, -i * h * 0.05, -i * i * h * 0.020)) for i, v in enumerate(along)]
        rope(down, [0.14, 0.11, 0.09, 0.08, 0.07], colors["top"], 8)
        b.ball(down[-1], (half * 0.20, half * 0.20, half * 0.34), colors["hair"], weights=two)
    elif kind == "horse":
        down = [v + Vector((0, -i * h * 0.055, -i * i * h * 0.030)) for i, v in enumerate(along)]
        rope(down, [0.20, 0.32, 0.40, 0.34, 0.04], colors["hair"])
    elif kind == "dragon":
        far = [v + Vector((0, i * h * 0.13, -i * h * 0.015)) for i, v in enumerate(along)]
        rope(far, [0.62, 0.48, 0.34, 0.20, 0.08], colors["top"], 12)
        for index in range(1, 4):
            place = far[index] + Vector((0, 0, half * (0.52 - 0.11 * index)))
            spike(b, place, place + Vector((0, half * 0.22, half * (0.46 - 0.08 * index))), half * 0.16, colors["bottom"], [one, joint, two][index - 1], flat=0.4)  # fmt: skip
        line(b, [far[-1] - Vector((0, h * 0.02, 0)), far[-1] + Vector((0, h * 0.06, 0.01)), far[-1] + Vector((0, h * 0.24, 0.02))], [half * 0.06, half * 0.32, half * 0.01], colors["bottom"], two, flat=0.3, up=(0, 0, 1))  # fmt: skip


def _mane(b: Builder, p: dict[str, Any], look: dict[str, Any], bones: _skeletons.Bones, h: float, half: float,
          skull: Vector, big: float, neck: Vector, along: Vector, length: float) -> None:  # fmt: skip
    kind, colors, thick = look["mane"], p["colors"], look["thick"]
    if kind == "lion":
        for ring, (count, size, y, wide) in enumerate(((12, 0.42, 0.28, 0.98), (12, 0.46, 0.75, 1.02))):  # fmt: skip
            for index in range(count):
                turn = 2 * math.pi * (index + ring * 0.5) / count
                place = skull + Vector((math.cos(turn) * wide, y, math.sin(turn) * wide - 0.08)) * big  # fmt: skip
                b.ball(place, (big * size, big * size * 0.8, big * size), shade(colors["hair"], -0.12 * ring), weights=ON_HEAD if ring == 0 else _mix("Neck", "Head", 0.5))  # fmt: skip
        b.ball(neck + Vector((0, -half * 0.45, -half * 0.15)), (half * 0.85, half * 0.62, half * 0.95), shade(colors["hair"], -0.12), detail=3, rough=0.1, weights={"Chest": 1.0})  # fmt: skip
    elif kind == "ruff":
        for index in range(9):
            turn = math.pi * (1.0 + (index - 1) / 6.5)
            place = neck + along * 0.35 + Vector((math.cos(turn) * half * 0.62, 0, math.sin(turn) * half * 0.62))  # fmt: skip
            out = Vector((math.cos(turn) * 0.35, -0.12, math.sin(turn) * 0.45 - 0.25)) * half
            spike(b, place, place + out, half * 0.26, colors["skin"], {"Neck": 0.5, "Chest": 0.5}, flat=0.7)  # fmt: skip
    elif kind == "horse":
        behind = Vector((0, along.z, -along.y)).normalized()
        for index in range(7):
            part = index / 6
            place = neck + along * (0.15 + part * 0.95) + behind * half * 0.52 * thick
            weights: Weights = {"Neck": 1.0} if part < 0.8 else ON_HEAD
            b.ball(place, (half * 0.14, half * 0.34, half * 0.30), colors["hair"], weights=weights)
            fall = place + Vector((half * 0.44, half * 0.10, -half * 0.75))
            line(b, [place, place.lerp(fall, 0.4) + Vector((half * 0.18, 0, 0)), fall], [half * 0.20, half * 0.18, half * 0.03], colors["hair"], weights, flat=0.5, up=(1, 0, 0))  # fmt: skip
        spike(b, skull + Vector((0, big * 0.10, big * 0.86)), skull + Vector((0, -big * 0.98, big * 0.40)), big * 0.24, colors["hair"], ON_HEAD, bend=(0, 0, big * 0.16), flat=0.5)  # fmt: skip
    elif kind == "spikes":
        chain: list[tuple[Vector, float, Weights]] = [(skull + Vector((0, big * 0.55, big * 0.62)), 0.34, ON_HEAD)]  # fmt: skip
        behind = Vector((0, along.z, -along.y)).normalized()
        for part in (0.75, 0.35):
            chain.append((neck + along * part + behind * half * 0.52 * thick, 0.42, {"Neck": 1.0}))
        for y, weights in ((-0.38, {"Chest": 1.0}), (-0.16, _mix("Spine", "Chest", 0.5)), (0.08, {"Spine": 1.0}), (0.30, {"Hips": 1.0})):  # fmt: skip
            chain.append((Vector((0, y * length, h * 0.79 + half * 1.0)), 0.50, weights))
        for place, high, weights in chain:
            spike(b, place, place + Vector((0, half * 0.24, half * high)), half * 0.20, colors["bottom"], weights, flat=0.4)  # fmt: skip


def _wings(b: Builder, bones: _skeletons.Bones, h: float, half: float, bone: Any, skin: Any) -> None:  # fmt: skip
    on: Weights = {"Chest": 1.0}
    for sign in (1, -1):
        root = Vector((sign * half * 0.70, bones["Chest"][2][1] * 0.72, h * 0.98))
        tip = root + Vector((sign * 0.42, 0.10, 0.62)) * h
        line(b, [root, root.lerp(tip, 0.55) + Vector((sign * 0.05, 0, 0.04)) * h, tip], [h * 0.055, h * 0.040, h * 0.028], bone, on, sides=8)  # fmt: skip
        spike(b, tip, tip + Vector((0, -0.10, 0.10)) * h, h * 0.030, WHITE, on)
        before = None
        ends = [tip + Vector((sign * x, y, z)) * h for x, y, z in ((0.62, 0.30, -0.12), (0.46, 0.52, -0.46), (0.16, 0.66, -0.66))]  # fmt: skip
        ends.append(root + Vector((sign * 0.02, 0.55, -0.04)) * h)
        for end in ends:
            start = tip if end is not ends[-1] else root
            line(b, [start, start.lerp(end, 0.5) + Vector((0, 0, 0.03 * h)), end], [h * 0.026, h * 0.020, h * 0.006], bone, on)  # fmt: skip
            if before is not None:
                _web(b, tip, before, end, skin, on, h)
            before = end
        _web(b, tip, ends[-1], root, skin, on, h)


def _web(b: Builder, tip: Vector, one: Vector, two: Vector, color: Any, weights: Weights, h: float) -> None:  # fmt: skip
    middle = one.lerp(two, 0.5).lerp(tip, 0.16)
    thick = (one - tip).cross(two - tip).normalized() * h * 0.006
    rows = [[b.bm.verts.new(p + shift) for p in (tip, one, middle, two)] for shift in (thick, -thick)]  # fmt: skip
    faces = []
    for a, c in ((1, 2), (2, 3)):
        faces += [b.bm.faces.new((rows[0][0], rows[0][a], rows[0][c])), b.bm.faces.new((rows[1][0], rows[1][c], rows[1][a]))]  # fmt: skip
    for i in range(4):
        j = (i + 1) % 4
        faces.append(b.bm.faces.new((rows[0][i], rows[1][i], rows[1][j], rows[0][j])))
    for row in rows:
        for vert in row:
            b.weigh(vert, weights)
    b.paint(faces, color, False)


def _pattern(b: Builder, kind: str, h: float, deep: float, half: float, length: float, color: Any) -> None:  # fmt: skip
    """Flat patches that lie on the back and the sides."""
    if kind == "spots":
        places = [(y, turn, 0.055) for y in (-0.36, -0.22, -0.08, 0.06, 0.20, 0.34) for turn in (28, 62)]  # fmt: skip
    else:
        places = [(-0.30, 38, 0.30), (0.02, 70, 0.34), (0.36, 30, 0.28), (0.30, 82, 0.24), (-0.05, 12, 0.24)]  # fmt: skip
    for index, (y, turn, size) in enumerate(places):
        for sign in (1, -1):
            if kind == "patches" and (index + (sign > 0)) % 2:
                continue
            a = math.radians(90 - turn)
            shift = (index % 3 - 1) * 0.03 * length if kind == "spots" else 0
            place = Vector((sign * math.cos(a) * half * 0.99, y * length + shift, h * 0.785 + math.sin(a) * deep * 1.04))  # fmt: skip
            out = Vector((sign * math.cos(a), 0, math.sin(a)))
            wide = size * half * (1.0 if kind == "spots" else 1.6)
            made = b.ball((0, 0, 0), (1, 1, 1), color, detail=2, rough=0.0 if kind == "spots" else 0.25, seed=index)  # fmt: skip
            side = Vector((0, 1, 0))
            other = out.cross(side)
            for vert in made:
                co = vert.co.copy()
                vert.co = place + out * co.x * half * 0.05 + side * co.y * wide * 1.15 + other * co.z * wide  # fmt: skip
                b.weigh(vert, {"Chest": 1.0} if y < -0.2 else {"Spine": 1.0} if y < 0.2 else {"Hips": 1.0})  # fmt: skip
