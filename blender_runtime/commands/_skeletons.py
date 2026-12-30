"""Skeletons and the poses of the ready-made animations.

Characters stand on the ground, face -Y (Blender's front) and have their left side at +X. Poses are
angles around the character's own axes, in degrees: ``x`` swings forward (positive: the limb goes
to the front), ``y`` lifts sideways, ``z`` turns. They fit every rig made here, however its bones
are rolled.
"""

from __future__ import annotations

import itertools
import math
from typing import Any, Callable

# name -> (parent, head, tail)
Bones = dict[str, tuple[str | None, tuple[float, float, float], tuple[float, float, float]]]
Pose = dict[str, Any]
SIDES = (("Left", 1), ("Right", -1))


def humanoid(
    height: float, *, head: float, shoulder: float, arm: float, arm_down_deg: float, hip: float
) -> Bones:
    """``head`` is the head's own height; ``shoulder`` and ``hip`` are half the width there."""
    h = (height - head) / 0.81  # the height of the same body with a head of ordinary size
    bones: Bones = {
        "Hips": (None, (0, 0, h * 0.50), (0, 0, h * 0.57)),
        "Spine": ("Hips", (0, 0, h * 0.57), (0, 0, h * 0.66)),
        "Chest": ("Spine", (0, 0, h * 0.66), (0, 0, h * 0.77)),
        "Neck": ("Chest", (0, 0, h * 0.77), (0, 0, h * 0.81)),
        "Head": ("Neck", (0, 0, h * 0.81), (0, 0, height)),
    }
    down = math.radians(arm_down_deg)
    for side, sign in SIDES:

        def along(part: float, sign: int = sign) -> tuple[float, float, float]:
            return (sign * (shoulder + math.cos(down) * arm * part), 0.0,
                    h * 0.745 - math.sin(down) * arm * part)  # fmt: skip

        bones[f"{side}UpperArm"] = ("Chest", along(0), along(0.42))
        bones[f"{side}LowerArm"] = (f"{side}UpperArm", along(0.42), along(0.80))
        bones[f"{side}Hand"] = (f"{side}LowerArm", along(0.80), along(1.0))
        x = sign * hip
        bones[f"{side}UpperLeg"] = ("Hips", (x, 0, h * 0.50), (x, 0, h * 0.27))
        bones[f"{side}LowerLeg"] = (f"{side}UpperLeg", (x, 0, h * 0.27), (x, 0, h * 0.05))
        bones[f"{side}Foot"] = (f"{side}LowerLeg", (x, 0, h * 0.05), (x, -h * 0.085, h * 0.015))
    return bones


def quadruped(
    height: float, length: float, half_width: float, *, reach: float = 0.22, lift: float = 0.30
) -> Bones:
    """``height`` is the back's, ``length`` from the chest to the hips.

    ``reach`` (in lengths) and ``lift`` (in heights) say how far the neck goes forward and up.
    """
    h, back, front = height, length * 0.5, -length * 0.5
    nape = (0.0, front - length * reach, h * (0.92 + lift))
    bones: Bones = {
        "Hips": (None, (0, back, h * 0.86), (0, back * 0.4, h * 0.88)),
        "Spine": ("Hips", (0, back * 0.4, h * 0.88), (0, front * 0.4, h * 0.88)),
        "Chest": ("Spine", (0, front * 0.4, h * 0.88), (0, front, h * 0.90)),
        "Neck": ("Chest", (0, front, h * 0.92), nape),
        "Head": ("Neck", nape, (0, nape[1] - length * 0.38, nape[2] - h * 0.02)),
        "Tail1": ("Hips", (0, back, h * 0.92), (0, back + length * 0.22, h * 0.86)),
        "Tail2": ("Tail1", (0, back + length * 0.22, h * 0.86), (0, back + length * 0.44, h * 0.70)),
    }  # fmt: skip
    for end, parent, y in (("Front", "Chest", front * 0.86), ("Back", "Hips", back * 0.86)):
        for side, sign in SIDES:
            x, name = sign * half_width * 0.72, f"{end}{side}"
            bones[f"{name}UpperLeg"] = (parent, (x, y, h * 0.80), (x, y, h * 0.42))
            bones[f"{name}LowerLeg"] = (f"{name}UpperLeg", (x, y, h * 0.42), (x, y, h * 0.09))
            bones[f"{name}Foot"] = (
                f"{name}LowerLeg",
                (x, y, h * 0.09),
                (x, y - h * 0.12, h * 0.02),
            )
    return bones


# --- poses --------------------------------------------------------------------------------------
# Each takes the time from 0 to 1 and the strength, and gives angles per bone. "root" moves the hips,
# in body heights. In clips that stand on the ground, its height counts from where the feet touch.


def _wave(t: float, shift: float = 0.0) -> float:
    return math.sin(2 * math.pi * (t + shift))


def _ease(t: float, *points: tuple[float, float]) -> float:
    """A smooth line through (time, value) points."""
    if t <= points[0][0]:
        return points[0][1]
    for (t0, v0), (t1, v1) in itertools.pairwise(points):
        if t <= t1:
            part = (t - t0) / (t1 - t0)
            return v0 + (v1 - v0) * part * part * (3 - 2 * part)
    return points[-1][1]


def _stride(t: float, a: float, *, thigh: float, knee: float, arm: float, elbow: float) -> Pose:
    pose: Pose = {}
    for side, shift in (("Left", 0.0), ("Right", 0.5)):
        swing = _wave(t, shift)
        lift = max(0.0, _wave(t, shift + 0.25))  # bent while the leg comes forward
        pose[f"{side}UpperLeg"] = {"x": swing * thigh * a}
        pose[f"{side}LowerLeg"] = {"x": -(6 + lift * knee) * a}
        pose[f"{side}Foot"] = {"x": (-swing * thigh * 0.35 + lift * 12) * a}
        pose[f"{side}UpperArm"] = {"x": -swing * arm * a, "down": 74}
        pose[f"{side}LowerArm"] = {"x": elbow * a}
    return pose


def _idle(t: float, a: float) -> Pose:
    breath = _wave(t) * a
    return {
        "Spine": {"x": breath * 1.2}, "Chest": {"x": breath * 1.6},
        "Head": {"x": -breath * 1.5, "z": _wave(t, 0.1) * 3 * a},
        "LeftUpperArm": {"x": breath * 2, "down": 76 - breath * 2},
        "RightUpperArm": {"x": breath * 2, "down": 76 - breath * 2},
        "LeftLowerArm": {"x": 10}, "RightLowerArm": {"x": 10},
    }  # fmt: skip


def _walk(t: float, a: float) -> Pose:
    pose = _stride(t, a, thigh=27, knee=46, arm=24, elbow=16)
    pose |= {
        "Hips": {"z": _wave(t) * 6 * a}, "Chest": {"z": -_wave(t) * 9 * a, "x": -3 * a},
        "Head": {"z": _wave(t) * 3 * a},
    }  # fmt: skip
    return pose


def _run(t: float, a: float) -> Pose:
    pose = _stride(t, a, thigh=46, knee=88, arm=46, elbow=82)
    pose |= {
        "root": (0, 0, max(0.0, _wave(2 * t, 0.62)) * 0.045 * a),
        "Hips": {"z": _wave(t) * 8 * a, "x": -6 * a},
        "Chest": {"z": -_wave(t) * 13 * a, "x": -9 * a}, "Head": {"x": 11 * a},
    }  # fmt: skip
    return pose


def _jump(t: float, a: float) -> Pose:
    crouch = _ease(t, (0, 0), (0.18, 1), (0.32, 0), (0.74, 0), (0.84, 0.8), (1, 0)) * a
    air = _ease(t, (0.24, 0), (0.50, 1), (0.76, 0)) * a
    arms = _ease(t, (0, 0), (0.18, -40), (0.42, 150), (0.80, 20), (1, 0)) * a
    pose: Pose = {
        "root": (0, 0, air * 0.34), "Spine": {"x": -14 * crouch},
        "Chest": {"x": -12 * crouch}, "Head": {"x": 14 * crouch},
    }  # fmt: skip
    for side in ("Left", "Right"):
        pose[f"{side}UpperLeg"] = {"x": 58 * crouch + 26 * air}
        pose[f"{side}LowerLeg"] = {"x": -104 * crouch - 52 * air}
        pose[f"{side}Foot"] = {"x": 46 * crouch - 28 * air}
        pose[f"{side}UpperArm"] = {"x": arms, "down": 72}
        pose[f"{side}LowerArm"] = {"x": 18}
    return pose


def _attack(t: float, a: float) -> Pose:
    raised = _ease(t, (0, 0), (0.34, 1), (0.50, -0.45), (0.66, -0.40), (1, 0)) * a
    turn = _ease(t, (0, 0), (0.34, -30), (0.50, 34), (0.66, 30), (1, 0)) * a
    step = _ease(t, (0.30, 0), (0.50, 1), (0.70, 1), (1, 0)) * a
    return {
        "root": (0, -0.05 * step, 0), "Hips": {"z": turn * 0.4},
        "Chest": {"z": turn, "x": -10 * step}, "Head": {"z": -turn * 0.8},
        "RightUpperArm": {"x": 45 + 115 * raised, "down": 58}, "RightLowerArm": {"x": 58 * abs(raised)},
        "LeftUpperArm": {"x": 26, "down": 62}, "LeftLowerArm": {"x": 72},
        "LeftUpperLeg": {"x": 34 * step}, "LeftLowerLeg": {"x": -32 * step},
        "RightUpperLeg": {"x": -20 * step}, "RightLowerLeg": {"x": -10 * step},
    }  # fmt: skip


def _greet(t: float, a: float) -> Pose:
    up = _ease(t, (0, 0), (0.2, 1), (0.8, 1), (1, 0))
    swing = math.sin(2 * math.pi * 3 * t) * up * a
    pose = _idle(t, 1)
    pose |= {
        "RightUpperArm": {"x": 0, "down": 76 - 112 * up}, "RightLowerArm": {"y": (52 + swing * 24) * up},
        "Head": {"y": 6 * up, "z": -6 * up}, "Chest": {"y": -3 * up},
    }  # fmt: skip
    return pose


def _dance(t: float, a: float) -> Pose:
    beat, side = _wave(2 * t), _wave(t)
    bounce = abs(_wave(t, 0.25))
    pose: Pose = {
        "root": (side * 0.035 * a, 0, 0),
        "Hips": {"y": side * 9 * a, "z": side * 12 * a}, "Chest": {"y": -side * 13 * a, "z": -side * 14 * a},
        "Head": {"y": side * 10 * a, "x": beat * 6 * a},
    }  # fmt: skip
    for name, sign in SIDES:
        up = 0.5 + 0.5 * sign * side
        pose[f"{name}UpperArm"] = {"x": 40 + 34 * up * a, "down": 40 - 60 * up * a}
        pose[f"{name}LowerArm"] = {"x": 88 - 26 * beat * a}
        pose[f"{name}UpperLeg"] = {"x": 20 * (1 - bounce) * a + 12 * up * a, "y": 5}
        pose[f"{name}LowerLeg"] = {"x": -38 * (1 - bounce) * a - 24 * up * a}
        pose[f"{name}Foot"] = {"x": 18 * (1 - bounce) * a}
    return pose


def _fall(t: float, a: float) -> Pose:
    hit = _ease(t, (0, 0), (0.16, 1), (1, 1))
    down = _ease(t, (0.12, 0), (0.62, 1), (0.72, 0.96), (0.80, 1), (1, 1))
    return {
        "root": (0, 0.24 * down, -0.435 * down), "Hips": {"x": 88 * down},
        "Chest": {"x": 12 * hit * (1 - down)}, "Head": {"x": 16 * hit * (1 - down)},
        "LeftUpperArm": {"x": 34 * hit * (1 - down), "down": 74 - 46 * down},
        "RightUpperArm": {"x": 20 * hit * (1 - down), "down": 74 - 34 * down},
        "LeftUpperLeg": {"x": 22 * hit * (1 - down * 0.7), "y": 7 * down},
        "RightUpperLeg": {"x": 12 * hit * (1 - down), "y": 9 * down},
        "LeftLowerLeg": {"x": -38 * hit * (1 - down * 0.6)}, "RightLowerLeg": {"x": -20 * hit * (1 - down)},
    }  # fmt: skip


def _sit(t: float, a: float) -> Pose:
    breath = _wave(t) * a
    pose: Pose = {
        "root": (0, 0, -0.235),
        "Chest": {"x": breath * 1.6 - 2},
        "Head": {"x": -breath * 2},
    }
    for side in ("Left", "Right"):
        pose[f"{side}UpperLeg"] = {"x": 88}
        pose[f"{side}LowerLeg"] = {"x": -88}
        pose[f"{side}UpperArm"] = {"x": 34, "down": 72}
        pose[f"{side}LowerArm"] = {"x": 42}
    return pose


def _legs(t: float, a: float, shifts: dict[str, float], thigh: float, knee: float) -> Pose:
    pose: Pose = {}
    for leg, shift in shifts.items():
        swing, lift = _wave(t, shift), max(0.0, _wave(t, shift + 0.25))
        pose[f"{leg}UpperLeg"] = {"x": swing * thigh * a}
        pose[f"{leg}LowerLeg"] = {"x": -(4 + lift * knee) * a}
        pose[f"{leg}Foot"] = {"x": lift * 20 * a}
    return pose


def _animal_idle(t: float, a: float) -> Pose:
    breath = _wave(t) * a
    return {"Neck": {"x": breath * 3}, "Head": {"x": -breath * 3},
            "Tail1": {"z": _wave(2 * t) * 16 * a}, "Tail2": {"z": _wave(2 * t, -0.1) * 20 * a}}  # fmt: skip


def _animal_walk(t: float, a: float) -> Pose:
    shifts = {"FrontLeft": 0.0, "BackRight": 0.12, "FrontRight": 0.5, "BackLeft": 0.62}
    pose = _legs(t, a, shifts, 24, 38)
    return pose | {
        "Neck": {"x": _wave(2 * t) * 4 * a},
        "Spine": {"z": _wave(t) * 3 * a}, "Tail1": {"z": _wave(t) * 14 * a},
        "Tail2": {"z": _wave(t, -0.12) * 16 * a},
    }  # fmt: skip


def _animal_run(t: float, a: float) -> Pose:
    shifts = {"FrontLeft": 0.0, "FrontRight": 0.10, "BackLeft": 0.48, "BackRight": 0.58}
    pose = _legs(t, a, shifts, 48, 74)
    return pose | {
        "root": (0, 0, max(0.0, _wave(t, 0.2)) * 0.09 * a), "Hips": {"x": _wave(t) * 8 * a},
        "Chest": {"x": -_wave(t) * 14 * a}, "Neck": {"x": _wave(t, 0.1) * 10 * a - 8 * a},
        "Tail1": {"x": 22 * a}, "Tail2": {"x": _wave(t) * 14 * a},
    }  # fmt: skip


def _animal_jump(t: float, a: float) -> Pose:
    crouch = _ease(t, (0, 0), (0.18, 1), (0.32, 0), (0.76, 0), (0.86, 0.7), (1, 0)) * a
    air = _ease(t, (0.24, 0), (0.50, 1), (0.78, 0)) * a
    tilt = _ease(t, (0.18, 0), (0.36, -20), (0.66, 14), (0.84, 0)) * a
    pose: Pose = {"root": (0, 0, air * 0.62), "Hips": {"x": tilt}, "Tail1": {"x": 24 * air}}
    for leg, reach in (("FrontLeft", 1), ("FrontRight", 1), ("BackLeft", -1), ("BackRight", -1)):
        pose[f"{leg}UpperLeg"] = {"x": 34 * crouch + 44 * reach * air}
        pose[f"{leg}LowerLeg"] = {"x": -66 * crouch - 30 * air}
        pose[f"{leg}Foot"] = {"x": 30 * crouch}
    return pose


def _animal_attack(t: float, a: float) -> Pose:
    back = _ease(t, (0, 0), (0.32, 1), (0.46, 0), (1, 0)) * a
    bite = _ease(t, (0.32, 0), (0.48, 1), (0.62, 0.9), (1, 0)) * a
    return {
        "root": (0, 0.09 * back - 0.18 * bite, 0),
        "Neck": {"x": 26 * back - 34 * bite}, "Head": {"x": 10 * back - 16 * bite},
        "FrontLeftUpperLeg": {"x": -14 * back + 28 * bite}, "FrontRightUpperLeg": {"x": -14 * back + 20 * bite},
        "BackLeftUpperLeg": {"x": -24 * bite}, "BackRightUpperLeg": {"x": -24 * bite},
        "Tail1": {"x": 18 * bite},
    }  # fmt: skip


def _animal_fall(t: float, a: float) -> Pose:
    down = _ease(t, (0.1, 0), (0.6, 1), (0.72, 0.95), (0.82, 1), (1, 1))
    pose: Pose = {
        "root": (0.12 * down, 0, -0.60 * down),
        "Hips": {"y": 86 * down},
        "Neck": {"x": -14 * down},
    }
    for leg in ("FrontLeft", "FrontRight", "BackLeft", "BackRight"):
        pose[f"{leg}UpperLeg"] = {"x": (14 if "Left" in leg else -8) * down}
        pose[f"{leg}LowerLeg"] = {"x": -22 * down}
    return pose


# name -> (pose, whether it repeats, seconds)
Clip = tuple[Callable[[float, float], Pose], bool, float]
CLIPS: dict[str, dict[str, Clip]] = {
    "humanoid": {
        "idle": (_idle, True, 2.4), "walk": (_walk, True, 1.0), "run": (_run, True, 0.62),
        "jump": (_jump, False, 1.1), "attack": (_attack, False, 0.8), "wave": (_greet, False, 2.0),
        "dance": (_dance, True, 1.2), "sit": (_sit, True, 2.4), "fall": (_fall, False, 1.4),
    },
    "quadruped": {
        "idle": (_animal_idle, True, 2.4), "walk": (_animal_walk, True, 1.1),
        "run": (_animal_run, True, 0.55), "jump": (_animal_jump, False, 1.1),
        "attack": (_animal_attack, False, 0.8), "fall": (_animal_fall, False, 1.2),
    },
}  # fmt: skip
# How late each bone does its part, as a share of the clip. What hangs on something follows it: the
# chest after the hips, the hands after the arms, the tip of a tail last. Legs are on time, because
# the feet carry the body.
LAG = {
    "Spine": 0.02, "Chest": 0.04, "Neck": 0.07, "Head": 0.1,
    "LeftUpperArm": 0.03, "RightUpperArm": 0.03, "LeftLowerArm": 0.09, "RightLowerArm": 0.09,
    "LeftHand": 0.13, "RightHand": 0.13, "Tail1": 0.05, "Tail2": 0.17, "Tail3": 0.26,
}  # fmt: skip


def pose_at(clip: Clip, t: float, strength: float) -> Pose:
    """The pose at ``t`` (0 to 1) with every bone a little behind what carries it."""
    make, loop, _ = clip
    main = make(t, strength)
    out: Pose = {}
    for bone in set(main) - {"root"}:
        lag = LAG.get(bone, 0.0)
        # A loop goes round; a single movement begins and ends where it always did.
        late = (t - lag) % 1.0 if loop else max(0.0, t - lag * (1 - t))
        out[bone] = main[bone] if not lag else make(late, strength).get(bone, main[bone])
    if "root" in main:
        out["root"] = main["root"]
    return out


IN_THE_AIR = frozenset(["sit", "fall"])  # the feet do not carry the body in these
