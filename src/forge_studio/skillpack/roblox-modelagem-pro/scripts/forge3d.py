"""forge3d: professional modelling helpers on top of Blender's Python API.

Works with `pip install bpy` or inside Blender (Text Editor / `blender -b -P file.py`).
Conventions: 1 unit = 1 stud, Z up, front = +Y in Blender (becomes -Z, "front", in Roblox).
Everything is built from lofts, sweeps and outlines, so shapes have designed profiles instead of
being stacked cubes. See references/tecnicas.md.
"""
import math
import os

import bpy  # must come before bmesh/mathutils when bpy is the pip package
import bmesh
import numpy as np
from mathutils import Matrix, Vector

TAU = math.tau


# ---------------------------------------------------------------- scene
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.view_settings.view_transform = "Standard"
    return scene


def rgb(hex_color):
    """'#c8a24a' -> linear RGBA."""
    h = hex_color.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return (*out, 1.0)


# ---------------------------------------------------------------- materials
def _mix(nodes, links, kind, fac, a, b):
    n = nodes.new("ShaderNodeMix")
    n.data_type, n.blend_type = "RGBA", kind
    n.clamp_result = True
    for sock, value in ((n.inputs[0], fac), (n.inputs[6], a), (n.inputs[7], b)):
        if hasattr(value, "links"):
            links.new(value, sock)
        else:
            sock.default_value = value
    return n.outputs[2]


def mat(name, color, metal=0.0, rough=0.5, edge=0.35, ao=0.65, grime=0.0, glow=0.0,
        top=None, bevel=0.03, ao_dist=0.5, vertex=False):
    """Painted material: base colour + lit edges + dark cavities + optional vertical gradient.

    The same node tree is previewed and baked, so what you see is what goes into the texture.
    edge/ao/grime are 0..1 strengths. `top` is the hex colour the surface drifts to upwards.
    """
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    N.clear()
    out = N.new("ShaderNodeOutputMaterial")
    if vertex:
        a = N.new("ShaderNodeVertexColor")
        a.layer_name = "Paint"
        col = a.outputs[0]
    else:
        c = N.new("ShaderNodeRGB")
        c.outputs[0].default_value = rgb(color)
        col = c.outputs[0]
    if top:
        geo = N.new("ShaderNodeTexCoord")
        sep = N.new("ShaderNodeSeparateXYZ")
        L.new(geo.outputs["Generated"], sep.inputs[0])
        col = _mix(N, L, "MIX", sep.outputs[2], col, rgb(top))
    if grime > 0:
        noise = N.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 3.5
        noise.inputs["Detail"].default_value = 4
        ramp = N.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = 0.35, 0.7
        ramp.color_ramp.elements[0].color = (1 - grime, 1 - grime, 1 - grime, 1)
        geo = N.new("ShaderNodeTexCoord")
        L.new(geo.outputs["Object"], noise.inputs["Vector"])
        L.new(noise.outputs[0], ramp.inputs[0])
        col = _mix(N, L, "MULTIPLY", 1.0, col, ramp.outputs[0])
    if ao > 0:
        a = N.new("ShaderNodeAmbientOcclusion")
        a.samples = 8
        a.inputs["Distance"].default_value = ao_dist
        ramp = N.new("ShaderNodeValToRGB")
        k = 1 - ao
        ramp.color_ramp.elements[0].color = (k * 0.8, k * 0.78, k, 1)
        ramp.color_ramp.elements[1].position = 0.85
        L.new(a.outputs["AO"], ramp.inputs[0])
        col = _mix(N, L, "MULTIPLY", 1.0, col, ramp.outputs[0])
    if edge > 0:
        bev = N.new("ShaderNodeBevel")
        bev.samples = 6
        bev.inputs["Radius"].default_value = bevel
        geo = N.new("ShaderNodeNewGeometry")
        dot = N.new("ShaderNodeVectorMath")
        dot.operation = "DOT_PRODUCT"
        L.new(bev.outputs[0], dot.inputs[0])
        L.new(geo.outputs["Normal"], dot.inputs[1])
        rng = N.new("ShaderNodeMapRange")
        rng.inputs["From Min"].default_value, rng.inputs["From Max"].default_value = 0.995, 0.86
        rng.inputs["To Max"].default_value = edge
        L.new(dot.outputs["Value"], rng.inputs["Value"])
        col = _mix(N, L, "SCREEN", rng.outputs[0], col, (0.85, 0.82, 0.75, 1))
    if glow > 0:
        sh = N.new("ShaderNodeEmission")
        sh.inputs["Strength"].default_value = glow
        L.new(col, sh.inputs["Color"])
    else:
        sh = N.new("ShaderNodeBsdfPrincipled")
        sh.inputs["Metallic"].default_value = metal
        sh.inputs["Roughness"].default_value = rough
        L.new(col, sh.inputs["Base Color"])
    L.new(sh.outputs[0], out.inputs[0])
    m["metal"], m["rough"], m["glow"] = metal, rough, glow
    m.diffuse_color = rgb(color)
    colour_node = N.new("NodeReroute")  # remembered so bake() can find the painted colour
    colour_node.name = "PAINTED"
    L.new(col, colour_node.inputs[0])
    return m


# ---------------------------------------------------------------- mesh core
def mesh(name, verts, faces, material=None, face_mats=None, smooth=35):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    mats = material if isinstance(material, (list, tuple)) else [material]
    for m in mats:
        if m:
            me.materials.append(m)
    if face_mats:
        for poly, index in zip(me.polygons, face_mats):
            poly.material_index = index
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    shade(ob, smooth)
    return ob


def shade(ob, angle=35):
    """Smooth shading with hard edges above `angle` degrees (None = fully faceted)."""
    me = ob.data
    if angle is None:
        me.shade_flat()
    else:
        me.shade_smooth()
        me.set_sharp_from_angle(angle=math.radians(angle))
    return ob


def loft(name, sections, material=None, seg_mats=None, closed=False, cap=True, smooth=35):
    """Skin a list of cross-sections (same point count). The base of almost everything here.

    seg_mats: material index for each segment around the section (paint an edge, a stripe...).
    closed: joins last section to the first (rings).
    """
    n, k = len(sections), len(sections[0])
    verts = [p for s in sections for p in s]
    faces, fm = [], []
    for i in range(n if closed else n - 1):
        a, b = i * k, ((i + 1) % n) * k
        for j in range(k):
            q = (j + 1) % k
            faces.append((a + j, a + q, b + q, b + j))
            fm.append(seg_mats[j] if seg_mats else 0)
    if cap and not closed:
        faces.append(tuple(reversed(range(k))))
        faces.append(tuple((n - 1) * k + j for j in range(k)))
        fm += [0, 0]
    return mesh(name, verts, faces, material, fm, smooth)


def lathe(name, profile, material=None, segs=24, squash=1.0, ring_mats=None, smooth=35, axis="Z"):
    """Revolve [(radius, height), ...]. squash flattens Y (oval grips, guards)."""
    verts, faces, fm = [], [], []
    for r, z in profile:
        for j in range(segs):
            a = TAU * j / segs
            verts.append((max(r, 1e-5) * math.cos(a), max(r, 1e-5) * math.sin(a) * squash, z))
    for i in range(len(profile) - 1):
        for j in range(segs):
            q = (j + 1) % segs
            faces.append((i * segs + j, i * segs + q, (i + 1) * segs + q, (i + 1) * segs + j))
            fm.append(ring_mats[i] if ring_mats else 0)
    for i, flip in ((0, True), (len(profile) - 1, False)):
        ring = [i * segs + j for j in range(segs)]
        faces.append(tuple(reversed(ring)) if flip else tuple(ring))
        fm.append(ring_mats[min(i, len(ring_mats) - 1)] if ring_mats else 0)
    ob = mesh(name, verts, faces, material, fm, smooth)
    if axis == "Y":
        rotate(ob, x=-90)
    elif axis == "X":
        rotate(ob, y=90)
    return ob


def spline(points, count, closed=False):
    """Catmull-Rom through control points, resampled evenly by length."""
    P = np.array(points, float)
    if closed:
        P = np.vstack([P[-1], P, P[0], P[1]])
    else:
        P = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1:i + 3]
        for t in np.linspace(0, 1, 24, endpoint=False):
            out.append(0.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                              + (3 * p1 - p0 - 3 * p2 + p3) * t ** 3))
    out.append(P[-2])
    out = np.array(out)
    d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(out, axis=0), axis=1))])
    want = np.linspace(0, d[-1], count, endpoint=not closed)
    return np.stack([np.interp(want, d, out[:, a]) for a in range(out.shape[1])], 1)


def interp(values, count):
    """Smoothly resample a short list of numbers (radii along a tail, for example)."""
    v = np.array(values, float)
    return spline(np.stack([np.linspace(0, 1, len(v)), v], 1), count)[:, 1] if len(v) > 2 else np.linspace(v[0], v[-1], count)


def circle(k, rx=1.0, ry=None, power=2.0, phase=0.0):
    """Section: circle, ellipse or superellipse (power 3-5 = soft box, the 'designed' look)."""
    ry = rx if ry is None else ry
    pts = []
    for j in range(k):
        a = TAU * j / k + phase
        c, s = math.cos(a), math.sin(a)
        pts.append((rx * math.copysign(abs(c) ** (2 / power), c), ry * math.copysign(abs(s) ** (2 / power), s)))
    return pts


def sweep(name, path, section, scale=None, material=None, up=(0, 0, 1), normals=None, twist=0.0,
          closed=False, seg_mats=None, smooth=35, cap=True):
    """Run a 2D section along a path. scale: number list (uniform) or [(sx, sy)] per point.

    Uses parallel transport, so tails, horns and cables do not flip. Pass `normals` to pin the
    section's local Y to a surface (ribbons wrapped on a handle).
    """
    P = np.array(path, float)
    n = len(P)
    if closed:
        T = np.roll(P, -1, 0) - np.roll(P, 1, 0)
    else:
        T = np.gradient(P, axis=0)
    T /= np.linalg.norm(T, axis=1)[:, None]
    ref = np.array(up, float)
    if abs(ref @ T[0]) > 0.95:
        ref = np.array((0, 1, 0), float) if abs(T[0][1]) < 0.9 else np.array((1, 0, 0), float)
    y = ref - T[0] * (ref @ T[0])
    y /= np.linalg.norm(y)
    sections = []
    for i in range(n):
        if normals is not None:
            y = np.array(normals[i], float)
        y = y - T[i] * (y @ T[i])
        y /= np.linalg.norm(y)
        x = np.cross(y, T[i])
        s = (1, 1) if scale is None else (scale[i] if hasattr(scale[i], "__len__") else (scale[i],) * 2)
        a = twist * i / max(n - 1, 1)
        ca, sa = math.cos(a), math.sin(a)
        sections.append([tuple(P[i] + x * (u * s[0] * ca - v * s[1] * sa) + y * (u * s[0] * sa + v * s[1] * ca))
                         for u, v in section])
    return loft(name, sections, material, seg_mats, closed, cap, smooth)


def tube(name, points, radii, material=None, segs=12, rings=24, squash=1.0, **kw):
    """Tapered organic tube through control points: horns, tails, claws, handles, cables."""
    return sweep(name, spline(points, rings), circle(segs, 1, squash), list(interp(radii, rings)), material, **kw)


def plate(name, outline, depth, material=None, bevel=0.02, segs=2, plane="XZ", smooth=35, taper=None):
    """Extruded silhouette with bevelled rims. Draw the outline like a logo: this is what makes
    guards, armour plates, gun bodies and wings read as designed objects. taper<1 narrows the front."""
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(outline, outline[1:] + outline[:1]))
    pts = outline if area > 0 else outline[::-1]
    k = len(pts)
    cx, cy = sum(p[0] for p in pts) / k, sum(p[1] for p in pts) / k
    t = 1.0 if taper is None else taper

    def put(u, v, w):
        return {"XZ": (u, w, v), "YZ": (w, u, v), "XY": (u, v, w)}[plane]
    verts = [put(cx + (u - cx) * t, cy + (v - cy) * t, -depth / 2) for u, v in pts]
    verts += [put(cx + (u - cx) * t, cy + (v - cy) * t, depth / 2) for u, v in pts]
    if taper is not None:  # diamond profile: full outline in the middle, smaller faces outside
        verts += [put(u, v, 0) for u, v in pts]
        faces = [tuple(range(k)), tuple(range(2 * k - 1, k - 1, -1))]
        for j in range(k):
            q = (j + 1) % k
            faces += [(j, q, 2 * k + q, 2 * k + j), (2 * k + j, 2 * k + q, k + q, k + j)]
    else:
        faces = [tuple(range(k)), tuple(range(2 * k - 1, k - 1, -1))]
        faces += [(j, (j + 1) % k, k + (j + 1) % k, k + j) for j in range(k)]
    ob = mesh(name, verts, faces, material, smooth=smooth)
    if bevel:
        add_bevel(ob, bevel, segs, smooth)
    return ob


def add_bevel(ob, width=0.03, segs=2, smooth=35, angle=30):
    m = ob.modifiers.new("Bevel", "BEVEL")
    m.width, m.segments, m.limit_method, m.angle_limit = width, segs, "ANGLE", math.radians(angle)
    m.harden_normals = False
    apply(ob)
    return shade(ob, smooth)


def soft_box(name, size, material=None, bevel=0.08, segs=3, power=None):
    """A box is only acceptable with a real bevel. Use for small hidden or greeble parts."""
    x, y, z = (s / 2 for s in size)
    v = [(sx * x, sy * y, sz * z) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]
    f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    return add_bevel(mesh(name, v, f, material), min(bevel, min(size) * 0.45), segs)


def gem(name, radius, height, material=None, sides=6, waist=0.35, seed=0):
    """Faceted crystal: uneven pointed prism, never a cone."""
    rng = np.random.default_rng(seed)
    jitter = rng.uniform(0.82, 1.12, sides)
    base = [(radius * 0.55 * j, 0.0) for j in jitter]
    mid = [(radius * j, height * waist * rng.uniform(0.85, 1.1)) for j in jitter]
    up = [(radius * 0.8 * j, height * 0.72 * rng.uniform(0.92, 1.05)) for j in jitter]
    tip = [(1e-4, height)] * sides
    rings = [[(r * math.cos(TAU * i / sides), r * math.sin(TAU * i / sides), z) for i, (r, z) in enumerate(ring)]
             for ring in (base, mid, up, tip)]
    return loft(name, rings, material, smooth=None)


# ---------------------------------------------------------------- organic
def ball(name, center, radii, material=None, segs=24):
    r = (radii,) * 3 if not hasattr(radii, "__len__") else radii
    k = max(6, segs // 2)
    prof = [(math.sin(math.pi * i / k), -math.cos(math.pi * i / k)) for i in range(k + 1)]
    ob = lathe(name, prof, material, segs, smooth=180)
    ob.data.transform(Matrix.Translation(center) @ Matrix.Diagonal((*r, 1)))
    return ob


def fuse(name, parts, material=None, voxel=0.04, relax=12, paint=None):
    """Melt overlapping volumes into one continuous skin (head+body+legs without visible joints).

    paint(position, normal) -> hex colour; written as vertex colour on the dense mesh and baked later.
    """
    ob = join(name, parts)
    m = ob.modifiers.new("Remesh", "REMESH")
    m.mode, m.voxel_size, m.use_smooth_shade = "VOXEL", voxel, True
    s = ob.modifiers.new("Relax", "SMOOTH")
    s.factor, s.iterations = 0.5, relax
    apply(ob)
    ob.data.materials.clear()
    if material:
        ob.data.materials.append(material)
    if paint:
        layer = ob.data.color_attributes.new("Paint", "FLOAT_COLOR", "POINT")
        for v in ob.data.vertices:
            c = paint(v.co, v.normal)
            layer.data[v.index].color = rgb(c) if isinstance(c, str) else (*c, 1.0)
    return shade(ob, 180)


def blend(a, b, t):
    """Mix two hex colours in linear space, for paint()."""
    t = max(0.0, min(1.0, t))
    t = t * t * (3 - 2 * t)
    return tuple(x + (y - x) * t for x, y in zip(rgb(a)[:3], rgb(b)[:3]))


def decimate(ob, tris):
    now = tri_count(ob)
    if now > tris:
        m = ob.modifiers.new("Decimate", "DECIMATE")
        m.ratio = tris / now
        apply(ob)
    return ob


# ---------------------------------------------------------------- edit helpers
def apply(ob):
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), depsgraph=dg)
    ob.modifiers.clear()
    old, ob.data = ob.data, me
    bpy.data.meshes.remove(old)
    return ob


def move(ob, x=0, y=0, z=0):
    ob.data.transform(Matrix.Translation((x, y, z)))
    return ob


def rotate(ob, x=0, y=0, z=0, pivot=(0, 0, 0)):
    p = Matrix.Translation(pivot)
    r = Matrix.Rotation(math.radians(z), 4, "Z") @ Matrix.Rotation(math.radians(y), 4, "Y") @ Matrix.Rotation(math.radians(x), 4, "X")
    ob.data.transform(p @ r @ p.inverted())
    return ob


def scaled(ob, x=1, y=1, z=1):
    ob.data.transform(Matrix.Diagonal((x, y, z, 1)))
    if x * y * z < 0:
        ob.data.flip_normals()
    return ob


def copy(ob, name=None):
    new = ob.copy()
    new.data = ob.data.copy()
    new.name = name or ob.name
    bpy.context.collection.objects.link(new)
    return new


def mirror_x(ob):
    """Returns [original, mirrored copy]."""
    return [ob, scaled(copy(ob, ob.name + "_M"), x=-1)]


def cut(ob, cutters, op="DIFFERENCE"):
    """Boolean: holes, slots, barrels, eye sockets. Cutters are consumed."""
    for c in cutters if isinstance(cutters, (list, tuple)) else [cutters]:
        m = ob.modifiers.new("Bool", "BOOLEAN")
        m.object, m.operation, m.solver = c, op, "EXACT"
        apply(ob)
        bpy.data.objects.remove(c)
    return shade(ob)


def join(name, parts):
    flat = []
    for p in parts:
        flat += p if isinstance(p, (list, tuple)) else [p]
    with bpy.context.temp_override(active_object=flat[0], object=flat[0], selected_objects=flat,
                                   selected_editable_objects=flat):
        bpy.ops.object.join()
    flat[0].name = flat[0].data.name = name
    return flat[0]


def tri_count(ob):
    return sum(len(p.vertices) - 2 for p in ob.data.polygons)


# ---------------------------------------------------------------- bake + export
def bake(ob, out_dir, size=1024, high=None, normal=None, samples=16, margin=0.004):
    """Unwrap and bake every painted material into one texture set, then leave ONE material.

    Roblox takes one material per mesh, so this is what turns a many-material model into an asset.
    high: dense object(s) to project from (organic models). Writes <name>_Color/_Metalness/_Roughness
    (/_Normal with high) and returns {map: path}.
    """
    os.makedirs(out_dir, exist_ok=True)
    scene = bpy.context.scene
    scene.cycles.samples = samples
    scene.render.bake.margin = 8
    for o in bpy.data.objects:
        o.select_set(False)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    while ob.data.uv_layers:
        ob.data.uv_layers.remove(ob.data.uv_layers[0])
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=margin)
    bpy.ops.object.mode_set(mode="OBJECT")
    sources = [high] if high is not None and not isinstance(high, (list, tuple)) else (high or [])
    src_objects = sources or [ob]
    mats = {s.material for o in src_objects for s in o.material_slots if s.material}
    target = None
    if sources:
        target = bpy.data.materials.new(ob.name + "_Target")
        target.use_nodes = True
        ob.data.materials.clear()
        ob.data.materials.append(target)
    links_back = {}
    for m in mats:
        nt = m.node_tree
        out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
        links_back[m] = (out, out.inputs[0].links[0].from_socket)
    paths, images = {}, {}

    def run(label, setup, kind="EMIT", colorspace="Non-Color"):
        img = bpy.data.images.new(f"{ob.name}_{label}", size, size)
        img.colorspace_settings.name = colorspace
        temp = []
        for m in ([target] if target else mats):
            node = m.node_tree.nodes.new("ShaderNodeTexImage")
            node.image = img
            m.node_tree.nodes.active = node
            temp.append((m, node))
        for m in mats:
            if setup:
                em = m.node_tree.nodes.new("ShaderNodeEmission")
                setup(m, em)
                m.node_tree.links.new(em.outputs[0], links_back[m][0].inputs[0])
                temp.append((m, em))
        for o in sources:
            o.select_set(True)
        bpy.ops.object.bake(type=kind, use_selected_to_active=bool(sources), cage_extrusion=0.06,
                            max_ray_distance=0.0, use_clear=True)
        for m, node in temp:
            m.node_tree.nodes.remove(node)
        for m in mats:
            m.node_tree.links.new(links_back[m][1], links_back[m][0].inputs[0])
        img.filepath_raw = os.path.join(out_dir, f"{ob.name}_{label}.png")
        img.file_format = "PNG"
        img.save()
        paths[label], images[label] = img.filepath_raw, img

    run("Color", lambda m, e: m.node_tree.links.new(m.node_tree.nodes["PAINTED"].outputs[0], e.inputs[0]),
        colorspace="sRGB")
    scene.cycles.samples = 1
    grey = lambda key: (lambda m, e: setattr(e.inputs[0], "default_value", (m[key], m[key], m[key], 1)))
    run("Metalness", grey("metal"))
    run("Roughness", grey("rough"))
    if any(m["glow"] > 0 for m in mats):
        run("Emissive", lambda m, e: setattr(e.inputs[0], "default_value", (float(m["glow"] > 0),) * 3 + (1,)))
    if normal if normal is not None else bool(sources):
        scene.cycles.samples = 4
        run("Normal", None, "NORMAL")
    final = bpy.data.materials.new(ob.name + "_Baked")
    final.use_nodes = True
    N, L = final.node_tree.nodes, final.node_tree.links
    bsdf = next(n for n in N if n.type == "BSDF_PRINCIPLED")
    for label, sock in (("Color", "Base Color"), ("Metalness", "Metallic"), ("Roughness", "Roughness"), ("Normal", "Normal")):
        if label in images:
            t = N.new("ShaderNodeTexImage")
            t.image = images[label]
            if label == "Normal":
                nm = N.new("ShaderNodeNormalMap")
                L.new(t.outputs[0], nm.inputs["Color"])
                L.new(nm.outputs[0], bsdf.inputs[sock])
            else:
                L.new(t.outputs[0], bsdf.inputs[sock])
    if "Emissive" in images:
        em = N.new("ShaderNodeTexImage")
        em.image = images["Emissive"]
        L.new(em.outputs[0], bsdf.inputs["Emission Strength"])
        colour = next(n for n in N if n.type == "TEX_IMAGE" and n.image == images["Color"])
        L.new(colour.outputs[0], bsdf.inputs["Emission Color"])
    ob.data.materials.clear()
    ob.data.materials.append(final)
    for poly in ob.data.polygons:
        poly.material_index = 0
    for o in sources:
        bpy.data.objects.remove(o)
    return paths


def export(objects, path):
    """Write <path>.fbx and <path>.glb (textures embedded in the .glb)."""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    for o in bpy.data.objects:
        o.select_set(o in objects)
    bpy.context.view_layer.objects.active = objects[0]
    bpy.ops.export_scene.gltf(filepath=path + ".glb", use_selection=True, export_apply=True)
    bpy.ops.export_scene.fbx(filepath=path + ".fbx", use_selection=True, path_mode="COPY", embed_textures=True,
                             apply_scale_options="FBX_SCALE_ALL", mesh_smooth_type="FACE", use_triangles=True)
    _studio_script(objects, path)


def _studio_script(objects, path):
    """Write <path>_studio.luau, to paste in the Studio Command Bar after importing.

    It fixes the three things an import gets wrong: the size (unit mix-ups), the pivot (a MeshPart turns around
    the centre of its box, not around the origin modelled here) and the loose parts (one Model, PrimaryPart set).
    """
    rows = []
    for o in objects:
        lo = [min(v.co[i] for v in o.data.vertices) for i in range(3)]
        hi = [max(v.co[i] for v in o.data.vertices) for i in range(3)]
        c, d, p = [(a + b) / 2 for a, b in zip(lo, hi)], [b - a for a, b in zip(lo, hi)], o.location
        rows.append(f'\t{{ name = "{o.name}", size = Vector3.new({d[0]:.3f}, {d[2]:.3f}, {d[1]:.3f}), '
                    f'pivot = CFrame.new({-c[0]:.3f}, {-c[2]:.3f}, {c[1]:.3f}), at = CFrame.new({p[0]:.3f}, {p[2]:.3f}, {-p[1]:.3f}) }},')
    name = objects[0].name
    code = f"""-- 1. Import {os.path.basename(path)}.fbx   2. select what was imported   3. paste this in the Command Bar
local PARTS = {{
{chr(10).join(rows)}
}}
local found = {{}}
for _, picked in game:GetService("Selection"):Get() do
\tfor _, item in {{ picked, table.unpack(picked:GetDescendants()) }} do
\t\tif item:IsA("MeshPart") then found[item.Name] = item end
\tend
end
local model = Instance.new("Model")
model.Name = "{name}"
for index, info in PARTS do
\tlocal part = assert(found[info.name], "select the imported model first: missing " .. info.name)
\tpart.Anchored, part.CanCollide = true, false
\tpart.Size, part.PivotOffset = info.size, info.pivot
\tif index == 1 then model.PrimaryPart = part end
\tpart:PivotTo(CFrame.new(0, 5, 0) * info.at)
\tpart.Parent = model
end
model.Parent = workspace
game:GetService("Selection"):Set({{ model }})
print("{name}: ready. Drag it to ReplicatedStorage (weapons: ReplicatedStorage.Weapons).")
"""
    with open(path + "_studio.luau", "w", encoding="utf-8") as f:
        f.write(code)


def recolor(texture, out, changes):
    """Skins without rebuilding: recolor("Katana_Color.png", "Katana_Azul.png", {"#8f1420": "#1c4fa8"}).

    Pixels whose hue is close to a source colour take the new colour and keep their light, dirt and edges.
    """
    from PIL import Image
    img = np.asarray(Image.open(texture).convert("RGB"), np.float32) / 255
    result = img.copy()

    def split(rgb_values):
        light = rgb_values.max(-1, keepdims=True) + 1e-4
        return light, rgb_values / light
    light, tone = split(img)
    for source, target in changes.items():
        a, b = (np.array([int(h.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4)], np.float32) for h in (source, target))
        la, ta = split(a[None])
        near = np.clip(1.5 - np.linalg.norm(tone - ta, axis=-1, keepdims=True) / 0.22, 0, 1)
        result = result * (1 - near) + np.clip(b * (light / la), 0, 1) * near
    Image.fromarray((np.clip(result, 0, 1) * 255).astype(np.uint8)).save(out)
    return out


# ---------------------------------------------------------------- look at it
def bounds(objects):
    pts = [o.matrix_world @ Vector(c) for o in objects for c in o.bound_box]
    lo = Vector([min(p[i] for p in pts) for i in range(3)])
    hi = Vector([max(p[i] for p in pts) for i in range(3)])
    return lo, hi


def _light(name, loc, target, energy, size, color):
    data = bpy.data.lights.new(name, "AREA")
    data.energy, data.size, data.color = energy, size, color
    ob = bpy.data.objects.new(name, data)
    ob.location = loc
    ob.rotation_euler = (target - loc).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(ob)
    return ob


def _studio_world(bg):
    """Dark backdrop for the camera, bright sky-to-ground gradient for reflections (metal needs it)."""
    world = bpy.data.worlds.get("Studio") or bpy.data.worlds.new("Studio")
    world.use_nodes = True
    N, L = world.node_tree.nodes, world.node_tree.links
    N.clear()
    out, mix, path = N.new("ShaderNodeOutputWorld"), N.new("ShaderNodeMixShader"), N.new("ShaderNodeLightPath")
    sky, back = N.new("ShaderNodeBackground"), N.new("ShaderNodeBackground")
    back.inputs[0].default_value = rgb(bg)
    coord, sep, rng, ramp = (N.new(f"ShaderNode{k}") for k in ("TexCoord", "SeparateXYZ", "MapRange", "ValToRGB"))
    rng.inputs["From Min"].default_value = -1
    for pos, color in ((0.42, "#3a3f4a"), (0.5, "#e8eef5"), (0.62, "#9fb6d4")):
        e = ramp.color_ramp.elements.new(pos)
        e.color = rgb(color)
    ramp.color_ramp.elements[0].color, ramp.color_ramp.elements[-1].color = rgb("#23262e"), rgb("#7f9cc4")
    sky.inputs[1].default_value = 0.55
    L.new(coord.outputs["Generated"], sep.inputs[0])
    L.new(sep.outputs[2], rng.inputs["Value"])
    L.new(rng.outputs[0], ramp.inputs[0])
    L.new(ramp.outputs[0], sky.inputs[0])
    L.new(path.outputs["Is Camera Ray"], mix.inputs[0])
    L.new(sky.outputs[0], mix.inputs[1])
    L.new(back.outputs[0], mix.inputs[2])
    L.new(mix.outputs[0], out.inputs[0])
    return world


def render(objects, path, view=(1.0, 1.35, 0.55), size=(900, 700), samples=48, bg="#2b2f3a", fill=1.12, wire=False):
    """Studio render. `view` is the camera direction from the object. wire=True shows topology."""
    scene = bpy.context.scene
    bpy.context.view_layer.update()
    lo, hi = bounds(objects)
    c, r = (lo + hi) / 2, (hi - lo).length / 2
    made = []
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    bpy.context.collection.objects.link(cam)
    made.append(cam)
    cam.data.type = "ORTHO"
    d = Vector(view).normalized()
    cam.location = c + d * r * 4
    cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    cam.data.clip_end = r * 20
    bpy.context.view_layer.update()
    inv = cam.matrix_world.inverted()
    q = [inv @ (o.matrix_world @ v.co) for o in objects for v in o.data.vertices]
    x0, x1 = min(p.x for p in q), max(p.x for p in q)
    y0, y1 = min(p.y for p in q), max(p.y for p in q)
    cam.location = cam.matrix_world @ Vector(((x0 + x1) / 2, (y0 + y1) / 2, 0))
    aspect = size[0] / size[1]
    cam.data.ortho_scale = max(x1 - x0, (y1 - y0) * aspect) * fill if aspect >= 1 else max(y1 - y0, (x1 - x0) / aspect) * fill
    side = d.cross(Vector((0, 0, 1))).normalized()
    up = Vector((0, 0, 1))
    k = r * r
    made += [_light("Key", c + (d * 1.2 - side * 1.6 + up * 2.0) * r * 1.6, c, 150 * k, r * 1.6, (1, 0.95, 0.88)),
             _light("Rim", c + (-d * 1.6 + side * 1.6 + up * 1.4) * r * 1.6, c, 210 * k, r, (0.7, 0.85, 1)),
             _light("Fill", c + (d * 1.4 + side * 1.8 + up * 0.1) * r * 1.6, c, 45 * k, r * 2.5, (0.8, 0.85, 1))]
    scene.world = _studio_world(bg)
    hidden = [o for o in bpy.data.objects if o.type == "MESH" and o not in objects and not o.hide_render]
    for o in hidden:
        o.hide_render = True
    wires = []
    if wire:
        wm = bpy.data.materials.get("_wire") or mat("_wire", "#0b0d12", edge=0, ao=0)
        for o in objects:
            w = copy(o, "_w")
            w.data.materials.clear()
            w.data.materials.append(wm)
            for poly in w.data.polygons:
                poly.material_index = 0
            wf = w.modifiers.new("W", "WIREFRAME")
            wf.thickness = r * 0.004
            wires.append(w)
    scene.camera = cam
    scene.cycles.samples, scene.cycles.use_denoising = samples, True
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.render.filepath = os.path.abspath(path)
    scene.render.image_settings.file_format = "PNG"
    bpy.ops.render.render(write_still=True)
    for o in made + wires:
        bpy.data.objects.remove(o)
    for o in hidden:
        o.hide_render = False
    return path


def sheet(objects, path, views=None, cell=(560, 460), samples=32):
    """Contact sheet: 3/4 front, side, back, topology. Always look at this before delivering."""
    from PIL import Image
    views = views or [((1, 1.35, 0.55), False), ((1, 0.02, 0.08), False), ((-0.9, -1.2, 0.6), False), ((1, 1.35, 0.55), True)]
    tmp, tiles = os.path.splitext(path)[0], []
    for i, (v, w) in enumerate(views):
        p = f"{tmp}_{i}.png"
        render(objects, p, v, cell, samples, wire=w)
        tiles.append(Image.open(p).convert("RGB"))
    out = Image.new("RGB", (cell[0] * 2, cell[1] * math.ceil(len(tiles) / 2)))
    for i, t in enumerate(tiles):
        out.paste(t, ((i % 2) * cell[0], (i // 2) * cell[1]))
        t.close()
        os.remove(f"{tmp}_{i}.png")
    out.save(path)
    return path


def silhouette(objects, path, views=((1, 1.35, 0.35), (1, 0.01, 0), (0.01, 1, 0))):
    """Black shapes, large and at 64 px. Instant (no render): use it before adding any detail.
    If you cannot tell what it is here, no texture will save it."""
    from PIL import Image, ImageDraw
    bpy.context.view_layer.update()
    out = Image.new("RGB", (len(views) * 260, 260 + 84), (236, 238, 242))
    for i, view in enumerate(views):
        d = Vector(view).normalized()
        right = Vector((0, 0, 1)).cross(d).normalized()
        up = d.cross(right)
        polys = []
        for o in objects:
            m = o.matrix_world
            pts = [m @ v.co for v in o.data.vertices]
            flat = [(p.dot(right), -p.dot(up)) for p in pts]
            polys += [[flat[k] for k in f.vertices] for f in o.data.polygons]
        xs, ys = [p[0] for q in polys for p in q], [p[1] for q in polys for p in q]
        w, h = max(xs) - min(xs), max(ys) - min(ys)
        for size, x0, y0 in ((240, 10 + i * 260, 10), (64, 98 + i * 260, 266)):
            tile = Image.new("L", (size * 4, size * 4), 255)
            draw = ImageDraw.Draw(tile)
            k = size * 4 * 0.94 / max(w, h)
            ox, oy = size * 2 - k * (min(xs) + w / 2), size * 2 - k * (min(ys) + h / 2)
            for q in polys:
                draw.polygon([(ox + p[0] * k, oy + p[1] * k) for p in q], fill=20)
            out.paste(tile.resize((size, size), Image.LANCZOS).convert("RGB"), (x0, y0))
    out.save(path)
    return path


# ---------------------------------------------------------------- objective checks
def _islands(bm):
    seen = set()
    for start in bm.verts:
        if start in seen:
            continue
        stack, island = [start], set()
        while stack:
            v = stack.pop()
            if v not in island:
                island.add(v)
                stack += [e.other_vert(v) for e in v.link_edges]
        seen |= island
        yield island


def _raw_shape(verts, faces):
    """Name of the primitive an island still is, or None. Works on topology, so scaling does not hide it."""
    v, f = len(verts), len(faces)
    if v <= 8 and f <= 6:
        return "box"
    if v % 2 == 0 and f == v // 2 + 2 and all(len(x.verts) in (4, v // 2) for x in faces):
        return "cylinder or extrusion without bevel"
    if f == v and max(len(x.verts) for x in faces) == v - 1:
        return "cone"
    centre = sum((p.co for p in verts), Vector()) / v
    r = [(p.co - centre).length for p in verts]
    if v > 20 and (max(r) - min(r)) < 0.01 * max(r):
        return "perfect sphere"
    return None


def audit(objects, budget=5000):
    """Catches what makes a model look or behave amateur. Returns a list of problems (empty = ok)."""
    from mathutils.bvhtree import BVHTree
    problems, pieces = [], []
    bpy.context.view_layer.update()
    for ob in objects:
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        tris = tri_count(ob)
        open_edges = sum(1 for e in bm.edges if len(e.link_faces) != 2)
        raw = {}
        for island in _islands(bm):
            faces = {f for v in island for f in v.link_faces}
            kind = _raw_shape(island, faces)
            if kind:
                raw[kind] = raw.get(kind, 0) + 1
            order = {v: i for i, v in enumerate(island)}
            points = [ob.matrix_world @ v.co for v in island]
            pieces.append((ob.name, points, BVHTree.FromPolygons(points, [[order[v] for v in f.verts] for f in faces])))
        size = ob.dimensions
        print(f"[{ob.name}] {tris} tris | {size.x:.2f} x {size.z:.2f} x {size.y:.2f} studs (X, Y, Z in Roblox) | "
              f"{len(ob.data.materials)} material | {open_edges} open edges")
        if tris > 20000:
            problems.append(f"{ob.name}: {tris} tris, Roblox limit per mesh is 20000")
        elif tris > budget:
            problems.append(f"{ob.name}: {tris} tris, budget was {budget}")
        if open_edges:
            problems.append(f"{ob.name}: {open_edges} open or non-manifold edges (must be watertight)")
        for kind, count in raw.items():
            problems.append(f"{ob.name}: {count} x {kind} (bevel it or give it a designed profile)")
        if len(ob.data.materials) > 1:
            problems.append(f"{ob.name}: {len(ob.data.materials)} materials, call bake() first")
        if not ob.data.uv_layers:
            problems.append(f"{ob.name}: no UVs, call bake() first")
        bm.free()
    # Pieces that touch nothing float in the game. Starting from the largest, walk through contacts.
    reach = 0.012 * max(max(o.dimensions) for o in objects)
    pieces.sort(key=lambda p: -len(p[1]))
    joined, waiting = [pieces[0]], pieces[1:]
    k = 0
    while k < len(joined) and waiting:
        _, points, tree = joined[k]
        k += 1
        left = []
        for piece in waiting:
            close = tree.overlap(piece[2]) or any(tree.find_nearest(p, reach)[0] for p in piece[1][::max(1, len(piece[1]) // 60)]) \
                or any(piece[2].find_nearest(p, reach)[0] for p in points[::max(1, len(points) // 60)])
            (joined if close else left).append(piece)
        waiting = left
    for name, points, _ in waiting:
        c = sum(points, Vector()) / len(points)
        problems.append(f"{name}: a piece floats near ({c.x:.2f}, {c.y:.2f}, {c.z:.2f}), it touches nothing "
                        "(fine only if it is meant to hover)")
    for p in problems:
        print("PROBLEM:", p)
    print("audit:", "FAILED" if problems else "ok")
    return problems
