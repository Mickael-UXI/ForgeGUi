"""Icon models for the interface: chunky, saturated, readable at 48 px. Front is -z, about 2 units tall, centered at the origin."""
from forgekit import *

GOLD, GOLD2, GOLD3, INK, WHITE = "#ffc21f", "#ff9410", "#ffe680", "#1b1420", "#ffffff"
RED, RED2, BLUE, BLUE2, GREEN, GREEN2 = "#f5333f", "#b8152c", "#2f9bff", "#1a5fd0", "#4fd23c", "#1f8f34"
PURPLE, PURPLE2, STEEL, STEEL2, WOOD, WOOD2 = "#a24bff", "#6a22c9", "#c3d0dc", "#7d8ea3", "#b9692c", "#7d411c"

P = lambda o, c, n=(0, 0, -1), t=.3, col=GOLD, up=UP, inset=.86, kind="plain": plate(o, c, n, up, t, inset, col, kind)
circle = lambda r, n=20, sq=(1, 1): ngon(n, r, 0, sq)
rect = lambda w, h: [(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)]
starshape = lambda r, k=.5, n=5: [(math.sin(math.pi * i / n) * (r if i % 2 == 0 else r * k), math.cos(math.pi * i / n) * (r if i % 2 == 0 else r * k)) for i in range(2 * n)][::-1]


def disc(c, r, t, col, axis=UP, n=22, col2=None):
    a, c = unit(axis), np.asarray(c, float)
    return tube([c - a * t / 2, c + a * t / 2], [r, r], n, 2, (lambda q, w: col2 if col2 and .1 < q < .9 else col), "plain", caps=(False, False), up=FRONT if abs(a[1]) > .9 else UP)


def Cash():
    m = []
    for y, x in ((-.42, 0), (.22, .08)):
        m += [box((x, y, 0), (2.3, .58, 1.35), bevel=.06, color=GREEN), box((x, y, 0), (.62, .62, 1.4), bevel=.05, color=GOLD), *[box((x, y - .16 + .16 * i, 0), (2.33, .03, 1.38), bevel=0, color=GREEN2) for i in range(3)]]
    return join(m + [plate(circle(.34, 14), (.08, .54, 0), UP, FRONT, .08, .85, GOLD3, "plain")])


def Coin():
    one = lambda x, y, z, r: [disc((x, y, z), r, .28, GOLD, (0, 0, 1), 24), P(circle(r * .76), (x, y, z - .15), t=.1, col=GOLD2), P(starshape(r * .52, .5), (x, y, z - .22), t=.14, col=GOLD3)]
    return join(one(0, .12, 0, 1.0) + [disc((-.62, -.86, -.1), .62, .22, GOLD), disc((-.6, -.64, -.1), .62, .22, GOLD2), disc((.68, -.9, -.2), .6, .22, GOLD)])


def Gem(a="#3fd0ff", b="#1a7bf0", c="#d4f7ff"):
    top, mid = ngon(8, .72, 22.5), ngon(8, 1.12, 22.5)
    v = [(x, .72, z) for x, z in top] + [(x, .22, z) for x, z in mid] + [(0, -1.05, 0)]
    f = [tuple(range(8))[::-1]] + [(i, (i + 1) % 8, (i + 1) % 8 + 8, i + 8) for i in range(8)] + [(i + 8, (i + 1) % 8 + 8, 16) for i in range(8)]
    m = Mesh(v, f, a, "plain")
    if np.cross(m.v[f[1][1]] - m.v[f[1][0]], m.v[f[1][2]] - m.v[f[1][0]]) @ np.array([m.v[f[1][0]][0], 0, m.v[f[1][0]][2]]) < 0:
        m.f = [q[::-1] for q in m.f]
    m.c = np.array([rgb(c)] + [rgb([a, c, mix(a, b, .5)][i % 3]) for i in range(8)] + [rgb([b, a, mix(a, b, .5)][i % 3]) for i in range(8)])
    return m


def Gift(a=RED, b=GOLD):
    bow = [leaf((0, .72, 0), (s * 1, .55, 0), (0, .4, -1), 1.0, .85, .2, .35, .1, b, kind="plain") for s in (1, -1)]
    return join([box((0, -.42, 0), (1.85, 1.2, 1.7), bevel=.08, color=a), box((0, .38, 0), (2.1, .5, 1.95), bevel=.08, color=shade(a, 1.25)), box((0, -.4, 0), (.48, 1.24, 1.76), bevel=.04, color=b), box((0, .38, 0), (.5, .54, 2.0), bevel=.04, color=mix(b, WHITE, .3)), *bow, blob((0, .78, -.05), (.27, .24, .27), 2, GOLD2, "plain")])


def Crown():
    pts = [(math.cos(a), math.sin(a)) for a in np.linspace(0, 2 * math.pi, 11)[:-1]]
    m = [tube([(0, -.75, 0), (0, -.25, 0)], [1.02, 1.05], 20, 2, GOLD, "plain", caps=(False, False)), ring((0, -.72, 0), UP, 1.04, .12, 20, 5, GOLD2, "plain"), ring((0, -.28, 0), UP, 1.06, .09, 20, 5, GOLD3, "plain")]
    for i, (x, z) in enumerate(pts):
        h = 1.15 if i % 2 == 0 else .7
        m += [crystal((x * 1.0, -.35, z * 1.0), (x * .28, 1, z * .28), h, .42, 4, .2, GOLD, GOLD3, seed=i), blob((x * (1 + .27 * h), h - .28, z * (1 + .27 * h)), .15, 2, RED if i % 2 == 0 else GOLD3, "plain")]
    return join(m + [P(ngon(4, .28, squash=(.8, 1.1)), (0, -.5, -1.08), t=.2, col=RED), *[P(ngon(4, .17), (s * .62, -.5, -.9), (s * .6, 0, -1), t=.16, col=BLUE) for s in (1, -1)]])


def Potion(a=PURPLE, b="#e6c4ff"):
    glass = "#d6ecff"
    return join([tube([(0, -1.2, 0), (0, -.98, 0), (0, -.45, 0), (0, .02, 0)], [.45, .84, 1.02, .8], 18, 10, a, "plain", caps=(True, False)), tube([(0, .0, 0), (0, .3, 0), (0, .62, 0)], [.82, .5, .36], 16, 6, glass, "plain", caps=(False, False)),
                 ring((0, .02, 0), UP, .82, .07, 18, 5, b, "plain"), tube([(0, .55, 0), (0, .85, 0)], [.36, .36], 12, 2, glass, "plain", caps=(False, False)), ring((0, .84, 0), UP, .4, .1, 14, 5, WHITE, "plain"), tube([(0, .84, 0), (0, 1.22, 0)], [.3, .37], 10, 2, WOOD, "plain"),
                 P(starshape(.42, .45), (0, -.5, -1.03), t=.14, col=WHITE), blob((-.6, -.12, -.64), (.12, .2, .06), 2, WHITE, "plain"), *[blob(c, r, 2, b, "plain") for c, r in (((.62, -.2, -.78), .1), ((.5, -.92, -.78), .08), ((-.62, -.8, -.72), .1))]])


def Egg(a="#ffe9c9", b=GREEN):
    e = tube([(0, -1.05, 0), (0, -.75, 0), (0, -.1, 0), (0, .65, 0), (0, 1.1, 0)], [.12, .72, .92, .58, .1], 18, 14, a, "plain", caps=(False, False))
    s = Skin(e)
    return join([e] + [P(circle(r, 10), *s.outer((0, y, 0), (x, 0, -1))[:2], t=.1, col=b) for x, y, r in ((-.5, .25, .24), (.35, .55, .17), (.55, -.3, .28), (-.25, -.5, .2), (0, 0.0, .12))])


def Chest():
    m = [box((0, -.45, 0), (2.1, .95, 1.4), bevel=.07, color=WOOD), tube([(-1.05, .08, 0), (1.05, .08, 0)], [(.7, .62)] * 2, 14, 2, WOOD, "plain", caps=(False, False)), *[blob((s * 1.0, .08, 0), (.07, .68, .6), 3, WOOD2, "plain") for s in (1, -1)]]
    for x in (-.86, 0, .86):
        m += [box((x, -.45, 0), (.26, 1.0, 1.46), bevel=.04, color=GOLD), tube([(x - .13, .08, 0), (x + .13, .08, 0)], [(.74, .66)] * 2, 14, 2, GOLD, "plain", caps=(False, False))]
    return join(m + [box((0, .05, 0), (2.2, .2, 1.5), bevel=.04, color=GOLD2), box((0, -.02, -.8), (.5, .56, .2), bevel=.08, color=GOLD3), P(circle(.1, 10), (0, .04, -.92), t=.06, col=INK), P(rect(.08, .22), (0, -.1, -.92), t=.06, col=INK)])


def Gear(a=STEEL, b=STEEL2):
    o = []
    for i in range(8):
        for da, r in ((-.27, .76), (-.17, 1.08), (.17, 1.08), (.27, .76)):
            q = 2 * math.pi * i / 8 + da
            o.append((math.cos(q) * r, math.sin(q) * r))
    return join([P(o, (0, 0, 0), t=.62, col=a, inset=.93), P(circle(.6), (0, 0, -.28), t=.2, col=b), P(circle(.34), (0, 0, -.4), t=.14, col="#3a4656")])


def Calendar():
    m = [box((0, -.12, 0), (1.95, 1.8, .4), bevel=.12, color=WHITE), box((0, .56, -.02), (2.02, .56, .46), bevel=.12, color=RED)]
    m += [tube([(x, .62, -.3), (x, 1.12, -.12), (x, .8, .22)], [.09] * 3, 7, 7, STEEL, "plain") for x in (-.5, .5)]
    return join(m + [P(starshape(.52, .5), (0, -.36, -.23), t=.14, col=GOLD)])


def Book():
    m = [box((0, 0, 0), (1.55, 2.0, .5), bevel=.08, color=BLUE), box((.1, 0, .02), (1.5, 1.86, .34), bevel=.03, color=WHITE), box((-.7, 0, 0), (.22, 2.02, .54), bevel=.08, color=BLUE2)]
    return join(m + [P(starshape(.46, .5), (.1, .12, -.28), t=.1, col=GOLD), P(rect(.9, .14), (.1, -.62, -.28), t=.06, col=GOLD3)])


def Backpack():
    return join([blob((0, -.12, 0), (.95, 1.05, .62), 3, WOOD, "plain", 3.2), box((0, -.5, -.6), (1.15, .75, .36), bevel=.12, color=GOLD2), box((0, -.2, -.66), (1.25, .24, .36), bevel=.08, color=WOOD2), box((0, -.36, -.86), (.2, .3, .1), bevel=.03, color=GOLD3),
                 box((0, .55, -.38), (1.3, .5, .42), bevel=.14, color=WOOD2), tube([(-.3, .92, 0), (-.28, 1.25, 0), (.28, 1.25, 0), (.3, .92, 0)], [.1] * 4, 7, 9, WOOD2, "plain"), *[blob((s * .95, -.4, -.05), (.25, .5, .38), 2, WOOD2, "plain", 3) for s in (1, -1)]])


def Basket():
    m = [box((0, -.5, 0), (1.75, .95, 1.15), bevel=.1, taper=(1.2, 1.2), color=RED), box((0, .06, 0), (2.3, .3, 1.55), bevel=.1, color="#ff6a63")]
    m += [box((x, -.52, -.62 - .0), (.13, .6, .08), rot(-6, 0, 0), bevel=0, color=RED2) for x in (-.6, -.2, .2, .6)]
    return join(m + [tube([(-.85, .1, 0), (-.6, 1.05, 0), (.6, 1.05, 0), (.85, .1, 0)], [.12] * 4, 8, 13, STEEL, "plain")])


def Pin(a=RED):
    return join([blob((0, .32, 0), (.82, .82, .6), 3, a, "plain"), tube([(0, .05, 0), (0, -.55, 0), (0, -1.1, 0)], [(.7, .5), (.32, .26), (.03, .03)], 14, 7, a, "plain"), P(circle(.38), (0, .34, -.56), t=.2, col=WHITE)])


def Star(a=GOLD, b=GOLD3):
    return join([P(starshape(1.18, .54), (0, 0, 0), t=.75, col=a, inset=.62), P(starshape(.5, .54), (0, 0, -.42), t=.1, col=b)])


def Trophy():
    m = [tube([(0, -.15, 0), (0, .3, 0), (0, 1.0, 0)], [.3, .72, .82], 18, 7, GOLD, "plain", caps=(True, False)), ring((0, 1.0, 0), UP, .82, .1, 18, 5, GOLD3, "plain"), disc((0, .97, 0), .74, .04, GOLD2),
         tube([(0, -.2, 0), (0, -.6, 0)], [.16, .2], 10, 2, GOLD2, "plain", caps=(False, False)), disc((0, -.66, 0), .5, .18, GOLD), box((0, -.94, 0), (1.15, .4, 1.0), bevel=.07, color=WOOD2)]
    m += [tube([(s * .72, .8, 0), (s * 1.2, .75, 0), (s * 1.05, .2, 0), (s * .55, .15, 0)], [.1] * 4, 7, 11, GOLD, "plain") for s in (1, -1)]
    return join(m + [P(starshape(.36, .5), (0, .52, -.8), (0, -.12, -1), t=.14, col=WHITE)])


def Magnet():
    path = [(-.62, 1.0, 0), (-.68, .1, 0), (-.42, -.66, 0), (.42, -.66, 0), (.68, .1, 0), (.62, 1.0, 0)]
    return join([tube(path, [.34] * 6, 12, 22, lambda t, a: WHITE if t < .13 or t > .87 else RED, "plain", caps=(False, False), square=3.4, up=(0, 0, 1))]).move(R=rot(0, 0, -20))


def Fire():
    lick = lambda x, h, w, c, z, lean=0.: tube([(x, -.95, z), (x + lean * .4, -.35, z), (x + lean, .2 * h, z), (x + lean * .3, h - .9 + .2, z)], [w * .55, w, w * .62, .02], 10, 9, c, "plain")
    return join([lick(0, 2.0, .92, "#ff5a1f", 0, .16), lick(-.55, 1.45, .42, "#ff5a1f", .05, -.2), lick(.6, 1.3, .4, "#ff5a1f", .05, .22), lick(.02, 1.5, .62, GOLD2, -.42, .08), lick(.04, 1.05, .36, GOLD3, -.76)])


def Clock(a=RED):
    m = [disc((0, -.08, 0), 1.0, .5, a, (0, 0, 1), 26), P(circle(.78, 26), (0, -.08, -.26), t=.1, col=WHITE), P(rect(.12, .5), (0, .14, -.36), t=.08, col=INK), P(rect(.12, .4), (.17, -.08, -.36), t=.08, col=INK, up=(1, .02, 0)), P(circle(.1, 10), (0, -.08, -.4), t=.1, col=a)]
    return join(m + [box((0, 1.06, 0), (.34, .26, .3), bevel=.05, color=GOLD), *[box((s * .72, .82, 0), (.44, .2, .3), rot(0, 0, -s * 42), bevel=.05, color=GOLD) for s in (1, -1)]])


def Wheel():
    C, m = (RED, GOLD, GREEN, BLUE, PURPLE, "#ff5fae", GOLD2, "#27c8b8"), [disc((0, 0, .06), 1.12, .4, "#2b6f96", (0, 0, 1), 28)]
    for i, col in enumerate(C):
        a = np.linspace(i * math.pi / 4, (i + 1) * math.pi / 4, 5)
        o = [(0, 0)] + [(math.cos(q) * .95, math.sin(q) * .95) for q in a]
        m.append(P(o, (0, 0, -.18), t=.16, col=col, inset=.97))
    return join(m + [P(circle(.24, 14), (0, 0, -.3), t=.2, col=WHITE), P([(-.24, .3), (0, -.3), (.24, .3)], (0, 1.08, -.36), t=.24, col=GOLD3)])


def Rebirth():
    m = []
    for k, col in ((0, RED), (180, WHITE)):
        a = np.radians(np.linspace(18, 150, 9))
        m.append(tube([(math.cos(q) * .78, math.sin(q) * .78, 0) for q in a], [(.27, .2)] * 9, 8, 16, col, "plain", square=3.4, up=(0, 0, 1)).move(R=rot(0, 0, k)))
        m.append(P([(-.5, .1), (0, -.62), (.5, .1)], (.76, .12, 0), t=.42, col=col, up=(-.08, 1, 0)).move(R=rot(0, 0, k)))
    return join(m)


def Lock():
    return join([box((0, -.38, 0), (1.7, 1.3, .8), bevel=.18, color=GOLD), tube([(-.5, .2, 0), (-.5, .75, 0), (0, 1.12, 0), (.5, .75, 0), (.5, .2, 0)], [.17] * 5, 9, 15, STEEL, "plain"), P(circle(.21, 14), (0, -.24, -.42), t=.1, col=INK), P(rect(.15, .4), (0, -.52, -.42), t=.1, col=INK)])


def Shield():
    o = [(-.92, .85), (-.98, .1), (-.6, -.7), (0, -1.15), (.6, -.7), (.98, .1), (.92, .85), (0, 1.1)]
    return join([P(o, (0, 0, 0), t=.5, col=STEEL, inset=.86), P([(x * .74, y * .74) for x, y in o], (0, 0, -.24), t=.2, col=BLUE, inset=.86), P(starshape(.42, .5), (0, .04, -.36), t=.14, col=GOLD)])


def Boot(a="#ff7a1f"):
    m = [tube([(.25, 1.0, 0), (.22, .2, 0), (.18, -.35, 0)], [(.5, .48), (.46, .44), (.52, .48)], 12, 6, a, "plain", square=2.6, up=FRONT), tube([(.3, -.45, 0), (-.35, -.52, 0), (-.95, -.62, 0)], [(.48, .42), (.46, .36), (.34, .26)], 12, 7, a, "plain", square=2.6),
         box((-.2, -.95, 0), (2.0, .26, 1.0), bevel=.09, color=WHITE), box((.25, .95, 0), (1.12, .3, 1.02), bevel=.1, color=WHITE)]
    wing = [leaf((.35, .1 + .28 * i, -.5), (1, .5 + .2 * i, -.12), (0, .1, -1), 1.05 - .16 * i, .4, .08, .25, .1, WHITE, kind="plain") for i in range(3)]
    return join(m + wing).move((.05, 0, 0))


def Clover():
    m = []
    for k in range(4):
        q = math.radians(45 + 90 * k)
        d = np.array([math.cos(q), math.sin(q), 0])
        s = np.array([-d[1], d[0], 0])
        m += [blob(d * .62 + s * .2 * w, (.4, .4, .24), 3, GREEN, "plain") for w in (1, -1)] + [blob(d * .3, (.3, .3, .22), 2, GREEN, "plain"), leaf(d * .1 + np.array([0, 0, -.2]), d, (0, 0, -1), .75, .16, .03, .1, 0, "#a6f07c", kind="plain")]
    return join(m + [tube([(0, -.1, .05), (.12, -.75, .05), (.42, -1.2, .05)], [.1, .1, .08], 7, 7, GREEN2, "plain")])


def Ticket(a="#ff5a5a"):
    o = [(-1.15, .6), (-1.15, .22), (-.95, 0), (-1.15, -.22), (-1.15, -.6), (1.15, -.6), (1.15, -.22), (.95, 0), (1.15, .22), (1.15, .6)]
    return join([P(o, (0, 0, 0), t=.3, col=a, inset=.92), P(starshape(.36, .5), (-.12, 0, -.18), t=.1, col=GOLD3), *[P(rect(.07, .16), (.62, y, -.17), t=.06, col=WHITE) for y in (-.36, -.12, .12, .36)]]).move(R=rot(0, 0, 16))


def Codes():
    left, right = [(-.78, .02), (-.2, -.56), (-.2, .0), (-.5, .3)], [(-.2, -.56), (.8, .46), (.52, .74), (-.2, .0)]
    return join([box((0, 0, 0), (1.95, 1.95, .55), bevel=.16, color=BLUE), *[P([(-x, y) for x, y in o][::-1], (0, -.08, -.3), t=.14, col=WHITE, inset=.99) for o in (left, right)]]).move(R=rot(0, 0, 8))


def Paw():
    return join([blob((0, -.38, 0), (.72, .6, .34), 3, "#ff9a5a", "plain")] + [blob((x, y, 0), (.3, .38, .28), 2, "#ff9a5a", "plain") for x, y in ((-.86, .12), (-.34, .62), (.34, .62), (.86, .12))])


VARIANTS = {"PotionGreen": lambda: Potion("#43c94a", "#c8ffb0"), "PotionOrange": lambda: Potion("#ff9a1f", "#ffe3a0"), "GemRed": lambda: Gem("#ff5a6e", "#c0142c", "#ffd9de"), "GemGreen": lambda: Gem("#4fe07a", "#168f46", "#dcffe6"),
            "GiftBlue": lambda: Gift(BLUE, WHITE), "GiftGreen": lambda: Gift(GREEN, RED), "StarBlue": lambda: Star(BLUE, "#a8dcff")}
NAMES = ["Cash", "Coin", "Gem", "Gift", "Crown", "Potion", "Egg", "Chest", "Gear", "Calendar", "Book", "Backpack", "Basket", "Pin", "Star", "Trophy", "Magnet", "Fire", "Clock", "Wheel", "Rebirth", "Lock", "Shield", "Boot", "Clover", "Ticket", "Codes", "Paw"]
# yaw, pitch, roll of the camera pose that shows each one best (default 24, 14, 0)
POSE = {"Calendar": (16, 8, 4), "Gear": (14, 8, 0), "Clock": (12, 6, -6), "Wheel": (10, 6, 0), "Star": (12, 6, -8), "Shield": (16, 6, 0), "Ticket": (10, 10, 0), "Codes": (18, 10, 0), "Rebirth": (8, 4, 0), "Clover": (12, 4, 0), "Paw": (8, 4, -10), "Pin": (14, 6, 0),
        "Magnet": (16, 8, 0), "Fire": (6, 2, 0), "Gem": (18, 22, 0), "Cash": (32, 28, 0), "Coin": (18, 14, 0), "Book": (-24, 12, -8), "Boot": (12, 8, 0), "Lock": (18, 8, 0), "Chest": (28, 16, 0)}


def build(name):
    return VARIANTS[name]() if name in VARIANTS else globals()[name]()
