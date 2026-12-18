"""Texture baking with Cycles on the CPU: maps of one object, optionally from high-poly sources.

What a map means (all measured on the written file, never assumed):

* ``diffuse``    base colour without lighting (what a PBR workflow calls albedo). It is read from
                 the Principled *Base Color* input, so metals keep their colour. Blender's own
                 Diffuse bake multiplies by ``1 - metallic``; that is deliberately not used.
* ``normal``     tangent-space normal map; OpenGL (+Y up) or DirectX (-Y) green channel.
* ``ao``         ambient occlusion (1 = open, 0 = fully occluded).
* ``roughness``  the Principled Roughness input, read directly. Blender's own Roughness pass is
                 not that value on every version (4.0 returns 0.39 for an input of 0.75 and
                 shifts with metallic), so it is deliberately not used.
* ``metallic``   Principled metallic as grey values.
* ``emission``   the material's emitted light.
* ``curvature``  Cycles' *Pointiness* attribute: 0.5 on flat areas, brighter on convex edges,
                 darker in concave ones. It is computed per vertex, so it needs a mesh that has
                 vertices along the edges (a bevelled or subdivided mesh), or a high-poly source.
                 Raw pointiness rarely leaves 0.44-0.57, so ``curvature_gain`` pushes values away
                 from 0.5 (1 = raw) and clamps to 0..1.

Maps Blender cannot bake directly (diffuse colour, metallic, curvature) are baked with an
Emission shader that is wired in for the duration of the bake; every temporary node, material
slot, selection, hide state and render setting is restored afterwards, also when a bake fails.
"""

from __future__ import annotations

import contextlib
import os
from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
from typing import Any

import bpy

from blender_runtime.commands import uv as uvtools
from blender_runtime.commands._common import (
    enable_nodes,
    nodes_enabled,
    update_depsgraph,
    world_bounds,
)
from blender_runtime.commands._matutil import output_node
from blender_runtime.commands._meshutil import mesh_objects
from blender_runtime.registry import (
    CommandContext,
    CommandError,
    InvalidParams,
    LimitExceeded,
    MissingUV,
    S,
    UnsupportedFeature,
    check_path,
    command,
)

# map -> (Blender bake type, trick). A trick wires an Emission shader that shows one value.
# The socket each trick reads is in TRICK_SOCKETS.
MAPS: dict[str, tuple[str, str | None]] = {
    "diffuse": ("EMIT", "diffuse"),
    "normal": ("NORMAL", None),
    "ao": ("AO", None),
    "roughness": ("EMIT", "roughness"),
    "metallic": ("EMIT", "metallic"),
    "emission": ("EMIT", None),
    "curvature": ("EMIT", "curvature"),
}
TRICK_SOCKETS = {"diffuse": "Base Color", "metallic": "Metallic", "roughness": "Roughness"}
# When a material has no Principled BSDF the viewport value stands in: (attribute, wording).
LEGACY_VALUES = {
    "diffuse": ("diffuse_color", "colour"),
    "metallic": ("metallic", "metallic value"),
    "roughness": ("roughness", "roughness"),
}
SRGB_MAPS = frozenset({"diffuse", "emission"})  # colour maps; the rest are data
FORMATS = {"png": ("PNG", "png"), "exr": ("OPEN_EXR", "exr"), "tga": ("TARGA", "tga")}
NORMAL_CONVENTIONS = ("opengl", "directx")
BAKE_ATTRS = (
    "margin", "margin_type", "use_clear", "use_selected_to_active", "use_cage", "cage_extrusion",
    "max_ray_distance", "normal_space", "normal_r", "normal_g", "normal_b", "target",
)  # fmt: skip
TEMP_MATERIAL = "_forge_bake_tmp"
IMAGE_PREFIX = "_forge_bake_"
AUTO_CAGE_FRACTION = 0.02  # cage extrusion default: this fraction of the target's diagonal
STATS_MAX_PX = 4096  # beyond this reading the image back would need > 1 GB; stats are skipped
STATS_GRID_PX = 1024  # coverage is rasterised on at most this grid; pixels are sampled to match
OVERLAP_WARN_FACES = 0
CURVATURE_FLAT = 0.5  # Pointiness value of a flat surface
UNIFORM_STD = 2e-3  # below half an 8-bit level a map is "uniform": one value everywhere


def _rgba(value: Any) -> tuple[float, float, float, float]:
    if isinstance(value, (int, float)):
        return (float(value),) * 3 + (1.0,)
    items = [float(c) for c in value]
    return (items[0], items[1], items[2], items[3] if len(items) > 3 else 1.0)


def _surface_principled(mat: bpy.types.Material) -> Any:
    """The Principled BSDF that shades the surface, else any Principled node, else None."""
    out = output_node(mat)
    links = out.inputs["Surface"].links
    if links and links[0].from_node.bl_idname == "ShaderNodeBsdfPrincipled":
        return links[0].from_node
    for node in mat.node_tree.nodes:
        if node.bl_idname == "ShaderNodeBsdfPrincipled":
            return node
    return None


def _unique_materials(objects: list[bpy.types.Object]) -> list[bpy.types.Material]:
    seen: dict[str, bpy.types.Material] = {}
    for obj in objects:
        for slot in obj.material_slots:
            if slot.material is not None:
                seen.setdefault(slot.material.name, slot.material)
    return list(seen.values())


# --- temporary scene changes (every one is undone in ``finally``) -------------------------------


@contextmanager
def _scene_settings(scene: bpy.types.Scene) -> Iterator[bpy.types.BakeSettings]:
    if not hasattr(scene, "cycles"):
        raise UnsupportedFeature("this Blender build has no Cycles renderer, so it cannot bake")
    cycles = scene.cycles
    engine = scene.render.engine
    saved_cycles = (cycles.samples, cycles.device, cycles.use_denoising)
    bake = scene.render.bake
    saved_bake = {a: getattr(bake, a) for a in BAKE_ATTRS if hasattr(bake, a)}
    try:
        try:
            scene.render.engine = "CYCLES"
        except TypeError as exc:
            raise UnsupportedFeature("the Cycles renderer is not enabled in this Blender") from exc
        cycles.device = "CPU"
        cycles.use_denoising = False
        yield bake
    finally:
        scene.render.engine = engine
        cycles.samples, cycles.device, cycles.use_denoising = saved_cycles
        for attr, value in saved_bake.items():
            setattr(bake, attr, value)


@contextmanager
def _selection(
    view_layer: bpy.types.ViewLayer, selected: list[bpy.types.Object], active: bpy.types.Object
) -> Iterator[None]:
    """Select exactly ``selected`` with ``active`` as the active object; restore it all after."""
    names = {o.name for o in view_layer.objects}
    for obj in selected:
        if obj.name not in names:
            raise CommandError("'%s' is not in the active view layer" % obj.name)
        if obj.hide_viewport:
            raise CommandError(
                "'%s' is disabled in viewports, so Blender cannot bake it" % obj.name,
                {"hint": "enable it in the Outliner filter or unhide it, then try again"},
            )
    saved_selection = {o.name: o.select_get() for o in view_layer.objects}
    saved_hidden = {o.name: o.hide_get() for o in selected}
    saved_active = view_layer.objects.active
    try:
        for obj in view_layer.objects:
            obj.select_set(False)
        for obj in selected:
            if saved_hidden[obj.name]:
                obj.hide_set(False)
            obj.select_set(True)
        view_layer.objects.active = active
        yield
    finally:
        for obj in selected:
            obj.hide_set(saved_hidden[obj.name])
        for obj in view_layer.objects:
            obj.select_set(saved_selection.get(obj.name, False))
        view_layer.objects.active = saved_active


@contextmanager
def _active_uv(obj: bpy.types.Object, layer_name: str) -> Iterator[None]:
    layers = obj.data.uv_layers
    previous = layers.active
    layers.active = layers[layer_name]
    try:
        yield
    finally:
        if previous is not None:
            layers.active = previous


@contextmanager
def _filled_slots(objects: list[bpy.types.Object]) -> Iterator[None]:
    """Give objects without a material a grey one, so every face has something to bake."""
    changes: list[tuple[bpy.types.Object, int | None]] = []
    temp: bpy.types.Material | None = None
    try:
        for obj in objects:
            if not obj.material_slots:
                if temp is None:
                    temp = bpy.data.materials.new(TEMP_MATERIAL)
                    enable_nodes(temp)
                obj.data.materials.append(temp)
                changes.append((obj, None))
                continue
            for index, slot in enumerate(obj.material_slots):
                if slot.material is None:
                    if temp is None:
                        temp = bpy.data.materials.new(TEMP_MATERIAL)
                        enable_nodes(temp)
                    slot.material = temp
                    changes.append((obj, index))
        yield
    finally:
        for obj, index in reversed(changes):
            if index is None:
                obj.data.materials.clear()  # it had no slots before, so none must remain
            else:
                obj.material_slots[index].material = None
        if changes:
            bpy.context.view_layer.update()  # re-syncs the objects' slot lists with their meshes
        if temp is not None:
            bpy.data.materials.remove(temp)


@contextmanager
def _nodes_on(materials: list[bpy.types.Material], ctx: CommandContext) -> Iterator[None]:
    """Baking needs node trees. A material without one gets a Principled copy of its look."""
    switched: list[bpy.types.Material] = []
    try:
        for mat in materials:
            if nodes_enabled(mat):
                continue
            legacy = (tuple(mat.diffuse_color), float(mat.metallic), float(mat.roughness))
            enable_nodes(mat)
            switched.append(mat)
            bsdf = next(
                (n for n in mat.node_tree.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled"), None
            )
            if bsdf is not None:
                bsdf.inputs["Base Color"].default_value = _rgba(legacy[0])
                bsdf.inputs["Metallic"].default_value = legacy[1]
                bsdf.inputs["Roughness"].default_value = legacy[2]
            ctx.warn(
                "Material '%s' does not use nodes; its viewport colour, metallic and roughness "
                "were baked instead." % mat.name
            )
        yield
    finally:
        for mat in switched:
            mat.node_tree.nodes.clear()
            mat.use_nodes = False


@contextmanager
def _emit_trick(
    materials: list[bpy.types.Material], kind: str, ctx: CommandContext, gain: float = 1.0
) -> Iterator[None]:
    """Wire an Emission shader showing base colour, metallic or pointiness into each output."""
    undo: list[tuple[bpy.types.Material, Any, list[Any]]] = []
    try:
        for mat in materials:
            tree = mat.node_tree
            surface = output_node(mat).inputs["Surface"]
            original = surface.links[0].from_socket if surface.is_linked else None
            emission = tree.nodes.new("ShaderNodeEmission")
            extra: list[Any] = [emission]
            undo.append((mat, (surface, original), extra))
            socket = emission.inputs["Color"]
            if kind == "curvature":
                geometry = tree.nodes.new("ShaderNodeNewGeometry")
                extra.append(geometry)
                tail = geometry.outputs["Pointiness"]
                # 0.5 + (pointiness - 0.5) * gain, clamped: contrast around the flat value.
                for operation, operand in (
                    ("SUBTRACT", CURVATURE_FLAT),
                    ("MULTIPLY", gain),
                    ("ADD", CURVATURE_FLAT),
                ):
                    math = tree.nodes.new("ShaderNodeMath")
                    math.operation = operation
                    math.use_clamp = operation == "ADD"
                    math.inputs[1].default_value = operand
                    tree.links.new(tail, math.inputs[0])
                    extra.append(math)
                    tail = math.outputs["Value"]
                tree.links.new(tail, socket)
            else:
                bsdf = _surface_principled(mat)
                source = bsdf.inputs[TRICK_SOCKETS[kind]] if bsdf else None
                if source is not None and source.is_linked:
                    tree.links.new(source.links[0].from_socket, socket)
                elif source is not None:
                    socket.default_value = _rgba(source.default_value)
                else:
                    attribute, label = LEGACY_VALUES[kind]
                    socket.default_value = _rgba(getattr(mat, attribute))
                    ctx.warn(
                        "Material '%s' has no Principled BSDF; its viewport %s was baked."
                        % (mat.name, label)
                    )
            tree.links.new(emission.outputs["Emission"], surface)
        yield
    finally:
        for mat, (surface, original), nodes in reversed(undo):
            for node in nodes:
                mat.node_tree.nodes.remove(node)
            if original is not None:
                mat.node_tree.links.new(original, surface)


@contextmanager
def _image_nodes(materials: list[bpy.types.Material], image: bpy.types.Image) -> Iterator[None]:
    """An active Image Texture node in every material tells Blender where to write."""
    added: list[tuple[bpy.types.Material, Any, Any]] = []
    try:
        for mat in materials:
            tree = mat.node_tree
            previous = tree.nodes.active
            node = tree.nodes.new("ShaderNodeTexImage")
            node.image = image
            node.select = True
            tree.nodes.active = node
            added.append((mat, node, previous))
        yield
    finally:
        for mat, node, previous in added:
            mat.node_tree.nodes.remove(node)
            if previous is not None and previous.name in mat.node_tree.nodes:
                mat.node_tree.nodes.active = previous


# --- measuring and writing ------------------------------------------------------------------


def _numpy() -> Any:
    try:
        import numpy as np
    except ImportError as exc:
        raise UnsupportedFeature(
            "baking statistics need numpy, which this Blender build does not provide"
        ) from exc
    return np


def _measure(path: str, size: int, covered: Any) -> dict[str, Any]:
    """Per-channel statistics of the written file over the pixels inside UV islands."""
    if size > STATS_MAX_PX or covered is None:
        return {"measured": False, "reason": "larger than %d px: not read back" % STATS_MAX_PX}
    np = _numpy()
    image = bpy.data.images.load(path, check_existing=False)
    try:
        if tuple(image.size) != (size, size):
            raise CommandError(
                "the written file is %dx%d, expected %dx%d" % (*image.size, size, size),
                {"path": path},
            )
        buf = np.empty(size * size * 4, dtype=np.float32)
        image.pixels.foreach_get(buf)
    finally:
        bpy.data.images.remove(image)
    grid = covered.shape[0]
    index = ((np.arange(grid) + 0.5) / grid * size).astype(np.int64)
    rgb = buf.reshape(size, size, 4)[index[:, None], index[None, :], :3]
    inside = rgb[covered]
    if len(inside) == 0:
        return {"measured": True, "covered_fraction": 0.0}
    std = inside.std(axis=0)
    return {
        "measured": True,
        "covered_fraction": round(float(covered.mean()), 4),
        "mean_rgb": [round(float(v), 4) for v in inside.mean(axis=0)],
        "std_rgb": [round(float(v), 5) for v in std],
        "min_rgb": [round(float(v), 4) for v in inside.min(axis=0)],
        "max_rgb": [round(float(v), 4) for v in inside.max(axis=0)],
        "uniform": bool(std.max() < UNIFORM_STD),
        "sample_grid_px": grid,
    }


def _uv_report(
    ctx: CommandContext, obj: bpy.types.Object, layer: str, size: int, margin: int
) -> dict[str, Any]:
    """Facts about the UV map that decide whether a bake can be trusted, as warnings."""
    report = uvtools.analyze_layer(obj, layer, size, float(margin))
    overlap = report["overlap"]
    faces = int(overlap.get("overlapping_faces", 0) or 0)
    if faces > OVERLAP_WARN_FACES:
        ctx.warn(
            "%d face(s) of '%s' overlap in UV map '%s'; overlapping islands overwrite each "
            "other's pixels unless they hold identical content (mirrored copies are fine)."
            % (faces, obj.name, layer)
        )
    if not report["out_of_range"]["within_0_1"]:
        ctx.warn(
            "UV map '%s' of '%s' extends outside 0-1; only the 0-1 tile is baked."
            % (layer, obj.name)
        )
    collapsed = report["collapsed_faces"]["count"]
    if collapsed:
        ctx.warn("%d face(s) of '%s' have no UV area and bake nothing." % (collapsed, obj.name))
    gap = report["island_gap"].get("min_gap_px")
    if gap is not None and gap < margin:
        ctx.warn(
            "The closest islands of '%s' are %.1f px apart, so the %d px margin is cut short "
            "between them. Repack with more padding (forge_generate_uv) or lower margin_px."
            % (obj.name, gap, margin)
        )
    return {
        "islands": report["islands"],
        "overlapping_faces": faces,
        "within_0_1": report["out_of_range"]["within_0_1"],
        "min_gap_px": gap,
    }


def _write(image: bpy.types.Image, path: str, file_format: str) -> None:
    ext = os.path.splitext(path)[1]
    tmp = path[: -len(ext)] + ".forge-tmp" + ext
    try:
        image.filepath_raw = tmp
        image.file_format = file_format
        image.save()
        if not os.path.isfile(tmp):
            raise CommandError("Blender wrote no file for this map", {"path": path})
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


# --- the command ----------------------------------------------------------------------------


@command(
    "bake.run",
    {
        "object": S.str(required=True, max_len=63),
        "sources": S.list_of(S.str(max_len=63), default=None, max_items=50),
        "maps": S.list_of(S.str(choices=tuple(MAPS)), required=True, max_items=len(MAPS)),
        "directory": S.str(required=True),
        "prefix": S.str(required=True, max_len=64),
        "resolution": S.int(default=1024, minimum=16, maximum=16384),
        "max_resolution": S.int(default=8192, minimum=16, maximum=16384),
        "margin_px": S.int(default=8, minimum=0, maximum=256),
        "samples": S.int(default=16, minimum=1, maximum=4096),
        "format": S.str(default="png", choices=tuple(FORMATS)),
        "normal_convention": S.str(default="opengl", choices=NORMAL_CONVENTIONS),
        "uv_map": S.str(default=None, max_len=63),
        "curvature_gain": S.num(default=4.0, minimum=0.1, maximum=100.0),
        "cage_extrusion": S.num(default=None, minimum=0.0, maximum=1000.0),
        "max_ray_distance": S.num(default=0.0, minimum=0.0, maximum=1000.0),
        "dry_run": S.bool(default=False),
    },
)
def run(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    size = params["resolution"]
    if size > params["max_resolution"]:
        raise LimitExceeded(
            "resolution %d is above the allowed maximum of %d" % (size, params["max_resolution"]),
            {"resolution": size, "max": params["max_resolution"]},
        )
    maps = list(dict.fromkeys(params["maps"]))
    if not maps:
        raise InvalidParams("maps must name at least one of: %s" % ", ".join(MAPS))
    target = mesh_objects([params["object"]])[0]
    source_names = [n for n in dict.fromkeys(params["sources"] or []) if n != target.name]
    if params["sources"] and target.name in params["sources"]:
        raise InvalidParams("the target '%s' cannot also be one of its own sources" % target.name)
    sources = mesh_objects(source_names) if source_names else []

    layers = target.data.uv_layers
    if len(layers) == 0:
        raise MissingUV(
            "'%s' has no UV map, so there is nowhere to bake to" % target.name,
            {"hint": "run forge_generate_uv first"},
        )
    layer = params["uv_map"] or (layers.active.name if layers.active else layers[0].name)
    if layer not in layers:
        raise InvalidParams(
            "'%s' has no UV map named '%s'" % (target.name, layer),
            {"available": [uv.name for uv in layers]},
        )

    file_format, ext = FORMATS[params["format"]]
    directory = check_path(params["directory"])
    prefix = params["prefix"]
    paths = {m: os.path.join(directory, "%s_%s.%s" % (prefix, m, ext)) for m in maps}
    existing = [p for p in paths.values() if os.path.exists(p)]
    if existing:
        raise CommandError(
            "refusing to overwrite %d existing file(s)" % len(existing), {"files": existing[:10]}
        )

    uv_facts = _uv_report(ctx, target, layer, size, params["margin_px"])
    lo, hi = world_bounds(target, update_depsgraph())
    cage = params["cage_extrusion"]
    if cage is None:
        cage = round((hi - lo).length * AUTO_CAGE_FRACTION, 5) if sources else 0.0
    plan = [
        {"map": m, "path": paths[m], "bake_type": MAPS[m][0], "uses_emission_trick": bool(MAPS[m][1])}
        for m in maps
    ]  # fmt: skip
    result: dict[str, Any] = {
        "object": target.name,
        "uv_map": layer,
        "sources": [o.name for o in sources],
        "resolution": size,
        "format": params["format"],
        "directory": directory,
        "margin_px": params["margin_px"],
        "normal_convention": params["normal_convention"],
        "curvature_gain": params["curvature_gain"] if "curvature" in maps else None,
        "cage_extrusion_m": cage,
        "max_ray_distance_m": params["max_ray_distance"],
        "uv_checks": uv_facts,
        "blender_version": bpy.app.version_string,
        "dry_run": params["dry_run"],
    }
    if params["dry_run"]:
        return {**result, "maps": plan}

    scene = bpy.context.scene
    view_layer = bpy.context.view_layer
    covered = None
    if size <= STATS_MAX_PX:
        grid = min(size, STATS_GRID_PX)
        covered = uvtools.coverage_mask(target, layer, grid)

    created = not os.path.isdir(directory)
    os.makedirs(directory, exist_ok=True)
    written: list[dict[str, Any]] = []
    involved = [target, *sources]
    try:
        with ExitStack() as stack:
            bake = stack.enter_context(_scene_settings(scene))
            stack.enter_context(_selection(view_layer, involved, target))
            stack.enter_context(_active_uv(target, layer))
            stack.enter_context(_filled_slots(involved))
            stack.enter_context(_nodes_on(_unique_materials(involved), ctx))
            bake.margin = params["margin_px"]
            bake.margin_type = "ADJACENT_FACES"
            bake.use_clear = True
            bake.target = "IMAGE_TEXTURES"
            bake.use_selected_to_active = bool(sources)
            bake.use_cage = False
            bake.cage_extrusion = cage
            bake.max_ray_distance = params["max_ray_distance"]
            bake.normal_space = "TANGENT"
            bake.normal_r, bake.normal_b = "POS_X", "POS_Z"
            bake.normal_g = "NEG_Y" if params["normal_convention"] == "directx" else "POS_Y"
            receivers = _unique_materials([target])
            shaded = _unique_materials(sources or [target])
            for index, name in enumerate(maps):
                ctx.check_cancelled()
                ctx.progress(0.05 + 0.9 * index / len(maps), "baking %s" % name)
                written.append(
                    _bake_map(
                        ctx,
                        scene,
                        name,
                        paths[name],
                        params,
                        file_format,
                        receivers,
                        shaded,
                        covered,
                    )
                )
    except BaseException:
        # A half-finished set of maps is worse than none: remove what this call wrote.
        for item in written:
            with contextlib.suppress(OSError):
                os.remove(item["path"])
        if created:
            with contextlib.suppress(OSError):
                os.rmdir(directory)
        raise
    finally:
        for image in [i for i in bpy.data.images if i.name.startswith(IMAGE_PREFIX)]:
            bpy.data.images.remove(image)
    ctx.progress(1.0, "done")
    return {**result, "maps": written}


def _bake_map(
    ctx: CommandContext,
    scene: bpy.types.Scene,
    name: str,
    path: str,
    params: dict[str, Any],
    file_format: str,
    receivers: list[bpy.types.Material],
    shaded: list[bpy.types.Material],
    covered: Any,
) -> dict[str, Any]:
    bake_type, trick = MAPS[name]
    size = params["resolution"]
    samples = params["samples"] if name == "ao" else 1
    scene.cycles.samples = samples
    image = bpy.data.images.new(
        IMAGE_PREFIX + name, size, size, alpha=False,
        float_buffer=params["format"] == "exr", is_data=name not in SRGB_MAPS,
    )  # fmt: skip
    if name not in SRGB_MAPS:
        image.colorspace_settings.name = "Non-Color"
    try:
        with ExitStack() as stack:
            if trick is not None:
                stack.enter_context(_emit_trick(shaded, trick, ctx, params["curvature_gain"]))
            stack.enter_context(_image_nodes(receivers, image))
            try:
                bpy.ops.object.bake(type=bake_type)
            except RuntimeError as exc:
                raise CommandError(
                    "Blender could not bake '%s': %s" % (name, str(exc).strip()), {"map": name}
                ) from exc
        _write(image, path, file_format)
        color_space = image.colorspace_settings.name
    finally:
        bpy.data.images.remove(image)
    artifact = ctx.add_artifact(path, "bake_%s" % name)
    return {
        "map": name,
        "path": path,
        "format": params["format"],
        "bake_type": bake_type,
        "uses_emission_trick": trick is not None,
        "color_space": color_space,
        "width": size,
        "height": size,
        "samples": samples,
        "size_bytes": artifact["size_bytes"],
        "sha256": artifact["sha256"],
        "stats": _measure(path, size, covered),
    }
