"""Boitata: fire serpent of a hundred eyes. Style: chunky bricks, raised studs, black ink outline."""
from blender_runtime.forgekit import *

HIDE, HIDE2, BELLY = "#2a2350", "#3a3170", "#8f86c9"
PLATE, EYE, EYE2, INK = "#17122e", "#ffb21a", "#fff0a0", "#120a1c"
FIRE = ("#2457ff", "#18b4ff", "#a8f2ff")
BONE, TONGUE = "#f2ead6", "#ff3d7a"


def facing(direction, up=UP):
    """Brick frame: -z looks along `direction`."""
    F = frame(-np.asarray(direction, float), up)
    return np.stack([F[:, 0], F[:, 1], F[:, 2]], 1)


def side_eye(center, R, s, r=.42):
    n, u = R[:, 0] * s, R[:, 1]
    p = np.asarray(center, float)
    return join([box(p, (.16, r * 1.7, r * 2.1), R, bevel=.04, color=INK), box(p + n * .07, (.14, r * 1.15, r * 1.6), R, bevel=.04, color=EYE, kind="glow"),
                 box(p + n * .13, (.1, r * 1.1, r * .32), R, bevel=0, color=INK), box(p + n * .14 + u * r * .35 - R[:, 2] * r * .4, (.08, r * .3, r * .3), R, bevel=0, color=EYE2, kind="glow")])


def build():
    c = Creature("Boitata", outline=.055, smooth=0)
    # tail on the ground, one full coil, then the neck rises and hooks forward
    path = spline([(5.6, .5, 4.6), (3.6, .8, 6.0), (.4, 1.0, 6.3), (-2.8, 1.2, 4.6), (-3.8, 1.35, 1.6), (-2.0, 1.5, -1.2), (1.2, 1.7, -1.1), (2.6, 2.4, 1.3), (1.5, 4.4, 2.9), (.2, 7.2, 2.6), (0, 9.8, .9)], 15)
    girth = spline([.42, .8, 1.12, 1.35, 1.5, 1.55, 1.5, 1.35, 1.15], 15)[:, 0]
    parent, n = None, len(path) - 1
    order = list(range(n))
    names = [f"Body{i + 1}" for i in order]
    root = 5                       # the heaviest coil never moves; tail and neck hang from it
    def segment(i):
        a, b = path[i], path[i + 1]
        d, mid, g = unit(b - a), (a + b) / 2, girth[i]
        L_ = np.linalg.norm(b - a) * 1.16
        up = UP if abs(d[1]) < .6 else unit(np.array([0, 0, 1.]) + UP * .2)     # raised neck: back faces backwards
        R = facing(d, up)
        s, u = R[:, 0], R[:, 1]
        m = [brick(mid, (g * 1.8, g * 1.62, L_), R, HIDE if i % 2 else HIDE2, 5, .12, i, vary=.2),
             brick(mid - u * g * .74, (g * 1.42, g * .4, L_ * .9), R, BELLY, 1, .07, i + 50, vary=.08),
             brick(mid - u * g * .8 + d * L_ * .24, (g * 1.5, g * .4, L_ * .2), R, shade(BELLY, .78), 0, .05),
             brick(mid + u * g * .84, (g * 1.15, g * .3, L_ * .8), R, PLATE, 1, .08, i + 90),
             studs(mid + u * g * .84, (g * 1.15, g * .3, L_ * .8), R, shade(PLATE, 1.7), (2, 2), 1, 1, g * .17, .1)]
        for sd in (1, -1):
            m.append(brick(mid + s * sd * g * .92 + u * g * .34, (g * .26, g * .62, L_ * .62), R, PLATE, 1, .06, i * 3 + sd))
            if g > .75:
                m.append(side_eye(mid + s * sd * (g * .97) - u * g * .16, R, sd, g * .3))
        k = .55 + 1.05 * i / n
        for j in range(3):
            q = mid + u * g * .92 + d * L_ * (j / 3 - .3) + s * ((j % 2) - .5) * g * .34
            m.append(blockflame(q, u * 1.0 - d * .75, (1.0 + .5 * (j == 1)) * k * 1.25, .62 * k, FIRE, 4, i * 7 + j))
        return join(m)
    for i in range(root, n):
        c.piece(names[i], path[i], names[i - 1] if i > root else None, segment(i))
    for i in range(root - 1, -1, -1):
        c.piece(names[i], path[i + 1], names[i + 1], segment(i))
    tip, d = path[0], unit(path[0] - path[1])
    c.pieces[names[0]].add(blockflame(tip, d + UP * .5, 2.6, 1.0, FIRE, 6, 3), *[blockflame(tip, d + UP * .3 + np.array([z, 0, -z]) * .5, 1.7, .6, FIRE, 5, 4 + z) for z in (1, -1)])

    # ---- head: a wide wedge looking slightly down at the player
    top, H = path[-1], np.array([0, 10.7, -.6])
    R = rot(-10)
    at = lambda x, y, z: H + R @ np.array([x, y, z], float)
    P = lambda p, s, color, chips=2, seed=0, Q=R, **kw: brick(at(*p), s, Q, color, chips, .1, seed, **kw)
    head = [P((0, .15, .3), (3.0, 1.7, 2.7), HIDE2, 6, 1), P((0, .0, -1.75), (2.35, 1.1, 2.0), HIDE, 5, 2, taper=(.86, .92)), P((0, .28, -2.85), (1.9, .72, .7), HIDE2, 2, 3),
            P((0, 1.02, .5), (2.0, .42, 2.0), PLATE, 2, 4), studs(at(0, 1.02, .5), (2.0, .42, 2.0), R, shade(PLATE, 1.7), (3, 3), 1, 1, .2, .12),
            P((0, .66, -1.5), (1.1, .3, 1.7), PLATE, 1, 5), P((0, -.62, -.9), (2.1, .3, 3.2), TONGUE, 0, 6)]
    for s in (1, -1):
        T = R @ rot(0, 0, s * -20)
        head += [box(at(s * 1.4, .32, -.62), (.5, .95, 1.25), R, bevel=.08, color=INK), box(at(s * 1.52, .3, -.68), (.42, .66, .92), R, bevel=.06, color=EYE, kind="glow"),
                 box(at(s * 1.68, .3, -.76), (.2, .68, .2), R, bevel=0, color=INK), box(at(s * 1.7, .5, -.95), (.16, .2, .2), R, bevel=0, color=EYE2, kind="glow"),
                 brick(at(s * 1.22, .98, -.75), (.8, .4, 1.7), R @ rot(-14, 0, s * 16), PLATE, 1, .08, 7 + s), box(at(s * .52, .5, -3.22), (.3, .22, .14), R, bevel=0, color=INK),
                 brick(at(s * 1.62, -.1, .95), (.5, 1.2, 1.3), R @ rot(0, s * -14, s * -10), HIDE, 2, .08, 9 + s)]
        for j, (z, h) in enumerate(((-2.75, 1.15), (-2.1, .6), (-1.45, .8), (-.85, .5))):
            w = .3 if h > .7 else .22
            head += [box(at(s * (.82 + .1 * j), -.62 - h * .28, z), (w, h * .6, w), R, bevel=.04, color=BONE), box(at(s * (.82 + .1 * j), -.62 - h * .7, z), (w * .62, h * .5, w * .62), R, bevel=.03, color=BONE)]
        horn_ = [(1.05, 1.2, .9, .62), (1.5, 1.75, 1.5, .5), (1.95, 2.45, 1.95, .38), (2.15, 3.15, 2.05, .26)]
        head += [brick(at(s * x, y, z), (w, .9, w), R @ rot(-34 + 12 * k, 0, s * (-34 + 9 * k)), BONE if k > 1 else shade(BONE, .72), 1, .06, 20 + k) for k, (x, y, z, w) in enumerate(horn_)]
        for j, (x, y, z, dx, dy, h) in enumerate(((1.75, .3, 1.5, 1.0, .25, 2.3), (1.7, -.4, 1.5, 1.0, -.25, 1.7), (1.3, .95, 1.6, .55, .75, 2.6))):
            head.append(blockflame(at(s * x, y, z), R @ np.array([s * dx, dy, .75]), h, .82, FIRE, 5, 40 + j + s))
    head += [blockflame(at(x, 1.15, z), R @ np.array([x * .3, 1, .75]), h, .85, FIRE, 5, 60 + i) for i, (x, z, h) in enumerate(((0, 1.0, 3.3), (-.5, .2, 2.0), (.5, .2, 2.0), (0, -.55, 1.3)))]
    c.piece("Head", top + np.array([0, .2, -.1]), names[-1], *head)
    J = R @ rot(-24)
    jp = np.array([0, -.75, .55])
    jat = lambda x, y, z: at(*jp) + J @ np.array([x, y, z], float)
    jaw = [brick(jat(0, -.3, -1.5), (2.2, .62, 3.3), J, HIDE, 4, .1, 70, taper=(1.05, 1.02)), brick(jat(0, -.62, -1.4), (1.6, .3, 2.7), J, BELLY, 1, .07, 71),
           brick(jat(0, .06, -1.4), (1.5, .18, 2.8), J, TONGUE, 0, .05, 72), brick(jat(0, .2, -2.7), (.7, .16, 1.3), J, shade(TONGUE, 1.25), 0, .05, 73)]
    for s in (1, -1):
        jaw += [box(jat(s * .9, .3 + h * .2, z), (.24, h, .24), J, bevel=.04, taper=(.55, .55), color=BONE) for z, h in ((-2.95, .95), (-2.3, .5), (-1.7, .62))]
    c.piece("Jaw", at(*jp), "Head", *jaw)
    c.finish(floor=.86, top=1.06, grain=.03)

    # ---- motion: a wave that travels from the coil to both ends
    neck, tail = names[root + 1:], names[root - 1::-1]
    def travel(cycles, amp, lag=.09, lift=0.):
        tr = {m: {"ry": wave(amp * (.5 + .14 * i), cycles, -lag * i), "rx": wave(lift * (.6 + .1 * i), cycles, -lag * i + .25)} for i, m in enumerate(neck)}
        return tr | {m: {"ry": wave(amp * (.8 + .5 * i), cycles, .5 - lag * 1.3 * i)} for i, m in enumerate(tail)}
    c.anim("Idle", 3.6, travel(1, 3.2, .09, 1.2) | {"Head": {"rx": wave(4, 1, -.5), "ry": wave(5, 1, -.55)}, "Jaw": {"rx": wave(5, 1, .1, 2)}})
    c.anim("Walk", 1.8, travel(1, 8, .13, 1.6) | {"Head": {"ry": wave(-14, 1, -.7), "rx": wave(3, 2)}, "Jaw": {"rx": wave(4, 2, 0, 2)}})
    k = lambda back, hit: keys((0, 0), (.5, back, "outCubic"), (.72, back * 1.08, "linear"), (.83, hit, "inExpo"), (1.05, hit * .97, "linear"), (1.7, 0, "inOutCubic"))
    c.anim("Bite", 1.7, {m: {"rx": k(9 + 1.5 * i, -14 - 3.2 * i)} for i, m in enumerate(neck)} | {"Head": {"rx": k(-26, 44)}, "Jaw": {"rx": keys((0, 0), (.5, -14, "outCubic"), (.76, -22, "linear"), (.84, 24, "inExpo"), (1.05, 22), (1.7, 0))}},
           False, {.72: "Windup", .83: "Hit", 1.05: "Recover"})
    r = lambda x, y=0.: keys((0, 0), (.5, -x * .4, "outCubic"), (.72, x, "outBack"), (1.9, x, "linear"), (2.6, 0, "inOutCubic"), wave=(y, 30))
    c.anim("Roar", 2.6, {m: {"rx": r(5, .25)} for m in neck} | {m: {"ry": r(6 + 5 * i, .4)} for i, m in enumerate(tail)} | {"Head": {"rx": r(12, .8), "ry": wave(.7, 27)}, "Jaw": {"rx": r(-24, 1.4)}}, False, {.72: "Roar"})
    return c
