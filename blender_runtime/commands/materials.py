"""Material commands: PBR and procedural creation, assignment, texture wiring, inspection, preview."""

from __future__ import annotations

import os
from collections import Counter
from typing import Any

import bmesh
import bpy
from mathutils import Vector

from blender_runtime.commands import _presets
from blender_runtime.commands._common import enable_nodes
from blender_runtime.commands._matutil import (
    SLOTS,
    SRGB_SLOTS,
    Builder,
    base_nodes,
    describe_material,
    fingerprint,
    get_material,
    linear,
    new_material,
    preload_images,
    principled,
    set_alpha_mode,
    set_input,
    wire_texture,
)
from blender_runtime.commands._meshutil import mesh_objects
from blender_runtime.commands._stage import add_camera, add_lights
from blender_runtime.commands.meshops import select_faces
from blender_runtime.commands.render import (
    ENGINES,
    _image_stats,
    _resolve_eevee,
)
from blender_runtime.registry import (
    CommandContext,
    CommandError,
    InvalidParams,
    S,
    check_path,
    command,
)

ALPHA_MODES = ("opaque", "clip", "hashed", "blend")
COORDINATES = ("object", "uv", "generated")
COORDINATE_OUTPUT = {"object": "Object", "uv": "UV", "generated": "Generated"}
SHAPES = ("sphere", "cube", "plane")
NORMAL_CONVENTIONS = ("opengl", "directx")
HEIGHT_MODES = ("bump", "displacement")
PREVIEW_PREFIX = "_forge_matprev"


def _rgba(value: list[float], name: str) -> list[float]:
    if len(value) not in (3, 4):
        raise InvalidParams("%s needs 3 or 4 numbers (r, g, b[, a]) in 0..1" % name)
    if any(not 0.0 <= c <= 1.0 for c in value):
        raise InvalidParams("%s values must be within 0..1 (sRGB)" % name, {name: value})
    return [*value[:3], value[3] if len(value) == 4 else 1.0]


def _check_textures(textures: dict[str, Any] | None) -> dict[str, str]:
    if not textures:
        return {}
    bad = sorted(set(textures) - set(SLOTS))
    if bad:
        raise InvalidParams("unknown texture slot(s): %s" % ", ".join(bad), {"valid": list(SLOTS)})
    for slot, path in textures.items():
        if not isinstance(path, str) or not path:
            raise InvalidParams("textures.%s must be a file path" % slot)
    return dict(textures)


# --- create ----------------------------------------------------------------------------------


@command(
    "materials.create_pbr",
    {
        "name": S.str(required=True, max_len=63),
        "overwrite": S.bool(default=False),
        "base_color": S.list_of(S.num(), default=[0.8, 0.8, 0.8, 1.0], max_items=4),
        "metallic": S.num(default=0.0, minimum=0.0, maximum=1.0),
        "roughness": S.num(default=0.5, minimum=0.0, maximum=1.0),
        "ior": S.num(default=1.5, minimum=1.0, maximum=3.0),
        "alpha": S.num(default=1.0, minimum=0.0, maximum=1.0),
        "alpha_mode": S.str(default="opaque", choices=ALPHA_MODES),
        "emission_color": S.list_of(S.num(), default=[0.0, 0.0, 0.0], max_items=4),
        "emission_strength": S.num(default=0.0, minimum=0.0, maximum=1000.0),
        "subsurface": S.num(default=0.0, minimum=0.0, maximum=1.0),
        "textures": S.dict(default=None),
        "normal_convention": S.str(default="opengl", choices=NORMAL_CONVENTIONS),
        "normal_strength": S.num(default=1.0, minimum=0.0, maximum=10.0),
        "height_mode": S.str(default="bump", choices=HEIGHT_MODES),
        "height_strength": S.num(default=0.5, minimum=0.0, maximum=10.0),
        "tiling": S.vec(2, default=[1.0, 1.0]),
        "uv_map": S.str(default=None, max_len=63),
        "max_texture_px": S.int(default=None, minimum=16),
    },
    mutating=True,
)  # fmt: skip
def create_pbr(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    textures = _check_textures(params["textures"])
    base = _rgba(params["base_color"], "base_color")
    emission = _rgba(params["emission_color"], "emission_color")
    # Load and validate every texture BEFORE touching the material, so a missing, unreadable or
    # oversized file cannot leave a half-built (or half-cleared, with overwrite) material behind.
    spaces = {slot: "sRGB" if slot in SRGB_SLOTS else "Non-Color" for slot in textures}
    loaded = preload_images(textures, spaces, params["max_texture_px"])
    mat, replaced = new_material(params["name"], params["overwrite"])
    try:
        _, _, bsdf = base_nodes(mat)
        set_input(bsdf, "Base Color", (*linear(base), base[3]))
        set_input(bsdf, "Metallic", params["metallic"])
        set_input(bsdf, "Roughness", params["roughness"])
        set_input(bsdf, "IOR", params["ior"])
        set_input(bsdf, "Alpha", params["alpha"])
        set_input(bsdf, "Emission Color", (*linear(emission), 1.0))
        set_input(bsdf, "Emission Strength", params["emission_strength"])
        set_input(bsdf, "Subsurface Weight", params["subsurface"])
        mat.diffuse_color = (*linear(base), base[3])  # viewport solid shading
        mat.metallic, mat.roughness = params["metallic"], params["roughness"]
        set_alpha_mode(ctx, mat, params["alpha_mode"])
        wired: list[dict[str, Any]] = []
        for index, (slot, path) in enumerate(textures.items()):
            ctx.check_cancelled()
            ctx.progress(index / max(len(textures), 1), "wiring %s" % slot)
            strength = {
                "normal": params["normal_strength"],
                "height": params["height_strength"],
            }.get(slot, 1.0)
            wired.append(
                wire_texture(
                    ctx, mat, slot, path,
                    normal_convention=params["normal_convention"],
                    strength=strength,
                    scale=(params["tiling"][0], params["tiling"][1]),
                    uv_map=params["uv_map"],
                    height_mode=params["height_mode"],
                    max_px=params["max_texture_px"],
                )
            )  # fmt: skip
    except BaseException:
        if not replaced:
            bpy.data.materials.remove(mat)
        for image in loaded:
            if image.users == 0:
                bpy.data.images.remove(image)
        raise
    return {"material": describe_material(mat), "wired": wired, "replaced": replaced}


@command(
    "materials.create_procedural",
    {
        "name": S.str(required=True, max_len=63),
        "overwrite": S.bool(default=False),
        "preset": S.str(required=True, choices=tuple(_presets.BUILDERS)),
        "color": S.vec(3, default=None),
        "color2": S.vec(3, default=None),
        "scale": S.num(default=None, minimum=0.01, maximum=1000.0),
        "roughness": S.num(default=None, minimum=0.0, maximum=1.0),
        "bump": S.num(default=None, minimum=0.0, maximum=1.0),
        "wear": S.num(default=None, minimum=0.0, maximum=1.0),
        "emission_strength": S.num(default=None, minimum=0.0, maximum=1000.0),
        "seed": S.int(default=0, minimum=0, maximum=2_147_483_647),
        "coordinates": S.str(default="object", choices=COORDINATES),
    },
    mutating=True,
)  # fmt: skip
def create_procedural(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    preset = params["preset"]
    used: dict[str, Any] = dict(_presets.DEFAULTS[preset])
    for key in ("color", "color2", "scale", "roughness", "bump", "wear", "emission_strength"):
        if params[key] is not None:
            used[key] = params[key]
    for key in ("color", "color2"):
        _rgba(used[key], key)
    used.setdefault("emission_strength", 0.0)

    mat, replaced = new_material(params["name"], params["overwrite"])
    try:
        nt, _, bsdf = base_nodes(mat)
        b = Builder(mat)
        coords = b.node("ShaderNodeTexCoord", 0, 0)
        mapping = b.node("ShaderNodeMapping", 0, 1)
        mapping.inputs["Location"].default_value = _presets.seed_offset(params["seed"])
        b.link(coords.outputs[COORDINATE_OUTPUT[params["coordinates"]]], mapping.inputs["Vector"])
        surface = _presets.BUILDERS[preset](b, used, mapping.outputs["Vector"], bsdf)
        if not mapping.outputs["Vector"].is_linked:  # a flat preset (glass) uses no pattern space
            nt.nodes.remove(mapping)
            nt.nodes.remove(coords)

        _feed(nt, bsdf.inputs["Base Color"], surface.color)
        _feed(nt, bsdf.inputs["Roughness"], surface.roughness)
        _feed(nt, bsdf.inputs["Metallic"], surface.metallic)
        for name, value in surface.settings.items():
            set_input(bsdf, name, value)
        if surface.bump is not None and used["bump"] > 0.0:
            bump = b.node("ShaderNodeBump", 6, 2)
            bump.inputs["Strength"].default_value = used["bump"]
            bump.inputs["Distance"].default_value = 0.02
            nt.links.new(surface.bump, bump.inputs["Height"])
            nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
        if surface.emission is not None and surface.emission[1] > 0.0:
            nt.links.new(surface.emission[0], bsdf.inputs["Emission Color"])
            bsdf.inputs["Emission Strength"].default_value = surface.emission[1]
        # Solid-mode viewport colour: the preset's flat colour, or the user colour when the
        # preset is a pattern. Pattern presets are linear already, flat user colours are sRGB.
        shade = surface.color[:3] if isinstance(surface.color, tuple) else linear(used["color"])
        mat.diffuse_color = (*shade, 1.0)
        mat.roughness = used["roughness"]
        if preset == "glass":
            set_alpha_mode(ctx, mat, "blend")
            if hasattr(mat, "use_screen_refraction"):  # Eevee refraction; absent on newer builds
                mat.use_screen_refraction = True
    except BaseException:
        if not replaced:
            bpy.data.materials.remove(mat)
        raise
    description = describe_material(mat)
    description["fingerprint"] = fingerprint(mat)
    return {
        "material": description,
        "preset": preset,
        "parameters": {**used, "seed": params["seed"], "coordinates": params["coordinates"]},
        "replaced": replaced,
        "note": _presets.DESCRIPTIONS[preset],
    }


def _feed(nt: Any, socket: Any, value: Any) -> None:
    if hasattr(value, "node"):
        nt.links.new(value, socket)
    elif isinstance(value, (tuple, list)):
        socket.default_value = (*value[:3], 1.0)
    else:
        socket.default_value = value


# --- assign ----------------------------------------------------------------------------------


def slot_report(obj: bpy.types.Object) -> list[dict[str, Any]]:
    counts = [0] * max(len(obj.material_slots), 1)
    for poly in obj.data.polygons:
        if poly.material_index < len(counts):
            counts[poly.material_index] += 1
    return [
        {
            "index": i,
            "material": slot.material.name if slot.material else None,
            "faces": counts[i] if i < len(counts) else 0,
        }
        for i, slot in enumerate(obj.material_slots)
    ]


@command(
    "materials.apply",
    {
        "objects": S.list_of(S.str(max_len=63), required=True, max_items=1000),
        "material": S.str(required=True, max_len=63),
        "mode": S.str(default="replace_all", choices=("replace_all", "slot", "append", "faces")),
        "slot_index": S.int(default=0, minimum=0, maximum=1023),
        "selector": S.dict(default=None),
    },
    mutating=True,
)  # fmt: skip
def apply(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    mat = get_material(params["material"])
    objects = mesh_objects(params["objects"])
    mode = params["mode"]
    if mode == "faces" and not params["selector"]:
        raise InvalidParams(
            "mode 'faces' needs a selector (all, normal, indices or box_min/box_max)"
        )
    # Validate every object before changing any, so a bad request leaves the scene untouched.
    if mode == "slot":
        for obj in objects:
            if params["slot_index"] >= len(obj.material_slots):
                raise InvalidParams(
                    "'%s' has %d material slot(s); slot_index %d is out of range"
                    % (obj.name, len(obj.material_slots), params["slot_index"]),
                    {"object": obj.name, "slots": slot_report(obj)},
                )
    targeted = Counter(o.data.name for o in objects)
    for name, count in sorted(targeted.items()):
        if bpy.data.meshes[name].users > count:
            ctx.warn(
                "Mesh '%s' is shared with other objects; they receive the material too." % name
            )

    results = []
    done: set[str] = set()
    for obj in objects:
        mesh = obj.data
        if mesh.name in done:  # several objects on one mesh: edit the mesh once
            continue
        done.add(mesh.name)
        if mode == "replace_all":
            mesh.materials.clear()
            mesh.materials.append(mat)
            mesh.polygons.foreach_set("material_index", [0] * len(mesh.polygons))
        elif mode == "append":
            mesh.materials.append(mat)
        elif mode == "slot":
            obj.material_slots[params["slot_index"]].material = mat
        else:
            index = next((i for i, m in enumerate(mesh.materials) if m == mat), None)
            if index is None:
                mesh.materials.append(mat)
                index = len(mesh.materials) - 1
            bm = bmesh.new()
            bm.from_mesh(mesh)
            try:
                faces = select_faces(bm, obj, params["selector"])
                for face in faces:
                    face.material_index = index
                bm.to_mesh(mesh)
            finally:
                bm.free()
        mesh.update()
        entry: dict[str, Any] = {"object": obj.name, "slots": slot_report(obj)}
        if mode == "faces":
            entry["faces_assigned"] = len(faces)
        results.append(entry)
    return {"material": mat.name, "mode": mode, "results": results}


# --- textures --------------------------------------------------------------------------------


@command(
    "materials.assign_texture",
    {
        "material": S.str(required=True, max_len=63),
        "slot": S.str(required=True, choices=SLOTS),
        "path": S.str(required=True),
        "color_space": S.str(default="auto", choices=("auto", "srgb", "non_color")),
        "normal_convention": S.str(default="opengl", choices=NORMAL_CONVENTIONS),
        "strength": S.num(default=1.0, minimum=0.0, maximum=10.0),
        "tiling": S.vec(2, default=[1.0, 1.0]),
        "uv_map": S.str(default=None, max_len=63),
        "height_mode": S.str(default="bump", choices=HEIGHT_MODES),
        "invert": S.bool(default=False),
        "max_texture_px": S.int(default=None, minimum=16),
    },
    mutating=True,
)  # fmt: skip
def assign_texture(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    mat = get_material(params["material"])
    principled(mat)  # fail before loading anything when the material is not PBR
    space = None if params["color_space"] == "auto" else params["color_space"]
    wired = wire_texture(
        ctx, mat, params["slot"], params["path"],
        colorspace=space,
        normal_convention=params["normal_convention"],
        strength=params["strength"],
        scale=(params["tiling"][0], params["tiling"][1]),
        uv_map=params["uv_map"],
        height_mode=params["height_mode"],
        invert=params["invert"],
        max_px=params["max_texture_px"],
    )  # fmt: skip
    return {"wired": wired, "material": describe_material(mat)}


@command(
    "materials.set_resolution",
    {
        "materials": S.list_of(S.str(max_len=63), default=None, max_items=1000),
        "objects": S.list_of(S.str(max_len=63), default=None, max_items=1000),
        "max_size": S.int(required=True, minimum=16, maximum=16384),
        "power_of_two": S.bool(default=True),
        "directory": S.str(default=None),
        "dry_run": S.bool(default=False),
    },
    mutating=True,
)  # fmt: skip
def set_resolution(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    materials = _materials_for(params["materials"], params["objects"])
    images: dict[str, bpy.types.Image] = {}
    for mat in materials:
        if mat.node_tree is None:
            continue
        for node in mat.node_tree.nodes:
            if node.bl_idname == "ShaderNodeTexImage" and node.image is not None:
                images[node.image.name] = node.image
    if not images:
        raise CommandError("the selected materials use no image textures")
    if not params["dry_run"] and not params["directory"]:
        raise InvalidParams(
            "directory is required unless dry_run=true: resized files are written as new files there"
        )
    target_dir = check_path(params["directory"]) if params["directory"] else None

    def fit(value: int, longest: int) -> int:
        scaled = max(1, round(value * min(1.0, params["max_size"] / longest)))
        if params["power_of_two"]:
            scaled = 1 << max(0, scaled.bit_length() - 1)  # round down to a power of two
        return scaled

    plan = []
    for image in images.values():
        width, height = (int(image.size[0]), int(image.size[1]))
        longest = max(width, height)
        new_w, new_h = fit(width, longest), fit(height, longest)
        plan.append((image, width, height, new_w, new_h))
    if target_dir is not None and not params["dry_run"]:
        # Refuse before resizing anything, so a clash cannot leave a half-converted material.
        for image, width, height, new_w, new_h in plan:
            destination = os.path.join(target_dir, _resized_name(image, new_w, new_h))
            if (new_w, new_h) != (width, height) and os.path.exists(destination):
                raise CommandError(
                    "refusing to overwrite existing file '%s'; pick another directory"
                    % destination,
                    {"path": destination},
                )
    results: list[dict[str, Any]] = []
    for index, (image, width, height, new_w, new_h) in enumerate(plan):
        ctx.check_cancelled()
        ctx.progress(index / len(plan), "resizing %s" % image.name)
        entry: dict[str, Any] = {
            "image": image.name,
            "before_px": [width, height],
            "after_px": [new_w, new_h],
            "changed": (new_w, new_h) != (width, height),
            "color_space": image.colorspace_settings.name,
        }
        if entry["changed"] and not params["dry_run"]:
            if target_dir is None:  # unreachable: checked above, kept for type narrowing
                raise InvalidParams("directory is required")
            os.makedirs(target_dir, exist_ok=True)
            destination = os.path.join(target_dir, _resized_name(image, new_w, new_h))
            image.scale(new_w, new_h)
            image.filepath_raw = destination
            image.save()
            entry["path"] = destination
            ctx.add_artifact(destination, "texture")
        results.append(entry)
    return {"images": results, "dry_run": params["dry_run"]}


def _resized_name(image: bpy.types.Image, width: int, height: int) -> str:
    stem, ext = os.path.splitext(os.path.basename(bpy.path.abspath(image.filepath) or image.name))
    return "%s_%dx%d%s" % (stem or image.name, width, height, ext or ".png")


def _materials_for(
    names: list[str] | None, objects: list[str] | None, *, require: bool = True
) -> list[bpy.types.Material]:
    found: dict[str, bpy.types.Material] = {}
    for name in names or []:
        found[name] = get_material(name)
    if objects:
        for obj in mesh_objects(objects):
            for slot in obj.material_slots:
                if slot.material is not None:
                    found[slot.material.name] = slot.material
    if not found and require:
        raise InvalidParams("give materials, or objects that have materials")
    return list(found.values())


# --- inspect ---------------------------------------------------------------------------------


@command(
    "materials.inspect",
    {
        "materials": S.list_of(S.str(max_len=63), default=None, max_items=1000),
        "objects": S.list_of(S.str(max_len=63), default=None, max_items=1000),
        "all": S.bool(default=False),
    },
)
def inspect_materials(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    if params["all"]:
        mats = list(bpy.data.materials)
    else:
        if not (params["materials"] or params["objects"]):
            raise InvalidParams("give materials, objects or all=true")
        mats = _materials_for(params["materials"], params["objects"], require=False)
    objects = []
    for obj in mesh_objects(params["objects"] or []):
        objects.append(
            {
                "object": obj.name,
                "slots": slot_report(obj),
                "uv_maps": [uv.name for uv in obj.data.uv_layers],
            }
        )
    described = []
    for mat in mats:
        info = describe_material(mat)
        info["fingerprint"] = fingerprint(mat)
        described.append(info)
    return {"materials": described, "objects": objects}


# --- preview ---------------------------------------------------------------------------------


def _preview_mesh(shape: str) -> bpy.types.Mesh:
    bm = bmesh.new()
    try:
        if shape == "sphere":
            bmesh.ops.create_uvsphere(bm, u_segments=64, v_segments=32, radius=1.0, calc_uvs=True)
            for face in bm.faces:
                face.smooth = True
        elif shape == "cube":
            bmesh.ops.create_cube(bm, size=1.6, calc_uvs=True)
        else:
            bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=1.2, calc_uvs=True)
        mesh = bpy.data.meshes.new(PREVIEW_PREFIX + "_mesh")
        bm.to_mesh(mesh)
    finally:
        bm.free()
    return mesh


@command(
    "materials.preview",
    {
        "path": S.str(required=True),
        "material": S.str(required=True, max_len=63),
        "shape": S.str(default="sphere", choices=SHAPES),
        "width": S.int(default=512, minimum=16, maximum=4096),
        "height": S.int(default=512, minimum=16, maximum=4096),
        "engine": S.str(default="cycles_cpu", choices=tuple(ENGINES)),
        "samples": S.int(default=24, minimum=1, maximum=2048),
        "background": S.vec(3, default=[0.22, 0.22, 0.24]),
    },
)
def preview_material(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    path = check_path(params["path"])
    if not path.lower().endswith(".png"):
        raise CommandError("preview path must end with .png", {"path": path})
    mat = get_material(params["material"])
    engine = ENGINES[params["engine"]] or _resolve_eevee()
    tmp = path[: -len(".png")] + ".forge-tmp.png"
    scene = bpy.data.scenes.new(PREVIEW_PREFIX)
    mesh = obj = cam = cam_data = world = None
    lights: list[tuple[Any, Any]] = []
    try:
        ctx.progress(0.1, "building preview scene")
        mesh = _preview_mesh(params["shape"])
        mesh.materials.append(mat)
        obj = bpy.data.objects.new(PREVIEW_PREFIX + "_obj", mesh)
        scene.collection.objects.link(obj)
        if params["shape"] == "plane":
            obj.rotation_euler = (1.0, 0.0, 0.6)  # tilt so shading and relief read
        radius = max(v.co.length for v in mesh.vertices)  # centred on the origin by construction
        scene.render.engine = engine
        scene.render.resolution_x, scene.render.resolution_y = params["width"], params["height"]
        scene.render.resolution_percentage = 100
        scene.render.film_transparent = False
        scene.render.image_settings.file_format = "PNG"
        scene.render.image_settings.color_mode = "RGBA"
        scene.view_settings.view_transform = "Standard"
        scene.render.use_file_extension = False
        scene.render.filepath = tmp
        if engine == "CYCLES":
            scene.cycles.device = "CPU"
            scene.cycles.samples = params["samples"]
            scene.cycles.use_denoising = False
        world = bpy.data.worlds.new(PREVIEW_PREFIX + "_world")
        enable_nodes(world)
        bg = world.node_tree.nodes.get("Background")
        if bg is not None:
            bg.inputs["Color"].default_value = (*params["background"], 1.0)
            bg.inputs["Strength"].default_value = 1.0
        scene.world = world
        cam, cam_data = add_camera(
            scene,
            Vector((0, 0, 0)),
            radius,
            view="iso",
            width=params["width"],
            height=params["height"],
        )
        scene.camera = cam
        lights = add_lights(scene, Vector((0, 0, 0)), radius)
        ctx.progress(0.3, "rendering (%s)" % params["engine"])
        ctx.check_cancelled()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        bpy.ops.render.render(write_still=True, scene=scene.name)
        if not os.path.isfile(tmp):
            raise CommandError("renderer produced no output file", {"path": path})
        os.replace(tmp, path)
        stats = _image_stats(path, False)
    finally:
        for light, data in lights:
            bpy.data.objects.remove(light)
            bpy.data.lights.remove(data)
        if cam is not None:
            bpy.data.objects.remove(cam)
            bpy.data.cameras.remove(cam_data)
        if obj is not None:
            bpy.data.objects.remove(obj)
        if mesh is not None:
            bpy.data.meshes.remove(mesh)
        bpy.data.scenes.remove(scene)
        if world is not None:
            bpy.data.worlds.remove(world)
        if os.path.exists(tmp):
            os.remove(tmp)
    ctx.add_artifact(path, "preview_png")
    return {
        "path": path,
        "material": mat.name,
        "shape": params["shape"],
        "engine": params["engine"],
        "samples": params["samples"] if engine == "CYCLES" else None,
        "image": stats,
    }
