"""Cordel: block hero drawn like a woodcut booklet, half-moon leather hat, ribbon machete. Style: comic toon with ink lines."""
from blender_runtime.forgekit import *

SKIN, SKIN2, INK = "#b9743f", "#8f5429", "#1a1014"
LEATHER, LEATHER2, LEATHER3 = "#8a4b22", "#b9692c", "#5c2f16"
SHIRT, SCARF, PANTS, CREAM = "#19716f", "#e2412e", "#33405c", "#f4e4c1"
GOLD, STEEL, STEEL2 = "#f0ad2e", "#c9d3d6", "#8b9aa3"
RIBBONS = ["#e2412e", "#f0ad2e", "#19a08f", "#f4e4c1", "#d9508a"]


def star(p, n, r, color=GOLD, up=UP, thick=.12):
    o = [(math.sin(math.pi * i / 5) * (r if i % 2 == 0 else r * .45), math.cos(math.pi * i / 5) * (r if i % 2 == 0 else r * .45)) for i in range(10)][::-1]
    return plate(o, p, n, up, thick, .9, color, "plain")


def hatch(center, size, axis_n, n=4, color=INK, slant=.35, up=UP):
    """Gouge marks: short tapering strokes that make a flat block look carved."""
    F, m = frame(axis_n, up), []
    r, u, c = -F[:, 0], F[:, 1], np.asarray(center, float)
    for i in range(n):
        x, l = (i / max(n - 1, 1) - .5) * size[0], size[1] * (1 - .16 * ((i * 7) % 4))
        a, b = c + r * (x - slant * l / 2) - u * l / 2, c + r * (x + slant * l / 2) + u * l / 2
        m.append(ribbon([a, (a + b) / 2, b], [unit(axis_n)] * 3, [.015, .075, .02], color, "plain", .018, .03))
    return join(m)


def build():
    c = Creature("Cordel", outline=.045, smooth=0, toon=True)
    B = lambda p, s, col, bevel=.07, R=None, **kw: box(p, s, R, bevel=bevel, color=col, **kw)

    # torso: shirt, leather vest, crossed belts with studs, scarf
    t = [B((0, 3.05, 0), (2.0, 2.0, 1.0), SHIRT), B((.68, 3.02, 0), (.7, 1.9, 1.16), LEATHER), B((-.68, 3.02, 0), (.7, 1.9, 1.16), LEATHER), B((0, 3.02, .1), (1.5, 1.86, 1.0), LEATHER),
         B((0, 2.1, 0), (2.1, .3, 1.2), LEATHER3), B((0, 2.1, -.62), (.5, .42, .12), GOLD), B((0, 4.02, -.02), (1.5, .36, 1.2), SCARF)]
    for s in (1, -1):
        t.append(B((s * .02, 3.05, -.6), (.24, 2.35, .1), LEATHER2, .03, rot(0, 0, s * 42)))
        t += [box((s * (-.62 + .31 * k), 3.05 + (-.62 + .31 * k) * 1.08 * -1, -.67), (.13, .13, .08), rot(0, 0, 45), bevel=0, color=GOLD) for k in range(5) if k != 2]
        t.append(hatch((s * .78, 2.75, -.59), (.3, .7), (0, 0, -1), 3, LEATHER3, .2 * s))
        t.append(hatch((s * 1.0, 3.4, .2), (.5, .7), (s, 0, 0), 4, LEATHER3, .3))
    t += [star((0, 3.25, .62), (0, 0, 1), .52), hatch((.0, 2.5, .61), (1.0, .35), (0, 0, 1), 6, LEATHER3, .25), plate([(-.42, .16), (.42, .16), (.0, -.62)], (0, 3.9, -.66), (0, .1, -1), thick=.16, inset=.88, color=SCARF, kind="plain")]
    c.piece("Torso", (0, 2.1, 0), None, *t)
    for i, (n, par) in enumerate((("Scarf", "Torso"), ("Scarf2", "Scarf"))):
        z = .55 + .85 * i
        c.piece(n, (.3, 4.0, z), par, *[B((.3 + s * .22, 4.0 - .08 * i, z + .42), (.34 - .06 * i, .1, .95), SCARF, .03, rot(0, s * -9, 0)) for s in (1, -1)])

    # head: heavy brow, grin, half-moon hat with stars
    h = [B((0, 4.8, 0), (1.2, 1.2, 1.2), SKIN, .16), B((0, 4.72, -.68), (.24, .34, .2), SKIN2, .05), B((0, 5.28, .1), (1.26, .5, 1.2), INK, .1), B((0, 4.75, .56), (1.26, .8, .2), INK, .06)]
    for s in (1, -1):
        h += [plate([(-.17, -.15), (.17, -.15), (.17, .15), (-.17, .1)] if s > 0 else [(-.17, -.15), (.17, -.15), (.17, .1), (-.17, .15)], (s * .28, 4.88, -.62), (0, 0, -1), thick=.06, inset=.95, color=CREAM, kind="plain"),
              B((s * .23, 4.86, -.67), (.13, .2, .05), INK, 0), B((s * .3, 5.08, -.66), (.42, .12, .12), INK, .02, rot(0, 0, s * 17)), B((s * .64, 4.75, .05), (.14, .34, .3), SKIN2, .04), B((s * .62, 4.85, -.3), (.1, .5, .2), INK, .02)]
    h += [plate([(-.3, .05), (-.24, -.1), (.2, -.14), (.36, .1)], (.03, 4.44, -.63), (0, 0, -1), thick=.05, inset=.95, color=CREAM, kind="plain"), B((.03, 4.44, -.665), (.6, .03, .03), INK, 0), hatch((-.42, 4.5, -.605), (.16, .22), (0, 0, -1), 3, SKIN2, .4)]
    moon = [(math.cos(a) * 1.55, math.sin(a) * 1.12 - .1) for a in np.linspace(math.radians(-4), math.radians(184), 13)] + [(-1.0, .02), (-.5, .22), (0, .28), (.5, .22), (1.0, .02)]
    h += [plate(moon, (0, 5.32, -.5), (0, .12, -1), thick=.24, inset=.94, color=LEATHER, kind="plain"), plate([(x * .97, y * .95) for x, y in moon], (0, 5.32, -.18), (0, -.12, 1), thick=.2, inset=.94, color=LEATHER3, kind="plain"),
          B((0, 5.62, -.02), (1.36, .5, 1.3), LEATHER2, .12), B((0, 5.5, -.6), (1.5, .16, .14), CREAM, .03)]
    h += [star((x, y, -.7), (0, .12, -1), r) for x, y, r in ((0, 6.02, .3), (.68, 5.84, .2), (-.68, 5.84, .2))] + [hatch((s * 1.12, 5.72, -.655), (.35, .4), (0, .12, -1), 3, LEATHER3, .5 * s) for s in (1, -1)]
    c.piece("Head", (0, 4.1, 0), "Torso", *h)

    # arms and legs
    for s, side in ((1, "Right"), (-1, "Left")):
        c.piece(side + "UpperArm", (s * 1.5, 3.8, 0), "Torso", B((s * 1.52, 3.5, 0), (.98, 1.12, .98), SHIRT, .08), B((s * 1.56, 3.86, 0), (1.14, .42, 1.14), LEATHER, .08), star((s * 2.14, 3.86, 0), (s, 0, 0), .2),
                hatch((s * 2.02, 3.32, 0), (.6, .4), (s, 0, 0), 4, "#0f4a49", .3))
        c.piece(side + "LowerArm", (s * 1.52, 3.0, 0), side + "UpperArm", B((s * 1.52, 2.62, 0), (.88, .86, .88), SKIN, .08), B((s * 1.52, 2.72, 0), (1.02, .5, 1.02), LEATHER2, .07), B((s * 1.52, 2.72, 0), (1.08, .1, 1.08), CREAM, .02),
                B((s * 1.52, 2.12, 0), (.9, .46, .9), SKIN2, .1))
        c.piece(side + "UpperLeg", (s * .52, 2.0, 0), "Torso", B((s * .52, 1.55, 0), (.96, 1.05, .96), PANTS, .07), hatch((s * .55, 1.5, -.49), (.5, .6), (0, 0, -1), 4, "#1f2940", .25))
        c.piece(side + "LowerLeg", (s * .52, 1.15, 0), side + "UpperLeg", B((s * .52, .72, 0), (.92, .9, .92), PANTS, .06), B((s * .52, .46, 0), (1.04, .62, 1.04), LEATHER, .07), B((s * .52, .8, 0), (1.1, .12, 1.1), CREAM, .02),
                B((s * .52, .14, -.14), (1.04, .28, 1.34), LEATHER3, .06))
    # machete with a notch, a woodcut sun and five ribbons
    A = np.array([1.52, 2.05, -.1])
    z = lambda x, y, d: A + np.array([x, y, -d])
    blade = [(-.24, .5), (.3, .5), (.42, 1.6), (.62, 2.9), (.5, 3.7), (.05, 4.15), (-.3, 3.5), (-.18, 3.35), (-.32, 3.1), (-.26, 1.6)]
    w = [B(z(0, 0, .1), (.22, .3, 1.1), LEATHER3, .05), B(z(0, .0, .6), (.3, .85, .16), GOLD, .05), B(z(0, 0, -.5), (.32, .4, .2), GOLD, .06),
         plate([(-x, y - .0) for x, y in blade][::-1], A, (1, 0, 0), (0, 0, -1), .16, .8, STEEL, "plain"), plate([(-(x * .55 + .06), y * .9 + .28) for x, y in blade][::-1], A, (1, 0, 0), (0, 0, -1), .22, .9, STEEL2, "plain"),
         star(z(.12, -.06, 1.55), (1, 0, 0), .24, SCARF), star(z(-.12, -.06, 1.55), (-1, 0, 0), .24, SCARF)]
    c.piece("Weapon", A, "RightLowerArm", *w)
    for i, col in enumerate(RIBBONS[:3]):
        c.piece(f"Ribbon{i + 1}", z(0, 0, -.6), "Weapon", tube([z(0, -.02, -.6), z(.1 * (i - 1), -.35, -1.0), z(.22 * (i - 1), -.95, -1.15 - .1 * i), z(.3 * (i - 1), -1.6, -1.05)], [(.11, .035)] * 4, 4, 10, col, "plain"))

    # ---- fighting: light, light, launcher. Times come from the comic-combat reference.
    D = 2.6
    k = lambda *x: keys((0, 0), *x)
    c.anim("Idle", 1.6, {"Torso": {"y": wave(.05, 1, 0, -.12), "rx": wave(1.5, 1, 0, -6)}, "Head": {"rx": wave(2, 1, -.1, 5)}, "RightUpperArm": {"rx": wave(3, 1, .1, 34), "rz": wave(1, 1, 0, 8)}, "RightLowerArm": {"rx": wave(3, 1, 0, 48)},
                         "LeftUpperArm": {"rx": wave(3, 1, .15, 22), "rz": wave(1, 1, 0, -14)}, "LeftLowerArm": {"rx": wave(3, 1, .1, 62)}, "RightUpperLeg": {"rx": wave(1, 1, 0, -16), "rz": wave(0, 1, 0, 5)}, "LeftUpperLeg": {"rx": wave(1, 1, 0, 24), "rz": wave(0, 1, 0, -5)},
                         "RightLowerLeg": {"rx": wave(1, 1, 0, -12)}, "LeftLowerLeg": {"rx": wave(1, 1, 0, -20)}, "Scarf": {"rx": wave(10, 1, 0, -18)}, "Scarf2": {"rx": wave(14, 1, -.15, -12)}, **{f"Ribbon{i}": {"rx": wave(9, 1, -.1 * i), "rz": wave(6, 1, .1 * i)} for i in (1, 2, 3)}})
    c.anim("Combo", D, {
        "Torso": {"ry": k((.17, -48, "outCubic"), (.3, 42, "inExpo"), (.46, 46, "linear"), (.62, 62, "outCubic"), (.76, -40, "inExpo"), (.9, -44, "linear"), (1.32, -74, "outCubic"), (1.44, 58, "inExpo"), (1.95, 60, "linear"), (D, 0, "inOutCubic")),
                  "rx": k((.17, 4, "outQuad"), (.3, -14, "inExpo"), (1.32, 9, "outCubic"), (1.44, 14, "inExpo"), (1.95, 12, "linear"), (D, 0)), "z": k((.17, .3, "outQuad"), (.3, -.7, "inExpo"), (.62, -.6, "outQuad"), (.76, -1.4, "inExpo"), (1.32, -1.0, "outQuad"), (1.44, -2.2, "inExpo"), (1.95, -2.1, "linear"), (D, 0, "inOutCubic")),
                  "y": k((.17, -.2, "outQuad"), (.3, -.25, "inExpo"), (1.32, -.62, "outCubic"), (1.44, .3, "inExpo"), (1.7, .05, "inQuad"), (D, 0))},
        "Head": {"ry": k((.17, 40, "outCubic"), (.3, -34, "inExpo"), (.62, -50, "outCubic"), (.76, 34, "inExpo"), (1.32, 62, "outCubic"), (1.44, -46, "inExpo"), (1.95, -46, "linear"), (D, 0))},
        "RightUpperArm": {"rx": k((.17, 60, "outCubic"), (.3, 84, "inExpo"), (.62, 88, "outCubic"), (.76, 78, "inExpo"), (1.32, -34, "outCubic"), (1.44, 150, "inExpo"), (1.95, 156, "linear"), (D, 0, "inOutCubic")),
                          "rz": k((.17, 74, "outCubic"), (.3, -36, "inExpo"), (.62, -52, "outCubic"), (.76, 72, "inExpo"), (1.32, 34, "outCubic"), (1.44, -8, "inExpo"), (1.95, -8, "linear"), (D, 0, "inOutCubic"))},
        "RightLowerArm": {"rx": k((.17, 40, "outCubic"), (.3, 6, "inExpo"), (.62, 44, "outCubic"), (.76, 4, "inExpo"), (1.32, 30, "outCubic"), (1.44, 4, "inExpo"), (1.95, 8, "linear"), (D, 0))},
        "LeftUpperArm": {"rx": k((.17, 40, "outCubic"), (.3, -40, "inExpo"), (.76, 40, "inExpo"), (1.32, 50, "outCubic"), (1.44, -56, "inExpo"), (1.95, -50, "linear"), (D, 0)), "rz": k((.3, -30, "inExpo"), (.76, -20, "inExpo"), (1.44, -44, "inExpo"), (1.95, -40, "linear"), (D, 0))},
        "LeftLowerArm": {"rx": k((.17, 70, "outCubic"), (.3, 40, "inExpo"), (1.44, 30, "inExpo"), (D, 0))},
        "RightUpperLeg": {"rx": k((.17, -24, "outCubic"), (.3, -36, "inExpo"), (.76, 30, "inExpo"), (1.32, 6, "outCubic"), (1.44, -44, "inExpo"), (1.95, -40, "linear"), (D, 0))},
        "LeftUpperLeg": {"rx": k((.17, 20, "outCubic"), (.3, 40, "inExpo"), (.76, -34, "inExpo"), (1.32, 40, "outCubic"), (1.44, 34, "inExpo"), (1.95, 32, "linear"), (D, 0))},
        "RightLowerLeg": {"rx": k((.17, -10, "outCubic"), (.3, -18, "inExpo"), (.76, -30, "inExpo"), (1.32, -40, "outCubic"), (1.44, -20, "inExpo"), (D, 0))}, "LeftLowerLeg": {"rx": k((.3, -30, "inExpo"), (.76, -14, "inExpo"), (1.32, -54, "outCubic"), (1.44, -20, "inExpo"), (D, 0))},
        "Scarf": {"rx": k((.3, 30, "outExpo"), (.76, 26, "outExpo"), (1.44, 44, "outExpo"), (D, 0)), "ry": k((.17, 30), (.36, -44, "outExpo"), (.82, 40, "outExpo"), (1.5, -40, "outExpo"), (D, 0))}, "Scarf2": {"ry": k((.17, 24), (.42, -50, "outExpo"), (.88, 46, "outExpo"), (1.56, -46, "outExpo"), (D, 0))},
        **{f"Ribbon{i}": {"rx": k((.17, -30), (.34 + .03 * i, 60, "outExpo"), (.8 + .03 * i, -40, "outExpo"), (1.48 + .03 * i, 70, "outExpo"), (D, 0))} for i in (1, 2, 3)}},
        False, {.17: "Windup1", .3: "Hit1", .62: "Windup2", .76: "Hit2", 1.32: "Windup3", 1.44: "Launch"})
    return c.unstick()


def dummy():
    """Straw training dummy: something to hit in previews."""
    d = Creature("Boneco", outline=.045, smooth=0, toon=True)
    STRAW, STRAW2, ROPE = "#dcae4e", "#b98631", "#7a4a26"
    B = lambda p, s, col, R=None: brick(p, s, R, col, 3, .08, int(p[1] * 10), vary=.12)
    d.piece("Torso", (0, .3, 0), None, box((0, .3, 0), (.42, .8, .42), bevel=.05, color=ROPE), B((0, 2.2, 0), (2.1, 2.9, 1.3), STRAW), box((0, 1.6, 0), (2.2, .22, 1.4), bevel=.04, color=ROPE), box((0, 2.8, 0), (2.2, .22, 1.4), bevel=.04, color=ROPE),
            plate(ngon(14, .72), (0, 2.2, -.68), (0, 0, -1), thick=.1, inset=.92, color=CREAM, kind="plain"), plate(ngon(14, .48), (0, 2.2, -.72), (0, 0, -1), thick=.1, inset=.92, color=SCARF, kind="plain"), plate(ngon(12, .22), (0, 2.2, -.76), (0, 0, -1), thick=.1, inset=.92, color=CREAM, kind="plain"),
            *[leaf((x, .95, z), (x * .2, -1, z * .3), (0, 0, -1 if z < 0 else 1), .75, .4, color=STRAW2, tip=STRAW, kind="plain", shape=LEAF_LOW) for x in (-.8, -.4, 0, .4, .8) for z in (-.5, .5)])
    d.piece("Arms", (0, 3.1, 0), "Torso", box((0, 3.1, 0), (4.6, .36, .36), bevel=.05, color=ROPE), *[B((s * 1.85, 3.1, 0), (1.3, .85, .85), STRAW2) for s in (1, -1)])
    d.piece("Head", (0, 3.7, 0), "Torso", B((0, 4.45, 0), (1.5, 1.4, 1.4), STRAW), *[box((s * .34, 4.55, -.74), (.1, .42, .08), rot(0, 0, 45 * q), bevel=0, color=INK) for s in (1, -1) for q in (1, -1)], box((0, 4.1, -.74), (.62, .1, .08), bevel=0, color=INK),
            *[leaf((x, 5.1, 0), (x, 1, .1), (0, 0, -1), .95, .4, color=STRAW2, tip=STRAW, kind="plain", shape=LEAF_LOW) for x in (-.5, -.2, .1, .4)])
    return d
