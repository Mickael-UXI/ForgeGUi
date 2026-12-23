"""Roblox files: baked atlas, GLB in pieces, optional skinned GLBs, rig data as JSON and ModuleScript."""
from __future__ import annotations
import json, math, os
import bpy
import numpy as np
from mathutils import Matrix, Vector
from . import look
from .geo import join

MESH_LIMIT = 20000      # triangles per MeshPart (create.roblox.com/docs/art/modeling/specifications)


def _quiet(fn, **kw):
    out, null = os.dup(1), os.open(os.devnull, os.O_WRONLY)
    os.dup2(null, 1)
    try:
        return fn(**kw)
    finally:
        os.dup2(out, 1); os.close(null); os.close(out)


def _select(*obs):
    bpy.ops.object.select_all(action="DESELECT")
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]


def _bake_material(kind, image):
    """Plain emission of the painted color, so the bake holds color only and no light."""
    m = bpy.data.materials.new("Bake_" + kind)
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    N, L = t.nodes.new, t.links.new
    out, e, col, target = N("ShaderNodeOutputMaterial"), N("ShaderNodeEmission"), N("ShaderNodeVertexColor"), N("ShaderNodeTexImage")
    col.layer_name, target.image = "Col", image
    if kind == "stud":
        uv, a, mul = N("ShaderNodeUVMap"), N("ShaderNodeTexImage"), N("ShaderNodeVectorMath")
        uv.uv_map, a.image, mul.operation = "Stud", look._image("stud_shade.png"), "MULTIPLY"
        L(uv.outputs[0], a.inputs[0]); L(col.outputs[0], mul.inputs[0]); L(a.outputs[0], mul.inputs[1]); L(mul.outputs[0], e.inputs[0])
    else:
        L(col.outputs[0], e.inputs[0])
    L(e.outputs[0], out.inputs[0])
    t.nodes.active = target
    return m, target


def bake(c, folder, size):
    """One texture for the whole creature: paint x studs x soft contact shadow. Returns the image path and UVs per piece."""
    names = [n for n in c.pieces if any(k != "glow" for k in c.pieces[n].mesh.k)]
    bodies = {n: c.split(n)[0][1] for n in names}
    ob = look.to_object(join(bodies.values()), "Atlas", c.pitch, smooth=0)
    ob.data.uv_layers.new(name="Atlas")
    ob.data.uv_layers.active = ob.data.uv_layers["Atlas"]
    _select(ob)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(58), island_margin=1.5 / size, area_weight=.0, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    images = {k: bpy.data.images.new("bake_" + k, size, size, alpha=False, float_buffer=True) for k in ("color", "ao")}
    targets = []
    for i, m in enumerate(list(ob.data.materials)):
        nm, tgt = _bake_material(m.name.split("_")[1], images["color"])
        ob.data.materials[i] = nm
        targets.append(tgt)
    s = bpy.context.scene
    s.render.engine, s.cycles.samples = "CYCLES", 4
    s.render.bake.margin = 6
    hidden = [o for o in s.objects if o is not ob]
    for o in hidden:
        o.hide_render = True
    s.world = s.world or bpy.data.worlds.new("Sky")
    s.world.light_settings.distance = float(max(c.bounds()[1] - c.bounds()[0])) * .12
    _quiet(bpy.ops.object.bake, type="EMIT", uv_layer="Atlas")
    for t in targets:
        t.image = images["ao"]
    s.cycles.samples = 24
    _quiet(bpy.ops.object.bake, type="AO", uv_layer="Atlas")
    px = {}
    for k, im in images.items():
        a = np.empty(size * size * 4, np.float32)
        im.pixels.foreach_get(a)
        px[k] = a.reshape(size, size, 4)[::-1, :, :3]
    x = np.clip(px["color"] * (.5 + .5 * px["ao"].mean(-1, keepdims=True)), 0, 1)
    x = np.where(x <= .0031308, x * 12.92, 1.055 * x ** (1 / 2.4) - .055)
    path = look.save_png(os.path.join(folder, f"{c.name}_Color.png"), x)
    uv = np.empty(len(ob.data.loops) * 2, np.float32)
    ob.data.uv_layers["Atlas"].data.foreach_get("uv", uv)
    uv, out, at = uv.reshape(-1, 2), {}, 0
    for n, m in bodies.items():
        k = sum(len(q) for q in m.f)
        out[n] = uv[at:at + k]
        at += k
    used = float(np.mean(px["color"].max(-1) > 0))
    for o in hidden:
        o.hide_render = False
    bpy.data.objects.remove(ob)
    return path, out, used


def _finish_object(ob, uv, material):
    d = ob.data
    for name in [u.name for u in d.uv_layers]:
        d.uv_layers.remove(d.uv_layers[name])
    if uv is not None:
        d.uv_layers.new(name="UVMap").data.foreach_set("uv", np.asarray(uv, np.float32).ravel())
    d.color_attributes.remove(d.color_attributes["Col"])     # the importer multiplies vertex colors over the texture
    d.materials.clear()
    d.materials.append(material)
    d.polygons.foreach_set("material_index", [0] * len(d.polygons))


def _textured(name, path):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    tex = t.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(path)
    p = t.nodes["Principled BSDF"]
    p.inputs["Roughness"].default_value = .7
    t.links.new(tex.outputs[0], p.inputs["Base Color"])
    return m


def _neon(name, color):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    c = (*look.to_linear(color), 1)
    p.inputs["Base Color"].default_value = c
    return m


def _glb(path, obs, **kw):
    _select(*obs)
    _quiet(bpy.ops.export_scene.gltf, filepath=path, export_format="GLB", use_selection=True, export_yup=True, export_apply=False,
           export_vertex_color="NONE", export_animations=kw.pop("animations", False), **kw)


def creature(c, folder, atlas=1024, skinned=False):
    os.makedirs(folder, exist_ok=True)
    for ob in c.objects.values():
        bpy.data.objects.remove(ob)
    c.objects = {}
    texture, uvs, used = bake(c, folder, atlas)
    body, obs, biggest = _textured(c.name + "_Body", texture), [], 0
    groups = {}
    for n, p in c.pieces.items():
        for name, m, neon in c.split(n):
            ob = look.to_object(m, name, c.pitch, p.pivot, c.smooth)
            _finish_object(ob, uvs.get(n) if neon is None else None, body if neon is None else _neon(name, neon))
            ob.location = Vector((p.pivot[0], -p.pivot[2], p.pivot[1]))
            groups.setdefault(n, []).append(ob)
            obs.append(ob)
            biggest = max(biggest, m.tris)
    bpy.context.view_layer.update()
    _glb(os.path.join(folder, c.name + ".glb"), obs)
    data = c.data()
    with open(os.path.join(folder, c.name + ".rig.json"), "w") as f:
        json.dump(data, f, indent=1)
    with open(os.path.join(folder, c.name + "Rig.luau"), "w") as f:
        f.write("--!strict\n-- Generated by scripts/forge.py. Joints, sizes and animations of " + c.name + ". Do not edit by hand.\nreturn " + lua(data) + "\n")
    with open(os.path.join(folder, c.name + ".parity.json"), "w") as f:      # read by scripts/test_luau.luau
        json.dump(parity(c, data), f)
    print(f"export: {len(obs)} meshes, {c.tris} triangles, biggest {biggest}, atlas {atlas}px ({used:.0%} used) -> {folder}")
    if biggest > MESH_LIMIT:
        raise SystemExit(f"a mesh has {biggest} triangles; Roblox accepts {MESH_LIMIT} per MeshPart. Split the piece or use --lite.")
    if skinned:
        _skinned(c, folder, groups)


def parity(c, data):
    """Where the main mesh of each piece must be at a few moments of each animation. Scale is skipped down the chain, as in the game."""
    out = []
    main = {p["name"]: np.array(p["parts"][0]["center"] if p["parts"] else (0, 0, 0)) for p in data["pieces"]}
    for name, an in c.anims.items():
        for k in (0, .21, .37, .5, .68, .9):
            world, centers = c.pose(name, an["duration"] * k), {}
            for n in c.pieces:
                centers[n] = [round(float(x), 5) for x in (world[n] @ np.append(main[n], 1))[:3]]
            out.append(dict(anim=name, t=an["duration"] * k, centers=centers))
    return out


def _skinned(c, folder, groups):
    """One armature, one body mesh and one mesh per neon color. Each file carries a single animation, as Roblox asks."""
    arm = bpy.data.armatures.new(c.name)
    rig = bpy.data.objects.new(c.name, arm)
    bpy.context.scene.collection.objects.link(rig)
    _select(rig)
    bpy.ops.object.mode_set(mode="EDIT")
    root = arm.edit_bones.new("Root")
    root.head, root.tail = (0, 0, 0), (0, 1, 0)
    for n, p in c.pieces.items():       # every bone points the same way, so joint rotations are zero at rest
        b = arm.edit_bones.new(n)
        h = Vector((p.pivot[0], -p.pivot[2], p.pivot[1]))
        b.head, b.tail = h, h + Vector((0, .6, 0))
        b.parent = arm.edit_bones[p.parent] if p.parent else root
    bpy.ops.object.mode_set(mode="OBJECT")
    obs = []
    for n, parts in groups.items():
        for ob in parts:
            ob.vertex_groups.new(name=n).add(range(len(ob.data.vertices)), 1., "REPLACE")
            ob.modifiers.new("Armature", "ARMATURE").object = rig
            mw = ob.matrix_world.copy()
            ob.parent, ob.matrix_world = rig, mw
            obs.append(ob)
    B, fps = look.TO_BLENDER, 30
    bpy.context.scene.render.fps = fps
    for pb in rig.pose.bones:
        pb.rotation_mode = "QUATERNION"
    _glb(os.path.join(folder, c.name + "_Skinned.glb"), [rig, *obs], export_skins=True)
    for name, an in c.anims.items():
        act = bpy.data.actions.new(name)
        rig.animation_data_create().action = act
        frames = max(2, round(an["duration"] * fps))
        for i in range(frames + 1):
            world = c.pose(name, an["duration"] * i / frames)
            for n, p in c.pieces.items():
                if n not in an["tracks"]:
                    continue
                M = np.linalg.inv(world[p.parent]) @ world[n] if p.parent else world[n]
                rest = np.eye(4)
                rest[:3, 3] = p.pivot - (c.pieces[p.parent].pivot if p.parent else 0)
                L = B @ Matrix((np.linalg.inv(rest) @ M).tolist()) @ B.inverted()
                pb = rig.pose.bones[n]
                pb.matrix_basis = L
                for path in ("location", "rotation_quaternion", "scale"):
                    pb.keyframe_insert(path, frame=i)
        bpy.context.scene.frame_start, bpy.context.scene.frame_end = 0, frames
        _glb(os.path.join(folder, f"{c.name}@{name}.glb"), [rig, *obs], export_skins=True, animations=True, export_animation_mode="ACTIVE_ACTIONS", export_force_sampling=False)
        rig.animation_data.action = None
        for pb in rig.pose.bones:
            pb.matrix_basis = Matrix()
    print(f"export: skinned model and {len(c.anims)} animation files")


def lua(x, depth=0):
    pad, end = "\t" * (depth + 1), "\t" * depth
    if x is None:
        return "nil"
    if isinstance(x, bool):
        return "true" if x else "false"
    if isinstance(x, (int, float)):
        return f"{x:g}" if abs(x) < 1e6 else repr(x)
    if isinstance(x, str):
        return json.dumps(x)
    if isinstance(x, (list, tuple)):
        if all(not isinstance(v, (dict, list)) for v in x) or all(isinstance(v, list) and all(not isinstance(w, (dict, list)) for w in v) for v in x):
            return "{ " + ", ".join(lua(v) for v in x) + " }" if len(x) else "{}"
        return "{\n" + "".join(pad + lua(v, depth + 1) + ",\n" for v in x) + end + "}"
    items = [(k if k.isidentifier() else f"[{json.dumps(k)}]", v) for k, v in x.items() if v is not None]
    if not items:
        return "{}"
    if len(items) <= 4 and all(not isinstance(v, dict) and not (isinstance(v, list) and any(isinstance(w, (dict, list)) for w in v)) for _, v in items):
        return "{ " + ", ".join(f"{k} = {lua(v)}" for k, v in items) + " }"
    return "{\n" + "".join(f"{pad}{k} = {lua(v, depth + 1)},\n" for k, v in items) + end + "}"
