"""Material graph export/import: the Blender half of the material library.

A library material is plain JSON (nodes, properties, unlinked input values, links) plus texture
files. Import treats that JSON as untrusted: only node types on ``ALLOWED_NODES`` are created
(so no script/OSL nodes, node groups or anything that can reach files or run code), property
values are type-checked, counts are capped, and texture file names must be bare file names that
resolve inside the directory the server provides.
"""

from __future__ import annotations

import hashlib
import os
import re
import shutil
from typing import Any

import bpy

from blender_runtime.commands._matutil import (
    TAG,
    describe_material,
    fingerprint,
    get_material,
    image_extensions,
    load_image,
    new_material,
    node_state,
    sock,
)
from blender_runtime.registry import (
    CommandContext,
    CommandError,
    InvalidParams,
    S,
    TextureNotFound,
    UnsupportedFeature,
    check_path,
    command,
)

FORMAT_VERSION = 1
MAX_NODES = 400
MAX_LINKS = 2000
SAFE_FILENAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")

ALLOWED_NODES = frozenset(
    {
        "ShaderNodeOutputMaterial", "ShaderNodeBsdfPrincipled", "ShaderNodeEmission",
        "ShaderNodeMixShader", "ShaderNodeBsdfGlass", "ShaderNodeBsdfDiffuse",
        "ShaderNodeTexImage", "ShaderNodeTexNoise", "ShaderNodeTexVoronoi", "ShaderNodeTexWave",
        "ShaderNodeTexBrick", "ShaderNodeTexChecker", "ShaderNodeTexGradient",
        "ShaderNodeTexCoord", "ShaderNodeUVMap", "ShaderNodeMapping", "ShaderNodeBump",
        "ShaderNodeNormalMap", "ShaderNodeDisplacement", "ShaderNodeValToRGB", "ShaderNodeMath",
        "ShaderNodeVectorMath", "ShaderNodeMapRange", "ShaderNodeClamp", "ShaderNodeMix",
        "ShaderNodeSeparateColor", "ShaderNodeCombineColor", "ShaderNodeSeparateXYZ",
        "ShaderNodeCombineXYZ", "ShaderNodeInvert", "ShaderNodeRGB", "ShaderNodeValue",
        "ShaderNodeGamma", "ShaderNodeHueSaturation", "ShaderNodeBrightContrast",
    }
)  # fmt: skip
MATERIAL_SETTINGS = ("blend_method", "metallic", "roughness")


def _sha256(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def _safe_name(base: str, taken: set[str]) -> str:
    stem, ext = os.path.splitext(os.path.basename(base))
    stem = re.sub(r"[^A-Za-z0-9._-]+", "_", stem).strip("._-") or "texture"
    ext = ext.lower() if ext.lower() in image_extensions() else ".png"
    name, counter = stem + ext, 1
    while name in taken:
        counter += 1
        name = "%s_%d%s" % (stem, counter, ext)
    taken.add(name)
    return name


def _export_image(image: bpy.types.Image, directory: str, taken: set[str]) -> dict[str, Any]:
    """Put one image in ``directory`` (copy the file, or write a PNG for packed/generated ones)."""
    source_path = bpy.path.abspath(image.filepath) if image.filepath else ""
    if image.source == "FILE" and image.packed_file is None and os.path.isfile(source_path):
        filename = _safe_name(source_path, taken)
        shutil.copyfile(source_path, os.path.join(directory, filename))
        origin = "file"
    else:
        filename = _safe_name(image.name + ".png", taken)
        clone = image.copy()
        try:
            clone.filepath_raw = os.path.join(directory, filename)
            clone.file_format = "PNG"
            clone.save()
        finally:
            bpy.data.images.remove(clone)
        origin = "packed" if image.packed_file is not None else "generated"
    return {
        "filename": filename,
        "sha256": _sha256(os.path.join(directory, filename)),
        "color_space": image.colorspace_settings.name,
        "size_px": [int(image.size[0]), int(image.size[1])],
        "origin": origin,
    }


@command(
    "materials.export_graph",
    {
        "material": S.str(required=True, max_len=63),
        "textures_dir": S.str(required=True),
    },
)  # fmt: skip
def export_graph(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    mat = get_material(params["material"])
    if mat.node_tree is None:
        raise CommandError("material '%s' has no node tree to export" % mat.name)
    nodes = list(mat.node_tree.nodes)
    if len(nodes) > MAX_NODES:
        raise CommandError(
            "material '%s' has %d nodes; the library accepts at most %d"
            % (mat.name, len(nodes), MAX_NODES)
        )
    banned = sorted({n.bl_idname for n in nodes} - ALLOWED_NODES)
    if banned:
        raise UnsupportedFeature(
            "material '%s' uses node types the library cannot store: %s"
            % (mat.name, ", ".join(banned)),
            {"node_types": banned, "allowed": sorted(ALLOWED_NODES)},
        )
    directory = check_path(params["textures_dir"])
    os.makedirs(directory, exist_ok=True)
    taken: set[str] = set(os.listdir(directory))
    exported: dict[str, dict[str, Any]] = {}  # image name -> texture record (a file is stored once)
    entries: list[dict[str, Any]] = []
    for index, node in enumerate(nodes):
        ctx.check_cancelled()
        ctx.progress(index / max(len(nodes), 1), "exporting %s" % node.name)
        state = node_state(node)
        state.pop("image", None)
        entry: dict[str, Any] = {
            "name": node.name,
            "label": node.label,
            "location": [round(node.location[0], 1), round(node.location[1], 1)],
            "slot": node.get(TAG),
            "state": state,
        }
        image = getattr(node, "image", None)
        if image is not None:
            if image.name not in exported:
                exported[image.name] = _export_image(image, directory, taken)
            entry["texture"] = exported[image.name]["filename"]
        entries.append(entry)
    links = [
        [lk.from_node.name, lk.from_socket.identifier, lk.to_node.name, lk.to_socket.identifier]
        for lk in mat.node_tree.links
        if lk.is_valid
    ]
    settings: dict[str, Any] = {"diffuse_color": [round(v, 5) for v in mat.diffuse_color]}
    for key in MATERIAL_SETTINGS:
        if hasattr(mat, key):
            value = getattr(mat, key)
            settings[key] = round(value, 5) if isinstance(value, float) else value
    return {
        "format_version": FORMAT_VERSION,
        "blender_version": bpy.app.version_string,
        "name": mat.name,
        "settings": settings,
        "nodes": entries,
        "links": links,
        "textures": list(exported.values()),
        "fingerprint": fingerprint(mat),
    }


# --- import ----------------------------------------------------------------------------------


def _bad(message: str, **details: Any) -> InvalidParams:
    return InvalidParams("invalid material library data: " + message, details or None)


def _check_spec(spec: dict[str, Any]) -> None:
    if spec.get("format_version") != FORMAT_VERSION:
        raise UnsupportedFeature(
            "library format_version %r is not supported (this build reads %d)"
            % (spec.get("format_version"), FORMAT_VERSION),
            {"supported": [FORMAT_VERSION]},
        )
    nodes, links = spec.get("nodes"), spec.get("links")
    if not isinstance(nodes, list) or not isinstance(links, list):
        raise _bad("'nodes' and 'links' must be lists")
    if len(nodes) > MAX_NODES or len(links) > MAX_LINKS:
        raise _bad("too many nodes or links", nodes=len(nodes), links=len(links))
    seen: set[str] = set()
    for entry in nodes:
        if not isinstance(entry, dict) or not isinstance(entry.get("state"), dict):
            raise _bad("every node needs a 'state' object")
        name, kind = entry.get("name"), entry["state"].get("type")
        if not isinstance(name, str) or not name or len(name) > 63 or name in seen:
            raise _bad("node names must be unique non-empty strings of up to 63 characters")
        seen.add(name)
        if kind not in ALLOWED_NODES:
            raise UnsupportedFeature(
                "node type %r is not allowed in library materials" % (kind,),
                {"node": name, "allowed": sorted(ALLOWED_NODES)},
            )
    for link in links:
        if not (
            isinstance(link, list) and len(link) == 4 and all(isinstance(x, str) for x in link)
        ):
            raise _bad("every link must be [from_node, from_socket, to_node, to_socket]")
        if link[0] not in seen or link[2] not in seen:
            raise _bad("link refers to an unknown node", link=link)


def _set_property(node: Any, key: str, value: Any, problems: list[str]) -> None:
    prop = node.bl_rna.properties.get(key)
    if (
        prop is None
        or prop.is_readonly
        or prop.type not in ("BOOLEAN", "INT", "FLOAT", "ENUM", "STRING")
    ):
        problems.append("%s.%s ignored (unknown or read-only on this build)" % (node.name, key))
        return
    try:
        if prop.type == "ENUM" and prop.is_enum_flag:
            value = set(value)
        elif prop.type == "ENUM":
            if value not in {item.identifier for item in prop.enum_items}:
                raise ValueError("not one of the enum items")
        elif prop.type == "STRING" and not isinstance(value, str):
            raise ValueError("expected text")
        setattr(node, key, value)
    except (TypeError, ValueError, AttributeError) as exc:
        problems.append("%s.%s ignored (%s)" % (node.name, key, exc))


def _texture_path(directory: str, filename: Any) -> str:
    if not isinstance(filename, str) or not SAFE_FILENAME.match(filename):
        raise _bad(
            "texture file names must be plain names (letters, digits, . _ -)", filename=filename
        )
    path = os.path.realpath(os.path.join(directory, filename))
    if os.path.dirname(path) != os.path.realpath(directory):
        raise _bad("texture path escapes its directory", filename=filename)
    return path


@command(
    "materials.import_graph",
    {
        "spec": S.dict(required=True),
        "textures_dir": S.str(required=True),
        "name": S.str(required=True, max_len=63),
        "overwrite": S.bool(default=False),
        "max_texture_px": S.int(default=None, minimum=16),
    },
    mutating=True,
)  # fmt: skip
def import_graph(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    spec = params["spec"]
    _check_spec(spec)
    directory = check_path(params["textures_dir"])
    records = {t["filename"]: t for t in spec.get("textures", []) if isinstance(t, dict)}
    # Load every texture first: a bad file must fail before the material is created or cleared.
    loaded: dict[str, bpy.types.Image] = {}
    before = set(bpy.data.images.keys())
    try:
        for filename, record in records.items():
            space = record.get("color_space")
            if space not in ("sRGB", "Non-Color"):
                raise _bad("texture colour space must be 'sRGB' or 'Non-Color'", filename=filename)
            path = _texture_path(directory, filename)
            if not os.path.isfile(path):
                raise TextureNotFound("library texture is missing: %s" % filename, {"path": path})
            loaded[filename] = load_image(path, space, params["max_texture_px"])
    except BaseException:
        for key in set(bpy.data.images.keys()) - before:
            image = bpy.data.images.get(key)
            if image is not None and image.users == 0:
                bpy.data.images.remove(image)
        raise

    mat, replaced = new_material(params["name"], params["overwrite"])
    problems: list[str] = []
    try:
        nt = mat.node_tree
        made: dict[str, Any] = {}
        for index, entry in enumerate(spec["nodes"]):
            ctx.check_cancelled()
            ctx.progress(index / max(len(spec["nodes"]), 1), "building %s" % entry["name"])
            state = entry["state"]
            node = nt.nodes.new(state["type"])
            node.name = entry["name"]
            node.label = entry.get("label") or ""
            loc = entry.get("location")
            if isinstance(loc, list) and len(loc) == 2:
                node.location = (float(loc[0]), float(loc[1]))
            if isinstance(entry.get("slot"), str):
                node[TAG] = entry["slot"]
            made[entry["name"]] = node
            for key, value in state.items():
                if key not in ("type", "inputs", "ramp"):
                    _set_property(node, key, value, problems)
        for entry in spec["nodes"]:  # second pass: sockets depend on properties like data_type
            node, state = made[entry["name"]], entry["state"]
            ramp = state.get("ramp")
            if ramp and getattr(node, "color_ramp", None) is not None:
                stops = ramp.get("stops", [])
                while len(node.color_ramp.elements) < len(stops):
                    node.color_ramp.elements.new(0.5)
                for element, (pos, color) in zip(node.color_ramp.elements, stops, strict=False):
                    element.position, element.color = pos, color
            for identifier, value in (state.get("inputs") or {}).items():
                socket = next((s for s in node.inputs if s.identifier == identifier), None)
                if socket is None or not hasattr(socket, "default_value"):
                    problems.append("%s input %s ignored" % (entry["name"], identifier))
                    continue
                try:
                    socket.default_value = value
                except (TypeError, ValueError) as exc:
                    problems.append("%s input %s ignored (%s)" % (entry["name"], identifier, exc))
            if entry.get("texture") is not None:
                image = loaded.get(entry["texture"])
                if image is None:
                    raise _bad(
                        "node refers to a texture the library does not list", node=entry["name"]
                    )
                node.image = image
        for from_node, from_id, to_node, to_id in spec["links"]:
            try:
                nt.links.new(
                    sock(made[from_node].outputs, from_id), sock(made[to_node].inputs, to_id)
                )
            except CommandError:
                problems.append(
                    "link %s.%s -> %s.%s skipped" % (from_node, from_id, to_node, to_id)
                )
        settings = spec.get("settings") or {}
        for key in MATERIAL_SETTINGS:
            if key in settings and hasattr(mat, key):
                try:
                    setattr(mat, key, settings[key])
                except (TypeError, ValueError):
                    problems.append("material setting %s ignored" % key)
        color = settings.get("diffuse_color")
        if isinstance(color, list) and len(color) == 4:
            mat.diffuse_color = color
    except BaseException:
        if not replaced:
            bpy.data.materials.remove(mat)
        for image in loaded.values():
            if image.users == 0:
                bpy.data.images.remove(image)
        raise
    for problem in problems[:20]:
        ctx.warn(problem)
    if len(problems) > 20:
        ctx.warn("%d more import problems not shown" % (len(problems) - 20))
    info = describe_material(mat)
    info["fingerprint"] = fingerprint(mat)
    expected = spec.get("fingerprint")
    return {
        "material": info,
        "replaced": replaced,
        "fingerprint_matches_saved": bool(expected) and expected == info["fingerprint"],
        "problems": len(problems),
    }
