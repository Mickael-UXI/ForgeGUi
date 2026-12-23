"""Map props in studs. Every function returns a Vox standing on y = 0. Add one: write the function, list it in PROPS.
Ground pieces come in the colors of each biome; the plan in luau/shared/MapPlan.luau decides where everything goes."""
import math
from blender_runtime.forgekit import Vox, disc, dice

WOOD, WOOD2, PALE = ["#7a4526", "#6b3a1f", "#85502d"], ["#5a3019", "#4c2814"], ["#f3efe4", "#e6e0d2", "#ffffff"]
LEAF, LEAF2, LIME = ["#2fae3a", "#27a035", "#3cbd40"], ["#1d8a37", "#187a31"], ["#8fdc3c", "#7fd034", "#a4e84e"]
STONE = ["#9aa2ad", "#8b939f", "#abb3bd"]
RED, WHITE, GOLD = "#e2322c", "#fbf7ee", "#ffc928"


def trunk(v, h, w=2, color=WOOD, flare=1, lean=(0, 0)):
    a = -(w // 2)
    for y in range(h):
        k = y / max(h - 1, 1)
        v.box(a + round(lean[0] * k * k), y, a + round(lean[1] * k * k), w, 1, w, color)
    if flare:
        for x, z in ((a - 1, a), (a + w, a + w - 1), (a, a + w), (a + w - 1, a - 1)):
            v.box(x, 0, z, 1, 1 + int(dice(x, 1, z, v.seed) > .5), 1, WOOD2 if color is WOOD else color)
    return v


# ------------------------------------------------------------------ trees

def Umbrella(seed=1, leaf=LEAF):
    """Wide flat tiers over a thin trunk: reads from very far and leaves the path visible."""
    v = trunk(Vox(seed=seed), 13)
    v.line([(0, 6, 0), (-4, 8.5, 1)], 1, WOOD)
    disc(v, (-5, 8, 1), 4.1, 1, leaf, .8); disc(v, (-5, 9, 1), 2.7, 1, leaf)
    disc(v, (0, 11, 0), 5.2, 1, LEAF2 if leaf is LEAF else leaf, .6)
    disc(v, (0, 12, 0), 8.4, 2, leaf, .9); disc(v, (0, 14, 0), 6.6, 1, leaf, .7); disc(v, (0, 15, 0), 4.4, 1, leaf); disc(v, (0, 16, 0), 2.2, 1, leaf)
    return v


def Embauba(seed=2):
    """Pale trunk with dark scars and a boxy bright crown: breaks the rhythm of brown trunks."""
    v = trunk(Vox(seed=seed), 14, 2, PALE, 0)
    for y, x, z in ((3, -1, -1), (4, 0, -1), (7, -1, 0), (8, -1, -1), (11, 0, 0), (5, 0, 0)):
        v.put(x, y, z, "#2a2a30")
    v.ball((0, 14.5, 0), (5, 3.6, 5), LIME, power=4, rough=.35)
    v.ball((2.5, 18, -.5), (3.2, 2.4, 3.2), LIME, power=4, rough=.3)
    return v


def _ipe(petals, seed):
    v = trunk(Vox(seed=seed), 9, 2, WOOD, 1, (1, 0))
    v.line([(1, 7, 0), (5, 11, 1)], 1.4, WOOD).line([(0, 6, 0), (-4, 10, -1)], 1.4, WOOD)
    for c, r in (((0, 13.5, 0), 4.6), ((5, 12, 1.5), 3.5), ((-5, 11.5, -1), 3.7), ((-1, 11.5, 4), 3.2), ((1.5, 11.8, -4), 3.3)):
        v.ball(c, (r, r * .78, r), petals, rough=.4)
    for i in range(26):           # petals on the grass tie the tree to the ground
        a, r = i * 2.4, 2.2 + 5.6 * dice(i, 0, 0, seed)
        v.put(int(math.cos(a) * r), 0, int(math.sin(a) * r), petals)
    return v


def IpeAmarelo(): return _ipe(["#ffcf1f", "#ffbd12", "#ffe04a"], 3)
def IpeRosa(): return _ipe(["#f58fdc", "#e874cf", "#ffb0ea"], 4)
def IpeRoxo(): return _ipe(["#b05cf0", "#9a45de", "#c883ff"], 5)


def Mangueira(seed=6, fruit=(RED, GOLD)):
    v = trunk(Vox(seed=seed), 7, 2)
    v.ball((0, 11, 0), (6.4, 5.2, 6.4), LEAF, rough=.35, flat=6).ball((3.5, 8.5, -3), (3.4, 2.8, 3.4), LEAF, rough=.3).ball((-3.5, 9, 2.5), (3.6, 3, 3.6), LEAF2, rough=.3)
    return v.recolor(lambda x, y, z, c: fruit[(x + z) % 2] if y > 6 and dice(x, y, z, 9) > .955 else c)


def Buriti(seed=7):
    v = Vox(seed=seed)
    v.line([(0, 0, 0), (.6, 6, 0), (2, 12, 0), (3.4, 16, 0)], (2.4, 2, 2, 2), ["#a3703c", "#8f5f31"])
    top = (3.5, 16.5, 0)
    for i in range(9):
        a = i * math.tau / 9
        pts = [(top[0] + math.cos(a) * r, top[1] + h, top[2] + math.sin(a) * r) for r, h in ((0, 0), (3, 2.2), (6, 1.4), (8.4, -1.6))]
        v.line(pts, (2, 2, 1.6, 1), LEAF if i % 2 else LIME)
    for x, z in ((3, 1), (4, -2), (2, -1), (4, 1)):
        v.box(x, 14, z, 1, 2, 1, "#c4472a")
    return v


def Mandacaru(seed=8):
    ribs = lambda x, y, z: "#2f9a4e" if (x + z) % 2 else "#267f42"
    v = Vox(seed=seed).box(-1, 0, -1, 2, 13, 2, ribs)
    for s, y, h in ((1, 5, 6), (-1, 3, 7)):
        v.box(1 if s > 0 else -4, y, -1, 3, 2, 2, ribs).box(3 if s > 0 else -5, y, -1, 2, h, 2, ribs)
        v.box(3 if s > 0 else -5, y + h, -1, 2, 1, 2, "#ff6fb5")
    v.box(-1, 13, -1, 2, 1, 2, "#ff6fb5").box(0, 14, 0, 1, 1, 1, GOLD)
    return v


def Araucaria(seed=9):
    """The candelabra pine of the south: bare trunk, tiers that turn up at the rim."""
    v = trunk(Vox(seed=seed), 19, 2)
    for y, r in ((11, 5.4), (14, 7.6), (17, 6.2), (20, 3.4)):
        disc(v, (0, y, 0), r - .8, 1, LEAF2, .3)
        for i in range(int(r * 3)):
            a = i * math.tau / int(r * 3)
            x, z = int(math.floor(math.cos(a) * (r - .4))), int(math.floor(math.sin(a) * (r - .4)))
            v.box(x, y, z, 1, 3 if i % 2 else 2, 1, LEAF2 if i % 3 else ["#2c9a4a"])
    return v


def Cogumelao(seed=10, cap="#39e6ff", spot="#ff5ce1"):
    v = Vox(seed=seed)
    v.line([(0, 0, 0), (.6, 5, 0), (0, 10, 0)], (3.2, 2, 2.2), ["#d8d0f0", "#c3b8e6"])
    disc(v, (0, 10, 0), 6.2, 1, ["#6b56c8", "#5d49b6"]); disc(v, (0, 11, 0), 6.8, 1, cap, 0, "glow")
    v.ball((0, 11.5, 0), (6, 3.8, 6), ["#5b3fd0", "#4c33ba", "#6d50e2"], flat=12)
    return v.recolor(lambda x, y, z, c: c) if not spot else _spots(v, spot)


def _spots(v, spot):
    for (x, y, z), (c, k) in list(v.d.items()):
        if k == "stud" and y >= 12 and dice(x // 2, y // 2, z // 2, 5) > .78:
            v.d[x, y, z] = (spot, "glow")
    return v


def Samauma(seed=11):
    """Landmark tree: buttress roots, a crown the size of a house, visible from the previous biome."""
    v = Vox(seed=seed)
    v.line([(0, 0, 0), (0, 12, 0), (0, 25, 0)], (7, 5, 4.4), WOOD)
    for i in range(6):
        a = i * math.tau / 6 + .3
        v.line([(math.cos(a) * 7.5, 0, math.sin(a) * 7.5), (math.cos(a) * 3.4, 4, math.sin(a) * 3.4), (0, 10, 0)], (1.6, 2.2, 1.6), WOOD2)
    for c, r in (((0, 29, 0), (11, 7, 11)), ((9, 25, 3), (7, 5, 7)), ((-9, 26, -2), (7.4, 5, 7.4)), ((1, 25, 9), (6.6, 4.6, 6.6)), ((-1, 25.5, -9), (6.6, 4.8, 6.6)), ((0, 35, 0), (7, 4.6, 7))):
        v.ball(c, r, LEAF, rough=.3)
    for x, z, n in ((7, 3, 5), (-8, 0, 7), (2, 9, 4), (-2, -9, 6), (4, -6, 3)):
        v.box(x, 20 - n, z, 1, n, 1, LIME)
    return v.recolor(lambda x, y, z, c: (RED if dice(x, y, z, 2) > .985 else GOLD if dice(x, y, z, 4) > .985 else c) if y > 21 else c)


# ------------------------------------------------------------------ low plants (never taller than the knee inside the lane)

def Tufo(leaf=LIME, seed=20):
    v = Vox(.5, seed=seed)
    for i in range(11):
        a, r = i * 2.4, .6 + i * .28
        x, z = int(math.cos(a) * r), int(math.sin(a) * r)
        v.box(x, 0, z, 1, 1 + int(dice(i, 2, 0, seed) * 3.4), 1, leaf)
    return v


def _flores(colors, seed, heart=GOLD):
    v = Vox(.5, seed=seed)
    for i in range(6):
        a, r = i * 2.4 + seed, 1.2 + i * .75
        x, z, h = int(math.cos(a) * r), int(math.sin(a) * r), 2 + int(dice(i, 0, 1, seed) * 3)
        v.box(x, 0, z, 1, h, 1, LEAF)
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            v.put(x + dx, h, z + dz, colors)
        v.put(x, h, z, heart).put(x, h + 1, z, colors)
    return v


def FlorVermelha(): return _flores(["#ff4a3d", "#ff6a4a"], 21)
def FlorAzul(): return _flores(["#5a7dff", "#7a9bff"], 22)
def FlorRosa(): return _flores(["#ff9be8", "#f7b8f2"], 23, WHITE)
def FlorBranca(): return _flores([WHITE, "#eeeaf8"], 24)
def FlorLuz():
    v = _flores(["#57f0ff"], 25, "#ffffff")
    for p, (c, k) in list(v.d.items()):
        if c == "#57f0ff":
            v.d[p] = (c, "glow")
    return v


def Girassol(seed=26):
    v = Vox(.75, seed=seed).box(0, 0, 0, 1, 9, 1, LEAF).box(-2, 3, 0, 2, 1, 1, LEAF).box(1, 5, 0, 2, 1, 1, LEAF)
    for x in range(-3, 4):
        for y in range(-3, 4):
            r = math.hypot(x, y)
            if r <= 3.3:
                v.put(x, 11 + y, -1, ["#5b3416", "#6b3f1c"] if r < 1.6 else ["#ffd21f", "#ffc107"])
    return v


def Cogumelo(seed=27):
    v = Vox(.5, seed=seed).box(-1, 0, -1, 2, 4, 2, PALE)
    disc(v, (0, 4, 0), 4, 1, RED); disc(v, (0, 5, 0), 3.2, 1, RED); disc(v, (0, 6, 0), 1.6, 1, RED)
    for p in ((-3, 4, -2), (2, 4, -3), (0, 6, 0), (2, 5, 1), (-3, 5, 1), (-1, 5, -3)):
        if p in v.d:
            v.put(*p, WHITE)
    return v


def Arbusto(seed=28, leaf=LEAF):
    v = Vox(seed=seed).ball((0, 1, 0), (3.4, 2.6, 2.6), leaf, flat=0, rough=.3).ball((2.5, .6, 1), (2.2, 1.9, 2), LIME if leaf is LEAF else leaf, flat=0)
    return v.recolor(lambda x, y, z, c: RED if dice(x, y, z, 8) > .95 else c)


def Pedra(seed=29, tones=STONE):
    return Vox(seed=seed).ball((0, .4, 0), (3.2, 2.6, 2.5), tones, flat=0, rough=.35).ball((2.6, 0, 1.4), (1.8, 1.6, 1.6), tones, flat=0)


def Toco(seed=30):
    v = Vox(.5, seed=seed).box(-3, 0, -3, 6, 4, 6, WOOD).box(-2, 4, -2, 4, 1, 4, ["#d8a467", "#c99555"]).box(3, 0, -1, 2, 1, 2, WOOD2).box(-5, 0, 0, 2, 2, 2, WOOD2)
    return v.box(2, 5, 1, 1, 1, 1, RED)


def Vitoria(seed=31):
    """Giant water lily for the river."""
    v = Vox(.5, seed=seed)
    disc(v, (0, 0, 0), 5.4, 1, ["#3fae3f", "#4fc04a"])
    for i in range(30):
        a = i * math.tau / 30
        v.put(int(math.floor(math.cos(a) * 5)), 1, int(math.floor(math.sin(a) * 5)), "#c94f6a")
    for x, z in ((0, 0), (1, 0), (0, 1), (-1, 0), (0, -1)):
        v.put(x + 1, 1 + (x == z == 0), z + 1, ["#ff8fd0", "#ffc4ea"])
    return v


def Junco(seed=32):
    v = Vox(.5, seed=seed)
    for i in range(7):
        a, r = i * 2.4, .8 + i * .4
        x, z, h = int(math.cos(a) * r), int(math.sin(a) * r), 5 + int(dice(i, 0, 0, seed) * 6)
        v.box(x, 0, z, 1, h, 1, LEAF).box(x, h, z, 1, 3, 1, "#8a5128")
    return v


# ------------------------------------------------------------------ things people built: one per zone tells a story

def Cerca():
    v = Vox(.5).box(-1, 0, -1, 2, 6, 2, WOOD).box(7, 0, -1, 2, 5, 2, WOOD).box(-8, 2, 0, 16, 1, 1, ["#a4683a", "#96602f"]).box(-8, 4, 0, 16, 1, 1, ["#a4683a", "#96602f"])
    return v


def Mastro():
    """Festa junina pole: marks every stage and gives the scale."""
    v = Vox(seed=40).box(-2, 0, -2, 4, 1, 4, STONE).box(-1, 1, -1, 2, 13, 2, lambda x, y, z: RED if (y // 2) % 2 else WHITE).box(-2, 14, -2, 4, 1, 4, GOLD)
    return v.ball((0, 17, 0), (2.6, 2.4, 2.6), ["#f58fdc", "#e874cf"])


def Bandeirinhas():
    """Bunting across the lane; the ends hang on two poles 64 studs apart."""
    v, tones = Vox(1.), ["#ff4a3d", "#ffd21f", "#3f8cff", "#3fc95a", "#ff7ad9"]
    for i in range(-32, 32):
        y = round((abs(i + .5) / 32) ** 2 * 7)
        v.box(i, y, 0, 1, 1, 1, "#f6efdd")
        if i % 4 in (0, 1, 2):
            c = tones[(i // 4) % 5]
            v.box(i, y - 3, 0, 1, 3, 1, c)
            if i % 4 != 1:
                v.put(i, y - 4, 0, c)
    return v


def Portal(top=("#ffcf1f", "#ffbd12"), seed=41):
    """Gate of a biome. The board is empty: the name goes on it as a SurfaceGui, so it can be translated."""
    v = Vox(2., 2, seed)
    for s in (-1, 1):
        v.box(-12 if s < 0 else 9, 0, -1, 3, 2, 3, STONE).box(-12 if s < 0 else 10, 2, 0, 2, 11, 1, WOOD)
        v.ball((-11 if s < 0 else 11, 13.5, .5), (3, 2, 2), list(top), rough=.3)
    v.box(-12, 11, 0, 24, 1, 1, WOOD2).box(-8, 10, -1, 16, 3, 1, ["#c98a4a", "#b97b3d", "#d59a58"]).box(-9, 13, -1, 18, 1, 2, list(top)).box(-9, 9, -1, 18, 1, 2, WOOD2)
    return v


def _casa(wall, roof, trim, seed):
    v = Vox(seed=seed).box(-7, 0, -5, 14, 1, 10, STONE).box(-6, 1, -4, 12, 7, 8, wall)
    for x in (-6, 5):
        v.box(x, 1, -4, 1, 7, 1, trim)
    v.box(-6, 7, -4, 12, 1, 1, trim)
    for i in range(6):            # stepped roof with a tile edge
        v.box(-8, 8 + i, -7 + i, 16, 1, 14 - 2 * i, roof)
        if i < 5:
            for z in range(-3 + i, 3 - i):
                for x in (-6, 5):
                    v.put(x, 8 + i, z, wall)
    v.box(-1, 1, -5, 3, 5, 1, WOOD2).put(1, 3, -6, GOLD)
    for x in (-5, 3):
        v.box(x, 3, -5, 2, 3, 1, ["#9fe3ff", "#c9f1ff"]).box(x, 2, -6, 2, 1, 1, WOOD).box(x, 3, -6, 2, 1, 1, ["#ff5a4a", "#ffd21f", "#ff8fd0"])
    v.box(3, 12, 1, 2, 4, 2, STONE)
    return v


def CasaAzul(): return _casa(["#fbf7ee", "#f0eadb"], ["#2f77e0", "#2566c8", "#3c87ee"], "#6b3a1f", 42)
def CasaTelha(): return _casa(["#ffe9b8", "#f7dca0"], ["#d2432c", "#bb3722", "#e0553b"], "#2f8f5b", 43)


def Palafita(seed=44):
    v = Vox(seed=seed)
    for x in (-6, 5):
        for z in (-5, 4):
            v.box(x, 0, z, 1, 6, 1, WOOD2)
    v.box(-8, 6, -7, 16, 1, 14, ["#b9824a", "#a8733e"]).box(-5, 7, -4, 10, 6, 8, ["#3fbfa8", "#36ad98"]).box(-1, 7, -5, 2, 4, 1, WOOD2).box(-4, 9, -5, 2, 2, 1, "#ffe08a").box(2, 9, -5, 2, 2, 1, "#ffe08a")
    for i in range(5):
        v.box(-7, 13 + i, -6 + i, 14, 1, 12 - 2 * i, ["#d9b45a", "#c9a24a", "#e6c56e"])
    for i in range(6):
        v.box(-1, 5 - i, -8 - i, 2, 1, 1, WOOD)
    return v


def Capela(seed=45):
    v = Vox(seed=seed).box(-5, 0, -6, 10, 1, 13, STONE).box(-4, 1, -5, 8, 9, 11, [WHITE, "#efe9dc"])
    for i in range(4):
        v.box(-5 + i, 10 + i, -5, 10 - 2 * i, 1, 11, ["#d2432c", "#bb3722"])
    v.box(-2, 1, -7, 4, 14, 3, [WHITE, "#efe9dc"]).box(-1, 1, -8, 2, 4, 1, "#2f77e0").box(-1, 10, -8, 2, 2, 1, "#4a3320").box(-1, 11, -8, 2, 1, 1, GOLD)
    for i in range(2):
        v.box(-2 + i, 15 + i, -7 + i, 4 - 2 * i, 1, 3 - 2 * i, ["#2f77e0"])
    return v.box(0, 17, -6, 1, 3, 1, GOLD).box(-1, 18, -6, 3, 1, 1, GOLD)


def Moinho(seed=46):
    v = Vox(seed=seed)
    for y in range(17):
        disc(v, (0, y, 0), 5.6 - y * .13, 1, STONE if y < 2 else [WHITE, "#efe9dc"], .3 if y < 3 else 0)
    disc(v, (0, 9, 0), 4.9, 1, WOOD)
    for i in range(6):
        disc(v, (0, 17 + i, 0), 5.2 - i * .85, 1, ["#e2322c", "#c92a26"])
    v.box(-1, 23, -1, 2, 2, 2, GOLD).box(-1, 1, -6, 2, 5, 1, WOOD2).box(-1, 11, -6, 2, 2, 1, "#4a3320")
    return v.box(-1, 14, -7, 2, 2, 3, WOOD2)


def MoinhoPas():
    """Blades alone, centered on the hub, so the game can spin them. The plan puts them on Moinho."""
    v = Vox(seed=47)
    v.box(-1, -1, 0, 2, 2, 2, GOLD)
    for i in range(1, 13):
        for x, y, w, h in ((-1, i, 1, 1), (0, -1 - i, 1, 1), (i, 0, 1, 1), (-1 - i, -1, 1, 1)):
            v.box(x, y, 0, w, h, 1, WOOD2)
        if i > 2:
            c = RED if (i // 2) % 2 else WHITE
            v.box(0, i, 0, 3, 1, 1, c).box(-3, -1 - i, 0, 3, 1, 1, c).box(i, -3, 0, 1, 3, 1, c).box(-1 - i, 0, 0, 1, 3, 1, c)
    return v


def Balao(seed=48):
    tones = ["#ff4a3d", "#ffd21f", "#3fc95a", "#3f8cff", "#ff7ad9", "#ff9a2f"]
    v = Vox(2., 2, seed)
    v.ball((0, 12, 0), (6.4, 6.8, 6.4), lambda x, y, z: tones[int((math.atan2(z + .5, x + .5) + math.pi) / math.tau * 6) % 6], flat=6)
    disc(v, (0, 5, 0), 3, 1, GOLD)
    for x, z in ((-2, -2), (1, -2), (-2, 1), (1, 1)):
        v.box(x, 2, z, 1, 3, 1, WOOD2)
    return v.box(-2, 0, -2, 4, 2, 4, ["#a4683a", "#96602f"]).box(-1, 1, -1, 2, 1, 2, WOOD2)


def Poco(seed=49):
    v = Vox(seed=seed)
    for y in range(3):
        disc(v, (0, y, 0), 3.4, 1, STONE)
    disc(v, (0, 2, 0), 2.2, 1, ["#3f8cff"])
    v.box(-3, 3, 0, 1, 5, 1, WOOD).box(2, 3, 0, 1, 5, 1, WOOD).box(-3, 7, 0, 6, 1, 1, WOOD2)
    for i in range(3):
        v.box(-5, 8 + i, -3 + i, 10, 1, 7 - 2 * i, ["#d2432c", "#bb3722"])
    return v


def Barraca(a=RED, seed=50):
    v = Vox(seed=seed)
    for x in (-7, 6):
        for z in (-3, 3):
            v.box(x, 0, z, 1, 10, 1, WOOD)
    v.box(-7, 0, -3, 14, 4, 2, ["#b9824a", "#a8733e"]).box(-8, 4, -4, 16, 1, 3, ["#d59a58"])
    for z in range(-5, 5):
        for x in range(-8, 8):
            c = a if (x // 2) % 2 else WHITE
            v.put(x, 10 + (z + 5) // 4, z, c)
            if z == -5:
                v.put(x, 9, z, c)
                if (x // 2) % 2:
                    v.put(x, 8, z, c)
    for i, c in enumerate(("#ff4a3d", "#ffd21f", "#3fc95a", "#ff9a2f")):
        v.box(-6 + i * 3, 5, -3, 2, 1, 2, c)
    return v


def BarracaAzul(): return Barraca("#3f8cff", 51)


def Feno(seed=52):
    straw = lambda x, y, z: "#8a5a22" if x in (-2, 1) and y % 3 == 1 else ["#f2c94c", "#e6b93c", "#ffd96a"][int(dice(x, y, z, 3) * 2.99)]
    return Vox(seed=seed).box(-4, 0, -2, 8, 3, 4, straw).box(-2, 3, -2, 5, 3, 4, straw)


def Canoa(seed=53):
    v = Vox(.75, seed=seed)
    for z in range(-9, 9):
        w = max(1, round(3 * (1 - (abs(z + .5) / 9.4) ** 3)))
        up = int(abs(z + .5) > 6.5) + int(abs(z + .5) > 8)
        v.box(-w, up, z, 2 * w, 1, 1, WOOD).box(-w - 1, 1 + up, z, 1, 1, 1, ["#ff9a2f"]).box(w, 1 + up, z, 1, 1, 1, ["#ff9a2f"])
    return v.box(-3, 1, -1, 6, 1, 2, ["#d59a58"]).line([(2, 2, -4), (6, 4, 3)], 1, ["#d59a58"])


def Lampiao():
    v = Vox(.75).box(-1, 0, -1, 2, 1, 2, STONE).box(0, 1, 0, 1, 10, 1, "#2a2a34").box(0, 10, -3, 1, 1, 4, "#2a2a34").box(-1, 6, -4, 3, 1, 3, "#2a2a34").box(-1, 9, -4, 3, 1, 3, "#2a2a34")
    return v.box(-1, 7, -4, 3, 2, 3, "#ffc34a", "glow")


def Trofeu(seed=54):
    """End of the race: a golden macaw on a podium."""
    v = Vox(2., 2, seed)
    for y, r in ((0, 9), (1, 9), (2, 7), (3, 7), (4, 5), (5, 5)):
        disc(v, (0, y, 0), r, 1, [WHITE, "#efe9dc"] if (y // 2) % 2 else ["#ff4a3d", "#e2322c"])
    g, g2 = ["#ffc928", "#ffb81a", "#ffdb55"], ["#f59a12", "#e78a08"]
    v.ball((0, 11, 0), (3.2, 4.6, 3), g).ball((0, 16, -.5), (2.6, 2.5, 2.6), g)
    v.box(-1, 14, -5, 2, 3, 2, g2).box(-1, 13, -5, 2, 1, 1, g2)
    for s in (-1, 1):
        for i in range(6):
            v.box((3 if s > 0 else -4) + s * i, 9 + i, 0, 1, 6 - i // 2, 2, g2 if i % 2 else g)
        v.put(2 if s > 0 else -3, 17, -2, "#201a2c")
    v.box(-1, 5, 2, 2, 5, 2, g2)
    for i in range(3):
        v.box(-1, 18 + i, -1 + i, 2, 1, 1, "#ff4a3d")
    return v


# ------------------------------------------------------------------ sky and horizon

def Nuvem(seed=60):
    t = [WHITE, "#ffffff", "#eef4ff"]
    return Vox(2., 2, seed).ball((0, 1.5, 0), (7, 2.6, 3.6), t, flat=0, power=3).ball((-2, 3, 0), (3.6, 2.8, 2.8), t, flat=1).ball((3, 2.6, .5), (3, 2.2, 2.6), t, flat=1)


def NuvemGrande():
    t = [WHITE, "#ffffff", "#eef4ff"]
    return Vox(2., 2, 61).ball((0, 1.5, 0), (12, 3, 5), t, flat=0, power=3).ball((-4, 4, 0), (5, 4, 4), t, flat=1).ball((4, 3.6, 1), (5, 3.4, 3.6), t, flat=1)


def peak(tones, cap, seed, mesa=False):
    """Mountain in cells of 4 studs. mesa: flat top like a chapada, with colored layers."""
    v = Vox(4., 2, seed)
    for y in range(15 if mesa else 19):
        r = (8.6 - (.9 if y in (4, 9) else 0) - y * .12) if mesa else 8.6 * (1 - y / 19.5) ** .8
        for x in range(-10, 10):
            for z in range(-10, 10):
                n = r + 1.7 * math.sin(math.atan2(z, x) * 5 + seed) * (1 - y / 26) + dice(x, 0, z, seed) * 1.1 - .6
                if math.hypot(x + .5, (z + .5) * 1.15) <= n:
                    c = cap if (y >= 14 if mesa else y + dice(x, 1, z, seed) * 4 > 14) else tones[(y // 2) % len(tones)] if mesa else tones
                    v.put(x, y, z, c)
    return v


# ------------------------------------------------------------------ ground, in the colors of a biome

def Chao(a, b, speck, seed):
    """32 x 32 floor slab: checkerboard of two close tones, so speed is visible, and a few loose flowers."""
    def tone(x, y, z):
        r = dice(x, y, z, seed)
        return speck[int(r * 1e4) % len(speck)] if speck and r > .985 else a if (x // 2 + z // 2) % 2 else b
    return Vox(2., 2, seed).box(-8, 0, -8, 16, 1, 16, tone)


def Barranco(rock, grass, seed, vines=None):
    """32 studs of cliff, 20 tall: patches of tone, ribs, buried stones and a lip that drips over the edge."""
    v = Vox(2., 2, seed)
    for x in range(-8, 8):
        rib = int(dice((x + 40) // 3, 0, 0, seed) > .72)
        for y in range(10):
            patch = dice((x + 40) // 3, y // 2, 5, seed)
            c = rock[0] if patch < .55 else rock[1] if patch < .85 else rock[2]
            v.box(x, y, -rib, 1, 1, 3 + rib, STONE[0] if dice(x, y, 1, seed) > .965 else c)
        drop = 1 + int(dice(x, 9, 9, seed) * 3.2)
        v.box(x, 9, -rib - 1, 1, 1, 4 + rib, grass)
        v.box(x, 10 - drop, -rib - 1, 1, drop, 1, grass)
        if vines and dice(x, 3, 3, seed) > .8:
            n = 3 + int(dice(x, 4, 4, seed) * 4)
            v.box(x, 9 - n, -rib - 1, 1, n, 1, vines)
    return v


def Rio(bank, seed=70):
    """32 studs of river beside the lane, a little lower than the floor."""
    v = Vox(2., 2, seed).box(-2, 0, -8, 5, 1, 16, lambda x, y, z: "#5fd4ff" if dice(x, 0, z // 2, seed) > .8 else ["#2fb0f5", "#289fe8"], "plain")
    for z in range(-8, 8):
        v.box(-3, 0, z, 1, 1, 1, bank).box(3, 0, z, 1, 1, 1, bank)
    return v


BIOMES = {   # floor a, floor b, loose specks | rock tones | lip | mountain
    "Campo": dict(floor=("#66e832", "#46c826"), speck=("#ff6a5a", "#fff3a8", "#8aa4ff"), rock=("#a8683a", "#95592f", "#b97a49"), grass=["#4bcb28", "#42bb25"], vines=["#7fe04a"], peak=(["#e9edf2", "#d6dce5"], "#ffffff")),
    "Ipezal": dict(floor=("#92e452", "#74c63c"), speck=("#ffcf1f", "#f58fdc", "#ffe680"), rock=("#b0713f", "#9c6034", "#c08450"), grass=["#76c93f", "#69b938"], vines=["#f58fdc", "#ffcf1f"], peak=(["#c9b6e6", "#b9a3da"], "#f7ecff")),
    "Caatinga": dict(floor=("#f8d67c", "#e6bb5c"), speck=("#c99a48", "#a9cf5a"), rock=("#d99a52", "#c98843", "#e6ae69"), grass=["#efc566", "#e3b656"], vines=None, peak=(["#d4572f", "#c04a27"], "#f1dfa8")),
    "Pantanal": dict(floor=("#48d2a6", "#32ad86"), speck=("#ff9be8", "#d8ffe8"), rock=("#7d6a4a", "#6d5b3e", "#8e7a57"), grass=["#36b38b", "#2fa37e"], vines=["#8fe07a"], peak=(["#4f9f8c", "#45907e"], "#a7e8cf")),
    "Chapada": dict(floor=("#ee9558", "#d4763c"), speck=("#ffd27a", "#8fbf4a"), rock=("#c2532c", "#ad4624", "#d8693c"), grass=["#9fbf48", "#90b03e"], vines=None, peak=(["#c2532c", "#e0824a", "#a8401f", "#efa765"], "#9fbf48"), mesa=True),
    "Noturna": dict(floor=("#634dc6", "#4a379f"), speck=("#57f0ff", "#ff5ce1"), rock=("#3a2c78", "#30246a", "#483890"), grass=["#7a4fe0", "#6b43cf"], vines=["#39e6ff"], peak=(["#2c2260", "#251c54"], "#8a6bff")),
}

PROPS = {f.__name__: f for f in (Umbrella, Embauba, IpeAmarelo, IpeRosa, IpeRoxo, Mangueira, Buriti, Mandacaru, Araucaria, Cogumelao, Samauma, Tufo, FlorVermelha, FlorAzul, FlorRosa, FlorBranca, FlorLuz,
                                 Girassol, Cogumelo, Arbusto, Pedra, Toco, Vitoria, Junco, Cerca, Mastro, Bandeirinhas, Portal, CasaAzul, CasaTelha, Palafita, Capela, Moinho, MoinhoPas, Balao, Poco,
                                 Barraca, BarracaAzul, Feno, Canoa, Lampiao, Trofeu, Nuvem, NuvemGrande)}
PROPS["TufoSeco"] = lambda: Tufo(["#d9b45a", "#c9a24a"], 33)
PROPS["TufoRoxo"] = lambda: Tufo(["#8a6bff", "#6fdcff"], 34)
PROPS["ArbustoSeco"] = lambda: Arbusto(35, ["#b98a3e", "#a87a33"])
PROPS["ArbustoRoxo"] = lambda: Arbusto(36, ["#6b43cf", "#7a4fe0"])
PROPS["PedraVermelha"] = lambda: Pedra(37, ["#c2532c", "#ad4624", "#d8693c"])
PROPS["PortalRosa"] = lambda: Portal(("#f58fdc", "#e874cf"), 55)
PROPS["PortalVerde"] = lambda: Portal(("#3cbd40", "#8fdc3c"), 62)
PROPS["CogumelaoRosa"] = lambda: Cogumelao(57, "#ff5ce1", "#39e6ff")
PROPS["Caminho"] = lambda: Chao("#f3cd72", "#eac268", ("#e0b45a",), 58)
for _b, _d in BIOMES.items():
    PROPS["Chao" + _b] = lambda d=_d: Chao(*d["floor"], d["speck"], 71)
    PROPS["ChaoLonge" + _b] = lambda d=_d: Chao(*d["floor"], None, 73).coarse()
    PROPS["Barranco" + _b] = lambda d=_d: Barranco(d["rock"], d["grass"], 72, d["vines"])
    PROPS["Barranco2" + _b] = lambda d=_d: Barranco(d["rock"], d["grass"], 95, d["vines"])
    PROPS["Serra" + _b] = lambda d=_d: peak(*d["peak"], 74, d.get("mesa", False))
    PROPS["Serra2" + _b] = lambda d=_d: peak(*d["peak"], 87, d.get("mesa", False))
    PROPS["Rio" + _b] = lambda d=_d: Rio(list(d["rock"]))

FLAT = ("Chao", "Caminho", "Barranco", "Serra", "Rio")       # nobody sees them from below
TRUNK = dict(Umbrella=(2, 12, 2), Embauba=(2, 14, 2), IpeAmarelo=(2, 9, 2), IpeRosa=(2, 9, 2), IpeRoxo=(2, 9, 2), Mangueira=(2, 7, 2), Buriti=(3, 14, 2), Mandacaru=(4, 13, 2), Araucaria=(2, 18, 2),
             Cogumelao=(3, 10, 3), CogumelaoRosa=(3, 10, 3), Samauma=(9, 24, 9), Mastro=(2, 16, 2), Lampiao=(1, 8, 1))      # solid part when it is smaller than the prop


TINY = ("Cerca", "Tufo", "Junco", "Lampiao", "Canoa")         # too small for studs: flat faces, joined
FAR = ("Umbrella", "Embauba", "IpeAmarelo", "IpeRosa", "IpeRoxo", "Mangueira", "Buriti", "Araucaria", "Cogumelao", "CogumelaoRosa", "Arbusto", "ArbustoRoxo")
for _n in FAR:           # second terrace: nobody gets close, a quarter of the triangles is enough
    PROPS[_n + "Longe"] = lambda f=PROPS[_n]: f().coarse()
SIDES = ("+x", "-x", "+z", "-z")


def meshes(names=None):
    out = {}
    for n in names or PROPS:
        v = PROPS[n]()
        if n.startswith(TINY):
            out[n] = v.smooth_mesh(bump=0, ao=0, tones=0)
        else:
            skip = ("-y", *SIDES) if n.startswith(("Chao", "Caminho")) else ("-y", "+z") if n.startswith("Serra") else ("-y",) if n.startswith(FLAT) else ()
            out[n] = v.mesh(skip=skip, jitter=.02 if n.startswith("Chao") else .14)
    return out


# What the tools call them.
IDS = {
    "umbrella_tree": "Umbrella", "embauba_tree": "Embauba", "ipe_yellow": "IpeAmarelo", "ipe_pink": "IpeRosa", "ipe_purple": "IpeRoxo", "mango_tree": "Mangueira",
    "buriti_palm": "Buriti", "cactus": "Mandacaru", "araucaria": "Araucaria", "kapok_tree": "Samauma", "giant_mushroom": "Cogumelao", "giant_mushroom_pink": "CogumelaoRosa",
    "grass": "Tufo", "grass_dry": "TufoSeco", "grass_night": "TufoRoxo", "flower_red": "FlorVermelha", "flower_blue": "FlorAzul", "flower_pink": "FlorRosa", "flower_white": "FlorBranca",
    "flower_glow": "FlorLuz", "sunflower": "Girassol", "mushroom": "Cogumelo", "bush": "Arbusto", "bush_dry": "ArbustoSeco", "bush_night": "ArbustoRoxo", "lily_pad": "Vitoria", "reeds": "Junco",
    "rock": "Pedra", "rock_red": "PedraVermelha", "stump": "Toco", "fence": "Cerca", "striped_pole": "Mastro", "bunting": "Bandeirinhas", "gate": "Portal", "gate_pink": "PortalRosa", "gate_green": "PortalVerde",
    "house_blue": "CasaAzul", "house_tiled": "CasaTelha", "stilt_house": "Palafita", "chapel": "Capela", "windmill": "Moinho", "windmill_blades": "MoinhoPas", "balloon": "Balao", "well": "Poco",
    "stall": "Barraca", "stall_blue": "BarracaAzul", "hay": "Feno", "canoe": "Canoa", "street_lamp": "Lampiao", "trophy": "Trofeu", "cloud": "Nuvem", "cloud_large": "NuvemGrande", "path": "Caminho",
}
for _name, _b in (("meadow", "Campo"), ("ipe_grove", "Ipezal"), ("dryland", "Caatinga"), ("wetland", "Pantanal"), ("mesa", "Chapada"), ("night", "Noturna")):
    IDS |= {"floor_" + _name: "Chao" + _b, "bank_" + _name: "Barranco" + _b, "high_bank_" + _name: "Barranco2" + _b, "peaks_" + _name: "Serra" + _b, "high_peaks_" + _name: "Serra2" + _b,
            "river_" + _name: "Rio" + _b, "far_floor_" + _name: "ChaoLonge" + _b}
IDS |= {"far_" + _id: _n + "Longe" for _id, _n in list(IDS.items()) if _n in FAR}
