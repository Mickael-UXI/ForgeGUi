"""R15 rig: forward kinematics, two-bone IK and the clip evaluator.

Axes are Roblox's: +X right, +Y up, -Z forward. Origin = HumanoidRootPart centre, floor at y = -3.
Joint offsets are the classic blocky R15. Other avatar shapes play the same rotations, so contacts
move a little on them: see references/producao.md ("Outros avatares").
"""
import math

import numpy as np

FLOOR = -3.0
# joint: (part, parent, offset in parent, offset in part) -> part = parent * C0 * T * inverse(C1)
JOINTS = {
    "Root": ("LowerTorso", "HumanoidRootPart", (0, -1, 0), (0, -0.2, 0)),
    "Waist": ("UpperTorso", "LowerTorso", (0, 0.2, 0), (0, -0.8, 0)),
    "Neck": ("Head", "UpperTorso", (0, 0.8, 0), (0, -0.6, 0)),
}
for side, s in (("Right", 1), ("Left", -1)):
    JOINTS[side + "Shoulder"] = (side + "UpperArm", "UpperTorso", (s, 0.563, 0), (-0.5 * s, 0.394, 0))
    JOINTS[side + "Elbow"] = (side + "LowerArm", side + "UpperArm", (0, -0.334, 0), (0, 0.259, 0))
    JOINTS[side + "Wrist"] = (side + "Hand", side + "LowerArm", (0, -0.501, 0), (0, 0.125, 0))
    JOINTS[side + "Hip"] = (side + "UpperLeg", "LowerTorso", (0.5 * s, -0.2, 0), (0, 0.421, 0))
    JOINTS[side + "Knee"] = (side + "LowerLeg", side + "UpperLeg", (0, -0.401, 0), (0, 0.379, 0))
    JOINTS[side + "Ankle"] = (side + "Foot", side + "LowerLeg", (0, -0.547, 0), (0, 0.1, 0))
SIZES = {"Head": (1.2, 1.2, 1.2), "UpperTorso": (2, 1.6, 1), "LowerTorso": (2, 0.4, 1)}
for side in ("Right", "Left"):
    SIZES.update({side + "UpperArm": (1, 1.169, 1), side + "LowerArm": (1, 1.052, 1), side + "Hand": (1, 0.3, 1),
                  side + "UpperLeg": (1, 1.217, 1), side + "LowerLeg": (1, 1.193, 1), side + "Foot": (1, 0.3, 1)})
GRIP = np.array((0, -0.15, 0))          # palm, in hand space
WRIST = np.array((0, 0.125, 0))


def rx(d):
    c, s = math.cos(math.radians(d)), math.sin(math.radians(d))
    return np.array(((1, 0, 0), (0, c, -s), (0, s, c)))


def ry(d):
    c, s = math.cos(math.radians(d)), math.sin(math.radians(d))
    return np.array(((c, 0, s), (0, 1, 0), (-s, 0, c)))


def rz(d):
    c, s = math.cos(math.radians(d)), math.sin(math.radians(d))
    return np.array(((c, -s, 0), (s, c, 0), (0, 0, 1)))


def turn(angles):
    """(lean, yaw, tilt) in degrees. lean + = forward, yaw + = to the left, tilt + = to the right."""
    lean, yaw, tilt = angles
    return ry(yaw) @ rx(-lean) @ rz(-tilt)


def unit(v):
    v = np.asarray(v, float)
    n = np.linalg.norm(v)
    return v / n if n > 1e-9 else v


def frame(primary, secondary):
    """Right-handed orthonormal basis with column 0 = primary and column 1 closest to secondary."""
    a = unit(primary)
    b = np.asarray(secondary, float) - a * (a @ np.asarray(secondary, float))
    if np.linalg.norm(b) < 1e-6:
        b = np.cross(a, (0.3, 0.9, 0.2))
    b = unit(b)
    return np.stack([a, b, np.cross(a, b)], 1)


def weapon_rotation(blade, edge):
    """Weapon frame: +Y = blade (or top of a gun), -Z = cutting edge (or barrel)."""
    y = unit(blade)
    z = -(np.asarray(edge, float) - y * (y @ np.asarray(edge, float)))
    if np.linalg.norm(z) < 1e-6:
        z = np.cross((1, 0, 0), y)
    z = unit(z)
    return np.stack([np.cross(y, z), y, z], 1)


HAND_TO_WEAPON = rx(-90)                 # C0 rotation of the grip joint


def angle_axis(R):
    c = max(-1.0, min(1.0, (np.trace(R) - 1) / 2))
    a = math.acos(c)
    if a < 1e-6:
        return 0.0, np.array((1.0, 0, 0))
    if a > math.pi - 1e-4:
        w, v = np.linalg.eigh((R + R.T) / 2)
        return a, v[:, -1]
    return a, np.array((R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1])) / (2 * math.sin(a))


def rot(axis, a):
    x, y, z = unit(axis)
    K = np.array(((0, -z, y), (z, 0, -x), (-y, x, 0)))
    return np.eye(3) + math.sin(a) * K + (1 - math.cos(a)) * K @ K


def slerp(A, B, t):
    a, axis = angle_axis(A.T @ B)
    return A @ rot(axis, a * t)


def limit(R, degrees):
    a, axis = angle_axis(R)
    return rot(axis, min(a, math.radians(degrees)))


def soften(R):
    """How far the wrist follows the weapon: fully for small angles, at most ~70 degrees, and back to
    zero near 180. A hard limit would flip sides there and show as a one-frame spin."""
    a, axis = angle_axis(R)
    return rot(axis, a * (1 - (a / math.pi) ** 2))


def carry(v, a, b):
    """Rotate v by the shortest arc from direction a to b: poles without a singularity in normal use."""
    a, b = unit(a), unit(b)
    axis = np.cross(a, b)
    n = np.linalg.norm(axis)
    if n < 1e-6:
        return np.asarray(v, float)
    return rot(axis / n, math.atan2(n, a @ b)) @ np.asarray(v, float)


def soft_reach(distance, longest, soft):
    """Ease into full extension. A limb that snaps straight pops: the angle changes infinitely fast there."""
    start = longest - soft
    return distance if distance <= start else start + soft * (1 - math.exp(-(distance - start) / soft))


def two_bone(pivot, target, parent, upper, lower, pole, sign, side, soft):
    """Returns (rotation of the root joint, hinge angle). upper/lower are the bone vectors at rest.

    side: direction (at rest) that ends up facing the pole. It is fixed, not derived from the bend, so the
    limb does not roll while it straightens.
    """
    d = parent.T @ (target - pivot)
    along = abs(upper[1]) * abs(lower[1])
    base = upper @ upper + lower @ lower
    dist = soft_reach(np.linalg.norm(d), math.sqrt(base + 2 * along), soft)
    c = (dist * dist - base) / (2 * along)
    theta = sign * math.degrees(math.acos(max(-0.8, min(0.99999, c))))
    w = upper + rx(theta) @ lower
    return frame(d, parent.T @ np.asarray(pole, float)) @ frame(w, side).T, theta


class Pose:
    """Joint rotations plus the resulting world transforms of every part."""

    def __init__(self):
        self.local = {j: np.eye(3) for j in JOINTS}
        self.hip = np.zeros(3)
        self.parts = {"HumanoidRootPart": (np.eye(3), np.zeros(3))}

    def step(self, joint):
        part, parent, c0, c1 = JOINTS[joint]
        R, p = self.parts[parent]
        pivot = p + R @ np.array(c0, float)
        if joint == "Root":
            pivot = pivot + self.hip
        W = R @ self.local[joint]
        self.parts[part] = (W, pivot - W @ np.array(c1, float))

    def pivot(self, joint):
        _, parent, c0, _ = JOINTS[joint]
        R, p = self.parts[parent]
        return p + R @ np.array(c0, float)


EASE = {
    "lin": lambda t: t,
    "io": lambda t: t * t * (3 - 2 * t),
    "in": lambda t: t ** 2.6,
    "out": lambda t: 1 - (1 - t) ** 2.6,
    "snap": lambda t: 1 - (1 - t) ** 5,                       # hits: nearly there in the first third
    "back": lambda t: 1 + 2.3 * (t - 1) ** 3 + 1.3 * (t - 1) ** 2,  # overshoots, then settles
    "hold": lambda t: 0.0 if t < 1 else 1.0,
}


def H(pos, blade=None, edge=None, pole=None):
    """Hand target. pos = palm in root space. blade/edge aim the weapon (gun: blade = top, edge = barrel)."""
    return {"pos": pos, "blade": blade, "edge": edge, "pole": pole}


def S(slide=0.0, side=0.0, lift=0.0, pole=None):
    """Palm on the stored weapon's grip; slide = studs already pulled out along the sheath."""
    return {"stored": (slide, side, lift), "pole": pole}


def M(along=0.0, pole=None):
    """Free hand holding the sheath near its mouth."""
    return {"mouth": along, "pole": pole}


def G(along=-0.55, pole=None):
    """Second hand on the weapon being held; along = studs from the main hand towards the blade."""
    return {"grip": along, "pole": pole}


def F(x, z, yaw=0.0, lift=0.0, pitch=0.0):
    """Foot: x/z on the floor, yaw + = toes to the left, pitch + = heel up."""
    return (x, z, yaw, lift, pitch)


DEFAULT = {
    "hip": (0, -0.12, 0), "hiprot": (0, 0, 0), "spine": (0, 0, 0), "look": (0, 0, 0), "spin": 0.0, "sheath": (0, 0, 0),
    "LF": F(-0.55, 0.0, 8), "RF": F(0.55, 0.0, -8),
    "RH": H((1.52, -1.0, -0.08)), "LH": H((-1.52, -1.0, -0.08)),
}

# Where weapons live when stored: part, grip position, blade direction (hilt to tip), edge direction.
STORAGE = {
    "hip": ("LowerTorso", (-0.6, 0.24, -1.12), (-0.5, -0.22, 0.84), (0, 1, 0.26)),
    "back": ("UpperTorso", (0.95, 1.25, 0.74), (-0.52, -0.85, 0.03), (0.85, -0.52, 0)),
    "holster": ("LowerTorso", (1.18, 0.02, 0.0), (0, 0.1, -1), (0, -1, -0.1)),
}


def toward(pole, want, axis, most):
    """Turn `pole` around `axis` towards `want`, at most `most` radians."""
    axis = unit(axis)
    a, b = (np.asarray(v, float) - axis * (axis @ np.asarray(v, float)) for v in (pole, want))
    if np.linalg.norm(a) < 1e-4 or np.linalg.norm(b) < 1e-4:
        return np.asarray(want, float) if np.linalg.norm(a) < 1e-4 else a
    a, b = unit(a), unit(b)
    angle = math.atan2(np.cross(a, b) @ axis, a @ b)
    return rot(axis, max(-most, min(most, angle))) @ a


class Clip:
    RATE = 240           # samples per second of the elbow pass
    SWIVEL = 900.0       # degrees per second an elbow may swing around the arm on its own
    def __init__(self, name, length, storage="hip", weapon="katana", loop=False, priority="Action", start="hand", view="front", note=""):
        self.name, self.length, self.storage, self.weapon = name, length, storage, weapon
        self.loop, self.priority, self.start, self.view, self.note = loop, priority, start, view, note
        self.tracks = {}
        self.markers = []
        self.elbows = None

    def key(self, t, ease="io", **channels):
        self.elbows = None
        for name, value in channels.items():
            if name not in DEFAULT:
                raise KeyError(f"unknown channel {name}")
            self.tracks.setdefault(name, []).append((t, ease, value))
        return self

    def mark(self, t, name, value=""):
        """Event the game listens to. 'Grab' and 'Store' move the weapon between sheath and hand."""
        self.markers.append((t, name, value))
        return self

    def attached(self, t):
        state = self.start
        for when, name, _ in sorted(self.markers):
            if when <= t + 1e-6 and name in ("Grab", "Store"):
                state = "hand" if name == "Grab" else "sheath"
        return state

    # ---- interpolation
    def segment(self, channel, t):
        keys = sorted(self.tracks.get(channel, []), key=lambda k: k[0])
        if not keys:
            return DEFAULT[channel], DEFAULT[channel], 0.0, None, None
        if self.loop and keys[-1][0] < self.length - 1e-6:
            keys = keys + [(self.length, "io", keys[0][2])]
        if t <= keys[0][0]:
            return keys[0][2], keys[0][2], 0.0, None, None
        for i in range(len(keys) - 1):
            a, b = keys[i], keys[i + 1]
            if t <= b[0]:
                before = keys[i - 1][2] if i > 0 else a[2]
                after = keys[i + 2][2] if i + 2 < len(keys) else b[2]
                u = (t - a[0]) / max(b[0] - a[0], 1e-6)
                return a[2], b[2], EASE[b[1]](u), before, after
        return keys[-1][2], keys[-1][2], 0.0, None, None

    @staticmethod
    def curve(p0, p1, p2, p3, u):
        """Hands and hips travel on arcs, not straight lines: Catmull-Rom with limited tangents."""
        p0, p1, p2, p3 = (np.asarray(p, float) for p in (p0, p1, p2, p3))
        size = np.linalg.norm(p2 - p1)

        def tangent(v):
            n = np.linalg.norm(v)
            return v * min(1.0, size * 0.9 / n) if n > 1e-9 else v
        m1, m2 = tangent((p2 - p0) * 0.5), tangent((p3 - p1) * 0.5)
        if u < 0 or u > 1:
            return p1 + (p2 - p1) * u
        u2, u3 = u * u, u * u * u
        return (2 * u3 - 3 * u2 + 1) * p1 + (u3 - 2 * u2 + u) * m1 + (-2 * u3 + 3 * u2) * p2 + (u3 - u2) * m2

    def vector(self, channel, t):
        a, b, u, before, after = self.segment(channel, t)
        if before is None:
            return np.asarray(a, float)
        return self.curve(before, a, b, after, u)

    # ---- pose
    def stored(self, pose, extra=(0, 0, 0)):
        part, pos, blade, edge = STORAGE[self.storage]
        R, p = pose.parts[part]
        W = weapon_rotation(blade, edge) @ turn(extra)
        return R @ W, p + R @ np.array(pos, float)

    def resolve(self, value, pose, extra):
        """Hand target -> (palm position, weapon rotation or None, pole or None) in root space."""
        if "stored" in value:
            W, p = self.stored(pose, extra)
            slide, side, lift = value["stored"]
            return p - W[:, 1] * slide + W[:, 0] * side - W[:, 2] * lift, W, value["pole"]
        if "mouth" in value:
            W, p = self.stored(pose, extra)
            return p + W[:, 1] * (0.95 + value["mouth"]) - W[:, 0] * 0.12, None, value["pole"]
        if "grip" in value:
            palm = pose.goal["RightHand"]
            return (palm + pose.aim[:, 1] * value["grip"] if pose.aim is not None else palm), None, value["pole"]
        W = weapon_rotation(value["blade"], value["edge"] or (0, -1, -0.4)) if value["blade"] is not None else None
        return np.asarray(value["pos"], float), W, value["pole"]

    def arm(self, pose, side, t, extra, elbow=None, previous=None):
        """elbow: pole to use (torso space). previous: (pole, direction) of the last sample, for the elbow pass."""
        s = 1 if side == "Right" else -1
        channel = "RH" if side == "Right" else "LH"
        a, b, u, before, after = self.segment(channel, t)
        pa, Wa, qa = self.resolve(a, pose, extra)
        weight = 1.0
        if before is None:
            palm, W, pole = pa, Wa, qa
        else:
            pb, Wb, qb = self.resolve(b, pose, extra)
            p0, p3 = self.resolve(before, pose, extra)[0], self.resolve(after, pose, extra)[0]
            palm = self.curve(p0, pa, pb, p3, u)
            if Wa is not None and Wb is not None:
                W = slerp(Wa, Wb, u)
            elif Wa is not None or Wb is not None:       # opening or closing the hand on a weapon
                W, weight = (Wa, 1 - u) if Wa is not None else (Wb, u)
            else:
                W = None
            pole = None
            if qa is not None or qb is not None:
                da, db = (np.asarray(q if q is not None else (s, -0.6, 0.35), float) for q in (qa, qb))
                pole = da + (db - da) * u
        shoulder = side + "Shoulder"
        pivot = pose.pivot(shoulder)
        torso = pose.parts["UpperTorso"][0]
        upper = np.array((0.5 * s, -0.728, 0.0))
        lower = np.array((0.0, -0.76, 0.0))
        if W is not None:
            hand = W @ HAND_TO_WEAPON.T
            wrist = palm + hand @ (WRIST - GRIP)
        else:
            hand = None
            wrist = palm - unit(palm - pivot) * 0.275
        reach = np.linalg.norm(wrist - pivot)
        if pole is None:
            k = max(0.0, min(1.0, (1.55 - reach) / 0.7))
            rest = (s * 0.35, -0.75, -0.56)
            pole = torso @ carry((s * (0.5 + 0.2 * k), -0.1 - 0.5 * k, 0.85 - 0.35 * k), rest, torso.T @ (wrist - pivot))
        if previous is not None:             # follow the arm from the last sample, then drift to the ideal
            d = torso.T @ (wrist - pivot)
            carried = carry(previous[0], previous[1], d)
            pole = torso @ toward(carried, torso.T @ np.asarray(pole, float), d, math.radians(self.SWIVEL / self.RATE))
        elif elbow is not None:
            pole = torso @ elbow
        for _ in range(3 if hand is not None else 1):
            R, bend = two_bone(pivot, wrist, torso, upper, lower, pole, 1, np.array((0.55 * s, 0, 0.85)), 0.12)
            fore = torso @ R @ rx(bend)
            if hand is None:
                local = np.eye(3)
                break
            local = soften(fore.T @ hand)
            if weight < 1:
                local = slerp(np.eye(3), local, max(0.0, weight))
            wrist = palm + fore @ local @ (WRIST - GRIP)
        pose.local[shoulder], pose.local[side + "Elbow"], pose.local[side + "Wrist"] = R, rx(bend), local
        for j in ("Shoulder", "Elbow", "Wrist"):
            pose.step(side + j)
        if side == "Right":
            pose.aim = W if weight >= 1 else None
        pose.elbow[side] = (torso.T @ np.asarray(pole, float), torso.T @ (wrist - pivot))
        return palm

    def solve_elbows(self):
        """An elbow has one free angle. Choosing it frame by frame makes the shoulder snap whenever the hand
        passes behind or over it, so it is solved once along the whole clip and stays continuous."""
        n = max(2, math.ceil(self.length * self.RATE))
        self.elbows = {"Right": [], "Left": []}
        last = {"Right": None, "Left": None}
        for lap in range(2 if self.loop else 1):          # loops: second lap starts where the first ended
            self.elbows = {"Right": [], "Left": []}
            for i in range(n + 1):
                t = self.length * i / n
                pose, extra = self.trunk(t)
                for side in ("Right", "Left"):
                    pose.goal[side + "Hand"] = self.arm(pose, side, t, extra, previous=last[side])
                    last[side] = pose.elbow[side]
                    self.elbows[side].append(last[side][0])

    def elbow_at(self, side, t):
        track = self.elbows[side]
        x = max(0.0, min(1.0, t / self.length)) * (len(track) - 1)
        i = min(int(x), len(track) - 2)
        return track[i] + (track[i + 1] - track[i]) * (x - i)

    def leg(self, pose, side, t):
        s = 1 if side == "Right" else -1
        x, z, yaw, lift, pitch = self.vector("RF" if side == "Right" else "LF", t)
        foot = ry(yaw) @ rx(-pitch)
        ankle = np.array((x, FLOOR + 0.15 + lift, z)) + foot @ np.array((0, 0.1, 0))
        if pitch > 0:                              # roll over the toes instead of sinking them
            ankle[1] += 0.5 * math.sin(math.radians(min(pitch, 90)))
        hip = side + "Hip"
        base = pose.parts["LowerTorso"][0]
        toes = ry(yaw) @ np.array((0, 0, -1.0))
        pole = carry(unit(toes + base @ np.array((0.15 * s, 0, -0.5))), (0, -1, 0), ankle - pose.pivot(hip))
        R, bend = two_bone(pose.pivot(hip), ankle, base, np.array((0, -0.822, 0.0)), np.array((0, -0.926, 0.0)), pole, -1, np.array((0, 0, -1.0)), 0.05)
        pose.local[hip], pose.local[side + "Knee"] = R, rx(bend)
        shin = base @ R @ rx(bend)
        pose.local[side + "Ankle"] = limit(shin.T @ foot, 65)
        for j in ("Hip", "Knee", "Ankle"):
            pose.step(side + j)
        return ankle

    def trunk(self, t):
        pose = Pose()
        pose.elbow, pose.goal, pose.aim = {}, {}, None
        pose.hip = self.vector("hip", t)
        pose.local["Root"] = turn(self.vector("hiprot", t))
        pose.step("Root")
        pose.local["Waist"] = turn(self.vector("spine", t))
        pose.step("Waist")
        return pose, self.vector("sheath", t)

    def at(self, t):
        if self.elbows is None:
            self.solve_elbows()
        pose, extra = self.trunk(t)
        want = turn(self.vector("look", t))
        pose.local["Neck"] = limit(pose.parts["UpperTorso"][0].T @ want, 68)
        pose.step("Neck")
        for side in ("Right", "Left"):       # right first: the left hand may hold the same weapon
            pose.goal[side + "Hand"] = self.arm(pose, side, t, extra, elbow=self.elbow_at(side, t))
        pose.goal["RightFoot"], pose.goal["LeftFoot"] = self.leg(pose, "Right", t), self.leg(pose, "Left", t)
        pose.sheath = self.stored(pose, extra)
        pose.spin = float(self.vector("spin", t)) if "spin" in self.tracks else 0.0
        # The weapon goes exactly where the clip aims it. What the wrist cannot reach is absorbed by the
        # grip joint (weapon turning inside the closed hand), which nobody sees on a blocky hand.
        R, p = pose.parts["RightHand"]
        palm = p + R @ GRIP
        W = pose.aim if pose.aim is not None else R @ HAND_TO_WEAPON
        gap = pose.goal["RightHand"] - palm
        n = np.linalg.norm(gap)
        if pose.aim is not None and n > 1e-6:
            palm = palm + gap * min(1.0, 0.3 / n)
        pose.in_hand = (W @ rx(pose.spin), palm)
        base = R @ HAND_TO_WEAPON
        pose.grip = (base.T @ pose.in_hand[0], base.T @ (palm - (p + R @ GRIP)))   # Transform of the grip joint
        pose.weapon = pose.in_hand if self.attached(t) == "hand" else pose.sheath
        return pose
