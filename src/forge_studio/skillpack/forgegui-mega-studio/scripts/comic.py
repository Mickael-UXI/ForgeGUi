#!/usr/bin/env python3
"""Fight storyboard: the Combo of a hero with freeze, impact frames, speed lines and sound words, as ComicCombat plays it.
  python3 scripts/comic.py cordel out.png [--font Bangers.ttf]        needs lune"""
import argparse, importlib, math, os, random, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "blender"), os.path.join(HERE, "..", "blender", "creatures")]
import bpy
import numpy as np
from mathutils import Matrix
from PIL import Image, ImageDraw, ImageFont
from forgekit import look
from forgekit.geo import rot
from forgekit.rig import keys, value
import vfx

W, H = 640, 400
INK, PAPER = (12, 8, 16), (255, 250, 238)


def flat(color):
    m = bpy.data.materials.new("Flat")
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    e, o = t.nodes.new("ShaderNodeEmission"), t.nodes.new("ShaderNodeOutputMaterial")
    e.inputs[0].default_value = (*look.to_linear(np.array(color) / 255), 1)
    t.links.new(e.outputs[0], o.inputs[0])
    return m


def word(img, text, xy, size, fill, font, turn=-9):
    f = ImageFont.truetype(font, size) if font else ImageFont.load_default(size)
    box = f.getbbox(text, stroke_width=size // 9)
    tile = Image.new("RGBA", (box[2] + size, box[3] + size))
    d = ImageDraw.Draw(tile)
    d.text((size // 2 + size // 14, size // 2 + size // 11), text, font=f, fill=INK, stroke_width=size // 8, stroke_fill=INK)
    d.text((size // 2, size // 2), text, font=f, fill=fill, stroke_width=size // 22, stroke_fill=PAPER)
    tile = tile.rotate(-turn, Image.BICUBIC, expand=True)
    img.paste(tile, (int(xy[0] - tile.width / 2), int(xy[1] - tile.height / 2)), tile)


def lines(img, center, seed=1, ink=INK):
    d, r = ImageDraw.Draw(img, "RGBA"), random.Random(seed)
    for i in range(46):
        a = (i + r.uniform(-.4, .4)) / 46 * 2 * math.pi
        inner, w = r.uniform(.46, .72) * W * .62, r.uniform(.006, .022)
        p = lambda q, l: (center[0] + math.cos(q) * l, center[1] + math.sin(q) * l * .8)
        d.polygon([p(a, inner), p(a - w, W), p(a + w, W)], fill=(*ink, 235))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("hero"); ap.add_argument("out"); ap.add_argument("--font")
    a = ap.parse_args()
    st = vfx.Stage("comic")
    mod = importlib.import_module(a.hero)
    hero, foe = mod.build().build(), mod.dummy().build()
    marks = {m: t for t, m in hero.anims["Combo"]["marks"]}
    h1, h2, h3 = marks["Hit1"], marks["Hit2"], marks["Launch"]
    push = {"rx": keys((h1, 0), (h1 + .06, 14, "outExpo"), (h2, 4, "inOutSine"), (h2 + .06, 24, "outExpo"), (h3, 8, "inOutSine"), (h3 + .5, 96, "outQuad"), (h3 + .9, 90, "inQuad")),
            "z": keys((h1, 0), (h1 + .08, -.35, "outExpo"), (h2, -.35), (h2 + .08, -.9, "outExpo"), (h3, -.9), (h3 + .9, -9, "outQuad")),
            "y": keys((h3, 0), (h3 + .35, 4.2, "outQuad"), (h3 + .9, .4, "inQuad"))}
    P = lambda c, t: value(push[c], t, 1)
    # panel: time, camera (yaw, distance, target), effects [(name, time, where)], drawing
    side, near = (96, 17.5, (0, 3.2, -2.6)), (74, 16.5, (0, 3.5, -2.6))
    F = [(marks["Windup1"], side, [], None), (h1 + .03, side, [("SlashRed", .1, "hero", -8), ("HitLight", .08, "foe", 0)], None),
         (h2 + .03, side, [("SlashRed", .1, "hero", 172), ("HitLight", .08, "foe", 0)], None), (marks["Windup3"], near, [], "hold"),
         (h3, near, [], "dark"), (h3 + .02, near, [], "light"), (h3 + .1, near, [("SlashRed", .13, "hero", 82), ("HitHeavy", .14, "foe", 0)], "peak"), (h3 + .5, (100, 26, (0, 4.6, -4.6)), [("HitHeavy", .52, "foe0", 0)], "fly")]
    cells = []
    floor = bpy.data.objects["Floor"]
    layer = bpy.context.view_layer
    for i, (t, (yaw, dist, target), fx, kind) in enumerate(F):
        hero.show("Combo", t)
        foe.show(at=(0, P("y", t), -4.1 + P("z", t)), yaw=180)
        R = rot(P("rx", t))
        for ob in foe.objects.values():         # tilt the whole dummy backwards around its foot
            G, B = np.eye(4), look.TO_BLENDER
            foot = np.array([0, P("y", t), -4.1 + P("z", t)])
            G[:3, :3], G[:3, 3] = R.T, foot - R.T @ foot
            ob.matrix_world = B @ Matrix(G.tolist()) @ B.inverted() @ ob.matrix_world
        cam = look.camera(target, dist, yaw, 5, 28)
        first = True
        st.show([])
        for name, at, where, roll in fx:
            G = np.eye(4)
            G[:3, :3] = rot(0, 0, roll)
            z = value(hero.anims["Combo"]["tracks"]["Torso"]["z"], t, 1)
            G[:3, 3] = (0, 2.7, z) if where == "hero" else (0, 3.0, -3.5 + (P("z", t) if where == "foe" else -.9))
            st.show(vfx.sample(name, [at])[0], G, keep=not first)
            first = False
        s = bpy.context.scene
        if kind in ("dark", "light"):
            floor.hide_render = True
            layer.material_override = flat(PAPER if kind == "dark" else INK)
            s.render.film_transparent, old = True, s.get("backdrop", "")
            s["backdrop"] = "#%02x%02x%02x" % (INK if kind == "dark" else PAPER)
            img = Image.fromarray(look.shoot(W, H, 6, bloom=0))
            s["backdrop"], s.render.film_transparent, layer.material_override, floor.hide_render = old, False, None, False
        else:
            img = Image.fromarray(look.shoot(W, H, 12, bloom=.35))
        if kind == "peak":
            lines(img, (W * .56, H * .5))
        if kind in ("dark", "light", "peak", "fly"):
            word(img, "TCHAK!", (W * .22, H * .2), 92 if kind != "fly" else 60, (255, 176, 32), a.font)
        cells.append(np.array(img))
    Image.fromarray(look.tile(cells, 4, 8, INK)).save(a.out)
    print("wrote", a.out)


main()
