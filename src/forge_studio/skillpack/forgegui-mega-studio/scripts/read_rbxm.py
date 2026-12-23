#!/usr/bin/env python3
"""Read a binary .rbxm/.rbxl without Studio and without running anything in it. Made to study interface kits.
  python3 -I scripts/read_rbxm.py kit.rbxm                  summary: classes, fonts, strokes, corners, gradients, scripts
  python3 -I scripts/read_rbxm.py kit.rbxm --tree [Name]    tree with position, size, colors, strokes (from the first object with that name)
  python3 -I scripts/read_rbxm.py kit.rbxm --source Name    prints the code of the scripts with that name, as text
  python3 -I scripts/read_rbxm.py kit.rbxm --images         image ids and where they are used"""
import argparse, collections, struct, sys

ENUM = {"Font": {}, "ScaleType": {0: "Stretch", 1: "Slice", 2: "Tile", 3: "Fit", 4: "Crop"}, "ApplyStrokeMode": {0: "Contextual", 1: "Border"},
        "LineJoinMode": {0: "Round", 1: "Bevel", 2: "Miter"}, "TextXAlignment": {0: "Left", 1: "Right", 2: "Center"},
        "FillDirection": {0: "Horizontal", 1: "Vertical"}, "BorderStrokePosition": {0: "Outer", 1: "Center", 2: "Inner"}, "StrokeSizingMode": {0: "Fixed", 1: "Scaled"}}


def lz4(src, size):
    out, i = bytearray(), 0
    while i < len(src):
        token = src[i]; i += 1
        n = token >> 4
        if n == 15:
            while True:
                b = src[i]; i += 1; n += b
                if b != 255:
                    break
        out += src[i:i + n]; i += n
        if i >= len(src):
            break
        back = src[i] | src[i + 1] << 8; i += 2
        n = (token & 15) + 4
        if n == 19:
            while True:
                b = src[i]; i += 1; n += b
                if b != 255:
                    break
        at = len(out) - back
        if back <= 0 or at < 0:
            raise ValueError("damaged block")
        for k in range(n):
            out.append(out[at + k])
    if len(out) != size:
        raise ValueError("damaged block")
    return bytes(out)


class Reader:
    def __init__(self, data):
        self.d, self.i = data, 0

    def raw(self, n):
        b = self.d[self.i:self.i + n]
        if len(b) != n:
            raise ValueError("unexpected end")
        self.i += n
        return b

    def u8(self): return self.raw(1)[0]
    def u32(self): return struct.unpack("<I", self.raw(4))[0]
    def text(self): return self.raw(self.u32())
    def f32(self, n): return struct.unpack(f"<{n}f", self.raw(4 * n))

    def lanes(self, n, width=4):
        b = self.raw(n * width)
        return [int.from_bytes(bytes(b[i + k * n] for k in range(width)), "big") for i in range(n)]

    def ints(self, n, width=4): return [(x >> 1) ^ -(x & 1) for x in self.lanes(n, width)]
    def floats(self, n): return [struct.unpack(">f", struct.pack(">I", (x >> 1) | ((x & 1) << 31)))[0] for x in self.lanes(n)]

    def refs(self, n):
        out, at = [], 0
        for x in self.ints(n):
            at += x
            out.append(at)
        return out


def r(x): return round(x, 3)


def values(R, kind, n):
    if kind == 0x01: return [R.text() for _ in range(n)]
    if kind == 0x02: return [bool(b) for b in R.raw(n)]
    if kind == 0x03: return R.ints(n)
    if kind == 0x04: return [r(x) for x in R.floats(n)]
    if kind == 0x05: return [r(x) for x in struct.unpack(f"<{n}d", R.raw(8 * n))]
    if kind == 0x06: return list(zip(map(r, R.floats(n)), R.ints(n)))
    if kind == 0x07:
        a, b, c, d = R.floats(n), R.floats(n), R.ints(n), R.ints(n)
        return [(r(a[i]), c[i], r(b[i]), d[i]) for i in range(n)]
    if kind == 0x0C:
        a = [R.floats(n) for _ in range(3)]
        return ["#%02x%02x%02x" % tuple(max(0, min(255, round(c[i] * 255))) for c in a) for i in range(n)]
    if kind == 0x0D: return list(zip(map(r, R.floats(n)), map(r, R.floats(n))))
    if kind == 0x0E: return list(zip(map(r, R.floats(n)), map(r, R.floats(n)), map(r, R.floats(n))))
    if kind in (0x0B, 0x12): return R.lanes(n)
    if kind == 0x13: return R.refs(n)
    if kind == 0x15: return [[tuple(map(r, R.f32(3)))[:2] for _ in range(R.u32())] for _ in range(n)]
    if kind == 0x16:
        out = []
        for _ in range(n):
            keys = []
            for _ in range(R.u32()):
                t, a, b, c, _e = R.f32(5)
                keys.append((r(t), "#%02x%02x%02x" % tuple(max(0, min(255, round(x * 255))) for x in (a, b, c))))
            out.append(keys)
        return out
    if kind == 0x18: return list(zip(*[map(r, R.floats(n)) for _ in range(4)]))
    if kind == 0x1A:
        a = [R.raw(n) for _ in range(3)]
        return ["#%02x%02x%02x" % (a[0][i], a[1][i], a[2][i]) for i in range(n)]
    if kind == 0x1B: return R.ints(n, 8)
    if kind == 0x20:
        out = []
        for _ in range(n):
            family = R.text().decode("utf-8", "replace")
            weight, style = struct.unpack("<HB", R.raw(3))
            R.text()
            out.append(f"{family.split('/')[-1].replace('.json', '')} {weight}{' italic' if style else ''}")
        return out
    if kind == 0x22:
        kinds = R.ints(n)
        uris = [R.text().decode("utf-8", "replace") for _ in range(R.u32())]
        it = iter(uris)
        return [next(it, "") if k == 1 else "" for k in kinds]
    return None


class Item:
    def __init__(self, cls):
        self.cls, self.p, self.kids, self.parent = cls, {}, [], None

    @property
    def name(self):
        return self.get("Name", self.cls)

    def get(self, key, rest=None):
        v = self.p.get(key, rest)
        return v.decode("utf-8", "replace") if isinstance(v, bytes) else v

    def walk(self):
        yield self
        for k in self.kids:
            yield from k.walk()


def load(path):
    data = open(path, "rb").read()
    if data[:8] != b"<roblox!":
        raise SystemExit("not a binary .rbxm/.rbxl (XML files open in any text editor)")
    i, types, items, roots = 32, {}, {}, []
    while i < len(data):
        name = data[i:i + 4]
        packed, size, _ = struct.unpack("<III", data[i + 4:i + 16])
        body = data[i + 16:i + 16 + (packed or size)]
        i += 16 + (packed or size)
        if name == b"END\0":
            break
        if name not in (b"INST", b"PROP", b"PRNT"):
            continue
        if packed and body[:4] == b"\x28\xb5\x2f\xfd":
            try:
                import zstandard
            except ImportError:
                raise SystemExit("this file uses zstd: pip install zstandard")
            body = zstandard.ZstdDecompressor().decompress(body, max_output_size=size)
        elif packed:
            body = lz4(body, size)
        R = Reader(body)
        if name == b"INST":
            t, cls = R.u32(), R.text().decode()
            R.u8()
            ids = R.refs(R.u32())
            types[t] = ids
            for q in ids:
                items[q] = Item(cls)
        elif name == b"PROP":
            t, key = R.u32(), R.text().decode()
            kind = R.u8()
            v = values(R, kind, len(types[t]))
            if v is not None:
                for q, x in zip(types[t], v):
                    items[q].p[key] = x
        else:
            R.u8()
            n = R.u32()
            for child, parent in zip(R.refs(n), R.refs(n)):
                c = items[child]
                if parent in items:
                    c.parent = items[parent]
                    items[parent].kids.append(c)
                else:
                    roots.append(c)
    return roots


def udim2(v):
    f = lambda s, o: f"{s:g}" + (f"{o:+d}" if o else "")
    return f"({f(v[0], v[1])}, {f(v[2], v[3])})"


def line(o):
    g, out = o.get, [f"{o.name} [{o.cls}]"]
    if g("Size") and len(g("Size")) == 4:
        out.append(f"at {udim2(g('Position', (0, 0, 0, 0)))} size {udim2(g('Size'))}")
        if g("AnchorPoint") not in (None, (0.0, 0.0)): out.append(f"anchor {g('AnchorPoint')}")
        if g("Rotation"): out.append(f"rot {g('Rotation'):g}")
        if g("BackgroundTransparency", 0) < 1: out.append(f"bg {g('BackgroundColor3')}" + (f" t{g('BackgroundTransparency')}" if g("BackgroundTransparency") else ""))
        if g("ZIndex", 1) != 1: out.append(f"z{g('ZIndex')}")
        if g("ClipsDescendants"): out.append("clips")
        if g("Visible") is False: out.append("hidden")
    if o.cls.startswith("Text"): out.append(f"\"{(g('Text') or '')[:40]}\" {g('FontFace')} {g('TextColor3')}" + (" scaled" if g("TextScaled") else f" {g('TextSize')}px"))
    if o.cls.startswith("Image"): out.append(f"img {g('Image') or g('ImageContent') or '-'} {ENUM['ScaleType'].get(g('ScaleType'), '')}" + (f" t{g('ImageTransparency')}" if g("ImageTransparency") else "") + (f" tint {g('ImageColor3')}" if g("ImageColor3") not in (None, "#ffffff") else ""))
    if o.cls == "UIStroke": out.append(f"{g('Thickness')} {g('Color')} {ENUM['ApplyStrokeMode'].get(g('ApplyStrokeMode'))} {ENUM['LineJoinMode'].get(g('LineJoinMode'))}" + (f" t{g('Transparency')}" if g("Transparency") else "") + (f" {ENUM['BorderStrokePosition'].get(g('BorderStrokePosition'))}" if g("BorderStrokePosition") else "") + (" scaled" if g("StrokeSizingMode") else ""))
    if o.cls == "UICorner": out.append(str(g("CornerRadius")))
    if o.cls == "UIGradient": out.append(f"{g('Color')} rot {g('Rotation')}" + (f" alpha {g('Transparency')}" if g("Transparency") and any(k[1] for k in g("Transparency")) else ""))
    if o.cls == "UIAspectRatioConstraint": out.append(str(g("AspectRatio")))
    if o.cls == "UIScale": out.append(str(g("Scale")))
    if o.cls in ("UIListLayout", "UIGridLayout"): out.append(f"pad {g('Padding') or g('CellPadding')} cell {g('CellSize')}")
    if o.cls == "UIPadding": out.append(f"{g('PaddingTop')} {g('PaddingRight')} {g('PaddingBottom')} {g('PaddingLeft')}")
    if o.cls in ("LocalScript", "Script", "ModuleScript"): out.append(f"{len(g('Source') or '')} chars")
    return " ".join(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file"); ap.add_argument("--tree", nargs="?", const=""); ap.add_argument("--source"); ap.add_argument("--images", action="store_true"); ap.add_argument("--depth", type=int, default=12)
    a = ap.parse_args()
    roots = load(a.file)
    every = [o for q in roots for o in q.walk()]
    if a.tree is not None:
        def show(o, d):
            if d <= a.depth:
                print("  " * d + line(o))
                for k in o.kids:
                    show(k, d + 1)
        for q in ([o for o in every if o.name == a.tree][:1] if a.tree else roots):
            show(q, 0)
        return
    if a.source:
        for o in every:
            if o.name == a.source and o.get("Source"):
                print(f"-- {o.cls} {o.name}\n{o.get('Source')}")
        return
    count = collections.Counter
    if a.images:
        for img, n in count(o.get("Image") or o.get("ImageContent") for o in every if o.get("Image") or o.get("ImageContent")).most_common():
            print(n, img, sorted({o.name for o in every if (o.get("Image") or o.get("ImageContent")) == img})[:5])
        return
    top = lambda title, c, n=14: print(f"{title}: " + " | ".join(f"{k} x{v}" for k, v in c.most_common(n)))
    print(f"{len(every)} objects, roots: {', '.join(q.name for q in roots)}")
    top("classes", count(o.cls for o in every), 22)
    top("fonts", count(o.get("FontFace") for o in every if o.cls.startswith("Text")))
    top("strokes", count(line(o).split("] ", 1)[1] for o in every if o.cls == "UIStroke"))
    top("corners", count(str(o.get("CornerRadius")) for o in every if o.cls == "UICorner"))
    top("gradients", count(line(o).split("] ", 1)[1] for o in every if o.cls == "UIGradient"), 12)
    top("images", count(ENUM["ScaleType"].get(o.get("ScaleType")) for o in every if o.cls.startswith("Image")))
    for o in every:
        if o.cls in ("LocalScript", "Script", "ModuleScript"):
            print("script", o.name, f"[{o.cls}]", len(o.get("Source") or ""), "chars")


if __name__ == "__main__":
    main()
