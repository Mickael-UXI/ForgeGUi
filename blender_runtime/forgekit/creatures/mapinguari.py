"""Mapinguari: one-eyed forest giant with a mouth in the belly. Style: organic body, stud skin, layered leaves."""
from blender_runtime.forgekit import *
from blender_runtime.forgekit import anims

LEAF = ["#2b8a3a", "#3aa544", "#58b83c", "#1f6b34"]
LIME = ["#92d93c", "#b4ea48", "#74c93a"]
BARK, BARK2, BARK3 = "#87593a", "#b27c4c", "#5a3a28"
VINE, FLOWER, FLOWER2, BONE = "#a6da38", "#ff3f8e", "#ffb3d2", "#f6ecd4"
FIRE, FIRE2, DARK = "#ff7a18", "#ffd45a", "#24100f"


def bromeliad(at, up, size=1.):
    """A star of leaves with a bright heart: the marker plant of the design."""
    F, m = frame(up), []
    for ring_i, (n, lean, length, color) in enumerate(((8, 1.0, 1.0, LEAF[1]), (7, .5, .72, FLOWER), (5, .16, .45, FLOWER2))):
        for i in range(n):
            a = 2 * math.pi * (i + ring_i * .4) / n
            out = F[:, 0] * math.cos(a) + F[:, 1] * math.sin(a)
            d = unit(F[:, 2] + out * lean)
            m.append(leaf(at, d, unit(F[:, 2] - out * .4), length * size, .42 * size, curl=-.22, color=color, tip=mix(color, "#ffffff", .25), kind="plain"))
    return join(m)


def mushroom(at, up, size=.5):
    u, p = unit(up), np.asarray(at, float)
    F = frame(u)
    cap = blob((0, 0, 0), (size, size * .55, size), 2, "#3fe6d8", "glow").move(p + u * size * 1.1, np.stack([F[:, 0], u, np.cross(F[:, 0], u)], 1))
    return tube([p - u * .1, p + u * size], [size * .3, size * .26], 6, 3, "#e9e2c9", "plain") + cap


def build():
    c = Creature("Mapinguari", pitch=.44)

    # ---- torso: melted muscles, belly painted lighter, mouth in the middle
    hide = lambda t, a: mix(BARK2, BARK, min(1, abs(a - .5) * 4)) if .22 < a < .78 else rgb(LEAF[3])
    spine = tube([(0, 4.1, .7), (0, 6.2, .2), (0, 8.8, -.1), (0, 10.5, -.9)], [(1.9, 1.7), (2.5, 2.2), (3.2, 2.35), (1.7, 1.5)], 14, 14, hide, up=(0, 0, 1))
    chest = [blob((s * 1.35, 9.0, -1.7), (1.55, 1.15, .95), 2, BARK2) for s in (1, -1)]
    traps = [tube([(s * .6, 10.8, .1), (s * 3.3, 9.9, -.1)], [1.5, 1.45], 10, 5, LEAF[3]) for s in (1, -1)]
    hump = blob((0, 9.8, 1.1), (2.7, 1.9, 1.6), 2, LEAF[3])
    body = fuse([spine, *chest, *traps, hump], .2, 1500)
    skin = Skin(body)
    lip = []
    for i in range(20):
        a = 2 * math.pi * i / 20
        q = skin.ray((math.cos(a) * 1.75, 6.35 + math.sin(a) * .95 + .22 * math.cos(2 * a), -8), (0, 0, 1))
        lip.append(q[0] + np.array([0, 0, -.12]))
    mouth = [blob((0, 6.4, -1.75), (1.62, .95, .62), 3, DARK, "plain"), blob((0, 6.2, -2.02), (1.12, .42, .42), 2, FIRE, "glow"),
             tube([*lip, lip[0], lip[1]], [.27] * 22, 6, 44, BARK3, caps=(False, False))]
    for i in range(20):
        a = 2 * math.pi * i / 20
        if abs(math.sin(a)) < .35:
            continue
        big = 1.25 if i in (3, 7, 13, 17) else .8
        mouth.append(crystal(lip[i] + np.array([0, 0, -.1]), (-.1 * math.cos(a), -math.sin(a), -.25), .82 * big, .19 * big, 5, .15, BONE, seed=i))
    fur = [shingles(spine, (.42, .98), (-.27, .27), 6, 9, 1.85, 1.15, .32, -1, .3, LEAF, "#7ccc46", skin, seed=3, shape=LEAF_LOW),
           scatter(skin, 46, lambda p, n: p[1] > 9.1 and n[1] > -.1 and p[2] > -1.4 and abs(p[0]) > .9, lambda p, n: (np.sign(p[0]) * 1.2, -.7, .25),
                   1.7, 1.0, .3, LEAF + LIME[:1], "#6cc440", .62, 7),
           scatter(skin, 12, lambda p, n: p[1] > 8.9 and p[2] < -1.0 and abs(p[0]) > 2.2, lambda p, n: (np.sign(p[0]) * .8, -1, 0), 1.4, .85, .25, LIME, "#c9f05a", .5, 9)]
    skirt = [leaf(spine.at(.08, i / 15)[0] + UP * .5, (math.sin(i / 15 * 6.283) * .35, -1, math.cos(i / 15 * 6.283) * .35), spine.at(.08, i / 15)[1],
                  2.0 + .5 * (i % 2), 1.0, color=LEAF[i % 3], tip=LIME[0]) for i in range(15)]
    belt = tube([spine.at(.13, i / 14, .22)[0] + UP * .12 * (-1) ** i for i in range(16)], [.24] * 16, 6, 40, VINE, "plain", caps=(False, False))
    garden = [bromeliad((-1.6, 11.35, 1.0), (-.35, 1, .25), 1.55), bromeliad((1.9, 11.0, 1.5), (.45, 1, .5), 1.2), bromeliad((.2, 10.2, 2.8), (0, .7, 1), 1.0),
              *[mushroom(p, u, s) for p, u, s in (((2.9, 11.0, .2), (.5, 1, -.1), .5), ((3.5, 10.6, .7), (.8, 1, 0), .34), ((-3.1, 10.9, .6), (-.6, 1, .1), .42),
                                                  ((-.4, 11.2, 2.0), (0, 1, .6), .38), ((-2.4, 9.9, 2.4), (-.4, .6, 1), .46))]]
    cord = [skin.outer((0, 9.9 - 1.75 * math.sin(math.pi * k), -.6), (math.cos(math.pi * (1 - k)) * 1.5, .1, -1))[0] + np.array([0, 0, -.1]) for k in np.linspace(.04, .96, 15)]
    necklace = [tube(cord, [.12] * 15, 5, 30, BARK3, "plain")] + [crystal(cord[i] + np.array([0, .1, -.08]), (0, -1, -.15), .95 if i == 7 else .7, .21, 5, .2, BONE, seed=i) for i in (3, 5, 7, 9, 11)]
    c.piece("Torso", (0, 5.0, .5), None, body, *mouth, *fur, *skirt, belt, *garden, *necklace)

    # ---- head: small, low and forward, so the shoulders look huge
    skull = fuse([blob((0, 11.0, -2.0), (1.35, 1.3, 1.4), 3, LEAF[3]), blob((0, 10.75, -2.75), (1.12, .95, .9), 3, BARK2),
                  blob((0, 10.45, -3.25), (.86, .5, .62), 2, BARK2)], .12, 620)
    hs = Skin(skull)
    brow = tube([(-1.12, 11.62, -2.75), (0, 12.05, -3.5), (1.12, 11.62, -2.75)], [.3, .42, .3], 7, 9, BARK3)
    nose = [blob((s * .3, 10.72, -3.86), (.24, .19, .16), 2, BARK3, "plain") for s in (1, -1)]
    face = [eye((0, 11.32, -3.5), (0, .05, -1), .74, 0, iris=FIRE2, socket=DARK, pupil="#7a1d00"), brow, *nose]
    paint = [plate([(-.42, -.1), (.42, -.1), (.36, .1), (-.36, .1)], hs.outer((s * 1.0, y, -2.6), (s, 0, -.9))[0], (s, 0, -.9), (s * .3, 1, 0), .1, .85, FIRE, "glow")
             for s in (1, -1) for y in (10.95, 10.6)]
    mane = scatter(hs, 34, lambda p, n: p[2] > -2.75 and p[1] > 10.3, lambda p, n: (p[0] * .6, .55, 1.0), 1.5, .8, .42, LEAF, "#6cc440", .42, 4)
    ears = [leaf((s * 1.15, 11.4, -1.9), (s * 1, .28, .35), (0, .4, -1), 1.5, .8, color=LIME[1], tip=LIME[0]) for s in (1, -1)]
    antlers = []
    for s in (1, -1):
        main = [(s * .75, 12.0, -1.8), (s * 1.5, 13.1, -1.7), (s * 1.75, 14.3, -1.2), (s * 2.5, 15.2, -1.3)]
        antlers += [horn(main, .36, 7, BARK, BARK2, "stud", 9), horn([main[1], (s * 2.4, 13.6, -2.2), (s * 2.7, 14.3, -2.5)], .22, 6, BARK, BARK2, "stud"),
                    horn([main[2], (s * 1.1, 15.0, -.9), (s * 1.0, 15.8, -1.0)], .2, 6, BARK, BARK2, "stud")]
        for tip_ in ((s * 2.5, 15.1, -1.3), (s * 2.7, 14.2, -2.5), (s * 1.0, 15.7, -1.0)):
            for i in range(6):
                a = i * 1.047 + s
                antlers.append(leaf(tip_, (math.cos(a), .55, math.sin(a)), UP, 1.15, .7, curl=-.15, color=LIME[i % 3], tip="#d8fa6a", shape=LEAF_LOW))
    c.piece("Head", (0, 10.6, -1.0), "Torso", skull, *face, *paint, mane, *ears, *antlers)
    jaw = fuse([blob((0, 10.05, -2.95), (.98, .42, .95), 3, BARK), blob((0, 10.0, -2.2), (.9, .5, .7), 2, BARK)], .11, 260)
    tusks = [horn([(s * .58, 10.2, -3.6), (s * .74, 10.75, -3.95), (s * .66, 11.2, -3.9)], .2, 6, BONE) for s in (1, -1)]
    beard = [leaf((x, 9.85, -3.5 + abs(x) * .35), (x * .3, -1, -.12), (0, 0, -1), 1.35 - abs(x) * .5, .55, color=LEAF[i % 3], tip=LIME[0]) for i, x in enumerate((-.75, -.38, 0, .38, .75))]
    c.piece("Jaw", (0, 10.3, -1.9), "Head", jaw, *tusks, *beard, fangs([(x, 10.33, -3.62 + abs(x) * .3) for x in (-.3, -.1, .1, .3)], UP, .3, .1, BONE))

    # ---- arms: long enough to touch the ground
    arm = tube([(3.2, 9.7, -.1), (4.5, 8.6, 0), (5.0, 6.4, .3)], [1.55, 1.38, 1.0], 12, 9, lambda t, a: LEAF[3] if t < .75 else BARK)
    upper = fuse([arm, blob((4.7, 7.8, -.5), (.95, 1.3, .9), 2, LEAF[3])], .17, 460)
    c.piece("RightUpperArm", (3.4, 9.6, -.1), "Torso", upper,
            shingles(arm, (.0, .82), (-.42, .42), 6, 9, 1.6, 1.0, .3, 1, .35, LEAF + LIME[:1], "#8ad64a", Skin(upper), seed=5, shape=LEAF_LOW))
    fore = tube([(5.0, 6.5, .3), (5.35, 4.9, -.2), (5.2, 3.0, -.8)], [1.02, 1.32, .92], 12, 10, lambda t, a: mix(BARK, BARK2, t))
    fb = fuse([fore], .16, 380)
    fs = Skin(fb)
    vines = []
    for k in range(3):
        pts = [fs.outer(fore.at(.12 + .075 * i, 0)[0] * 0 + fore.path[min(int((.12 + .075 * i) * (len(fore.path) - 1)), len(fore.path) - 1)],
                        fore.at(.12 + .075 * i, (i / 9 + k / 3) % 1)[1])[0] + fore.at(.12 + .075 * i, (i / 9 + k / 3) % 1)[1] * .12 for i in range(10)]
        vines.append(tube(pts, [.17] * 10, 6, 28, VINE, "plain"))
    c.piece("RightLowerArm", (5.0, 6.3, .3), "RightUpperArm", fb, *vines,
            shingles(fore, (.08, .34), (-.45, .45), 2, 8, 1.3, .85, .35, 1, .2, LEAF + LIME[:2], "#8ad643", fs, seed=8))
    c.piece("RightHand", (5.2, 2.9, -.8), "RightLowerArm", hand((5.2, 3.05, -.8), (0, -1, -.22), (0, .22, -1), 1.5, 4, BARK2, curl=.35, thumb=1, nail=BONE, nail_len=.75))

    # ---- legs: short
    leg = tube([(1.55, 5.0, .5), (2.1, 3.4, -.1), (2.1, 2.2, .1)], [(1.35, 1.35), (1.2, 1.25), .95], 10, 7, LEAF[3])
    c.piece("RightUpperLeg", (1.6, 4.6, .5), "Torso", leg, shingles(leg, (.1, .95), (0, 1), 4, 9, 1.35, .95, .3, 1, .2, LEAF, "#7ccc46", seed=6, shape=LEAF_LOW))
    shin = tube([(2.1, 2.5, .1), (2.15, 1.5, .35), (2.15, .7, .2)], [.98, .9, .85], 10, 6, BARK)
    foot = fuse([box((2.15, .5, -.35), (1.9, 1.0, 2.5), bevel=.3, taper=(.8, .75), color=BARK2, kind="stud"), blob((2.15, .75, .4), (.9, .75, .9), 2, BARK2)], .14, 300)
    c.piece("RightLowerLeg", (2.1, 2.4, .1), "RightUpperLeg", shin, foot, claws((2.15, .42, -1.45), (0, -.05, -1), (1.25, 0, 0), 3, .85, .24, BONE, .3),
            shingles(shin, (.1, .55), (0, 1), 2, 8, 1.1, .8, .3, 1, .2, LEAF, LIME[0], seed=9, shape=LEAF_LOW))
    c.mirror("RightUpperArm", "RightLowerArm", "RightHand", "RightUpperLeg", "RightLowerLeg")
    c.finish()
    anims.biped(c, heavy=1.)
    return c
