#!/usr/bin/env python3
"""Storyboard of a summon: creature, animation and effects together, at the seconds you ask for (needs lune).
  python3 scripts/summon.py BoiBumba boi_bumba out.png 0.35 0.9 1.55 1.65 2.1 2.55 3.9 4.6      name in SummonConfig, file in blender/creatures"""
import importlib, json, os, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "blender"), os.path.join(HERE, "..", "blender", "creatures")]
import bpy
import numpy as np
from PIL import Image
from forgekit import look
import vfx


def fade(alpha):
    """See-through copy of the creature materials: the game changes Transparency, here a mix with nothing."""
    for name in list(bpy.data.materials.keys()):
        m = bpy.data.materials[name]
        if name.startswith("Forge_") and "outline" not in name:
            t = m.node_tree
            mix = t.nodes.get("Fade")
            if not mix:
                out = next(n for n in t.nodes if n.type == "OUTPUT_MATERIAL")
                source = out.inputs[0].links[0].from_socket
                mix, clear = t.nodes.new("ShaderNodeMixShader"), t.nodes.new("ShaderNodeBsdfTransparent")
                mix.name = "Fade"
                t.links.new(clear.outputs[0], mix.inputs[1]); t.links.new(source, mix.inputs[2]); t.links.new(mix.outputs[0], out.inputs[0])
            mix.inputs[0].default_value = alpha


def main():
    if len(sys.argv) < 5:
        raise SystemExit(__doc__)
    name, module, out, times = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4:]
    st = vfx.Stage("proto")
    vfx.caster()
    c = importlib.import_module(module).build().build()
    path = os.path.join(tempfile.gettempdir(), f"summon_{os.getpid()}.json")
    subprocess.run([vfx.LUNE, "run", "scripts/summon_plan.luau", path, name, json.dumps({k: a["duration"] for k, a in c.anims.items()}), *times], cwd=vfx.ROOT, check=True)
    plan = json.load(open(path))
    look.camera((0, 4.2, -9.5), 40, 42, 11, 34)
    shots = []
    for f in plan["frames"]:
        a = c.anims[f["act"]]
        c.show(f["act"], f["actTime"] % a["duration"] if a["loop"] else min(f["actTime"], a["duration"]), f["place"])
        for ob in c.objects.values():
            ob.hide_render = f["seen"] <= .01
        fade(f["seen"])
        st.show(f["items"])
        shots.append(look.shoot(640, 400, 12, bloom=.7))
    Image.fromarray(look.tile(shots, min(4, len(shots)))).save(out)
    print(len(shots), "frames ->", out)


if __name__ == "__main__":
    main()
