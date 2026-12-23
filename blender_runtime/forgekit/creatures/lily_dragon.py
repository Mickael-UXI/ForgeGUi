"""Dragao Vitoria: baby water-lily dragon, a pet. Style: cute proportions, stud skin, friendly eyes with a highlight."""
from blender_runtime.forgekit import *
from blender_runtime.forgekit import anims

GREEN, GREEN2, MINT = "#37b36a", "#2a9159", "#bff0c4"
PINK, PINK2, LILY = "#ff86bd", "#ffd0e4", "#ff5fa2"
PAD, PAD2, INK, WHITE = "#7ad148", "#4fae3a", "#1c1530", "#ffffff"


def cute_eye(p, n, r, s):
    """Tall dark oval, colored lower half, two white dots: reads as friendly from any distance."""
    p, n = np.asarray(p, float), unit(n)
    F = frame(n)
    right, up = -F[:, 0], F[:, 1]
    oval = lambda k, c, off, dy=0., kind="plain": plate([(x * .78 * r * k, y * r * k + dy) for x, y in ngon(14, 1)], p + n * off, n, thick=.1, inset=.9, color=c, kind=kind)
    return join([oval(1.0, INK, 0), oval(.62, "#8b4dff", .06, -r * .24), plate(ngon(10, r * .3), p + n * .13 + up * r * .4 + right * r * .22, n, thick=.08, inset=.9, color=WHITE, kind="glow"),
                 plate(ngon(8, r * .14), p + n * .13 - up * r * .38 - right * r * .26, n, thick=.08, inset=.9, color=WHITE, kind="glow")])


def flower(at, up, size=1.):
    F, m = frame(up), []
    for k, (n, lean, l, c) in enumerate(((8, 1.3, 1.0, PINK2), (7, .75, .85, PINK), (5, .3, .62, LILY))):
        for i in range(n):
            a = 2 * math.pi * (i + k * .5) / n
            o = F[:, 0] * math.cos(a) + F[:, 1] * math.sin(a)
            m.append(leaf(at, unit(F[:, 2] + o * lean), unit(F[:, 2] - o * .5), l * size, .5 * size, curl=.12, color=c, tip=PINK2, kind="plain", shape=LEAF_LOW))
    return join(m + [blob(np.asarray(at, float) + F[:, 2] * size * .3, size * .2, 2, "#ffd33d", "glow")])


def lilypad(at, normal, forward, r):
    """Round leaf with the V notch and a raised rim."""
    o = [(math.cos(a) * r, math.sin(a) * r) for a in np.linspace(math.radians(108), math.radians(432), 16)] + [(0, r * .12)]
    m = [plate(o, at, normal, forward, .16, .88, PAD, "stud")]
    F = frame(normal, forward)
    for a in np.linspace(math.radians(120), math.radians(420), 8):
        d = -F[:, 0] * math.cos(a) + F[:, 1] * math.sin(a)
        c = np.asarray(at, float) + unit(normal) * .1
        m.append(ribbon([c + d * r * .12, c + d * r * .5, c + d * r * .88], [unit(normal)] * 3, [.12, .1, .05], PAD2, "plain", .05))
    return join(m)


def build():
    c = Creature("DragaoVitoria", pitch=.3)
    skinc = lambda t, a: MINT if .3 < a < .7 else GREEN
    trunk = tube([(0, 1.9, 1.2), (0, 2.05, .2), (0, 2.5, -.75)], [(.85, .8), (1.08, 1.02), (.78, .78)], 12, 8, skinc)
    body = fuse([trunk], .1, 420, 4)
    spikes = [leaf((0, y, z), (0, .9, .5), (0, .4, -1), l, .5, color=PINK, tip=PINK2, kind="plain", shape=LEAF_LOW) for y, z, l in ((3.22, -.55, .75), (3.08, .05, .85), (2.92, .65, .75), (2.68, 1.2, .55))]
    collar = [leaf(np.array([math.sin(a) * .72, 2.62 + math.cos(a) * .55, -.95 - math.cos(a) * .12]), (math.sin(a) * .9, math.cos(a) * .75 - .2, -.35), (0, .2, -1), .85, .5, color=PAD if i % 2 else PAD2, tip="#c9f07a")
              for i, a in enumerate(np.linspace(1.2, 2 * math.pi - 1.2, 9))]
    c.piece("Torso", (0, 2.0, .3), None, body, *spikes, *collar)

    skull = fuse([blob((0, 4.2, -1.55), (1.62, 1.42, 1.45), 3, GREEN), blob((0, 3.72, -2.55), (1.08, .72, .78), 3, GREEN2), blob((0, 3.5, -2.35), (1.1, .5, .9), 2, MINT),
                  *[blob((s * 1.05, 3.75, -2.1), (.55, .5, .5), 2, GREEN) for s in (1, -1)]], .12, 760, 5)
    hs = Skin(skull)
    face = []
    for s in (1, -1):
        q, n, _ = hs.outer((s * .72, 4.32, -2.2), (s * .52, .12, -1))
        face += [cute_eye(q, n * .6 + unit((s * .5, .1, -1)) * .4, .52, s)]
        q, n, _ = hs.outer((s * 1.08, 3.72, -2.1), (s * .75, 0, -1))
        face += [plate(ngon(8, .24, squash=(1.25, .75)), q, n, thick=.08, inset=.85, color=PINK, kind="plain"),
                 blob(hs.outer((s * .3, 3.92, -2.8), (s * .2, .5, -1))[0], (.11, .08, .08), 2, INK, "plain"),
                 crystal((s * .45, 3.32, -3.02), (0, -1, -.1), .3, .1, 4, .2, WHITE),
                 horn([(s * .72, 5.25, -1.2), (s * 1.05, 5.95, -.95), (s * 1.0, 6.5, -.55)], .3, 7, PINK, PINK2),
                 *[leaf((s * 1.42, 4.35 - .3 * k, -1.15 + .1 * k), (s * 1, .5 - .5 * k, .55), (0, .3, -1), 1.15 - .18 * k, .62, color=PAD if k % 2 else PAD2, tip="#c9f07a") for k in range(3)]]
    lipline = [hs.outer((x, 3.42 + abs(x) * .16, -2.4), (x * .5, -.12, -1))[0] + np.array([0, 0, -.01]) for x in np.linspace(-.8, .8, 9)]
    c.piece("Head", (0, 3.0, -.95), "Torso", skull, *face, tube(lipline, [.045] * 9, 4, 14, INK, "plain"), flower((.0, 5.42, -1.75), (.0, 1, -.75), .95))
    c.piece("RightWing", (.75, 2.95, .2), "Torso", tube([(.7, 2.9, .2), (1.5, 3.5, .5)], [.17, .12], 6, 4, GREEN2), lilypad((2.35, 3.95, .8), (-.35, .25, -1), (.6, 1, 0), 1.15))
    for name, x, z in (("RightFrontLeg", .72, -.62), ("RightBackLeg", .8, .95)):
        leg = tube([(x, 1.8, z), (x * 1.12, .95, z - .05), (x * 1.12, .42, z - .1)], [.5, .42, .4], 10, 6, GREEN)
        c.piece(name, (x, 1.75, z), "Torso", leg, blob((x * 1.12, .3, z - .26), (.47, .3, .55), 2, GREEN), *[blob((x * 1.12 + d * .24, .22, z - .72), (.13, .14, .16), 2, PINK2, "plain") for d in (-1, 0, 1)])
    P = [(0, 1.9, 1.75), (0, 1.65, 2.7), (0, 1.95, 3.6), (0, 2.75, 4.1)]
    for i, (n, par) in enumerate((("Tail", "Torso"), ("Tail2", "Tail"), ("Tail3", "Tail2"))):
        a = spline(P, 10)[i * 3:i * 3 + 4]
        c.piece(n, a[0], par, tube(a, [.6 - .13 * i] * 3 + [.47 - .13 * i], 10, 5, skinc, up=UP), *([flower(a[-1], (0, 1, .55), .7)] if i == 2 else []))
    c.mirror("RightWing", "RightFrontLeg", "RightBackLeg")
    c.finish(floor=.86, top=1.06, grain=.03)

    anims.quadruped(c)
    return c
