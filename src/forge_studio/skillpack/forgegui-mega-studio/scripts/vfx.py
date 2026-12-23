#!/usr/bin/env python3
"""Effects: export the shapes and preview what the Luau code will draw.
  python3 scripts/vfx.py export build/                                      VfxShapes.glb + luau/shared/VfxShapes.luau
  python3 scripts/vfx.py preview IpeStorm out.png 0.4 0.9 2.0 5.6            pictures at those seconds (needs lune)
  python3 scripts/vfx.py preview RaioTupa out.png 0.3 0.7 1.6 --look proto   on a bright sky, to see if it survives daylight"""
import json, math, os, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
sys.path.insert(0, os.path.join(ROOT, "blender"))
import bpy
import numpy as np
from mathutils import Matrix
from PIL import Image
from forgekit import export, geo, look
from forgekit.vfx_shapes import all_shapes

LUNE = os.environ.get("LUNE", "lune")


def paint_material(neon, strength=1.45):
    m = bpy.data.materials.new("Neon" if neon else "Matte")
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    N, L = t.nodes.new, t.links.new
    out, info, tr, mx = N("ShaderNodeOutputMaterial"), N("ShaderNodeObjectInfo"), N("ShaderNodeBsdfTransparent"), N("ShaderNodeMixShader")
    e = N("ShaderNodeEmission")
    if neon:
        e.inputs["Strength"].default_value = strength
        L(info.outputs["Color"], e.inputs["Color"])
        body = e
    else:      # two flat tones, like the references
        dark, toon, body = N("ShaderNodeMixRGB"), N("ShaderNodeBsdfToon"), N("ShaderNodeAddShader")
        dark.blend_type = "MULTIPLY"
        dark.inputs[0].default_value, dark.inputs[2].default_value = 1, (.70, .56, .66, 1)
        toon.inputs["Size"].default_value, toon.inputs["Smooth"].default_value = .8, .05
        L(info.outputs["Color"], dark.inputs[1]); L(dark.outputs[0], e.inputs["Color"]); L(info.outputs["Color"], toon.inputs["Color"])
        L(e.outputs[0], body.inputs[0]); L(toon.outputs[0], body.inputs[1])
    L(info.outputs["Alpha"], mx.inputs[0]); L(tr.outputs[0], mx.inputs[1]); L(body.outputs[0], mx.inputs[2]); L(mx.outputs[0], out.inputs[0])
    return m


def caster():
    """Grey stand-in with the size of a Roblox character."""
    b = [((0, 4.6, 0), (1.25, 1.25, 1.25)), ((0, 3, 0), (2, 2, 1)), *[((s * 1.52, 3, 0), (1, 2, 1)) for s in (1, -1)], *[((s * .5, 1, 0), (.98, 2, 1)) for s in (1, -1)]]
    return look.to_object(geo.join([geo.box(p, s, bevel=.06, color="#7c7f8c") for p, s in b]), "Caster", smooth=0)


class Stage:
    def __init__(self, scene_look="night"):
        look.reset()
        look.stage(scene_look)
        self.mats = {True: paint_material(True, 1. if scene_look == "comic" else 1.45), False: paint_material(False)}
        self.meshes = {}
        for n, m in all_shapes().items():
            for neon in (True, False):
                ob = look.to_object(m, n, smooth=40)
                ob.data.materials.clear(); ob.data.materials.append(self.mats[neon])
                self.meshes[n, neon] = ob.data
                bpy.data.objects.remove(ob)
        self.items = []

    def show(self, items, origin=None, keep=False):
        if not keep:
            for o in self.items:
                bpy.data.objects.remove(o)
            self.items = []
        B, G = look.TO_BLENDER, np.eye(4) if origin is None else origin
        cam = bpy.context.scene.camera
        turn = np.array(B.inverted() @ cam.matrix_world)[:3, :3] if cam else np.eye(3)      # camera axes in Roblox space
        for shape, cf, size, color, alpha, matte, face in items:
            ob = bpy.data.objects.new(shape, self.meshes[shape, not matte])
            M = np.eye(4)
            M[:3, 3], M[:3, :3] = cf[:3], np.array(cf[3:]).reshape(3, 3) @ np.diag(size)
            W = G @ M
            if face:
                W[:3, :3] = turn @ M[:3, :3]
            ob.matrix_world = B @ Matrix(W.tolist()) @ B.inverted()
            ob.color = (*look.to_linear(geo.rgb(color)), 1 - alpha)
            bpy.context.scene.collection.objects.link(ob)
            self.items.append(ob)


def sample(effect, times):
    path = os.path.join(tempfile.gettempdir(), f"fx_{os.getpid()}.json")
    subprocess.run([LUNE, "run", "scripts/vfx_sample.luau", path, effect, *map(str, times)], cwd=ROOT, check=True)
    return json.load(open(path))["frames"]


def main():
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    if sys.argv[1] == "export":
        folder = sys.argv[2]
        os.makedirs(folder, exist_ok=True)
        look.reset()
        obs, table, tris = [], [], 0
        white = export._neon("Vfx", np.ones(3))
        for n, m in all_shapes().items():
            lo, hi = m.v.min(0), m.v.max(0)
            ob = look.to_object(m, n, smooth=40)
            export._finish_object(ob, np.zeros((len(ob.data.loops), 2)), white)
            obs.append(ob)
            tris += m.tris
            table.append(f"\t{n} = {{ center = {export.lua([round(float(x), 4) for x in (lo + hi) / 2])}, size = {export.lua([round(float(x), 4) for x in hi - lo])}, tris = {m.tris} }},")
        export._glb(os.path.join(folder, "VfxShapes.glb"), obs)
        with open(os.path.join(ROOT, "luau", "shared", "VfxShapes.luau"), "w") as f:
            f.write("--!strict\n-- Generated by scripts/vfx.py export: where each imported shape sits inside its unit cube.\nexport type Shape = { center: { number }, size: { number }, tris: number }\n"
                    "local Shapes: { [string]: Shape } = {\n" + "\n".join(table) + "\n}\nreturn Shapes\n")
        print(f"{len(obs)} shapes, {tris} triangles -> {folder}/VfxShapes.glb")
        return
    args = sys.argv[2:]
    scene = "night"
    if "--look" in args:
        i = args.index("--look")
        scene = args[i + 1]
        del args[i:i + 2]
    effect, out, times = args[0], args[1], args[2:]
    st = Stage(scene)
    caster()
    look.camera((0, 7.2, 0), 41, 14, 9, 34)
    shots = []
    for items in sample(effect, times):
        st.show(items)
        shots.append(look.shoot(480, 600, 12, bloom=.7))
    Image.fromarray(look.tile(shots, min(4, len(shots)))).save(out)


if __name__ == "__main__":
    main()
