"""Blender side of the look: stud tile, materials, light, cameras, renders."""
from __future__ import annotations
import math, os, tempfile
import bpy
import numpy as np
from mathutils import Matrix, Vector

# Roblox (x, y, z) -> Blender (x, -z, y)
TO_BLENDER = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))


def stud_tile(size=128, fill=.62, corner=.16, edge=.09):
    """Height, shade (multiply over the body color) and normal of one stud. Tiles in both directions."""
    y, x = (np.mgrid[0:size, 0:size] + .5) / size * 2 - 1
    q = np.stack([np.abs(x), np.abs(y)]) - (fill - corner)
    d = np.hypot(*np.maximum(q, 0)) + np.minimum(q.max(0), 0) - corner       # signed distance to a rounded square
    top = np.clip(-d / edge, 0, 1)
    height = top * top * (3 - 2 * top)
    groove = np.exp(-((d - .03) / .07) ** 2)
    light = np.clip(-(x + y) / 1.4, -1, 1) * np.exp(-((d + edge * .5) / .08) ** 2)
    shade = .97 + .10 * height - .30 * groove + .17 * light
    gy, gx = np.gradient(np.pad(height, 1, mode="wrap") * size * .06)
    n = np.stack([-gx[1:-1, 1:-1], gy[1:-1, 1:-1], np.ones_like(x)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return height, np.clip(shade, 0, 1.12) / 1.12, n * .5 + .5


def save_png(path, pixels):
    from PIL import Image
    a = np.clip(pixels, 0, 1)
    Image.fromarray((a * 255 + .5).astype(np.uint8)).save(path)
    return path


def write_stud_textures(folder):
    """stud_overlay.png: black/white with alpha, for SurfaceAppearance.AlphaMode = Overlay (any part color shows through)."""
    os.makedirs(folder, exist_ok=True)
    height, shade, normal = stud_tile()
    k = shade * 1.12 - 1
    alpha = np.clip(np.abs(k) * 1.15, 0, 1)
    overlay = np.stack([(k > 0) * 1.] * 3 + [alpha], -1)
    save_png(os.path.join(folder, "stud_shade.png"), np.stack([shade] * 3, -1))
    save_png(os.path.join(folder, "stud_overlay.png"), overlay)
    save_png(os.path.join(folder, "stud_normal.png"), normal)
    save_png(os.path.join(folder, "stud_height.png"), np.stack([height] * 3, -1))
    return folder


_tmp = None


def _textures():
    global _tmp
    if _tmp is None:
        _tmp = write_stud_textures(tempfile.mkdtemp(prefix="forge_"))
    return _tmp


def _image(name, data=True):
    img = bpy.data.images.get(name) or bpy.data.images.load(os.path.join(_textures(), name))
    img.colorspace_settings.name = "Non-Color" if data else "sRGB"
    return img


GLOW = 2.2


def material(kind):
    """stud: textured body. plain: painted. metal: gold trim. glow: neon. wing: thin, lets light through."""
    m = bpy.data.materials.get("Forge_" + kind)
    if m:
        return m
    m = bpy.data.materials.new("Forge_" + kind)
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    N, L = t.nodes.new, t.links.new
    out, col = N("ShaderNodeOutputMaterial"), N("ShaderNodeVertexColor")
    col.layer_name = "Col"
    if kind.startswith("toon"):      # two flat tones with a hard edge, like printed ink
        e, b, add, cold, warm = N("ShaderNodeEmission"), N("ShaderNodeBsdfToon"), N("ShaderNodeAddShader"), N("ShaderNodeMixRGB"), N("ShaderNodeMixRGB")
        for n, c, f in ((cold, (.30, .34, .52, 1), 1), (warm, (1, .97, .9, 1), 1)):
            n.blend_type = "MULTIPLY"
            n.inputs[0].default_value, n.inputs[2].default_value = f, c
            L(col.outputs["Color"], n.inputs[1])
        b.component = "DIFFUSE"
        b.inputs["Size"].default_value, b.inputs["Smooth"].default_value = .78, .03
        e.inputs["Strength"].default_value = .75
        L(cold.outputs[0], e.inputs["Color"]); L(warm.outputs[0], b.inputs["Color"])
        L(e.outputs[0], add.inputs[0]); L(b.outputs[0], add.inputs[1]); L(add.outputs[0], out.inputs[0])
        return m
    if kind == "glow":
        e = N("ShaderNodeEmission")
        e.inputs["Strength"].default_value = GLOW
        L(col.outputs["Color"], e.inputs["Color"]); L(e.outputs[0], out.inputs[0])
        return m
    p = N("ShaderNodeBsdfPrincipled")
    rough, metal, spec = {"stud": (.5, 0, .4), "metal": (.32, .45, .6), "wing": (.4, 0, .4)}.get(kind, (.6, 0, .3))
    p.inputs["Roughness"].default_value, p.inputs["Metallic"].default_value = rough, metal
    p.inputs["Specular IOR Level"].default_value = spec
    if kind == "stud":
        uv, a, h, mul, bump = N("ShaderNodeUVMap"), N("ShaderNodeTexImage"), N("ShaderNodeTexImage"), N("ShaderNodeVectorMath"), N("ShaderNodeBump")
        uv.uv_map = "Stud"
        a.image, h.image = _image("stud_shade.png"), _image("stud_height.png")
        L(uv.outputs[0], a.inputs[0]); L(uv.outputs[0], h.inputs[0])
        mul.operation = "MULTIPLY"
        L(col.outputs["Color"], mul.inputs[0]); L(a.outputs[0], mul.inputs[1])
        bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = .55, .06
        L(h.outputs[0], bump.inputs["Height"]); L(bump.outputs[0], p.inputs["Normal"])
        L(mul.outputs[0], p.inputs["Base Color"])
    else:
        L(col.outputs["Color"], p.inputs["Base Color"])
    if kind == "wing":
        p.inputs["Emission Strength"].default_value = .25
        L(col.outputs["Color"], p.inputs["Emission Color"])
    L(p.outputs[0], out.inputs[0])
    return m


def outline_material():
    m = bpy.data.materials.get("Forge_outline")
    if m:
        return m
    m = bpy.data.materials.new("Forge_outline")
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    N, L = t.nodes.new, t.links.new
    out, g, tr, e, mx, lp, mx2 = (N("ShaderNodeOutputMaterial"), N("ShaderNodeNewGeometry"), N("ShaderNodeBsdfTransparent"),
                                  N("ShaderNodeEmission"), N("ShaderNodeMixShader"), N("ShaderNodeLightPath"), N("ShaderNodeMixShader"))
    e.inputs["Color"].default_value = (.004, .003, .008, 1)
    L(g.outputs["Backfacing"], mx.inputs[0]); L(e.outputs[0], mx.inputs[1]); L(tr.outputs[0], mx.inputs[2])
    L(lp.outputs["Is Camera Ray"], mx2.inputs[0]); L(tr.outputs[0], mx2.inputs[1]); L(mx.outputs[0], mx2.inputs[2])
    L(mx2.outputs[0], out.inputs[0])
    return m


KINDS = ("stud", "plain", "metal", "glow", "wing")


def to_linear(c):
    c = np.asarray(c, float)
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


def face_uvs(mesh, pitch):
    """Box projection for faces that came without their own stud mapping. Neighbours vote, so studs do not break up."""
    v, f = mesh.v, mesh.f
    n = np.array([np.cross(v[q[1]] - v[q[0]], v[q[2]] - v[q[0]]) if len(q) == 3 else np.cross(v[q[2]] - v[q[0]], v[q[3]] - v[q[1]]) for q in f])
    acc = np.zeros_like(v)
    for q, x in zip(f, n):
        acc[list(q)] += x
    smooth = np.array([acc[list(q)].sum(0) for q in f])
    axis = np.abs(smooth * .7 + n * .3).argmax(1)
    pick = {0: (2, 1), 1: (0, 2), 2: (0, 1)}
    out = []
    for q, a, own in zip(f, axis, mesh.uv):
        out.append(own if own is not None else tuple((v[i][pick[a][0]] / pitch, v[i][pick[a][1]] / pitch) for i in q))
    return out


def to_object(mesh, name, pitch=.4, pivot=(0, 0, 0), smooth=32., outline=0., toon=False, collection=None):
    """Blender object whose origin is the joint, in Blender axes."""
    v = mesh.v - np.asarray(pivot, float)
    data = bpy.data.meshes.new(name)
    data.from_pydata(np.stack([v[:, 0], -v[:, 2], v[:, 1]], 1).tolist(), [], mesh.f)
    used = [k for k in KINDS if k in set(mesh.k)]
    for k in used:
        data.materials.append(material("toon" if toon and k != "glow" else k))
    data.polygons.foreach_set("material_index", [used.index(k) for k in mesh.k])
    counts = np.array([len(q) for q in mesh.f])
    col = data.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
    lin = np.repeat(to_linear(np.clip(mesh.c, 0, 1)), counts, 0)
    col.data.foreach_set("color", np.concatenate([lin, np.ones((len(lin), 1))], 1).ravel())
    uv = data.uv_layers.new(name="Stud")
    uv.data.foreach_set("uv", np.array([p for q in face_uvs(mesh, pitch) for p in q], float).ravel())
    data.validate(); data.update()
    if smooth:
        data.shade_smooth()
        data.set_sharp_from_angle(angle=math.radians(smooth))
    ob = bpy.data.objects.new(name, data)
    (collection or bpy.context.scene.collection).objects.link(ob)
    if outline:
        data.materials.append(outline_material())
        s = ob.modifiers.new("Outline", "SOLIDIFY")
        s.thickness, s.offset, s.use_flip_normals, s.use_rim = -outline, -1, True, False
        s.material_offset = len(data.materials)
        s.use_quality_normals = False
    return ob


# ---------------------------------------------------------------- scene

def reset():
    global _tmp
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.device, s.cycles.samples, s.cycles.use_denoising = "CPU", 24, True
    s.cycles.max_bounces, s.cycles.diffuse_bounces, s.cycles.glossy_bounces, s.cycles.transparent_max_bounces = 4, 2, 2, 8
    s.render.use_persistent_data = True   # keeps the scene in memory between frames of a sheet or video
    s.view_settings.view_transform = "Raw"
    s.render.image_settings.file_format = "OPEN_EXR"
    s.render.image_settings.color_depth = "16"
    return s


LOOKS = {  # sky top, sky horizon, ground, ground line, sun, ambient, background flat color
    "studio": dict(top="#2f9ff5", low="#bfe6ff", ground="#8d8fb6", line="#7f81aa", sun=4.2, amb=1.15),
    "pastel": dict(flat="#c9efcf", ground="#c9efcf", line=None, sun=3.5, amb=1.1, hot=1.75),
    "sheet": dict(flat="#d6d5d8", ground="#d6d5d8", line=None, sun=3.6, amb=1.15, hot=1.75),
    "comic": dict(top="#e9c98a", low="#f6e6bd", ground="#cf9a5a", line=None, sun=3.4, amb=.25),
    "storm": dict(top="#55676b", low="#22333a", ground="#0c2329", line=None, sun=1.5, amb=.75, fog=("#1f343a", 95, 330), clouds=True, water=True, grade=(1.0, .9)),
    "proto": dict(top="#2f5fd0", low="#a9cdf5", ground="#15151c", line="#1f1f2a", sun=3.2, amb=.8),
    "map": dict(top="#1f8df0", low="#a9e0ff", ground="#5fb4ee", line=None, sun=4.6, amb=1.3, tilt=46, fog=("#a9dcff", 420, 1500)),
    "dusk": dict(top="#241a5c", low="#6a4fc0", ground="#2a2060", line=None, sun=1.7, amb=.8, tilt=46, fog=("#5a45a8", 200, 900)),
    "night": dict(top="#070a1c", low="#141a38", ground="#1b1b26", line=None, sun=.9, amb=.55),
}


def stage(look="studio", size=120., grid=4., floor=0.):
    """Sky, sun and a Studio-like baseplate."""
    s, k = bpy.context.scene, LOOKS[look]
    w = bpy.data.worlds.new("Sky")
    s.world = w
    w.use_nodes = True
    t = w.node_tree
    t.nodes.clear()
    N, L = t.nodes.new, t.links.new
    out, cam, amb, mx, lp = N("ShaderNodeOutputWorld"), N("ShaderNodeBackground"), N("ShaderNodeBackground"), N("ShaderNodeMixShader"), N("ShaderNodeLightPath")
    if "flat" in k:
        cam.inputs[0].default_value = (*to_linear(rgb_(k["flat"])), 1)
        amb.inputs[0].default_value = (1, 1, 1, 1)
    else:
        geo, sep, ramp = N("ShaderNodeTexCoord"), N("ShaderNodeSeparateXYZ"), N("ShaderNodeValToRGB")
        L(geo.outputs["Generated"], sep.inputs[0]); L(sep.outputs["Z"], ramp.inputs[0]); L(ramp.outputs[0], cam.inputs[0])
        ramp.color_ramp.elements[0].color = (*to_linear(rgb_(k["low"])), 1)
        ramp.color_ramp.elements[1].color = (*to_linear(rgb_(k["top"])), 1)
        ramp.color_ramp.elements[1].position = .45
        if k.get("clouds"):
            noise, tint, m2 = N("ShaderNodeTexNoise"), N("ShaderNodeValToRGB"), N("ShaderNodeMixRGB")
            mp = N("ShaderNodeMapping")
            mp.inputs["Scale"].default_value = (1.6, 1.0, 5.5)
            noise.inputs["Scale"].default_value, noise.inputs["Detail"].default_value, noise.inputs["Distortion"].default_value = 1.7, 9, 1.1
            tint.color_ramp.elements[0].position, tint.color_ramp.elements[1].position = .42, .72
            tint.color_ramp.elements[0].color, tint.color_ramp.elements[1].color = (.012, .022, .027, 1), (.42, .5, .52, 1)
            m2.inputs[0].default_value = .8
            L(geo.outputs["Generated"], mp.inputs[0]); L(mp.outputs[0], noise.inputs[0]); L(noise.outputs[0], tint.inputs[0])
            L(ramp.outputs[0], m2.inputs[1]); L(tint.outputs[0], m2.inputs[2]); L(m2.outputs[0], cam.inputs[0])
        amb.inputs[0].default_value = (*(to_linear(rgb_(k["low"])) * .6 + .4 * np.ones(3) * (1 if look == "studio" else .1)), 1)
    amb.inputs[1].default_value = k["amb"] * .75
    L(lp.outputs["Is Camera Ray"], mx.inputs[0]); L(amb.outputs[0], mx.inputs[1]); L(cam.outputs[0], mx.inputs[2]); L(mx.outputs[0], out.inputs[0])
    sun = bpy.data.lights.new("Sun", "SUN")
    sun.energy, sun.angle, sun.color = k["sun"], .02, (1, .96, .9)
    so = bpy.data.objects.new("Sun", sun)
    so.rotation_euler = (math.radians(k.get("tilt", -44)), 0, math.radians(-34))   # from the front, above, over the creature's right shoulder
    s.collection.objects.link(so)
    me = bpy.data.meshes.new("Floor")
    h = size
    me.from_pydata([(-h, -h, floor), (h, -h, floor), (h, h, floor), (-h, h, floor)], [], [(0, 1, 2, 3)])
    m = bpy.data.materials.new("Floor")
    m.use_nodes = True
    t = m.node_tree
    N, L = t.nodes.new, t.links.new
    p = t.nodes["Principled BSDF"]
    p.inputs["Roughness"].default_value = .9
    p.inputs["Specular IOR Level"].default_value = .1
    base = (*to_linear(rgb_(k["ground"])), 1)
    p.inputs["Base Color"].default_value = base
    if k["line"]:
        tc, ck = N("ShaderNodeTexCoord"), N("ShaderNodeTexChecker")
        ck.inputs["Scale"].default_value = 1 / grid
        ck.inputs["Color1"].default_value = base
        ck.inputs["Color2"].default_value = (*to_linear(rgb_(k["line"])), 1)
        L(tc.outputs["Object"], ck.inputs["Vector"]); L(ck.outputs[0], p.inputs["Base Color"])
    if k.get("water"):
        nz, bp, tc = N("ShaderNodeTexNoise"), N("ShaderNodeBump"), N("ShaderNodeTexCoord")
        mp = N("ShaderNodeMapping")
        mp.inputs["Scale"].default_value, mp.inputs["Rotation"].default_value = (.05, .16, 1), (0, 0, .5)
        nz.inputs["Scale"].default_value, nz.inputs["Detail"].default_value = 2.2, 6
        bp.inputs["Strength"].default_value, bp.inputs["Distance"].default_value = .8, 1.6
        p.inputs["Roughness"].default_value, p.inputs["Specular IOR Level"].default_value = .22, .5
        L(tc.outputs["Object"], mp.inputs[0]); L(mp.outputs[0], nz.inputs[0]); L(nz.outputs[0], bp.inputs["Height"]); L(bp.outputs[0], p.inputs["Normal"])
    me.materials.append(m)
    fl = bpy.data.objects.new("Floor", me)
    s.collection.objects.link(fl)
    fl.is_shadow_catcher = s.render.film_transparent = "flat" in k   # flat backdrop: the floor shows only shadows
    s["backdrop"], s["look"] = k.get("flat", ""), look
    return s


def rgb_(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)])


def camera(target, distance, yaw=0., pitch=12., fov=32.):
    """yaw 0 = front, 90 = the creature's right side, 180 = back. target in Roblox space."""
    s = bpy.context.scene
    cam = s.camera
    if cam is None:
        cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
        s.collection.objects.link(cam)
        s.camera = cam
        cam.data.clip_end = 2000
    cam.data.sensor_fit = "VERTICAL"
    cam.data.angle = math.radians(fov)
    a, b = math.radians(yaw), math.radians(pitch)
    t = np.asarray(target, float)
    eye = t + distance * np.array([math.sin(a) * math.cos(b), math.sin(b), -math.cos(a) * math.cos(b)])
    e, g = Vector((eye[0], -eye[2], eye[1])), Vector((t[0], -t[2], t[1]))
    cam.matrix_world = Matrix.Translation(e) @ (g - e).to_track_quat("-Z", "Y").to_matrix().to_4x4()
    return cam


def _blur(a, r):
    k = np.exp(-np.linspace(-2, 2, 2 * r + 1) ** 2)
    k /= k.sum()
    for ax in (0, 1):
        pad = [(r, r) if i == ax else (0, 0) for i in range(3)]
        b = np.pad(a, pad, mode="edge")
        a = sum(w * np.take(b, range(i, i + a.shape[ax]), ax) for i, w in enumerate(k))
    return a


def _distance(width, height):
    """How far each pixel is from the camera, in studs."""
    m = bpy.data.materials.new("Depth")
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    o, e, c = t.nodes.new("ShaderNodeOutputMaterial"), t.nodes.new("ShaderNodeEmission"), t.nodes.new("ShaderNodeCameraData")
    t.links.new(c.outputs["View Distance"], e.inputs[0]); t.links.new(e.outputs[0], o.inputs[0])
    s, layer = bpy.context.scene, bpy.context.view_layer
    old = s.world
    s.world, layer.material_override = None, m
    s["busy"] = 1
    d = shoot(width, height, 1, 0)
    s["busy"] = 0
    s.world, layer.material_override = old, None
    return d[..., 0]


def shoot(width=640, height=640, samples=24, bloom=.55):
    """Render the current scene. Returns an uint8 image with neon bloom, close to Studio with Bloom on."""
    s = bpy.context.scene
    s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = width, height, 100
    s.cycles.samples = samples
    path = os.path.join(tempfile.gettempdir(), f"forge_shot_{os.getpid()}.exr")
    s.render.filepath = path
    quiet = os.dup(1)
    null = os.open(os.devnull, os.O_WRONLY)
    os.dup2(null, 1)
    try:
        bpy.ops.render.render(write_still=True)
    finally:
        os.dup2(quiet, 1); os.close(null); os.close(quiet)
    img = bpy.data.images.load(path)
    px = np.empty(width * height * 4, np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    px = px.reshape(height, width, 4)[::-1]
    rgb, a = px[..., :3], px[..., 3:]
    shoot.alpha = a[..., 0].copy()
    if s.get("busy"):
        return rgb.copy()
    k = LOOKS.get(s.get("look", ""), {})
    if "fog" in k:
        color, near, far = k["fog"]
        d = _distance(width, height)
        f = np.clip((d - near) / (far - near), 0, 1)[..., None] ** .8 * (d[..., None] > 0)
        hot = np.clip(rgb.max(-1, keepdims=True) - 1, 0, 1)            # lanterns pierce the fog
        rgb = rgb + (to_linear(rgb_(color)).astype(np.float32) - rgb) * f * (1 - hot)
    if s.get("backdrop"):
        rgb = rgb + to_linear(rgb_(s["backdrop"])).astype(np.float32) * (1 - a)
    if bloom:
        hot = np.clip(rgb - k.get("hot", 1.05), 0, 2.5)      # white fur in the sun must not shine like neon
        small = hot[:height // 4 * 4, :width // 4 * 4].reshape(height // 4, 4, width // 4, 4, 3).mean((1, 3))
        glow = _blur(small, 3) * .6 + _blur(_blur(small, 8), 8) * .9
        rgb = rgb + np.repeat(np.repeat(glow, 4, 0), 4, 1)[:height, :width] * bloom if height % 4 == 0 and width % 4 == 0 else rgb
    if "grade" in k:         # contrast and saturation
        contrast, saturation = k["grade"]
        grey = rgb.mean(-1, keepdims=True)
        rgb = np.clip(grey + (rgb - grey) * saturation, 0, None) ** contrast * 1.7
    x = np.clip(rgb, 0, None)
    hi = np.maximum(x.max(-1, keepdims=True), 1)     # over-bright colors drift to white, like Neon does
    x = np.clip(x / hi + (1 - 1 / hi) * .42, 0, 1)
    x = np.where(x <= .0031308, x * 12.92, 1.055 * x ** (1 / 2.4) - .055)
    return (np.clip(x, 0, 1) * 255 + .5).astype(np.uint8)


def cutout(size=512, samples=24, ink=7, rim=5):
    """Transparent icon with the ink line and white rim of simulator shops."""
    from PIL import Image, ImageFilter
    s = bpy.context.scene
    old = s.get("backdrop", "")
    s["backdrop"] = "#808080"
    rgb = shoot(size, size, samples, 0)
    px = shoot.alpha
    s["backdrop"] = old
    a = Image.fromarray((np.clip(px, 0, 1) * 255).astype(np.uint8))
    a = a.point(lambda v: 255 if v > 200 else 0 if v < 60 else v)
    out = Image.new("RGBA", (size, size))
    for grow, color in ((ink + rim, (255, 255, 255)), (ink, (20, 12, 30))):
        if grow == ink and rim == 0 and color[0] == 255:
            continue
        m = a.filter(ImageFilter.MaxFilter(3))
        for _ in range(grow // 2):
            m = m.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.GaussianBlur(.6)).point(lambda v: min(255, int(v * 1.5)))
        out.paste(Image.new("RGBA", (size, size), (*color, 255)), (0, 0), m)
    out.paste(Image.fromarray(rgb).convert("RGBA"), (0, 0), a)
    return out


def fit(target, distance, yaw, pitch, fov=32., room=.88):
    """Center the subject and fill `room` of a square picture. Needs a flat backdrop (transparent film)."""
    for _ in range(2):
        cam = camera(target, distance, yaw, pitch, fov)
        shoot(128, 128, 1, 0)
        y, x = np.nonzero(shoot.alpha > .5)
        if not len(x):
            break
        view = 2 * distance * math.tan(math.radians(fov) / 2) / 128
        A = np.array(TO_BLENDER.inverted() @ cam.matrix_world)[:3, :3]
        target = np.asarray(target, float) + A[:, 0] * ((x.min() + x.max()) / 2 - 63.5) * view - A[:, 1] * ((y.min() + y.max()) / 2 - 63.5) * view
        distance *= max(np.ptp(x), np.ptp(y)) / 128 / room
    return camera(target, distance, yaw, pitch, fov)


def unstage():
    s = bpy.context.scene
    for o in [o for o in s.objects if o.name.split(".")[0] in ("Sun", "Floor")]:
        bpy.data.objects.remove(o)


def tile(images, columns, gap=0, back=(255, 255, 255)):
    h, w = images[0].shape[:2]
    rows = math.ceil(len(images) / columns)
    out = np.full((rows * h + (rows - 1) * gap, columns * w + (columns - 1) * gap, 3), back, np.uint8)
    for i, im in enumerate(images):
        y, x = i // columns * (h + gap), i % columns * (w + gap)
        out[y:y + h, x:x + w] = im
    return out
