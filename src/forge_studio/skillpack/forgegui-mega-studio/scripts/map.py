#!/usr/bin/env python3
"""Maps in studs: pictures of the pieces, pictures of the whole map, files for Roblox. The layout itself is Luau (MapPlan), read here through lune.
  python3 scripts/map.py sheet out.png [Samauma Moinho ...]          the pieces side by side
  python3 scripts/map.py shot out.png --view lane|aerial|lobby|side [--at 200] [--size 1280x720] [--look map|dusk|storm]
  python3 scripts/map.py shot out.png --eye 0,30,60 --target 0,5,-80 --fov 60
  python3 scripts/map.py export build/                               MapProps.glb + MapProps_Color.png + luau/shared/MapProps.luau
New piece: a function in blender/props/world.py. New biome: BIOMES there and biomes in luau/shared/MapConfig.luau. Export again after both."""
import argparse, json, math, os, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
sys.path[:0] = [os.path.join(ROOT, "blender"), os.path.join(ROOT, "blender", "props")]
import bpy
import numpy as np
from mathutils import Matrix
from PIL import Image, ImageDraw
import world
from forgekit import export, geo, look

LUNE = os.environ.get("LUNE", "lune")
GRID, TILE, SIDE = 21, 48, 1024      # the palette texture: 441 painted studs of 48 px


def plan():
    path = os.path.join(tempfile.gettempdir(), f"map_{os.getpid()}.json")
    subprocess.run([LUNE, "run", "scripts/map_plan.luau", path], cwd=ROOT, check=True)
    return json.load(open(path))


def sheet(out, names):
    look.reset()
    look.stage("sheet")
    tiles = []
    for n, m in world.meshes(names or None).items():
        ob = look.to_object(m, n, smooth=0)
        lo, hi = m.v.min(0), m.v.max(0)
        look.fit((lo + hi) / 2, float(np.linalg.norm(hi - lo)) * 2.2, 32, 24 if hi[1] - lo[1] < 8 else 14)
        im = Image.fromarray(look.shoot(240, 240, 12, .4))
        ImageDraw.Draw(im).text((8, 6), n, fill=(30, 26, 40))
        tiles.append(np.asarray(im))
        bpy.data.objects.remove(ob)
    Image.fromarray(look.tile(tiles, min(10, len(tiles)))).save(out)
    print(len(tiles), "pieces ->", out)


def place(data, near=None, reach=700):
    """Linked copies: a thousand trees cost the memory of one."""
    B, made, count, tris = look.TO_BLENDER, {}, 0, 0
    names = {p[0] for p in data["props"]}
    for n, m in world.meshes(sorted(names)).items():
        ob = look.to_object(m, n, smooth=0)
        made[n] = (ob.data, m.tris)
        bpy.data.objects.remove(ob)
    for name, x, y, z, turn, scale in data["props"]:
        if near is not None and math.hypot(x - near[0], z - near[2]) > reach:
            continue
        M = np.eye(4)
        M[:3, :3], M[:3, 3] = geo.rot(0, turn, 0) * scale, (x, y, z)
        ob = bpy.data.objects.new(name, made[name][0])
        ob.matrix_world = B @ Matrix(M.tolist()) @ B.inverted()
        bpy.context.scene.collection.objects.link(ob)
        count += 1
        tris += made[name][1]
    for x, y, z, w, h, d, color in data["paint"]:
        ob = look.to_object(geo.box((x, y, z), (w, h, d), bevel=0, color=color, kind="plain"), "Paint", smooth=0)
    return count, tris


def shot(a):
    data = plan()
    z = -a.at
    views = {"lane": ((0, 26, z + 40), (0, 10, z - 90), 68), "aerial": ((-150, 175, z + 150), (10, 0, z - 80), 52), "lobby": ((0, 60, 175), (0, 6, 20), 62), "side": ((-20, 30, z + 30), (60, 18, z - 40), 62),
             "walk": ((0, 7, z + 20), (0, 9, z - 60), 70)}
    eye, target, fov = views[a.view]
    vec = lambda t: tuple(map(float, t.split(",")))
    eye, target, fov = vec(a.eye) if a.eye else eye, vec(a.target) if a.target else target, a.fov or fov
    look.reset()
    look.stage(a.look, size=3000, floor=-60)
    n, tris = place(data, eye, a.reach)
    look.camera((0, 0, 0), 10, 0, 0, fov)
    from mathutils import Vector
    e, g = Vector((eye[0], -eye[2], eye[1])), Vector((target[0], -target[2], target[1]))
    cam = bpy.context.scene.camera
    cam.matrix_world = Matrix.Translation(e) @ (g - e).to_track_quat("-Z", "Y").to_matrix().to_4x4()
    cam.data.clip_end = 5000
    w, h = map(int, a.size.split("x"))
    Image.fromarray(look.shoot(w, h, a.samples, .35)).save(a.out)
    print(f"{n} pieces in view, {tris} triangles -> {a.out}")


# ------------------------------------------------------------------ Roblox

def palette(meshes):
    """At most GRID * GRID painted studs. Close colors share a tile, neighbours in the texture are close in tone, so mipmaps never bleed a wrong color."""
    keys, weight = {}, []
    for m in meshes.values():
        for c, k, uv in zip(m.c, m.k, m.uv):
            if k != "glow":
                n = 0 if k == "plain" else int(round(max(max(p) for p in uv)))
                key = (n, *np.round(c * 255).astype(int))
                if key not in keys:
                    keys[key] = len(weight)
                    weight.append(0)
                weight[keys[key]] += 1
    kinds = np.array([k[0] for k in keys])
    colors, weight = np.array([k[1:] for k in keys], float), np.array(weight, float)
    room, centers, assign = GRID * GRID, [], np.zeros(len(colors), int)
    for n in np.unique(kinds):
        idx = np.nonzero(kinds == n)[0]
        k = min(len(idx), max(1, int(room * len(idx) / len(colors))))
        pick = [idx[weight[idx].argmax()]]
        while len(pick) < k:           # farthest point first: rare but distinct colors survive
            d = ((colors[idx][:, None] - colors[pick][None]) ** 2).sum(-1).min(1)
            pick.append(idx[d.argmax()])
        cen = colors[pick]
        for _ in range(2):             # two steps only: more of them trade the rare colors for the common ones
            a = ((colors[idx][:, None] - cen[None]) ** 2).sum(-1).argmin(1)
            cen = np.array([np.average(colors[idx][a == i], 0, weight[idx][a == i] ** .25) if (a == i).any() else cen[i] for i in range(len(cen))])
        a = ((colors[idx][:, None] - cen[None]) ** 2).sum(-1).argmin(1)
        order = np.lexsort((cen.sum(1), np.round(np.arctan2(cen[:, 0] - cen[:, 2], cen[:, 1] - cen[:, 2]), 1)))
        rank = np.argsort(order)
        assign[idx] = rank[a] + len(centers)
        centers += [(n, *cen[i]) for i in order]
    error = np.sqrt(((colors - np.array(centers)[assign][:, 1:]) ** 2).sum(-1))
    _, shade, _ = look.stud_tile(TILE)
    face = {0: np.ones((TILE, TILE)), 1: shade, 2: np.tile(look.stud_tile(TILE // 2)[1], (2, 2)), 4: np.tile(look.stud_tile(TILE // 4)[1], (4, 4))}
    image = np.ones((SIDE, SIDE, 3))
    for i, (n, *c) in enumerate(centers):
        y, x = divmod(i, GRID)
        image[y * TILE:(y + 1) * TILE, x * TILE:(x + 1) * TILE] = (np.array(c) / 255) * face[int(n)][..., None]
    return {k: assign[i] for k, i in keys.items()}, image, len(centers), float(error.max())


def write(folder):
    os.makedirs(folder, exist_ok=True)
    look.reset()
    meshes = world.meshes()
    tiles, image, used, error = palette(meshes)
    path = look.save_png(os.path.join(folder, "MapProps_Color.png"), image)
    body, objects, rows, total, biggest = export._textured("MapProps", path), [], [], 0, 0
    body.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = .85
    for name, m in meshes.items():
        groups = {}
        for i, (c, k) in enumerate(zip(m.c, m.k)):
            groups.setdefault(tuple(np.round(c, 3)) if k == "glow" else None, []).append(i)
        parts = []
        for j, (glow, faces) in enumerate(sorted(groups.items(), key=lambda t: t[0] is not None)):
            part = name if glow is None else f"{name}_Neon{j}"
            used_v = sorted({i for f in faces for i in m.f[f]})
            at = {o: k for k, o in enumerate(used_v)}
            piece = geo.Mesh(m.v[used_v], [tuple(at[i] for i in m.f[f]) for f in faces])
            piece.c, piece.k, piece.uv = m.c[faces], [m.k[f] for f in faces], [m.uv[f] for f in faces]
            uv = []
            for c, k, corner in zip(piece.c, piece.k, piece.uv):
                n = 0 if k == "plain" else int(round(max(max(p) for p in corner)))
                size = max(max(p) for p in corner)
                y, x = divmod(tiles.get((n, *np.round(c * 255).astype(int)), 0), GRID)
                inset = 1.5 / TILE
                uv += [((x + inset + (s / size) * (1 - 2 * inset)) * TILE / SIDE, 1 - (y + inset + (1 - t / size) * (1 - 2 * inset)) * TILE / SIDE) for s, t in corner]
            ob = look.to_object(piece, part, smooth=0)
            export._finish_object(ob, uv, body if glow is None else export._neon(part, np.array(glow)))
            objects.append(ob)
            lo, hi = piece.v.min(0), piece.v.max(0)
            r = lambda v: [round(float(x), 3) for x in v]
            parts.append({"name": part, "center": r((lo + hi) / 2), "size": r(hi - lo), **({"neon": "#%02x%02x%02x" % tuple(int(round(x * 255)) for x in glow)} if glow else {})})
            total += piece.tris
            biggest = max(biggest, piece.tris)
        lo, hi = m.v.min(0), m.v.max(0)
        solid = world.TRUNK.get(name)
        rows.append(f"\t{name} = {{ size = {export.lua([round(float(x), 2) for x in hi - lo])}, " + (f"trunk = {export.lua(list(solid))}, " if solid else "") + f"parts = {export.lua(parts)} }},")
    export._glb(os.path.join(folder, "MapProps.glb"), objects)
    with open(os.path.join(ROOT, "luau", "shared", "MapProps.luau"), "w") as f:
        f.write("--!strict\n-- Generated by scripts/map.py export: size of every map piece and where each imported mesh sits. Do not edit by hand.\n"
                "export type Part = { name: string, center: { number }, size: { number }, neon: string? }\n"
                "export type Prop = { size: { number }, trunk: { number }?, parts: { Part } }\nlocal Props: { [string]: Prop } = {\n" + "\n".join(rows) + "\n}\nreturn Props\n")
    print(f"{len(meshes)} pieces, {len(objects)} meshes, {total} triangles, biggest {biggest}; palette {used}/{GRID * GRID}, largest color change {error:.0f}/255 -> {folder}")
    if biggest > export.MESH_LIMIT:
        raise SystemExit(f"a mesh passes {export.MESH_LIMIT} triangles")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=("sheet", "shot", "export")); ap.add_argument("out"); ap.add_argument("names", nargs="*")
    ap.add_argument("--view", default="lane", choices=("lane", "aerial", "lobby", "side", "walk")); ap.add_argument("--at", type=float, default=0); ap.add_argument("--look", default="map")
    ap.add_argument("--eye"); ap.add_argument("--target"); ap.add_argument("--fov", type=float); ap.add_argument("--size", default="1280x720"); ap.add_argument("--samples", type=int, default=12); ap.add_argument("--reach", type=float, default=1200)
    a = ap.parse_args()
    {"sheet": lambda: sheet(a.out, a.names), "shot": lambda: shot(a), "export": lambda: write(a.out)}[a.what]()


main()
