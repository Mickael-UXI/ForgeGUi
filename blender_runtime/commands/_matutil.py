"""Shared material helpers: creation, node building, texture wiring and fact gathering."""

from __future__ import annotations

import difflib
import hashlib
import json
import os
from typing import Any

import bpy

from blender_runtime.commands._common import enable_nodes, nodes_enabled, srgb_to_linear
from blender_runtime.registry import (
    CommandContext,
    CommandError,
    InvalidParams,
    LimitExceeded,
    MaterialExists,
    MaterialNotFound,
    TextureNotFound,
    UnsupportedFormat,
    check_path,
)

SLOTS = (
    "base_color",
    "roughness",
    "metallic",
    "normal",
    "height",
    "ao",
    "emission",
    "alpha",
    "orm",
)
SRGB_SLOTS = frozenset({"base_color", "emission"})
TAG = "forge_slot"  # custom property marking nodes that belong to one texture slot
COLORSPACE_NAMES = {"srgb": "sRGB", "non_color": "Non-Color"}
# Socket name on the Principled BSDF that each colour-space-sensitive input must use.
EXPECTED_SPACE = {
    "Base Color": "sRGB",
    "Emission Color": "sRGB",
    "Roughness": "Non-Color",
    "Metallic": "Non-Color",
    "Alpha": "Non-Color",
    "Normal": "Non-Color",
    "Height": "Non-Color",
}


def linear(rgb: list[float]) -> tuple[float, float, float]:
    return (srgb_to_linear(rgb[0]), srgb_to_linear(rgb[1]), srgb_to_linear(rgb[2]))


# --- materials -------------------------------------------------------------------------------


def get_material(name: str) -> bpy.types.Material:
    mat = bpy.data.materials.get(name)
    if mat is None:
        raise MaterialNotFound(
            "material not found: %s" % name,
            {
                "name": name,
                "did_you_mean": difflib.get_close_matches(name, list(bpy.data.materials.keys()), 3),
                "available": sorted(bpy.data.materials.keys())[:50],
            },
        )
    return mat


def new_material(name: str, overwrite: bool) -> tuple[bpy.types.Material, bool]:
    """A fresh node material called exactly ``name``; returns (material, replaced_existing)."""
    existing = bpy.data.materials.get(name)
    if existing is not None and not overwrite:
        raise MaterialExists(
            "material '%s' already exists; pass overwrite=true to rebuild it (objects using it "
            "keep it), or choose another name" % name,
            {"name": name, "users": existing.users - int(existing.use_fake_user)},
        )
    mat = existing if existing is not None else bpy.data.materials.new(name)
    # Blender drops datablocks nobody uses when it saves. A fake user keeps a material that has
    # been created but not applied yet alive through autosaves, snapshots and worker restarts.
    mat.use_fake_user = True
    enable_nodes(mat)
    mat.node_tree.nodes.clear()
    return mat, existing is not None


def base_nodes(mat: bpy.types.Material) -> tuple[Any, Any, Any]:
    """Material Output + Principled BSDF, linked."""
    nt = mat.node_tree
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (600, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (300, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return nt, out, bsdf


def principled(mat: bpy.types.Material) -> Any:
    if mat.node_tree is None:
        raise CommandError("material '%s' has no node tree" % mat.name)
    nodes = [n for n in mat.node_tree.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled"]
    if not nodes:
        raise CommandError(
            "material '%s' has no Principled BSDF, so it is not a PBR material" % mat.name,
            {
                "hint": "create it with forge_create_pbr_material or forge_create_procedural_material"
            },
        )
    return nodes[0]


def output_node(mat: bpy.types.Material) -> Any:
    for n in mat.node_tree.nodes:
        if n.bl_idname == "ShaderNodeOutputMaterial" and n.is_active_output:
            return n
    for n in mat.node_tree.nodes:
        if n.bl_idname == "ShaderNodeOutputMaterial":
            return n
    raise CommandError("material '%s' has no Material Output node" % mat.name)


def set_input(bsdf: Any, name: str, value: Any) -> None:
    sock = bsdf.inputs.get(name)
    if sock is None:
        raise CommandError("Principled BSDF has no input '%s' in this Blender build" % name)
    sock.default_value = value


def set_alpha_mode(ctx: CommandContext, mat: bpy.types.Material, mode: str) -> None:
    """Store the Eevee blend mode; exporters read it. Silently absent on builds without it."""
    table = {"opaque": "OPAQUE", "clip": "CLIP", "hashed": "HASHED", "blend": "BLEND"}
    try:
        mat.blend_method = table[mode]
    except (AttributeError, TypeError):
        ctx.warn(
            "This Blender build has no material blend_method; alpha mode '%s' not stored." % mode
        )


def set_displacement_method(mat: bpy.types.Material) -> None:
    for owner in (mat, getattr(mat, "cycles", None)):
        if owner is not None and hasattr(owner, "displacement_method"):
            owner.displacement_method = "BOTH"
            return


def sock(sockets: Any, identifier: str) -> Any:
    """A socket by its stable identifier. Name lookup is ambiguous on Mix (float/vector twins)."""
    for socket in sockets:
        if socket.identifier == identifier:
            return socket
    raise CommandError("node has no socket '%s' in this Blender build" % identifier)


# --- node building ---------------------------------------------------------------------------


class Builder:
    """Places nodes on a tidy grid and links sockets."""

    def __init__(self, mat: bpy.types.Material) -> None:
        self.nt = mat.node_tree
        self.column = 0
        self.row = 0

    def at(self, column: int, row: int = 0) -> Builder:
        self.column, self.row = column, row
        return self

    def node(self, idname: str, column: int, row: int = 0, **props: Any) -> Any:
        node = self.nt.nodes.new(idname)
        node.location = (-900 + column * 220, -row * 240)
        for key, value in props.items():
            setattr(node, key, value)
        return node

    def link(self, source: Any, target: Any) -> None:
        self.nt.links.new(source, target)

    def mix_color(self, column: int, row: int, factor: Any, a: Any, b: Any) -> Any:
        node = self.node("ShaderNodeMix", column, row, data_type="RGBA", blend_type="MIX")
        self._feed(sock(node.inputs, "Factor_Float"), factor)
        self._feed(sock(node.inputs, "A_Color"), a)
        self._feed(sock(node.inputs, "B_Color"), b)
        return sock(node.outputs, "Result_Color")

    def mix_float(self, column: int, row: int, factor: Any, a: Any, b: Any) -> Any:
        node = self.node("ShaderNodeMix", column, row, data_type="FLOAT", blend_type="MIX")
        self._feed(sock(node.inputs, "Factor_Float"), factor)
        self._feed(sock(node.inputs, "A_Float"), a)
        self._feed(sock(node.inputs, "B_Float"), b)
        return sock(node.outputs, "Result_Float")

    def multiply_color(self, column: int, row: int, a: Any, b: Any, factor: float = 1.0) -> Any:
        node = self.node("ShaderNodeMix", column, row, data_type="RGBA", blend_type="MULTIPLY")
        sock(node.inputs, "Factor_Float").default_value = factor
        self._feed(sock(node.inputs, "A_Color"), a)
        self._feed(sock(node.inputs, "B_Color"), b)
        return sock(node.outputs, "Result_Color")

    def ramp(
        self, column: int, row: int, source: Any, stops: list[tuple[float, tuple[float, ...]]]
    ) -> Any:
        node = self.node("ShaderNodeValToRGB", column, row)
        elements = node.color_ramp.elements
        while len(elements) < len(stops):
            elements.new(0.5)
        for element, (pos, color) in zip(elements, stops, strict=False):
            element.position = pos
            element.color = (*color[:3], 1.0) if len(color) == 3 else color
        self._feed(node.inputs["Fac"], source)
        return node.outputs["Color"]

    def map_range(
        self, column: int, row: int, source: Any, lo: float, hi: float, to_lo: float, to_hi: float
    ) -> Any:
        node = self.node("ShaderNodeMapRange", column, row)
        node.inputs["From Min"].default_value = lo
        node.inputs["From Max"].default_value = hi
        node.inputs["To Min"].default_value = to_lo
        node.inputs["To Max"].default_value = to_hi
        self._feed(node.inputs["Value"], source)
        return node.outputs["Result"]

    def math(
        self, column: int, row: int, op: str, a: Any, b: Any = None, clamp: bool = False
    ) -> Any:
        node = self.node("ShaderNodeMath", column, row, operation=op, use_clamp=clamp)
        self._feed(node.inputs[0], a)
        if b is not None:
            self._feed(node.inputs[1], b)
        return node.outputs[0]

    def _feed(self, socket: Any, value: Any) -> None:
        if hasattr(value, "node"):  # an output socket
            self.nt.links.new(value, socket)
        elif value is not None:
            socket.default_value = value


# --- images ----------------------------------------------------------------------------------


def image_extensions() -> frozenset[str]:
    return frozenset(e.lower() for e in bpy.path.extensions_image)


def load_image(path: str, colorspace: str, max_px: int | None) -> bpy.types.Image:
    """Load an image file (path already guarded), set its colour space and enforce the size cap."""
    resolved = check_path(path)
    ext = os.path.splitext(resolved)[1].lower()
    supported = image_extensions()
    if ext not in supported:
        raise UnsupportedFormat(
            "'%s' is not an image format this Blender can read" % ext,
            {"supported": sorted(supported), "path": resolved},
        )
    if not os.path.isfile(resolved):
        raise TextureNotFound("texture file not found: %s" % resolved, {"path": resolved})
    # A separate datablock per colour space: the same file can legitimately be read two ways.
    for existing in bpy.data.images:
        if (
            existing.filepath
            and os.path.abspath(bpy.path.abspath(existing.filepath)) == os.path.abspath(resolved)
            and existing.colorspace_settings.name == colorspace
        ):
            image = existing
            image.reload()  # the file may have been replaced since it was first loaded
            break
    else:
        try:
            image = bpy.data.images.load(resolved, check_existing=False)
        except RuntimeError as exc:
            raise CommandError(
                "Blender could not read '%s' as an image: %s" % (resolved, exc)
            ) from exc
        image.colorspace_settings.name = colorspace
        if colorspace == "Non-Color":
            image.alpha_mode = "CHANNEL_PACKED"  # data maps must not be premultiplied
    width, height = image.size
    if width == 0 or height == 0:
        bpy.data.images.remove(image)
        raise CommandError("'%s' decoded to an empty image" % resolved)
    if max_px is not None and max(width, height) > max_px:
        bpy.data.images.remove(image)
        raise LimitExceeded(
            "texture is %dx%d px, above the configured limit of %d px" % (width, height, max_px),
            {"width": width, "height": height, "limit": max_px},
        )
    return image


def is_power_of_two(value: int) -> bool:
    return value > 0 and value & (value - 1) == 0


# --- texture wiring --------------------------------------------------------------------------


def _tagged(mat: bpy.types.Material, slot: str) -> list[Any]:
    return [n for n in mat.node_tree.nodes if n.get(TAG) == slot]


def _tag(node: Any, slot: str, label: str) -> Any:
    node[TAG] = slot
    node.label = label
    return node


def _drop_slot(mat: bpy.types.Material, slot: str) -> None:
    for node in _tagged(mat, slot):
        mat.node_tree.nodes.remove(node)


def _first_link_source(socket: Any) -> Any:
    return socket.links[0].from_socket if socket.is_linked else None


def wire_texture(
    ctx: CommandContext,
    mat: bpy.types.Material,
    slot: str,
    path: str,
    *,
    colorspace: str | None = None,
    normal_convention: str = "opengl",
    strength: float = 1.0,
    scale: tuple[float, float] = (1.0, 1.0),
    uv_map: str | None = None,
    height_mode: str = "bump",
    invert: bool = False,
    max_px: int | None = None,
) -> dict[str, Any]:
    """Connect an image file to one slot of the material's Principled BSDF."""
    if slot not in SLOTS:
        raise InvalidParams("unknown slot '%s'" % slot, {"valid": list(SLOTS)})
    space = COLORSPACE_NAMES.get(colorspace or "") or (
        "sRGB" if slot in SRGB_SLOTS else "Non-Color"
    )
    expected = "sRGB" if slot in SRGB_SLOTS else "Non-Color"
    if space != expected:
        ctx.warn(
            "Slot '%s' normally uses %s but %s was requested; colours or values may look wrong."
            % (slot, expected, space)
        )
    nt = mat.node_tree
    bsdf = principled(mat)
    image = load_image(path, space, max_px)
    _drop_slot(mat, slot)

    tex = _tag(nt.nodes.new("ShaderNodeTexImage"), slot, "forge:%s" % slot)
    tex.image = image
    tex.location = (-500, _slot_row(slot))
    if uv_map:
        coords = _tag(nt.nodes.new("ShaderNodeUVMap"), slot, "forge:uv:%s" % slot)
        coords.uv_map = uv_map
        coords.location = (-900, _slot_row(slot))
        source = coords.outputs["UV"]
    else:
        coords = _tag(nt.nodes.new("ShaderNodeTexCoord"), slot, "forge:coords:%s" % slot)
        coords.location = (-900, _slot_row(slot))
        source = coords.outputs["UV"]
    if tuple(scale) != (1.0, 1.0):
        mapping = _tag(nt.nodes.new("ShaderNodeMapping"), slot, "forge:tiling:%s" % slot)
        mapping.location = (-700, _slot_row(slot))
        mapping.inputs["Scale"].default_value = (scale[0], scale[1], 1.0)
        nt.links.new(source, mapping.inputs["Vector"])
        source = mapping.outputs["Vector"]
    nt.links.new(source, tex.inputs["Vector"])
    color = tex.outputs["Color"]

    if slot in ("roughness", "metallic", "alpha") and invert:
        inv = _tag(nt.nodes.new("ShaderNodeInvert"), slot, "forge:invert:%s" % slot)
        inv.location = (-300, _slot_row(slot))
        nt.links.new(color, inv.inputs["Color"])
        color = inv.outputs["Color"]

    if slot == "base_color":
        _rebuild_base_color(mat, bsdf)
    elif slot == "emission":
        nt.links.new(color, bsdf.inputs["Emission Color"])
        if bsdf.inputs["Emission Strength"].default_value <= 0.0:
            bsdf.inputs["Emission Strength"].default_value = strength
    elif slot == "roughness":
        nt.links.new(color, bsdf.inputs["Roughness"])
    elif slot == "metallic":
        nt.links.new(color, bsdf.inputs["Metallic"])
    elif slot == "alpha":
        nt.links.new(color, bsdf.inputs["Alpha"])
    elif slot == "ao":
        _rebuild_base_color(mat, bsdf)
    elif slot == "orm":
        sep = _tag(nt.nodes.new("ShaderNodeSeparateColor"), slot, "forge:orm-split")
        sep.location = (-300, _slot_row(slot))
        nt.links.new(color, sep.inputs["Color"])
        nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
        nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
        _rebuild_base_color(mat, bsdf)
    elif slot == "normal":
        if normal_convention == "directx":
            color = _flip_green(nt, slot, color)
        nmap = _tag(nt.nodes.new("ShaderNodeNormalMap"), slot, "forge:normal-map")
        nmap.location = (-100, _slot_row(slot))
        nmap.inputs["Strength"].default_value = strength
        nt.links.new(color, nmap.inputs["Color"])
        _rebuild_normal_chain(mat, bsdf)
    elif slot == "height":
        if height_mode == "displacement":
            disp = _tag(nt.nodes.new("ShaderNodeDisplacement"), slot, "forge:displacement")
            disp.location = (-100, _slot_row(slot))
            disp.inputs["Scale"].default_value = strength
            nt.links.new(color, disp.inputs["Height"])
            nt.links.new(disp.outputs["Displacement"], output_node(mat).inputs["Displacement"])
            set_displacement_method(mat)
        else:
            bump = _tag(nt.nodes.new("ShaderNodeBump"), slot, "forge:bump")
            bump.location = (-100, _slot_row(slot))
            bump.inputs["Strength"].default_value = max(0.0, min(strength, 1.0))
            nt.links.new(color, bump.inputs["Height"])
            _rebuild_normal_chain(mat, bsdf)

    return {
        "slot": slot,
        "image": image.name,
        "path": os.path.abspath(bpy.path.abspath(image.filepath)),
        "color_space": image.colorspace_settings.name,
        "size_px": [int(image.size[0]), int(image.size[1])],
        "node": tex.name,
    }


def _slot_row(slot: str) -> int:
    return -(SLOTS.index(slot)) * 320


def _flip_green(nt: Any, slot: str, color: Any) -> Any:
    """DirectX normal maps point the green channel the other way; invert it."""
    split = _tag(nt.nodes.new("ShaderNodeSeparateColor"), slot, "forge:dx-split")
    join = _tag(nt.nodes.new("ShaderNodeCombineColor"), slot, "forge:dx-join")
    inv = _tag(nt.nodes.new("ShaderNodeMath"), slot, "forge:dx-flip-green")
    inv.operation = "SUBTRACT"
    inv.inputs[0].default_value = 1.0
    nt.links.new(color, split.inputs["Color"])
    nt.links.new(split.outputs["Green"], inv.inputs[1])
    nt.links.new(split.outputs["Red"], join.inputs["Red"])
    nt.links.new(inv.outputs[0], join.inputs["Green"])
    nt.links.new(split.outputs["Blue"], join.inputs["Blue"])
    for node, x in ((split, -420), (inv, -300), (join, -180)):
        node.location = (x, _slot_row(slot) - 140)
    return join.outputs["Color"]


def _rebuild_normal_chain(mat: bpy.types.Material, bsdf: Any) -> None:
    """Normal map -> bump -> BSDF Normal, whichever of the two exist."""
    nt = mat.node_tree
    nmap = next(iter(_tagged_by_label(mat, "normal", "forge:normal-map")), None)
    bump = next(iter(_tagged_by_label(mat, "height", "forge:bump")), None)
    if bump is not None:
        if nmap is not None:
            nt.links.new(nmap.outputs["Normal"], bump.inputs["Normal"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    elif nmap is not None:
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])


def _tagged_by_label(mat: bpy.types.Material, slot: str, label: str) -> list[Any]:
    return [n for n in _tagged(mat, slot) if n.label == label]


def _rebuild_base_color(mat: bpy.types.Material, bsdf: Any) -> None:
    """Base-colour texture, optionally multiplied by an AO map or the R channel of an ORM map."""
    nt = mat.node_tree
    for node in _tagged_by_label(mat, "ao", "forge:ao-multiply"):
        nt.nodes.remove(node)
    colour_tex = next(iter(_tagged_by_label(mat, "base_color", "forge:base_color")), None)
    ao_source = None
    ao_tex = next(iter(_tagged_by_label(mat, "ao", "forge:ao")), None)
    orm_split = next(iter(_tagged_by_label(mat, "orm", "forge:orm-split")), None)
    if ao_tex is not None:
        ao_source = ao_tex.outputs["Color"]
    elif orm_split is not None:
        ao_source = orm_split.outputs["Red"]
    base = colour_tex.outputs["Color"] if colour_tex is not None else None
    if ao_source is not None:
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type, mix.blend_type = "RGBA", "MULTIPLY"
        mix.label = "forge:ao-multiply"
        mix[TAG] = "ao"
        mix.location = (-50, 250)
        sock(mix.inputs, "Factor_Float").default_value = 1.0
        if base is not None:
            nt.links.new(base, sock(mix.inputs, "A_Color"))
        else:
            sock(mix.inputs, "A_Color").default_value = bsdf.inputs["Base Color"].default_value
        nt.links.new(ao_source, sock(mix.inputs, "B_Color"))
        nt.links.new(sock(mix.outputs, "Result_Color"), bsdf.inputs["Base Color"])
    elif base is not None:
        nt.links.new(base, bsdf.inputs["Base Color"])


# --- facts about a material ------------------------------------------------------------------

_BSDF_FIELDS = (
    ("base_color", "Base Color"),
    ("metallic", "Metallic"),
    ("roughness", "Roughness"),
    ("ior", "IOR"),
    ("alpha", "Alpha"),
    ("emission_color", "Emission Color"),
    ("emission_strength", "Emission Strength"),
    ("subsurface_weight", "Subsurface Weight"),
    ("transmission_weight", "Transmission Weight"),
)


def _socket_value(socket: Any) -> Any:
    value = socket.default_value
    try:
        return [round(float(v), 5) for v in value]
    except TypeError:
        return round(float(value), 5)


def _consumers(node: Any) -> list[str]:
    """Names of the Principled/Output inputs a texture node ends up driving (through helpers)."""
    found: list[str] = []
    seen: set[str] = set()
    stack = [node]
    while stack:
        current = stack.pop()
        if current.name in seen:
            continue
        seen.add(current.name)
        for output in current.outputs:
            for link in output.links:
                target = link.to_node
                if target.bl_idname in ("ShaderNodeBsdfPrincipled", "ShaderNodeOutputMaterial"):
                    found.append(link.to_socket.name)
                else:
                    stack.append(target)
    return sorted(set(found))


def describe_material(mat: bpy.types.Material) -> dict[str, Any]:
    """Facts only (no judgement): values, texture files, colour spaces, sizes, link targets."""
    info: dict[str, Any] = {
        "name": mat.name,
        "users": mat.users - int(mat.use_fake_user),  # real users only, not the keep-alive flag
        "uses_nodes": nodes_enabled(mat),
        "shader_nodes": [],
        "principled": None,
        "textures": [],
        "blend_method": getattr(mat, "blend_method", None),
    }
    if not info["uses_nodes"]:
        return info
    nodes = mat.node_tree.nodes
    info["shader_nodes"] = sorted(
        {
            n.bl_idname
            for n in nodes
            if n.type.startswith("BSDF")
            or n.type in ("EMISSION", "SUBSURFACE_SCATTERING", "VOLUME_ABSORPTION")
        }
    )
    bsdfs = [n for n in nodes if n.bl_idname == "ShaderNodeBsdfPrincipled"]
    if bsdfs:
        bsdf = bsdfs[0]
        values: dict[str, Any] = {}
        for key, socket_name in _BSDF_FIELDS:
            sock = bsdf.inputs.get(socket_name)
            if sock is not None:
                values[key] = _socket_value(sock)
                values[key + "_linked"] = sock.is_linked
        values["normal_linked"] = bsdf.inputs["Normal"].is_linked
        info["principled"] = values
    for node in nodes:
        if node.bl_idname != "ShaderNodeTexImage":
            continue
        image = node.image
        entry: dict[str, Any] = {
            "node": node.name,
            "slot": node.get(TAG),
            "linked_to": _consumers(node),
            "has_image": image is not None,
            "output_connected": any(o.is_linked for o in node.outputs),
        }
        if image is not None:
            path = bpy.path.abspath(image.filepath) if image.filepath else ""
            width, height = (int(image.size[0]), int(image.size[1]))
            entry.update(
                {
                    "image": image.name,
                    "path": os.path.abspath(path) if path else None,
                    "file_exists": bool(path) and os.path.isfile(path),
                    "packed": image.packed_file is not None,
                    "generated": image.source == "GENERATED",
                    "color_space": image.colorspace_settings.name,
                    "size_px": [width, height],
                    "power_of_two": is_power_of_two(width) and is_power_of_two(height),
                    "format": image.file_format,
                }
            )
        info["textures"].append(entry)
    return info


# --- preloading and fingerprints -------------------------------------------------------------


def preload_images(
    textures: dict[str, str], spaces: dict[str, str], max_px: int | None
) -> list[bpy.types.Image]:
    """Load every texture first; on any failure drop the images this call created and re-raise."""
    before = set(bpy.data.images.keys())
    loaded: list[bpy.types.Image] = []
    try:
        for slot, path in textures.items():
            loaded.append(load_image(path, spaces[slot], max_px))
    except BaseException:
        for name in set(bpy.data.images.keys()) - before:
            image = bpy.data.images.get(name)
            if image is not None and image.users == 0:
                bpy.data.images.remove(image)
        raise
    return loaded


# Layout and bookkeeping properties say nothing about what a node computes.
_SKIP_PROPS = frozenset(
    {"name", "label", "location", "width", "height", "dimensions", "select", "parent", "hide",
     "show_options", "show_preview", "show_texture", "width_hidden", "use_custom_color", "color"}
)  # fmt: skip


def _plain(value: Any) -> Any:
    if isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float):
        return round(value, 5)
    if isinstance(value, (set, frozenset)):  # enum-flag properties
        return sorted(value)
    try:
        return [round(float(v), 5) for v in value]
    except (TypeError, ValueError):
        return str(value)


def node_state(node: Any) -> dict[str, Any]:
    state: dict[str, Any] = {"type": node.bl_idname}
    for prop in node.bl_rna.properties:
        pid = prop.identifier
        if pid in _SKIP_PROPS or prop.is_readonly or pid.startswith("bl_"):
            continue
        if prop.type in ("BOOLEAN", "INT", "FLOAT", "ENUM", "STRING"):
            state[pid] = _plain(getattr(node, pid))
    ramp = getattr(node, "color_ramp", None)
    if ramp is not None:
        state["ramp"] = {
            "interpolation": ramp.interpolation,
            "stops": [[round(e.position, 5), _plain(e.color)] for e in ramp.elements],
        }
    image = getattr(node, "image", None)
    if image is not None:
        state["image"] = [os.path.basename(image.filepath), image.colorspace_settings.name]
    state["inputs"] = {
        sock.identifier: _plain(sock.default_value)
        for sock in node.inputs
        if hasattr(sock, "default_value")  # linked sockets too: the value returns if the link goes
    }
    return state


def fingerprint(mat: bpy.types.Material) -> str:
    """Hash of the node graph (what each node computes and how they connect), not its layout.

    Equal fingerprints mean equal graphs, which is how seed determinism is verified without
    rendering. The value is only comparable within one Blender build.
    """
    if mat.node_tree is None:
        return ""
    nodes = {n.name: node_state(n) for n in mat.node_tree.nodes}
    links = sorted(
        [lk.from_node.name, lk.from_socket.identifier, lk.to_node.name, lk.to_socket.identifier]
        for lk in mat.node_tree.links
    )
    blob = json.dumps({"nodes": nodes, "links": links}, sort_keys=True, default=str)
    return hashlib.sha256(blob.encode()).hexdigest()[:16]
