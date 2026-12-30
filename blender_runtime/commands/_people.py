"""Bodies of the ready-made people: trunk, limbs, clothes, and what they carry."""

from __future__ import annotations

import itertools
import math
from typing import Any

from mathutils import Matrix, Vector

from blender_runtime.commands import _skeletons
from blender_runtime.commands._faces import (
    GOLD,
    INK,
    LEATHER,
    WHITE,
    WOOD,
    Body,
    dress_head,
    line,
    placed,
    spike,
)
from blender_runtime.commands._r15 import IN_HAND, item_frame
from blender_runtime.commands._shapes import Builder, Weights, shade

SIDES = _skeletons.SIDES
# Height in body heights, half width and half depth in ``r``.
TRUNK = (
    (0.470, 1.12, 0.76), (0.490, 1.30, 0.84), (0.535, 1.24, 0.90), (0.575, 1.02, 0.82), (0.630, 0.98, 0.78),
    (0.665, 1.08, 0.84), (0.725, 1.34, 0.90), (0.760, 1.22, 0.80), (0.785, 0.55, 0.52),
)  # fmt: skip
CARRIES = (  # height, bone below, bone above: the skin changes hands softly between them
    (0.555, 0.595, "Hips", "Spine"),
    (0.645, 0.685, "Spine", "Chest"),
    (0.770, 0.800, "Chest", "Neck"),
)
SLEEVES = {"bare": 0, "tshirt": 1, "overalls": 1, "tunic": 1, "armor": 2}  # others: long
SHORT_LEGS = {"bare", "tunic", "dress"}


def mix(a: str, b: str, part: float) -> Weights:
    return {a: 1 - part, b: part}


def trunk_weights(z: float) -> Weights:
    for low, high, below, above in CARRIES:
        if z < low:
            return {below: 1.0}
        if z <= high:
            return mix(below, above, (z - low) / (high - low))
    return {"Neck": 1.0}


def _wide(o: Body, z: float) -> tuple[float, float]:
    if o.p["style"] == "brick":
        return 1.28 * o.r, 0.72 * o.r
    for (z0, x0, y0), (z1, x1, y1) in itertools.pairwise(TRUNK):
        if z <= z1:
            part = max(0.0, (z - z0) / (z1 - z0))
            return (x0 + (x1 - x0) * part) * o.r, (y0 + (y1 - y0) * part) * o.r
    return TRUNK[-1][1] * o.r, TRUNK[-1][2] * o.r


def _tube(o: Body, rings: list[tuple[Any, float, float, Weights | None]], color: Any, *,
          up: Any = (0, 1, 0), **look: Any) -> Any:  # fmt: skip
    """A tube in the character's style: round, with eight sides, or square."""
    if o.p["style"] == "brick":
        root = math.sqrt(2)
        rings = [(p, x * root, y * root, w) for p, x, y, w in rings]
        return o.b.tube(rings, color, sides=4, up=up, smooth=False, turn=math.pi / 4, **look)
    return o.b.tube(rings, color, sides=o.sides, up=up, **look)


def trunk(o: Body, low: float, high: float, color: Any, grow: float = 1.0, **look: Any) -> None:
    """The trunk, or a layer over it, between two heights."""
    inside = [z for z, _, _ in TRUNK if low + 0.004 < z < high - 0.004]
    rings = []
    for z in (low, *inside, high):
        wide, deep = _wide(o, z)
        rings.append((Vector((0, 0, z * o.h)), wide * grow, deep * grow, trunk_weights(z)))
    _tube(o, rings, color, **look)


def front(o: Body, x: float, z: float, out: float = 0.0) -> Vector:
    """A point on the chest: ``x`` from -1 to 1, ``z`` in body heights."""
    wide, deep = _wide(o, z)
    y = 1.0 if o.p["style"] == "brick" else math.sqrt(max(0.0, 1 - x * x))
    return Vector((x * wide, -(y * deep) - out * o.h, z * o.h))


def limb(o: Body, chain: list[str], sizes: list[float], colors: list[Any], grow: float = 1.0) -> None:  # fmt: skip
    """One tube along ``chain``: ``sizes`` are the radii at every joint, ``colors`` one per bone. It
    bends softly at the joints, and nothing is hidden inside them."""
    rings: list[tuple[Any, float, float, Weights | None]] = []
    starts = []  # of each bone: the ring at which its colour begins
    for index, name in enumerate(chain):
        head, tail = Vector(o.bones[name][1]), Vector(o.bones[name][2])
        before = chain[index - 1] if index else None
        after = chain[index + 1] if index + 1 < len(chain) else None
        low, high = sizes[index], sizes[index + 1]
        starts.append(max(len(rings) - 1, 0))
        for part in (0.0, 0.12, 0.5, 0.88, 1.0):
            if part == 0.0 and before:
                continue  # the ring of the joint is there already
            size = (low + (high - low) * part) * grow
            weights: Weights = {name: 1.0}
            if part == 0.12 and before:
                weights = mix(before, name, 0.8)
            elif part == 0.88 and after:
                weights = mix(name, after, 0.2)
            elif part == 1.0 and after:
                weights = mix(name, after, 0.5)
            rings.append((head.lerp(tail, part), size, size, weights))
    verts = _tube(o, rings, colors[0])
    per = len(verts) // len(rings)
    smooth = o.p["style"] != "brick"
    for color, start in zip(colors[1:], starts[1:], strict=True):
        rest = set(verts[start * per :])
        o.b.paint({f for v in rest for f in v.link_faces if all(c in rest for c in f.verts)}, color, smooth)  # fmt: skip


def _lower_leg(o: Body, shin: str, color: Any) -> None:
    """Knee to ankle alone, for legs whose upper part is under a long skirt."""
    leg = o.leg
    if o.p["style"] != "brick":
        o.b.ball(o.bones[shin][1], (leg * 0.80,) * 3, color, weights={shin: 1.0})
    cuff(o, shin, 0.0, 1.0, leg * 0.80, color, 0.90)


def cuff(o: Body, bone: str, low: float, high: float, size: float, color: Any, flare: float = 1.0, **look: Any) -> None:  # fmt: skip
    """A sleeve around part of one bone."""
    head, tail = Vector(o.bones[bone][1]), Vector(o.bones[bone][2])
    _tube(o, [(head.lerp(tail, p), size * f, size * f, {bone: 1.0}) for p, f in ((low, 1.0), (high, flare))], color, **look)  # fmt: skip


def skirt(o: Body, top: float, low: float, wide: float, color: Any, **look: Any) -> None:
    """Cloth from the waist down. It follows the hips above and each leg below."""
    width, deep = _wide(o, top)
    rings = []
    for part in (0.0, 0.15, 0.4, 0.7, 1.0):
        grow = 1.04 + (wide - 1.04) * part**0.8
        z = (top + (low - top) * part) * o.h
        across, through = width * grow, deep * (grow + 0.12 * part)
        if z < 0.53 * o.h:  # room for the thighs: they never come through the cloth
            across, through = max(across, o.hip + o.leg * 1.22), max(through, o.leg * 1.45)
        rings.append((Vector((0, 0, z)), across, through, None))
    for vert in _tube(o, rings, color, **look):
        part = max(0.0, min(1.0, (top - vert.co.z / o.h) / (top - low)))
        side = max(-1.0, min(1.0, vert.co.x / (o.hip * 1.4)))
        follow = 0.75 * part
        o.b.weigh(vert, {"Hips": 1 - follow, "LeftUpperLeg": follow * (1 + side) / 2,
                         "RightUpperLeg": follow * (1 - side) / 2})  # fmt: skip


def belt(o: Body, z: float = 0.575, color: Any = LEATHER) -> None:
    trunk(o, z - 0.012, z + 0.012, color, 1.09, roughness=0.6)
    o.b.box(front(o, 0, z, 0.008), (0.040 * o.h, 0.012 * o.h, 0.030 * o.h), GOLD, weights=trunk_weights(z), roughness=0.3, metallic=0.9)  # fmt: skip


# --- clothes --------------------------------------------------------------------------------------


def _clothes(o: Body) -> None:
    kind, c, b, h = o.p["outfit"], o.colors, o.b, o.h
    top, bottom, accent, metal = c["top"], c["bottom"], c["accent"], c["metal"]
    steel = {"roughness": 0.3, "metallic": 0.9}
    waist = 0.5755
    if kind == "bare":
        trunk(o, waist, 0.785, c["skin"])
        trunk(o, 0.470, waist, bottom, 1.04)
    elif kind == "jumpsuit":
        trunk(o, 0.470, 0.785, top)
        belt(o)
        line(b, [front(o, 0, z, 0.002) for z in (0.595, 0.665, 0.725, 0.760)], [0.004 * h] * 4, metal, {"Chest": 1.0}, **steel)  # fmt: skip
    else:
        trunk(o, waist, 0.785, top)
        trunk(o, 0.470, waist, bottom, 0.99)
    if kind == "tshirt":
        trunk(o, 0.545, waist + 0.001, top, 1.05)
    elif kind == "hoodie":
        trunk(o, 0.540, 0.600, top, 1.12)
        trunk(o, 0.532, 0.552, shade(top, -0.2), 1.10)
        points = [Vector((x * o.r, y * o.r, z * h)) for x, y, z in ((-0.95, -0.30, 0.775), (-0.85, 0.55, 0.785), (0, 1.02, 0.782), (0.85, 0.55, 0.785), (0.95, -0.30, 0.775))]  # fmt: skip
        line(b, points, [0.020 * h, 0.034 * h, 0.040 * h, 0.034 * h, 0.020 * h], shade(top, -0.08), {"Chest": 1.0}, sides=8, up=(0, 0, 1))  # fmt: skip
        for sign in (1, -1):
            line(b, [front(o, sign * 0.22, 0.765, 0.006), front(o, sign * 0.24, 0.700, 0.004)], [0.005 * h] * 2, WHITE, {"Chest": 1.0})  # fmt: skip
        b.box(front(o, 0, 0.605, 0.001), (0.12 * h, 0.014 * h, 0.045 * h), shade(top, -0.1), weights={"Spine": 1.0}, taper=0.75)  # fmt: skip
    elif kind == "overalls":
        trunk(o, 0.560, 0.625, bottom, 1.05)
        b.box(front(o, 0, 0.665, -0.002), (0.130 * h, 0.022 * h, 0.085 * h), bottom, weights=mix("Spine", "Chest", 0.6))  # fmt: skip
        for sign in (1, -1):
            x = sign * 0.42
            wide = _wide(o, 0.725)[1]
            points = [front(o, x, 0.700, 0.006), front(o, x, 0.755, 0.004), Vector((sign * 0.60 * o.r, 0, 0.792 * h)), Vector((sign * 0.45 * o.r, wide, 0.735 * h)), Vector((sign * 0.25 * o.r, _wide(o, 0.62)[1] * 1.03, 0.620 * h))]  # fmt: skip
            line(b, points, [0.013 * h] * 5, bottom, {"Chest": 1.0}, flat=0.4, up=(1, 0, 0))
            b.ball(front(o, x, 0.695, 0.014), (0.010 * h,) * 3, GOLD, detail=1, weights={"Chest": 1.0}, roughness=0.3)  # fmt: skip
    elif kind == "tunic":
        skirt(o, 0.590, 0.420, 1.42, top)
        skirt(o, 0.436, 0.408, 1.36, accent)
        belt(o)
    elif kind == "dress":
        skirt(o, 0.590, 0.270, 2.05, top)
        skirt(o, 0.292, 0.262, 2.02, accent)
        trunk(o, 0.578, 0.600, accent, 1.06)
        points = [
            front(o, x, 0.762 - 0.012 * (1 - abs(x)), 0.002) for x in (-0.8, -0.4, 0, 0.4, 0.8)
        ]
        line(b, points, [0.008 * h] * 5, accent, {"Chest": 1.0})
    elif kind == "robe":
        skirt(o, 0.600, 0.055, 1.75, top)
        skirt(o, 0.085, 0.045, 1.76, accent)
        belt(o, 0.585, accent)
        line(b, [front(o, 0, z, 0.003) for z in (0.610, 0.665, 0.725, 0.765)], [0.012 * h] * 4, accent, {"Chest": 1.0}, flat=0.5)  # fmt: skip
    elif kind == "suit":
        trunk(o, 0.520, 0.600, top, 1.07)
        for index, z in enumerate((0.640, 0.680, 0.720, 0.750)):
            b.box(front(o, 0, z, -0.004), ((0.016 + index * 0.012) * h, 0.018 * h, 0.044 * h), WHITE, weights={"Chest": 1.0})  # fmt: skip
        line(b, [front(o, 0, 0.758, 0.008), front(o, 0, 0.720, 0.010), front(o, 0, 0.650, 0.010), front(o, 0, 0.630, 0.008)], [0.010 * h, 0.009 * h, 0.014 * h, 0.002 * h], accent, {"Chest": 1.0}, flat=0.5)  # fmt: skip
        for sign in (1, -1):
            line(b, [front(o, sign * 0.36, 0.766, 0.004), front(o, sign * 0.34, 0.715, 0.008), front(o, sign * 0.06, 0.625, 0.008)], [0.012 * h, 0.017 * h, 0.004 * h], shade(top, -0.3), {"Chest": 1.0}, flat=0.4)  # fmt: skip
    elif kind == "jacket":
        trunk(o, 0.535, 0.772, accent, 1.09)
        for index, z in enumerate((0.560, 0.610, 0.665, 0.715, 0.752)):  # the shirt shows
            b.box(front(o, 0, z, 0.004), ((0.050 + index * 0.004) * h, 0.022 * h, 0.060 * h), top, weights=trunk_weights(z))  # fmt: skip
        for sign in (1, -1):
            line(b, [front(o, sign * 0.52, 0.775, 0.010), front(o, sign * 0.42, 0.715, 0.018), front(o, sign * 0.36, 0.650, 0.014)], [0.016 * h, 0.020 * h, 0.004 * h], shade(accent, -0.25), {"Chest": 1.0}, flat=0.4)  # fmt: skip
        belt(o, 0.560)
    elif kind == "armor":
        trunk(o, 0.600, 0.775, metal, 1.13, **steel)
        trunk(o, 0.700, 0.712, GOLD, 1.16, roughness=0.3, metallic=0.9)
        skirt(o, 0.600, 0.455, 1.36, shade(metal, -0.25), **steel)
        belt(o, 0.594)
        b.ball(front(o, 0, 0.740, 0.012), (0.018 * h, 0.010 * h, 0.022 * h), accent, weights={"Chest": 1.0}, roughness=0.15)  # fmt: skip
    if kind in ("tunic", "tshirt", "hoodie") and o.p["emblem"]:
        b.box(front(o, 0, 0.700, 0.002), (0.050 * h, 0.012 * h, 0.050 * h), accent, turn=Matrix.Rotation(math.radians(45), 3, "Y"), weights={"Chest": 1.0})  # fmt: skip


def _limbs(o: Body) -> None:
    kind, c, b, h = o.p["outfit"], o.colors, o.b, o.h
    arm, leg, blocky = o.arm, o.leg, o.blocky
    steel = {"roughness": 0.3, "metallic": 0.9}
    cloth = c["accent"] if kind == "jacket" else c["top"]
    sleeves = SLEEVES.get(kind, 2)
    trousers = c["top"] if kind == "jumpsuit" else c["bottom"]
    for side, sign in SIDES:
        upper, lower, at_hand = f"{side}UpperArm", f"{side}LowerArm", {f"{side}Hand": 1.0}
        paint = [cloth if sleeves > 0 else c["skin"], cloth if sleeves > 1 else c["skin"]]
        limb(o, [upper, lower], [arm * 1.25, arm, arm * 0.8], paint)
        shoulder = Vector(o.bones[upper][1])
        on_shoulder = mix("Chest", upper, 0.6)
        if o.p["style"] == "brick":
            b.box(shoulder, (arm * 2.3, arm * 2.3, arm * 2.3), paint[0], weights=on_shoulder)
        else:
            b.ball(shoulder, (arm * 1.32,) * 3, paint[0], weights=on_shoulder)
        if sleeves == 1:
            cuff(o, upper, 0.72, 0.99, arm * 1.22, cloth, 1.08)
        elif sleeves == 2 and kind != "armor":
            cuff(o, lower, 0.62 if kind == "robe" else 0.80, 1.0, arm * 1.02, shade(cloth, -0.12) if kind != "robe" else cloth, 1.7 if kind == "robe" else 1.06)  # fmt: skip
        if kind == "armor":
            top = shoulder + Vector((sign * arm * 0.35, 0, arm * 0.35))
            b.ball(top, (arm * 1.9, arm * 1.9, arm * 1.45), c["metal"], detail=3, weights=on_shoulder, **steel)  # fmt: skip
            cuff(o, lower, 0.30, 1.0, arm * 1.12, c["metal"], 1.32, **steel)
        # hands
        hand = Vector(o.bones[f"{side}Hand"][1]).lerp(Vector(o.bones[f"{side}Hand"][2]), 0.45)
        glove = c["metal"] if kind == "armor" else c["accent"] if kind == "jumpsuit" else c["skin"]
        look = steel if kind == "armor" else {}
        if o.p["style"] == "brick":
            b.box(hand, (arm * 1.9,) * 3, glove, weights=at_hand, **look)
        else:
            b.ball(hand, (arm * 1.25, arm * 1.05, arm * 1.45), glove, detail=1 if blocky else 2, weights=at_hand, **look)  # fmt: skip
            thumb = hand + Vector((-sign * arm * 0.5, -arm * 1.0, arm * 0.35))
            b.ball(thumb, (arm * 0.42, arm * 0.62, arm * 0.42), glove, detail=1, weights=at_hand, **look)  # fmt: skip
        # legs
        thigh, shin, foot = f"{side}UpperLeg", f"{side}LowerLeg", {f"{side}Foot": 1.0}
        bare = kind in SHORT_LEGS and o.p["boots"] is False
        below = c["skin"] if bare else trousers
        # The thighs under a long skirt are not made: they would come through the cloth.
        hidden = kind in ("robe", "dress")
        above = trousers if kind != "dress" else below
        if hidden:
            _lower_leg(o, shin, c["top"] if kind == "robe" else below)
        else:
            limb(o, [thigh, shin], [leg * 1.04, leg * 0.88, leg * 0.72], [above, below])
        if not hidden and o.p["style"] != "brick":  # a round hip, where the thigh meets the trunk
            b.ball(o.bones[thigh][1], (leg * 1.05,) * 3, above, weights=mix("Hips", thigh, 0.5))
        if bare and kind != "dress":
            cuff(o, thigh, 0.66, 1.0, leg * 1.04, trousers, 1.06)
        elif not bare:
            cuff(o, shin, 0.80, 1.0, leg * 0.86, shade(trousers, -0.12), 1.05)
        boots, shoes = o.p["boots"], c["metal"] if kind == "armor" else c["shoes"]
        if boots:
            cuff(o, shin, 0.38, 1.0, leg * 0.98, shoes, 0.96, **look)
            cuff(o, shin, 0.34, 0.48, leg * 1.10, shade(shoes, 0.12), 1.0, **look)
        x = sign * o.hip
        if blocky:
            b.box((x, -h * 0.026, h * 0.026), (leg * 2.0, h * 0.135, h * 0.052), shoes, weights=foot, taper=1.0 if o.p["style"] == "brick" else 0.86, **look)  # fmt: skip
        else:
            b.ball((x, -h * 0.026, h * 0.030), (leg * 1.02, h * 0.074, h * 0.034), shoes, weights=foot, **look)  # fmt: skip
            b.box((x, -h * 0.026, h * 0.006), (leg * 1.45, h * 0.105, h * 0.012), shade(c["shoes"], -0.4), weights=foot)  # fmt: skip


# --- on the back, a tail, in the hands -----------------------------------------------------------


def _back(o: Body) -> None:
    kind, c, b, h = o.p["back"], o.colors, o.b, o.h
    deep = _wide(o, 0.70)[1] * (1.2 if o.p["outfit"] in ("armor", "jacket") else 1.0)
    chest: Weights = {"Chest": 1.0}
    if kind == "cape":
        rings = []
        for z, y, wide, weights in ((0.775, 0.90, 0.080, chest), (0.720, 1.12, 0.108, chest),
                                    (0.600, 1.35, 0.122, mix("Chest", "Hips", 0.5)), (0.400, 1.75, 0.142, {"Hips": 1.0}),
                                    (0.150, 2.25, 0.168, {"Hips": 1.0})):  # fmt: skip
            rings.append((Vector((0, y * deep, z * h)), wide * h, 0.009 * h, weights))
        cloth = b.tube(rings, c["accent"], sides=16, up=(0, 1, 0))
        for vert in cloth:  # it hangs around the body, with folds below
            x = vert.co.x / (0.15 * h)
            low = max(0.0, 0.72 - vert.co.z / h)
            vert.co.y -= x * x * 0.030 * h - math.cos(x * 7) * 0.020 * h * low
        points = [Vector((x * o.r, y * deep, 0.778 * h)) for x, y in ((-1.10, 0.75), (-0.80, -0.55), (0, -1.10), (0.80, -0.55), (1.10, 0.75))]  # fmt: skip
        line(b, points, [0.013 * h, 0.017 * h, 0.017 * h, 0.017 * h, 0.013 * h], shade(c["accent"], -0.2), chest, up=(0, 0, 1))  # fmt: skip
        b.ball(Vector((0, -1.18 * deep, 0.778 * h)), (0.017 * h,) * 3, GOLD, weights=chest, roughness=0.3, metallic=0.9)  # fmt: skip
    elif kind == "backpack":
        middle = Vector((0, deep + 0.045 * h, 0.680 * h))
        b.box(middle, (0.165 * h, 0.090 * h, 0.165 * h), c["accent"], weights=chest, taper=0.86)
        b.box(middle + Vector((0, 0.052, -0.030)) * h, (0.115 * h, 0.030 * h, 0.075 * h), shade(c["accent"], -0.2), weights=chest)  # fmt: skip
        b.box(middle + Vector((0, 0.002, 0.082)) * h, (0.150 * h, 0.096 * h, 0.022 * h), shade(c["accent"], -0.2), weights=chest)  # fmt: skip
        for sign in (1, -1):
            points = [Vector((sign * 0.62 * o.r, deep, 0.745 * h)), Vector((sign * 0.70 * o.r, 0, 0.792 * h)), front(o, sign * 0.55, 0.735, 0.006), front(o, sign * 0.62, 0.660, 0.006), Vector((sign * _wide(o, 0.62)[0] * 1.02, 0.2 * deep, 0.620 * h))]  # fmt: skip
            line(b, points, [0.013 * h] * 5, shade(c["accent"], -0.3), chest, flat=0.5, up=(1, 0, 0))  # fmt: skip
    elif kind in ("bat_wings", "feather_wings"):
        for sign in (1, -1):
            root = Vector((sign * 0.030 * h, deep * 0.95, 0.735 * h))
            if kind == "bat_wings":
                tip = root + Vector((sign * 0.20, 0.07, 0.17)) * h
                line(b, [root, root.lerp(tip, 0.5) + Vector((0, 0, 0.02 * h)), tip], [0.015 * h, 0.012 * h, 0.009 * h], c["accent"], chest)  # fmt: skip
                before = None
                for far, low in ((0.44, 0.06), (0.40, -0.14), (0.28, -0.26), (0.12, -0.27)):
                    end = root + Vector((sign * far, 0.10, low)) * h
                    line(b, [tip, tip.lerp(end, 0.5) + Vector((sign * 0.015, 0, 0.02)) * h, end], [0.008 * h, 0.006 * h, 0.002 * h], c["accent"], chest)  # fmt: skip
                    if before is not None:
                        _sail(o, tip, before, end, shade(c["accent"], 0.18), chest)
                    before = end
                _sail(o, tip, before, root - Vector((0, 0, 0.10 * h)), shade(c["accent"], 0.18), chest)  # fmt: skip
            else:
                for row, (count, long, shift) in enumerate(((7, 0.36, 0.0), (6, 0.24, 0.012), (5, 0.14, 0.024))):  # fmt: skip
                    for index in range(count):
                        turn = math.radians(62 - index * (118 / count))
                        start = root + Vector((sign * (0.02 + index * 0.012), -shift, 0.03 - index * 0.012)) * h  # fmt: skip
                        end = start + Vector((sign * math.cos(turn) * long, 0.05 + 0.02 * row, math.sin(turn) * long)) * h  # fmt: skip
                        line(b, [start, start.lerp(end, 0.6), end], [0.020 * h, 0.028 * h, 0.006 * h], shade(WHITE, -0.03 * row), chest, flat=0.25)  # fmt: skip
    elif kind == "jetpack":
        for sign in (1, -1):
            foot = Vector((sign * 0.042 * h, deep + 0.040 * h, 0.600 * h))
            _pipe(b, foot, (0.022, 0.036, 0.036, 0.014), (0.0, 0.020, 0.150, 0.185), h, c["metal"], chest, roughness=0.35, metallic=0.8)  # fmt: skip
            _pipe(b, foot - Vector((0, 0, 0.035 * h)), (0.030, 0.018), (0.0, 0.036), h, INK, chest)
            b.ball(foot + Vector((0, 0.034 * h, 0.10 * h)), (0.010 * h,) * 3, c["accent"], weights=chest)  # fmt: skip


def _pipe(b: Builder, foot: Vector, sizes: Any, heights: Any, h: float, color: Any, weights: Weights, **look: Any) -> None:  # fmt: skip
    b.tube([(foot + Vector((0, 0, z * h)), s * h, s * h, weights) for s, z in zip(sizes, heights, strict=True)], color, sides=14, **look)  # fmt: skip


def _sail(o: Body, tip: Vector, one: Vector, two: Vector, color: Any, weights: Weights) -> None:
    """The skin between two fingers of a wing: a thin wedge whose lower edge is drawn in."""
    middle = one.lerp(two, 0.5).lerp(tip, 0.22)
    thick = Vector((0, 0.003 * o.h, 0))
    verts = []
    for shift in (thick, -thick):
        verts.append([o.b.bm.verts.new(p + shift) for p in (tip, one, middle, two)])
    faces = [o.b.bm.faces.new(verts[0]), o.b.bm.faces.new(tuple(reversed(verts[1])))]
    for i in range(4):
        j = (i + 1) % 4
        faces.append(o.b.bm.faces.new((verts[0][i], verts[1][i], verts[1][j], verts[0][j])))
    for vert in (*verts[0], *verts[1]):
        o.b.weigh(vert, weights)
    o.b.paint(faces, color, False)


def _tail(o: Body) -> None:
    kind, c, b, h = o.p["tail"], o.colors, o.b, o.h
    root = Vector((0, _wide(o, 0.51)[1] * 0.9, 0.510 * h))
    on: Weights = {"Hips": 1.0}

    def to(*points: tuple[float, float]) -> list[Vector]:
        return [root + Vector((0, y * h, z * h)) for y, z in points]

    if kind == "cat":
        line(b, to((0, 0), (0.10, -0.03), (0.19, 0.04), (0.21, 0.17), (0.17, 0.27)), [0.020 * h] * 4 + [0.014 * h], c["hair"], on, sides=8, up=(1, 0, 0))  # fmt: skip
    elif kind == "fox":
        points = to((0, 0), (0.08, -0.04), (0.18, 0.00), (0.25, 0.10), (0.27, 0.18))
        line(b, points, [0.018 * h, 0.045 * h, 0.068 * h, 0.058 * h, 0.034 * h], c["hair"], on, sides=10, up=(1, 0, 0))  # fmt: skip
        line(b, to((0.267, 0.165), (0.268, 0.20), (0.250, 0.27)), [0.040 * h, 0.034 * h, 0.003 * h], WHITE, on, sides=10, up=(1, 0, 0))  # fmt: skip
    elif kind == "devil":
        points = to((0, 0), (0.12, -0.10), (0.24, -0.06), (0.28, 0.07), (0.25, 0.16))
        line(b, points, [0.012 * h, 0.011 * h, 0.010 * h, 0.009 * h, 0.008 * h], c["skin"], on, up=(1, 0, 0))  # fmt: skip
        line(b, to((0.252, 0.15), (0.245, 0.175), (0.215, 0.235)), [0.004 * h, 0.034 * h, 0.002 * h], c["skin"], on, flat=0.35, up=(0, 1, 0))  # fmt: skip
    elif kind == "lizard":
        points = to((-0.02, 0), (0.12, -0.16), (0.28, -0.31), (0.46, -0.40), (0.62, -0.42))
        line(b, points, [0.060 * h, 0.052 * h, 0.038 * h, 0.022 * h, 0.004 * h], c["skin"], on, sides=10, up=(1, 0, 0))  # fmt: skip
        for (y, z), high in (((0.05, -0.02), 0.040), ((0.14, -0.13), 0.036), ((0.24, -0.23), 0.030), ((0.35, -0.31), 0.022)):  # fmt: skip
            start = root + Vector((0, y * h, z * h))
            spike(b, start, start + Vector((0, high * 0.8, high)) * h, 0.018 * h, c["accent"], on, flat=0.5)  # fmt: skip
    elif kind == "bunny":
        b.ball(root + Vector((0, 0.030, 0.012)) * h, (0.040 * h,) * 3, WHITE, rough=0.12, detail=3, weights=on)  # fmt: skip


def _item(b: Builder, kind: str, color: Any, metal: Any) -> None:
    """Upright around the origin, which is where the hand holds it. Sizes for a person of 1.8 m."""
    steel = {"roughness": 0.25, "metallic": 1.0}
    gold = {"roughness": 0.3, "metallic": 0.95}

    def rod(low: float, high: float, wide: float, paint: Any, top: float | None = None, **look: Any) -> None:  # fmt: skip
        b.tube([(Vector((0, 0, z)), s, s, None) for z, s in ((low, wide), (high, top or wide))], paint, sides=10, **look)  # fmt: skip

    if kind == "sword":
        rod(-0.09, 0.09, 0.018, LEATHER)
        b.ball((0, 0, -0.11), (0.03,) * 3, GOLD, **gold)
        line(b, [(0, y, 0.10 - abs(y) * 0.12) for y in (-0.13, 0, 0.13)], [0.014, 0.024, 0.014], GOLD, up=(1, 0, 0), sides=8, **gold)  # fmt: skip
        b.tube([(Vector((0, 0, z)), x, y, None) for z, x, y in ((0.10, 0.010, 0.040), (0.62, 0.008, 0.034), (0.76, 0.001, 0.002))], metal, sides=4, smooth=False, **steel)  # fmt: skip
    elif kind == "katana":
        rod(-0.13, 0.12, 0.015, INK)
        b.ball((0, 0, 0.125), (0.040, 0.040, 0.007), GOLD, **gold)
        line(b, [(0, 0, 0.13), (0, 0.015, 0.45), (0, 0.06, 0.80), (0, 0.10, 0.90)], [0.022, 0.021, 0.018, 0.002], metal, flat=0.25, up=(1, 0, 0), sides=6, **steel)  # fmt: skip
    elif kind == "greatsword":
        rod(-0.20, 0.14, 0.017, LEATHER)
        b.ball((0, 0, -0.22), (0.032,) * 3, metal, **steel)
        line(b, [(0, y, 0.15 - abs(y) * 0.18) for y in (-0.19, 0, 0.19)], [0.013, 0.030, 0.013], shade(metal, -0.35), up=(1, 0, 0), sides=8, **steel)  # fmt: skip
        b.tube([(Vector((0, 0, z)), x, y, None) for z, x, y in ((0.15, 0.014, 0.050), (0.26, 0.013, 0.074), (0.98, 0.011, 0.066), (1.18, 0.001, 0.003))], metal, sides=4, smooth=False, **steel)  # fmt: skip
        b.box((0, 0, 0.52), (0.026, 0.028, 0.56), color)
    elif kind == "pistol":  # it points along -y: the barrel is where a blade has its edge
        b.box((0, 0.012, 0.0), (0.030, 0.050, 0.125), LEATHER)
        b.box((0, -0.055, 0.086), (0.032, 0.215, 0.050), metal, **steel)
        b.box((0, -0.050, 0.055), (0.028, 0.170, 0.020), INK)
        b.tube([(Vector((0, y, 0.090)), 0.010, 0.010, None) for y in (-0.155, -0.180)], INK, sides=8, up=(0, 0, 1))  # fmt: skip
        line(b, [(0, -0.035, 0.045), (0, -0.075, 0.020), (0, -0.080, 0.045)], [0.004] * 3, INK, up=(1, 0, 0))  # fmt: skip
        b.box((0, -0.150, 0.115), (0.006, 0.012, 0.010), color)
    elif kind == "dagger":
        rod(-0.06, 0.06, 0.016, LEATHER)
        b.box((0, 0, 0.068), (0.024, 0.11, 0.018), GOLD, **gold)
        b.tube([(Vector((0, 0, z)), x, y, None) for z, x, y in ((0.07, 0.008, 0.026), (0.24, 0.007, 0.020), (0.31, 0.001, 0.001))], metal, sides=4, smooth=False, **steel)  # fmt: skip
    elif kind == "axe":
        rod(-0.30, 0.50, 0.018, WOOD)
        b.tube([(Vector((0, y, 0.40)), 0.010 if y < -0.05 else 0.026, z, None) for y, z in ((-0.20, 0.135), (-0.17, 0.125), (-0.04, 0.050), (0.05, 0.050))], metal, sides=4, smooth=False, up=(0, 0, 1), **steel)  # fmt: skip
    elif kind == "hammer":
        rod(-0.32, 0.46, 0.019, WOOD)
        b.box((0, 0, 0.46), (0.13, 0.26, 0.13), metal, **steel)
        for y in (-0.10, 0.10):
            b.box((0, y, 0.46), (0.145, 0.03, 0.145), shade(metal, -0.3), **steel)
    elif kind == "staff":
        rod(-0.55, 0.80, 0.017, WOOD, 0.021)
        for index in range(4):
            turn = math.pi / 2 * index
            x, y = math.cos(turn), math.sin(turn)
            line(b, [(x * 0.015, y * 0.015, 0.78), (x * 0.062, y * 0.062, 0.86), (x * 0.030, y * 0.030, 0.98)], [0.016, 0.013, 0.003], WOOD, up=(x, y, 0.1))  # fmt: skip
        b.ball((0, 0, 0.89), (0.052, 0.052, 0.062), color, detail=2, smooth=False, roughness=0.1)
    elif kind == "spear":
        rod(-0.55, 1.00, 0.015, WOOD)
        b.tube([(Vector((0, 0, z)), x, y, None) for z, x, y in ((0.98, 0.012, 0.016), (1.06, 0.010, 0.045), (1.25, 0.001, 0.001))], metal, sides=4, smooth=False, **steel)  # fmt: skip
        line(b, [(0, 0, 0.96), (0, 0.03, 0.90), (0, 0.04, 0.80)], [0.022, 0.026, 0.003], color)
    elif kind == "wand":
        rod(-0.05, 0.28, 0.010, WOOD, 0.006)
        for index in range(5):
            turn = 2 * math.pi * index / 5
            tip = (0, math.sin(turn) * 0.065, 0.31 + math.cos(turn) * 0.065)
            spike(b, (0, 0, 0.31), tip, 0.026, color, None, flat=0.5)
    elif kind == "torch":
        rod(-0.16, 0.24, 0.017, WOOD, 0.026)
        rod(0.21, 0.28, 0.036, INK)
        for size, paint in ((1.0, (0.95, 0.28, 0.03, 1)), (0.6, (1.0, 0.72, 0.15, 1))):
            b.tube([(Vector((0, -0.02 * (1 - size), z)), s * size, s * size, None) for z, s in ((0.27, 0.03), (0.34, 0.060), (0.42, 0.036), (0.40 + 0.12 * size, 0.002))], paint, sides=8, smooth=False)  # fmt: skip
    elif kind == "book":
        b.box((0, 0, 0.06), (0.050, 0.20, 0.27), color)
        b.box((0, -0.006, 0.06), (0.036, 0.20, 0.25), WHITE)
        for sign in (1, -1):
            b.box((sign * 0.026, 0, 0.06), (0.004, 0.08, 0.10), GOLD, **gold)
    elif kind == "pickaxe":
        rod(-0.32, 0.44, 0.018, WOOD)
        line(b, [(0, y, z) for y, z in ((-0.24, 0.33), (-0.12, 0.43), (0, 0.45), (0.12, 0.43), (0.24, 0.33))], [0.003, 0.022, 0.030, 0.022, 0.003], metal, up=(1, 0, 0), **steel)  # fmt: skip
    elif kind == "shield":  # round, faces +X
        for x, size, paint in ((0.0, 0.27, metal), (0.020, 0.235, color)):
            b.tube([(Vector((x + d, 0, 0)), size * s, size * s, None) for d, s in ((-0.014, 0.97), (0.0, 1.0), (0.022, 0.88), (0.040, 0.45))], paint, sides=20, up=(0, 0, 1), **(steel if paint is metal else {}))  # fmt: skip
        b.ball((0.055, 0, 0), (0.045, 0.070, 0.070), GOLD, **gold)
    elif kind == "lantern":
        line(b, [(0, 0, 0.0), (0, 0, -0.07)], [0.006, 0.006], INK)
        b.tube([(Vector((0, 0, z)), s, s, None) for z, s in ((-0.07, 0.015), (-0.10, 0.055))], INK, sides=8, smooth=False)  # fmt: skip
        b.tube([(Vector((0, 0, z)), 0.045, 0.045, None) for z in (-0.10, -0.21)], (1.0, 0.75, 0.25, 1), sides=8, smooth=False, roughness=0.1)  # fmt: skip
        b.tube([(Vector((0, 0, z)), 0.056, 0.056, None) for z in (-0.21, -0.24)], INK, sides=8, smooth=False)  # fmt: skip


LEAN = {"sword": 0.55, "katana": 0.55, "greatsword": 0.55, "pistol": 0.10, "dagger": 0.35, "axe": 0.7, "hammer": 0.7, "pickaxe": 0.7,
        "staff": 0.20, "spear": 0.20, "wand": 0.6, "torch": 0.35, "book": 0.2}  # fmt: skip


def _hands(o: Body) -> None:
    size = o.h / 1.8
    for side, sign in SIDES:
        kind = o.p["left_hand" if side == "Left" else "right_hand"]
        if kind == "none":
            continue
        head, tail = Vector(o.bones[f"{side}Hand"][1]), Vector(o.bones[f"{side}Hand"][2])
        along = (tail - head).normalized()  # down when the arm hangs
        ahead = Vector((0, -1, 0))
        color = o.colors["accent"]
        if kind == "shield":
            lower = o.bones[f"{side}LowerArm"]
            out = ahead.cross(along) * sign
            out = out if out.x * sign > 0 else -out
            out = (out + ahead * 0.35).normalized()
            up = (-along - out * out.dot(-along)).normalized()
            place, bone = Vector(lower[1]).lerp(Vector(lower[2]), 0.62) + out * o.arm * 1.5, f"{side}LowerArm"  # fmt: skip
            turn = Matrix((out, up.cross(out), up)).transposed()
        else:
            place, bone = head.lerp(tail, IN_HAND), f"{side}Item"
            if kind == "lantern":
                up = -along
            else:
                up = (ahead * LEAN[kind] - along * (1 - LEAN[kind])).normalized()
            if kind in ("staff", "spear"):  # long ones pass in front of the arm, not through it
                place = place + ahead * o.arm * 1.15
            turn = item_frame(up)
            o.bones[bone] = (f"{side}Hand", place, place + up * 0.06 * o.h)
        matrix = Matrix.Translation(place) @ turn.to_4x4() @ Matrix.Scale(size, 4)
        with placed(o.b, matrix, {bone: 1.0}):
            _item(o.b, kind, color, o.colors["metal"])


def person(b: Builder, p: dict[str, Any]) -> _skeletons.Bones:
    height, build = p["height"], p["build"]
    head = height * 0.19 * p["head_scale"]
    h = (height - head) / 0.81
    wide = 0.8 + 0.4 * build  # 0 slim, 1 broad
    shoulder, hip = h * 0.108 * wide, h * 0.053 * wide
    arm, leg = h * 0.035 * (0.85 + 0.3 * build), h * 0.050 * (0.85 + 0.3 * build)
    if p["style"] == "brick":
        arm, leg, hip = arm * 1.15, leg * 1.02, max(hip, leg * 1.06)
        shoulder = max(shoulder, h * 0.075 * wide * 1.28 + arm * 1.05)
    bones = _skeletons.humanoid(
        height, head=head, shoulder=shoulder, arm=h * 0.40, arm_down_deg=42, hip=hip
    )
    blocky = p["style"] != "rounded"
    middle = Vector((0, 0, h * 0.81 + head * 0.5))
    size = Vector((head * 0.42, head * 0.43, head * 0.52))
    o = Body(b, p, bones, h, head, middle, size, h * 0.075 * wide, arm, leg, hip, shoulder,
             8 if blocky else 14)  # fmt: skip
    _clothes(o)
    neck = o.r * 0.40
    _tube(o, [(Vector((0, 0, h * 0.765)), neck, neck * 1.05, {"Chest": 1.0}),
              (Vector((0, 0, h * 0.79)), neck * 0.95, neck, mix("Chest", "Neck", 0.7)),
              (Vector((0, 0, h * 0.84)), neck * 0.95, neck, mix("Neck", "Head", 0.6))], o.colors["skin"])  # fmt: skip
    if blocky:
        b.box(middle, size * 1.9, o.colors["skin"], weights={"Head": 1.0})
    else:
        b.ball(middle, size, o.colors["skin"], detail=3, weights={"Head": 1.0})
    dress_head(o)
    _limbs(o)
    _back(o)
    _tail(o)
    _hands(o)
    return bones
