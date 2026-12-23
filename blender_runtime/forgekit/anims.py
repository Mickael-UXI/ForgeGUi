"""Animation templates. They only name the pieces that exist, so partial bodies work too."""
from .rig import keys, wave


def _add(c, name, duration, tracks, loop=True, marks=None):
    c.anim(name, duration, {k: v for k, v in tracks.items() if k in c.pieces}, loop, marks)


def biped(c, heavy=1.):
    """Idle, Walk, Slam, Roar, Hurt, Defeat. heavy > 1 is slower and leans more."""
    h = heavy
    _add(c, "Idle", 3.2 * h, {
        "Torso": {"rx": wave(1.6, 1), "y": wave(.09, 1, .02)}, "Head": {"rx": wave(2.6, 1, -.12), "ry": wave(5, 1, .3)}, "Jaw": {"rx": wave(3, 1, .1, -3)},
        "RightUpperArm": {"rz": wave(2.6, 1, -.1, 1), "rx": wave(2, 1, .15)}, "LeftUpperArm": {"rz": wave(-2.6, 1, -.1, -1), "rx": wave(2, 1, .2)},
        "RightLowerArm": {"rx": wave(3, 1, -.2, 3)}, "LeftLowerArm": {"rx": wave(3, 1, -.15, 3)}, "RightHand": {"rx": wave(4, 1, -.3)}, "LeftHand": {"rx": wave(4, 1, -.25)},
        "Tail": {"ry": wave(10, 1)}, "Tail2": {"ry": wave(14, 1, -.12)}, "Tail3": {"ry": wave(18, 1, -.24)}})
    w = 1.25 * h
    _add(c, "Walk", w, {
        "Torso": {"rz": wave(4 * h, 1), "ry": wave(6, 1, .05), "y": wave(.22, 2, .1), "rx": wave(1.5, 2, 0, -5 * h)},
        "Head": {"rz": wave(-3 * h, 1), "ry": wave(-6, 1, .05), "rx": wave(3, 2, .2, 4 * h)}, "Jaw": {"rx": wave(3, 2, .2, -3)},
        "RightUpperLeg": {"rx": wave(30, 1)}, "LeftUpperLeg": {"rx": wave(30, 1, .5)},
        "RightLowerLeg": {"rx": wave(22, 1, -.27, -20)}, "LeftLowerLeg": {"rx": wave(22, 1, .23, -20)},
        "RightUpperArm": {"rx": wave(26, 1, .5)}, "LeftUpperArm": {"rx": wave(26, 1)},
        "RightLowerArm": {"rx": wave(12, 1, .38, 14)}, "LeftLowerArm": {"rx": wave(12, 1, -.12, 14)},
        "Tail": {"ry": wave(12, 1)}, "Tail2": {"ry": wave(16, 1, -.12)}, "Tail3": {"ry": wave(20, 1, -.24)}},
        marks={w * .25: "Step", w * .75: "Step"})
    # wind up slowly, hold, strike in ~0.1 s, freeze on the hit, recover late
    a, b, d, e = .55 * h, .78 * h, .9 * h, 1.12 * h
    end = 1.9 * h
    k = lambda up, hit, rest=0.: keys((0, 0), (a, up, "outCubic"), (b, up * 1.06), (d, hit, "inExpo"), (e, hit * .96, "linear"), (end, rest, "inOutCubic"))
    _add(c, "Slam", end, {
        "Torso": {"rx": k(17, -34), "y": k(.5, -1.0), "z": k(.5, -1.0)}, "Head": {"rx": k(8, 20)}, "Jaw": {"rx": k(-6, -30)},
        "RightUpperArm": {"rx": k(158, 48), "rz": k(-12, 6)}, "LeftUpperArm": {"rx": k(158, 48), "rz": k(12, -6)},
        "RightLowerArm": {"rx": k(48, 4)}, "LeftLowerArm": {"rx": k(48, 4)}, "RightHand": {"rx": k(20, -10)}, "LeftHand": {"rx": k(20, -10)},
        "RightUpperLeg": {"rx": k(-12, 44)}, "LeftUpperLeg": {"rx": k(-12, 20)}, "RightLowerLeg": {"rx": k(-6, -34)}, "LeftLowerLeg": {"rx": k(-6, -14)},
        "Tail": {"rx": k(-14, 24)}, "Tail2": {"rx": k(-10, 18)}}, False, {b: "Windup", d: "Hit", e: "Recover"})
    r = 2.3 * h
    j = lambda x, y=0.: keys((0, 0), (.42 * h, -x * .35, "outCubic"), (.62 * h, x, "outBack"), (1.6 * h, x, "linear"), (r, 0, "inOutCubic"), wave=(y, 26))
    _add(c, "Roar", r, {
        "Torso": {"rx": j(14), "y": j(.25)}, "Head": {"rx": j(20, .9), "ry": wave(.8, 23)}, "Jaw": {"rx": j(-34, 1.2)},
        "RightUpperArm": {"rz": j(46), "rx": j(14)}, "LeftUpperArm": {"rz": j(-46), "rx": j(14)}, "RightLowerArm": {"rx": j(34)}, "LeftLowerArm": {"rx": j(34)},
        "RightHand": {"rx": j(16)}, "LeftHand": {"rx": j(16)}, "Tail": {"rx": j(18)}}, False, {.62 * h: "Roar"})
    q = lambda x: keys((0, 0), (.07, x, "outExpo"), (.16, x, "linear"), (.55, 0, "outCubic"))
    _add(c, "Hurt", .55, {"Torso": {"rx": q(13), "z": q(.6), "rz": q(5)}, "Head": {"rx": q(-16), "rz": q(-9)}, "RightUpperArm": {"rz": q(20), "rx": q(-14)},
                          "LeftUpperArm": {"rz": q(-20), "rx": q(-14)}, "Jaw": {"rx": q(-14)}}, False)
    f = 1.7 * h
    g = lambda *x: keys((0, 0), *[(t * h, v, e) for t, v, e in x])
    _add(c, "Defeat", f, {
        "Torso": {"rx": g((.35, 14, "outCubic"), (.95, -80, "inCubic"), (1.08, -74, "outQuad"), (1.25, -80, "inQuad")), "y": g((.35, -.4, "outQuad"), (.95, -3.3, "inCubic")),
                  "z": g((.95, -1.5, "inCubic"))},
        "RightUpperLeg": {"rx": g((.4, 26, "outCubic"), (.95, 74, "inCubic"))}, "LeftUpperLeg": {"rx": g((.4, 20, "outCubic"), (.95, 68, "inCubic"))},
        "RightLowerLeg": {"rx": g((.4, -44, "outCubic"), (.95, -10, "inCubic"))}, "LeftLowerLeg": {"rx": g((.4, -40, "outCubic"), (.95, -4, "inCubic"))},
        "RightUpperArm": {"rx": g((.95, 130, "inCubic"), (1.1, 148, "outQuad"))}, "LeftUpperArm": {"rx": g((.95, 118, "inCubic"), (1.1, 138, "outQuad"))},
        "Head": {"rx": g((.35, -20, "outCubic"), (.95, 40, "inCubic"))}, "Jaw": {"rx": g((1.1, -18, "outQuad"))}}, False, {.95 * h: "Fall"})


def quadruped(c, size=1.):
    """Idle, Walk, Fly (when it has wings), Happy, Strike. Pieces: Right/Left Front/Back Leg, Wing, Head, Jaw, Tail, Tail2, Tail3."""
    tail = lambda amp, cyc=1: {n: {"ry": wave(amp * (1 + .3 * i), cyc, -.12 * i)} for i, n in enumerate(("Tail", "Tail2", "Tail3"))}
    flap = lambda amp, cyc, rest=0.: {"RightWing": {"rz": wave(amp, cyc, 0, rest)}, "LeftWing": {"rz": wave(-amp, cyc, 0, -rest)}}
    legs = lambda amp: {"RightFrontLeg": {"rx": wave(amp, 1)}, "LeftBackLeg": {"rx": wave(amp, 1)}, "LeftFrontLeg": {"rx": wave(amp, 1, .5)}, "RightBackLeg": {"rx": wave(amp, 1, .5)}}
    _add(c, "Idle", 2.4 * size, {"Torso": {"y": wave(.05, 1)}, "Head": {"rx": wave(3, 1, -.15), "rz": wave(4, 1, .2)}, "Jaw": {"rx": wave(2, 1, 0, -2)}} | flap(9, 2) | tail(12))
    w = .8 * size
    _add(c, "Walk", w, {"Torso": {"y": wave(.13, 2), "rz": wave(4, 1)}, "Head": {"rx": wave(4, 2, -.2), "rz": wave(-3, 1)}} | legs(34) | flap(16, 2) | tail(18), marks={w * .25: "Step", w * .75: "Step"})
    if "RightWing" in c.pieces:
        tuck = {n: {"rx": wave(8, 1, .1 * i, -45)} for i, n in enumerate(("RightFrontLeg", "LeftFrontLeg", "RightBackLeg", "LeftBackLeg"))}
        _add(c, "Fly", 1. * size, {"Torso": {"y": wave(.35, 1, .5, 3.), "rx": wave(4, 1, .2, 10)}, "Head": {"rx": wave(4, 1, .3, -6)}} | tuck | flap(38, 2, 12) | tail(8))
    j = lambda *x: keys((0, 0), *x)
    _add(c, "Happy", 1.4, {"Torso": {"y": j((.2, -.35, "outQuad"), (.45, 1.7, "outQuad"), (.72, 0, "inQuad"), (.8, -.3, "outQuad"), (1.05, 0, "outBack")), "ry": j((.2, -14, "outQuad"), (.72, 360), (1.4, 360, "linear"))},
                           "Head": {"rx": j((.2, -14, "outQuad"), (.45, 18, "outCubic"), (.8, -16, "inQuad"), (1.2, 0, "outBack"))}} | flap(30, 6), False, {.45: "Sparkle", .72: "Step"})
    k = lambda up, hit: j((.4, up, "outCubic"), (.56, up * 1.08, "linear"), (.66, hit, "inExpo"), (.84, hit * .96, "linear"), (1.4, 0, "inOutCubic"))
    _add(c, "Strike", 1.4, {"Torso": {"rx": k(16, -12), "z": k(.7, -1.9), "y": k(.2, -.1)}, "Head": {"rx": k(16, -20)}, "Jaw": {"rx": k(-26, 6)}, "RightFrontLeg": {"rx": k(-30, 42)}, "LeftFrontLeg": {"rx": k(-14, 30)},
                            "RightBackLeg": {"rx": k(-14, 24)}, "LeftBackLeg": {"rx": k(-14, 24)}}, False, {.56: "Windup", .66: "Hit", .84: "Recover"})


def chain(names, amp=(8, 6), cycles=1, start=0., lag=.12, grow=1.35, rest=(0, 0)):
    """Necks, tentacles, tails: the same wave travels down the pieces, late and larger at each joint. start: 0..1, where this chain is in the cycle.
    Give every chain another start, or seven heads will breathe like one."""
    return {n: {"rx": wave(amp[0] * grow ** i, cycles, start - lag * i, rest[0]), "ry": wave(amp[1] * grow ** i, cycles, start + .31 - lag * i, rest[1])} for i, n in enumerate(names)}


def merge(*tracks):
    out = {}
    for t in tracks:
        for piece, ch in t.items():
            out.setdefault(piece, {}).update(ch)
    return out


def strike_chain(names, at, raise_, hit, side=0., duration=2.):
    """One neck or tentacle: pulls back with the tip last, holds, whips with the base first, recovers. at: when it hits, in seconds."""
    out = {}
    for i, n in enumerate(names):
        late = .05 * i
        k = 1 + .35 * i
        out[n] = {"rx": keys((0, 0), (at - .3 + late, raise_ * k, "outCubic"), (at - .1 + late * .5, raise_ * k * 1.12, "linear"), (at + late * .6, hit * k, "inExpo"), (at + .22 + late, hit * k * .8, "outQuad"), (duration, 0, "inOutCubic")),
                  "ry": keys((0, 0), (at - .3 + late, side * .5, "outCubic"), (at + late * .6, -side, "inExpo"), (duration, 0, "inOutCubic"))}
    return out
