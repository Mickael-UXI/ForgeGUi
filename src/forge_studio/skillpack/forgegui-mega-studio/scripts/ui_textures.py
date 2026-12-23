#!/usr/bin/env python3
"""Draw the interface textures by code, so nothing depends on somebody else's asset.
  python3 scripts/ui_textures.py assets/ui
White textures are tinted in Roblox with ImageColor3. SLICE lists the 9-slice margins used by UiKit."""
import math, os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

S = 4       # drawn large, saved small


def grid(w, h):
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    return x + .5, y + .5


def rgba(rgb, a):
    h, w = a.shape
    out = np.zeros((h, w, 4), np.uint8)
    out[..., :3] = np.clip(np.asarray(rgb) * 255 if np.ndim(rgb) == 1 else rgb * 255, 0, 255).astype(np.uint8)
    out[..., 3] = np.clip(a * 255, 0, 255).astype(np.uint8)
    return Image.fromarray(out)


def relief(height, strength, gain=1.):
    """Black and white with alpha: light from the top left. Works over any gradient."""
    gy, gx = np.gradient(np.pad(height, 1, mode="wrap"))
    k = (gx + gy)[1:-1, 1:-1] * strength
    return rgba(np.stack([(k > 0) * 1.] * 3, -1), np.clip(np.abs(k) * gain, 0, 1))


def studs(cell=32, n=2, square=False):
    """Seamless bricks: round studs for colored faces, small square ones for dark panels."""
    w = cell * n * S
    x, y = grid(w, w)
    c = cell * S
    u, v = (x % c) / c * 2 - 1, (y % c) / c * 2 - 1
    d = np.maximum(np.abs(u), np.abs(v)) - .42 if square else np.hypot(u, v) - .56
    top = np.clip(-d / .13, 0, 1)
    h = top * top * (3 - 2 * top)
    img = relief(h, c * .11, .85 if square else .7)
    a = np.array(img).astype(np.float32)
    drop = np.clip(1 - np.abs(np.hypot(u - .1, v - .14) - .62) / .16, 0, 1) * .22 * (d > 0) if not square else 0
    a[..., 3] = np.maximum(a[..., 3], drop * 255)
    return Image.fromarray(a.astype(np.uint8)).resize((cell * n, cell * n), Image.LANCZOS)


def rays(size=512, n=12):
    x, y = grid(size, size)
    dx, dy = x - size / 2, y - size / 2
    r, a = np.hypot(dx, dy) / (size / 2), np.arctan2(dy, dx)
    beam = np.clip((np.cos(a * n) + .15) * 6, 0, 1)
    return rgba((1, 1, 1), beam * np.clip(1 - r, 0, 1) ** 1.3 * .9 + np.clip(1 - r * 1.6, 0, 1) ** 2 * .6)


def glow(size=256):
    x, y = grid(size, size)
    return rgba((1, 1, 1), np.clip(1 - np.hypot(x - size / 2, y - size / 2) / (size / 2), 0, 1) ** 2)


def hexagon(size, r, round_=.12):
    """Signed distance to a pointy-top hexagon with soft corners, in units of the half size."""
    x, y = grid(size, size)
    u, v = np.abs(x / size * 2 - 1), np.abs(y / size * 2 - 1)
    q = r - round_
    # pointy top: flat sides are vertical
    d = np.maximum(u - q * math.sqrt(3) / 2, u * .5 + v * math.sqrt(3) / 2 - q * math.sqrt(3) / 2)
    return d - round_


def hexes(size=256):
    d = hexagon(size * S, .92)
    aa = 2 / (size * S) * S
    solid = np.clip(-d / aa + .5, 0, 1)
    fill = np.array(studs(32, 8).resize((size * S, size * S), Image.LANCZOS)).astype(np.float32) / 255
    white = np.ones((size * S, size * S, 3), np.float32)
    k = fill[..., 3:] * .55
    face = rgba(white * (1 - k) + fill[..., :3] * k, solid)
    ring = rgba((1, 1, 1), solid * np.clip((d + .13) / aa + .5, 0, 1))
    halo = rgba((1, 1, 1), np.exp(-np.clip(hexagon(size * S, .72), 0, 1) * 9) * .95)
    return {k: v.resize((size, size), Image.LANCZOS) for k, v in dict(hex_fill=face, hex_ring=ring, hex_glow=halo).items()}


def snow(w=512, h=112, seed=4):
    """Cap of snow for the top edge of windows and buttons, with ink line. Slice it in the middle."""
    rng = np.random.default_rng(seed)
    W, H = w * S, h * S
    x = np.arange(W) / W
    bump = lambda n, a: sum(a * rng.uniform(.5, 1) * np.sin(2 * np.pi * (k * x + rng.random())) for k in n)
    edge = np.clip(np.minimum(x, 1 - x) / .06, 0, 1) ** .5
    top, low = H * (.40 - .16 * edge) + bump((2, 3, 5), H * .045) * edge, H * (.56 + .10 * edge) + bump((4, 7, 9), H * .07)
    im = Image.new("RGBA", (W, H))
    d = ImageDraw.Draw(im)
    pts = [(i, top[i]) for i in range(8 * S, W - 8 * S, 6)] + [(i, low[i]) for i in range(W - 8 * S, 8 * S, -6)]
    d.line(pts + pts[:2], fill=(26, 18, 40, 255), width=9 * S, joint="curve")
    d.polygon(pts, fill=(255, 255, 255, 255))
    m = Image.new("L", (W, H))
    ImageDraw.Draw(m).polygon(pts, fill=255)
    shade = Image.new("RGBA", (W, H))
    ImageDraw.Draw(shade).polygon([(i, low[i] - H * .10 + 4 * S * math.sin(i / 90)) for i in range(0, W, 6)] + [(W, H), (0, H)], fill=(176, 208, 246, 255))
    im.paste(shade, (0, 0), Image.composite(shade.getchannel("A"), Image.new("L", (W, H)), m))
    return im.resize((w, h), Image.LANCZOS)


def stripes(size=128):
    """Candy cane, tiles in both directions."""
    x, y = grid(size, size)
    k = ((x + y) / size * 2) % 1
    red = np.clip((np.abs(k - .5) - .25) * size * .5 + .5, 0, 1)[..., None]
    return rgba(np.array([.93, .13, .17]) * red + np.array([1., .98, .95]) * (1 - red), np.ones((size, size), np.float32))


def planks(size=256, n=4, seed=2):
    """Boards for the festive window, tiles vertically and horizontally."""
    rng = np.random.default_rng(seed)
    x, y = grid(size, size)
    row = (y // (size / n)).astype(int)
    v = (y % (size / n)) / (size / n)
    grain = sum(np.sin(2 * np.pi * (k * x / size) + rng.uniform(0, 6, n)[row] + 2.2 * np.sin(2 * np.pi * x / size + row) + v * f) * a for k, f, a in ((1, 16, .5), (1, 27, .3), (2, 41, .2)))
    line = np.exp(-np.minimum(v, 1 - v) * size / n / 2.2)
    dark = np.clip(.16 * (grain > .55) + .62 * line, 0, .75)
    light = np.exp(-np.abs(v - .12) * size / n / 3) * .25
    k = light - dark
    return rgba(np.stack([(k > 0) * 1.] * 3, -1), np.abs(k))


def ragged(w=256, h=256, margin=10, seed=1, grain=.12):
    """Torn paper: white, tint it. 9-slice with a margin of 24."""
    rng = np.random.default_rng(seed)
    W, H = w * S, h * S
    def side(n):
        p = np.interp(np.arange(n), np.linspace(0, n, n // (5 * S)), rng.uniform(0, 1, n // (5 * S)))
        q = np.interp(np.arange(n), np.linspace(0, n, n // (17 * S)), rng.uniform(0, 1, n // (17 * S)))
        return (p * .45 + q * .55) * margin * S
    pts = [(i, t + 2) for i, t in zip(range(0, W, S), side(W)[::S])] + [(W - 2 - t, i) for i, t in zip(range(0, H, S), side(H)[::S])]
    pts += [(i, H - 2 - t) for i, t in zip(range(W - 1, -1, -S), side(W)[::S])] + [(t + 2, i) for i, t in zip(range(H - 1, -1, -S), side(H)[::S])]
    m = Image.new("L", (W, H))
    ImageDraw.Draw(m).polygon(pts, fill=255)
    a = np.array(m.resize((w, h), Image.LANCZOS)).astype(np.float32) / 255
    noise = np.array(Image.fromarray((rng.random((h // 4, w // 4)) * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC)).astype(np.float32) / 255
    fine = rng.random((h, w)).astype(np.float32)
    inner = np.array(m.filter(ImageFilter.GaussianBlur(5 * S)).resize((w, h))).astype(np.float32) / 255
    rim = np.clip((inner - .5) * 3, 0, 1)
    c = 1 - grain * noise - .05 * fine
    return rgba(np.stack([np.clip(c * (.80 + .20 * rim) if grain > .1 else c, 0, 1)] * 3, -1), a)


def chamfer(size=128, cut=26):
    """Panel with two cut corners for the arena style. 9-slice with a margin of 40."""
    n, c = size * S, cut * S
    im = Image.new("RGBA", (n, n))
    ImageDraw.Draw(im).polygon([(c, 0), (n, 0), (n, n - c), (n - c, n), (0, n), (0, c)], fill=(255, 255, 255, 255))
    return im.resize((size, size), Image.LANCZOS)


def paper(size=256, seed=3):
    """Quiet grain with a few fibers, tiles."""
    rng = np.random.default_rng(seed)
    f = np.fft.rfft2(rng.standard_normal((size, size)))
    ky, kx = np.fft.fftfreq(size)[:, None], np.fft.rfftfreq(size)[None]
    n = np.fft.irfft2(f * np.exp(-(kx * kx + ky * ky) * 900), (size, size))
    n = n / np.abs(n).max()
    return rgba(np.stack([(n > 0) * 1.] * 3, -1) * np.array([1, .95, .85]) + np.array([.35, .2, .1]) * (n <= 0)[..., None], np.abs(n) * .22)


def leaves(w=512, h=128, seed=6):
    """Pine garland for the bottom edge."""
    rng = np.random.default_rng(seed)
    im = Image.new("RGBA", (w * 2, h * 2))
    d = ImageDraw.Draw(im)
    for layer, col in enumerate(((20, 74, 40), (33, 120, 52), (72, 176, 66))):
        for i in range(210):
            x = rng.uniform(-10, w * 2 + 10)
            y = h * 2 * (.18 + .20 * math.sin(x / (w * 2) * math.pi * 4) ** 2 + .07 * layer)
            a, l = rng.uniform(.18, .82) * math.pi, rng.uniform(38, 74) * (1 - .16 * layer)
            tip, s = (x + math.cos(a) * l, y + math.sin(a) * l), 6.5
            p = [(x - s, y), tip, (x + s, y)]
            if layer == 0:
                d.line([p[0], p[1], p[2]], fill=(18, 14, 26, 255), width=9)
            d.polygon(p, fill=(*col, 255))
    return im.resize((w, h), Image.LANCZOS)


def slant(w=288, h=400, lean=.16):
    """Leaning card, for character and map selection. White: tint it."""
    x, y = grid(w * S, h * S)
    x, y = x / S, y / S
    k = lean * w
    left = k * (1 - y / h) + 4
    d = np.maximum(np.maximum(left - x, x - (left + w - k - 8)), np.maximum(4 - y, y - (h - 4)))
    return rgba((1, 1, 1), np.clip(.5 - d, 0, 1)).resize((w, h), Image.LANCZOS)


def arcs(size=512):
    """Broken ring that turns behind the chosen card."""
    x, y = grid(size, size)
    dx, dy = x - size / 2, y - size / 2
    r, a = np.hypot(dx, dy) / (size / 2), np.degrees(np.arctan2(dy, dx)) % 360
    out = np.zeros_like(r)
    for r0, r1, spans in ((.80, .94, ((10, 150), (190, 250))), (.70, .73, ((0, 90), (120, 210), (240, 330))), (.94, 1.0, ((300, 345),))):
        ring_ = np.clip((r - r0) * size / 2, 0, 1) * np.clip((r1 - r) * size / 2, 0, 1)
        for a0, a1 in spans:
            out = np.maximum(out, ring_ * np.clip((a - a0) * 3, 0, 1) * np.clip((a1 - a) * 3, 0, 1))
    return rgba((1, 1, 1), out)


def halftone(size=256, cell=16):
    """Dots that shrink towards the bottom: comic shading for corners."""
    x, y = grid(size, size)
    row = np.floor(y / cell)
    u, v = ((x + (row % 2) * cell / 2) % cell) / cell * 2 - 1, (y % cell) / cell * 2 - 1
    return rgba((1, 1, 1), np.clip((.92 * (1 - row * cell / size) - np.hypot(u, v)) * cell / 2, 0, 1))


def bat(w=192, h=96):
    im = Image.new("L", (w * 4, h * 4))
    P = [(.5, .30), (.455, .18), (.44, .34), (.36, .30), (.24, .06), (.10, .12), (.0, .46), (.09, .40), (.16, .56), (.24, .46), (.32, .66), (.40, .56), (.5, .92)]
    ImageDraw.Draw(im).polygon([(x * w * 4, y * h * 4) for x, y in P + [(1 - x, y) for x, y in P[-2:0:-1]]], fill=255)
    return rgba((1, 1, 1), np.asarray(im.resize((w, h), Image.LANCZOS)) / 255.)


def spider(w=128, h=128):
    im = Image.new("RGBA", (w * 4, h * 4))
    d = ImageDraw.Draw(im)
    s = w * 4
    for side in (-1, 1):
        for i, (a, b) in enumerate(((.18, -.16), (.30, -.02), (.32, .16), (.24, .32))):
            d.line([(s * .5, s * .52), (s * (.5 + side * (a + .06)), s * (.50 + b * .4 - .10)), (s * (.5 + side * (a + .14)), s * (.54 + b + .06))], fill=(58, 22, 96, 255), width=int(s * .035), joint="curve")
    d.ellipse([s * .28, s * .30, s * .72, s * .74], fill=(124, 58, 196, 255), outline=(36, 12, 62, 255), width=int(s * .025))
    d.ellipse([s * .34, s * .35, s * .5, s * .47], fill=(170, 108, 240, 255))
    for x in (.42, .58):
        d.ellipse([s * (x - .075), s * .5, s * (x + .075), s * .65], fill=(255, 255, 255, 255), outline=(36, 12, 62, 255), width=int(s * .014))
        d.ellipse([s * (x - .02), s * .55, s * (x + .035), s * .62], fill=(20, 8, 32, 255))
    return im.resize((w, h), Image.LANCZOS)


def egg_outline(size):
    """Half width of the egg at each height: narrow top, heavy bottom."""
    y = np.linspace(-1, 1, size)
    return .40 * np.sqrt(np.clip(1 - y * y, 0, 1)) * (1 + .17 * y)


def egg(size=512):
    """Egg for the hatching screen: cream shell, green spots, light from the left, ink and white rim."""
    k = 2
    n = size * k
    im = Image.new("L", (n, n))
    half, pad = egg_outline(int(n * .92)), int(n * .04)
    d = ImageDraw.Draw(im)
    for i, h in enumerate(half):
        d.line([(n / 2 - h * n, pad + i), (n / 2 + h * n, pad + i)], fill=255)
    solid = np.asarray(im) / 255.
    x, y = grid(n, n)
    u, v = x / n * 2 - 1, y / n * 2 - 1
    far = np.hypot(u + .22, v + .30)
    dim = (.45 * np.clip((far - .55) / .75, 0, 1) + .55 * np.clip((far - .86) * 14, 0, 1))[..., None]        # soft shade plus one painted step
    shell = np.array((1, .965, .87)) * (1 - dim) + np.array((.93, .74, .60)) * dim
    spots = np.zeros_like(u)
    for cx, cy, r in ((-.52, -.06, .13), (.22, -.52, .12), (.36, .02, .19), (-.12, .20, .13), (-.46, .36, .17), (.18, .55, .20), (.02, -.14, .07), (.52, .42, .10), (-.05, -.74, .08)):
        spots = np.maximum(spots, np.clip((r - np.hypot((u - cx) / (1 - .35 * abs(cx)), v - cy)) * n / 6, 0, 1))
    green = np.array((.52, .90, .28)) * (1 - dim) + np.array((.20, .62, .30)) * dim
    color = shell * (1 - spots[..., None]) + green * spots[..., None]
    tilt = .5
    gx, gy = (u + .42) * math.cos(tilt) + (v + .42) * math.sin(tilt), -(u + .42) * math.sin(tilt) + (v + .42) * math.cos(tilt)
    gleam = np.clip((1 - np.hypot(gx / .085, gy / .22)) * 14, 0, 1)[..., None] * .85
    color = np.clip(color * (1 - gleam) + gleam, 0, 1)
    body = Image.fromarray((np.dstack([color, solid]) * 255).astype(np.uint8), "RGBA").resize((size, size), Image.LANCZOS)
    alpha = body.getchannel("A")
    out = Image.new("RGBA", (size, size))
    for times, ink in ((3, (255, 255, 255, 255)), (2, (24, 14, 34, 255))):
        wide = alpha
        for _ in range(times):
            wide = wide.filter(ImageFilter.MaxFilter(9))
        out.paste(Image.new("RGBA", (size, size), ink), (0, 0), wide.filter(ImageFilter.GaussianBlur(1)))
    out.paste(body, (0, 0), alpha)
    return out


def crack(size=512):
    """Broken line that crosses the egg, with small branches; the light of the rarity shows through it."""
    k = 2
    im = Image.new("L", (size * k, size * k))
    d = ImageDraw.Draw(im)
    P = [(.135, .55), (.21, .49), (.27, .58), (.35, .47), (.42, .57), (.50, .46), (.57, .57), (.65, .48), (.72, .59), (.79, .50), (.865, .56)]
    at = lambda p: (p[0] * size * k, p[1] * size * k)
    d.line([at(p) for p in P], fill=255, width=int(size * k * .021), joint="curve")
    for a, b, c in ((2, (.25, .67), (.29, .74)), (3, (.33, .38), (.38, .31)), (5, (.52, .36), (.47, .28)), (6, (.59, .68), (.54, .76)), (8, (.70, .69), (.74, .75)), (7, (.68, .39), (.64, .33))):
        d.line([at(P[a]), at(b), at(c)], fill=255, width=int(size * k * .012), joint="curve")
    return rgba((1, 1, 1), np.asarray(im.resize((size, size), Image.LANCZOS)) / 255.)


def main():
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    folder = sys.argv[1]
    os.makedirs(folder, exist_ok=True)
    out = dict(studs=studs(), studs_panel=studs(22, 4, True), rays=rays(), glow=glow(), snow=snow(), candy=stripes(), planks=planks(), torn=ragged(), tape=ragged(192, 64, 6, 8, .06),
               chamfer=chamfer(), paper=paper(), garland=leaves(), slant=slant(), arcs=arcs(), halftone=halftone(), bat=bat(), spider=spider(), egg=egg(), crack=crack(), **hexes())
    for n, im in out.items():
        im.save(os.path.join(folder, n + ".png"))
    print(len(out), "textures ->", folder)


main()
