"""Material commands run directly in a bpy process, checked against the node graph itself.

These tests look at what ended up in Blender (colour spaces on the image datablocks, which socket
each texture drives, the nodes inserted for a DirectX normal map) rather than at what a tool
reported, so they fail when the graph is wrong even if the report looks right. They need the
``bpy`` module; test_material_tools.py covers the same features through the tool layer.
"""

from __future__ import annotations

import hashlib
import json
import os
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

bpy = pytest.importorskip("bpy")

import blender_runtime.commands  # noqa: E402,F401  (registers every command)
from blender_runtime.commands import _presets  # noqa: E402
from blender_runtime.commands import materials as material_commands  # noqa: E402
from blender_runtime.commands._common import enable_nodes  # noqa: E402
from blender_runtime.commands.matgraph import ALLOWED_NODES  # noqa: E402
from blender_runtime.registry import (  # noqa: E402
    CommandContext,
    CommandError,
    InvalidParams,
    LimitExceeded,
    MaterialNotFound,
    TextureNotFound,
    UnsupportedFeature,
    UnsupportedFormat,
    dispatch,
)
from tests.helpers import png_size, write_png  # noqa: E402

pytestmark = pytest.mark.blender

SLOT_SPACE = {
    "base_color": "sRGB",
    "emission": "sRGB",
    "roughness": "Non-Color",
    "metallic": "Non-Color",
    "normal": "Non-Color",
    "height": "Non-Color",
    "ao": "Non-Color",
    "alpha": "Non-Color",
    "orm": "Non-Color",
}


@pytest.fixture(autouse=True)
def empty_scene() -> Iterator[None]:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    yield


def run(command: str, **params: Any) -> dict[str, Any]:
    return dispatch(command, params, CommandContext())["data"]


def run_with_warnings(command: str, **params: Any) -> tuple[dict[str, Any], list[str]]:
    ctx = CommandContext()
    out = dispatch(command, params, ctx)
    return out["data"], ctx.warnings


def textures(tmp_path: Path, *slots: str, size: tuple[int, int] = (64, 32)) -> dict[str, str]:
    return {s: str(write_png(tmp_path / f"{s}.png", *size)) for s in slots}


def state() -> tuple[set[str], set[str]]:
    return set(bpy.data.materials.keys()), set(bpy.data.images.keys())


def nodes_labelled(mat_name: str, label: str) -> list[Any]:
    return [n for n in bpy.data.materials[mat_name].node_tree.nodes if n.label == label]


def principled(mat_name: str) -> Any:
    return next(
        n
        for n in bpy.data.materials[mat_name].node_tree.nodes
        if n.bl_idname == "ShaderNodeBsdfPrincipled"
    )


def drivers(mat: dict[str, Any]) -> dict[str, list[str]]:
    return {t["slot"]: t["linked_to"] for t in mat["textures"]}


def cube(name: str = "Box", location: tuple[float, float, float] = (0, 0, 0)) -> None:
    run(
        "modeling.create_primitive",
        primitive="cube",
        name=name,
        dimensions=[1, 1, 1],
        location=list(location),
    )


# --- PBR creation -----------------------------------------------------------------------------


def test_every_slot_gets_the_colour_space_its_data_needs(tmp_path: Path) -> None:
    files = textures(tmp_path, *SLOT_SPACE)
    data = run("materials.create_pbr", name="Crate", textures=files)
    found = {t["slot"]: t["color_space"] for t in data["material"]["textures"]}
    assert found == SLOT_SPACE
    for node in bpy.data.materials["Crate"].node_tree.nodes:
        if node.bl_idname == "ShaderNodeTexImage":
            slot = node["forge_slot"]
            assert node.image.colorspace_settings.name == SLOT_SPACE[slot]
            if SLOT_SPACE[slot] == "Non-Color":
                assert node.image.alpha_mode == "CHANNEL_PACKED"  # data must not be premultiplied


def test_textures_drive_the_expected_sockets(tmp_path: Path) -> None:
    files = textures(tmp_path, "base_color", "roughness", "metallic", "normal", "emission", "alpha")
    data = run("materials.create_pbr", name="Crate", textures=files)
    assert drivers(data["material"]) == {
        "base_color": ["Base Color"],
        "roughness": ["Roughness"],
        "metallic": ["Metallic"],
        "normal": ["Normal"],
        "emission": ["Emission Color"],
        "alpha": ["Alpha"],
    }
    bsdf = principled("Crate")
    for name in ("Base Color", "Roughness", "Metallic", "Normal", "Emission Color", "Alpha"):
        assert bsdf.inputs[name].is_linked, name


def test_values_are_stored_as_linear_colour_with_the_requested_alpha_mode() -> None:
    data = run(
        "materials.create_pbr",
        name="Plain",
        base_color=[0.5, 0.5, 0.5, 0.75],
        metallic=0.25,
        roughness=0.6,
        ior=1.33,
        alpha_mode="hashed",
        emission_color=[1.0, 0.0, 0.0],
        emission_strength=4.0,
        subsurface=0.2,
    )
    p = data["material"]["principled"]
    assert p["base_color"][:3] == pytest.approx([0.21404] * 3, abs=1e-4)  # sRGB 0.5 -> linear
    assert p["base_color"][3] == pytest.approx(0.75)
    assert (p["metallic"], p["roughness"], p["ior"]) == (0.25, 0.6, pytest.approx(1.33))
    assert p["emission_color"][:3] == pytest.approx([1.0, 0.0, 0.0], abs=1e-6)
    assert p["emission_strength"] == 4.0 and p["subsurface_weight"] == pytest.approx(0.2)
    assert data["material"]["blend_method"] == "HASHED"


def test_directx_normal_maps_get_their_green_channel_flipped(tmp_path: Path) -> None:
    files = textures(tmp_path, "normal")
    run("materials.create_pbr", name="GL", textures=files, normal_convention="opengl")
    run("materials.create_pbr", name="DX", textures=files, normal_convention="directx")
    assert nodes_labelled("GL", "forge:dx-flip-green") == []
    flips = nodes_labelled("DX", "forge:dx-flip-green")
    assert len(flips) == 1 and flips[0].operation == "SUBTRACT"
    assert flips[0].inputs[0].default_value == 1.0  # 1 - green
    # The flipped channel, not the raw one, must reach the Normal Map node.
    nmap = nodes_labelled("DX", "forge:normal-map")[0]
    assert nmap.inputs["Color"].links[0].from_node.label == "forge:dx-join"


def test_orm_map_feeds_roughness_metallic_and_occlusion(tmp_path: Path) -> None:
    files = textures(tmp_path, "base_color", "orm")
    data = run("materials.create_pbr", name="Packed", textures=files)
    assert sorted(drivers(data["material"])["orm"]) == ["Base Color", "Metallic", "Roughness"]
    split = nodes_labelled("Packed", "forge:orm-split")[0]
    bsdf = principled("Packed")
    assert bsdf.inputs["Roughness"].links[0].from_socket == split.outputs["Green"]
    assert bsdf.inputs["Metallic"].links[0].from_socket == split.outputs["Blue"]
    multiply = nodes_labelled("Packed", "forge:ao-multiply")[0]
    assert multiply.blend_type == "MULTIPLY"  # base colour x R channel (occlusion)
    assert bsdf.inputs["Base Color"].links[0].from_node == multiply


def test_height_as_bump_or_displacement(tmp_path: Path) -> None:
    files = textures(tmp_path, "height")
    run("materials.create_pbr", name="Bumpy", textures=files, height_mode="bump")
    run("materials.create_pbr", name="Moved", textures=files, height_mode="displacement")
    assert principled("Bumpy").inputs["Normal"].is_linked
    assert nodes_labelled("Bumpy", "forge:bump")
    moved = bpy.data.materials["Moved"].node_tree
    out = next(n for n in moved.nodes if n.bl_idname == "ShaderNodeOutputMaterial")
    assert (
        out.inputs["Displacement"].is_linked and not principled("Moved").inputs["Normal"].is_linked
    )


def test_tiling_adds_a_mapping_node_only_when_needed(tmp_path: Path) -> None:
    files = textures(tmp_path, "base_color")
    run("materials.create_pbr", name="Once", textures=files)
    run("materials.create_pbr", name="Tiled", textures=files, tiling=[4.0, 2.0])
    assert nodes_labelled("Once", "forge:tiling:base_color") == []
    (mapping,) = nodes_labelled("Tiled", "forge:tiling:base_color")
    assert tuple(mapping.inputs["Scale"].default_value) == (4.0, 2.0, 1.0)


def test_reassigning_a_slot_replaces_the_previous_texture(tmp_path: Path) -> None:
    first = write_png(tmp_path / "a.png", 16, 16)
    second = write_png(tmp_path / "b.png", 32, 32)
    run("materials.create_pbr", name="Swap", textures={"roughness": str(first)})
    data = run("materials.assign_texture", material="Swap", slot="roughness", path=str(second))
    rough = [t for t in data["material"]["textures"] if t["slot"] == "roughness"]
    assert len(rough) == 1 and rough[0]["size_px"] == [32, 32]
    assert principled("Swap").inputs["Roughness"].links[0].from_node.image.size[0] == 32


def test_overriding_the_colour_space_warns(tmp_path: Path) -> None:
    run("materials.create_pbr", name="Odd")
    path = str(write_png(tmp_path / "r.png", 8, 8))
    data, warnings = run_with_warnings(
        "materials.assign_texture", material="Odd", slot="roughness", path=path, color_space="srgb"
    )
    assert data["wired"]["color_space"] == "sRGB"
    assert any("normally uses Non-Color" in w for w in warnings)


def test_inverted_glossiness_map_gets_an_invert_node(tmp_path: Path) -> None:
    run("materials.create_pbr", name="Gloss")
    path = str(write_png(tmp_path / "g.png", 8, 8))
    run("materials.assign_texture", material="Gloss", slot="roughness", path=path, invert=True)
    (inv,) = nodes_labelled("Gloss", "forge:invert:roughness")
    assert principled("Gloss").inputs["Roughness"].links[0].from_node == inv


def test_assign_texture_needs_a_principled_material(tmp_path: Path) -> None:
    mat = bpy.data.materials.new("Plain")
    enable_nodes(mat)
    mat.node_tree.nodes.remove(next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"))
    with pytest.raises(CommandError, match="no Principled BSDF"):
        run(
            "materials.assign_texture",
            material="Plain",
            slot="base_color",
            path=str(write_png(tmp_path / "t.png", 8, 8)),
        )


# --- failures must not leave anything behind -----------------------------------------------------


def test_a_bad_texture_creates_nothing(tmp_path: Path) -> None:
    good = write_png(tmp_path / "good.png", 16, 16)
    big = write_png(tmp_path / "big.png", 200, 100)
    odd = tmp_path / "odd.xyz"
    odd.write_text("not an image")
    cases: list[tuple[dict[str, str], dict[str, Any], type[Exception]]] = [
        ({"base_color": str(good), "normal": str(tmp_path / "gone.png")}, {}, TextureNotFound),
        ({"base_color": str(good), "roughness": str(odd)}, {}, UnsupportedFormat),
        ({"base_color": str(good), "height": str(big)}, {"max_texture_px": 128}, LimitExceeded),
    ]
    before = state()
    for files, extra, error in cases:
        with pytest.raises(error):
            run("materials.create_pbr", name="Ghost", textures=files, **extra)
        assert state() == before, f"{error.__name__} left datablocks behind"


def test_a_failed_overwrite_keeps_the_original_material(tmp_path: Path) -> None:
    run("materials.create_pbr", name="Keep", base_color=[1, 0, 0], roughness=0.1)
    fingerprint = run("materials.inspect", materials=["Keep"])["materials"][0]["fingerprint"]
    with pytest.raises(TextureNotFound):
        run(
            "materials.create_pbr",
            name="Keep",
            overwrite=True,
            textures={"normal": str(tmp_path / "nope.png")},
        )
    after = run("materials.inspect", materials=["Keep"])["materials"][0]
    assert after["fingerprint"] == fingerprint and after["principled"]["roughness"] == 0.1


def test_existing_names_need_overwrite_and_keep_their_users() -> None:
    cube()
    run("materials.create_pbr", name="Paint", base_color=[1, 0, 0])
    run("materials.apply", objects=["Box"], material="Paint")
    with pytest.raises(CommandError, match="already exists"):
        run("materials.create_pbr", name="Paint")
    data = run("materials.create_pbr", name="Paint", overwrite=True, base_color=[0, 0, 1])
    assert data["replaced"] is True
    assert bpy.data.objects["Box"].material_slots[0].material is bpy.data.materials["Paint"]
    assert data["material"]["principled"]["base_color"][2] == pytest.approx(1.0)


def test_unknown_material_suggests_close_names() -> None:
    run("materials.create_pbr", name="Brushed")
    with pytest.raises(MaterialNotFound) as caught:
        run("materials.inspect", materials=["Brushd"])
    assert "Brushed" in caught.value.data["did_you_mean"]


# --- procedural presets -------------------------------------------------------------------------

PRESETS = sorted(_presets.BUILDERS)


@pytest.mark.parametrize("preset", PRESETS)
def test_every_preset_builds_a_connected_library_safe_graph(preset: str, tmp_path: Path) -> None:
    data = run("materials.create_procedural", name="P", preset=preset, seed=5)
    tree = bpy.data.materials["P"].node_tree
    assert {n.bl_idname for n in tree.nodes} <= ALLOWED_NODES  # must be storable in the library
    out = next(n for n in tree.nodes if n.bl_idname == "ShaderNodeOutputMaterial")
    assert out.inputs["Surface"].is_linked
    dangling = [
        n.name
        for n in tree.nodes
        if n.outputs
        and not any(o.is_linked for o in n.outputs)
        and n.bl_idname != "ShaderNodeOutputMaterial"
    ]
    assert dangling == [], f"{preset} has nodes that feed nothing: {dangling}"
    assert data["parameters"]["seed"] == 5 and data["note"]
    # The graph must survive a library round trip unchanged.
    graph = run("materials.export_graph", material="P", textures_dir=str(tmp_path / "t"))
    bpy.data.materials.remove(bpy.data.materials["P"])
    again = run(
        "materials.import_graph",
        spec=json.loads(json.dumps(graph)),
        textures_dir=str(tmp_path / "t"),
        name="P",
    )
    assert again["material"]["fingerprint"] == data["material"]["fingerprint"]
    assert again["problems"] == 0


def test_presets_are_all_different_graphs() -> None:
    prints = {
        p: run("materials.create_procedural", name=f"M_{p}", preset=p)["material"]["fingerprint"]
        for p in PRESETS
    }
    assert len(set(prints.values())) == len(PRESETS)


def test_same_seed_same_graph_different_seed_different_graph() -> None:
    def make(name: str, seed: int, **kw: Any) -> str:
        return run("materials.create_procedural", name=name, preset="wood", seed=seed, **kw)[
            "material"
        ]["fingerprint"]

    a, b, c = make("A", 4), make("B", 4), make("C", 5)
    assert a == b and a != c
    assert make("D", 4, wear=0.9) != a  # parameters change the graph too
    assert make("E", 4, color=[0.1, 0.2, 0.3]) != a


def test_coordinates_choose_the_texture_space() -> None:
    for coords, socket in (("object", "Object"), ("uv", "UV"), ("generated", "Generated")):
        run("materials.create_procedural", name=f"C_{coords}", preset="stone", coordinates=coords)
        tree = bpy.data.materials[f"C_{coords}"].node_tree
        coord = next(n for n in tree.nodes if n.bl_idname == "ShaderNodeTexCoord")
        assert [lk.from_socket.name for lk in coord.outputs[socket].links], coords


def test_glass_is_transmissive_and_blended() -> None:
    data = run("materials.create_procedural", name="Glass", preset="glass")
    p = data["material"]["principled"]
    assert p["transmission_weight"] == 1.0 and p["ior"] == pytest.approx(1.45)
    assert data["material"]["blend_method"] == "BLEND"


def test_emissive_preset_glows_through_a_pattern() -> None:
    data = run("materials.create_procedural", name="Panel", preset="scifi_panel")
    p = data["material"]["principled"]
    assert p["emission_color_linked"] and p["emission_strength"] == 3.0


# --- apply --------------------------------------------------------------------------------------


def slots(obj: str) -> list[tuple[str | None, int]]:
    mesh = bpy.data.objects[obj].data
    counts = [0] * len(mesh.materials)
    for poly in mesh.polygons:
        if poly.material_index < len(counts):  # an object without slots keeps index 0 on its faces
            counts[poly.material_index] += 1
    return [(m.name if m else None, counts[i]) for i, m in enumerate(mesh.materials)]


def test_apply_modes_and_face_counts() -> None:
    cube()
    for name in ("Red", "Blue", "Green"):
        run("materials.create_pbr", name=name)
    run("materials.apply", objects=["Box"], material="Red")
    assert slots("Box") == [("Red", 6)]
    run("materials.apply", objects=["Box"], material="Blue", mode="append")
    assert slots("Box") == [("Red", 6), ("Blue", 0)]
    run("materials.apply", objects=["Box"], material="Green", mode="slot", slot_index=1)
    assert slots("Box") == [("Red", 6), ("Green", 0)]
    data = run(
        "materials.apply",
        objects=["Box"],
        material="Blue",
        mode="faces",
        selector={"normal": [0, 0, 1], "tolerance_deg": 10.0},
    )
    assert slots("Box") == [("Red", 5), ("Green", 0), ("Blue", 1)]
    assert data["results"][0]["faces_assigned"] == 1
    # Applying to the same faces again must reuse the slot, not add another.
    run(
        "materials.apply",
        objects=["Box"],
        material="Blue",
        mode="faces",
        selector={"normal": [0, 0, -1]},
    )
    assert slots("Box") == [("Red", 4), ("Green", 0), ("Blue", 2)]


def test_replace_all_resets_every_face_to_the_single_slot() -> None:
    cube()
    for name in ("One", "Two"):
        run("materials.create_pbr", name=name)
    run("materials.apply", objects=["Box"], material="One")
    run("materials.apply", objects=["Box"], material="Two", mode="faces", selector={"all": True})
    run("materials.apply", objects=["Box"], material="Two")
    assert slots("Box") == [("Two", 6)]


def test_bad_apply_requests_change_nothing() -> None:
    cube("A")
    cube("B", (3, 0, 0))
    run("materials.create_pbr", name="M")
    run("materials.apply", objects=["A"], material="M")  # A has one slot, B none
    with pytest.raises(InvalidParams, match="slot_index 1 is out of range"):
        run("materials.apply", objects=["A", "B"], material="M", mode="slot", slot_index=1)
    assert slots("B") == []
    with pytest.raises(InvalidParams, match="needs a selector"):
        run("materials.apply", objects=["A"], material="M", mode="faces")
    with pytest.raises(MaterialNotFound):
        run("materials.apply", objects=["A"], material="Nope")


def test_objects_sharing_a_mesh_get_a_warning_and_one_edit() -> None:
    cube("Orig")
    twin = bpy.data.objects.new("Twin", bpy.data.objects["Orig"].data)
    bpy.context.scene.collection.objects.link(twin)
    run("materials.create_pbr", name="M")
    _, warnings = run_with_warnings("materials.apply", objects=["Orig"], material="M")
    assert any("shared" in w for w in warnings)
    assert slots("Twin") == [("M", 6)]


# --- inspect --------------------------------------------------------------------------------------


def test_inspect_reports_missing_files_and_unconnected_textures(tmp_path: Path) -> None:
    files = textures(tmp_path, "base_color")
    run("materials.create_pbr", name="Lost", textures=files)
    Path(files["base_color"]).unlink()
    mat = bpy.data.materials["Lost"]
    stray = mat.node_tree.nodes.new("ShaderNodeTexImage")
    stray.image = bpy.data.images.new("generated", 4, 4)
    report = {
        t["node"]: t
        for t in run("materials.inspect", materials=["Lost"])["materials"][0]["textures"]
    }
    original = next(t for t in report.values() if t["slot"] == "base_color")
    assert original["file_exists"] is False and original["output_connected"] is True
    loose = report[stray.name]
    assert (
        loose["output_connected"] is False
        and loose["generated"] is True
        and loose["linked_to"] == []
    )


def test_inspect_lists_slots_and_uv_maps_of_objects() -> None:
    cube()
    run("uv.generate", objects=["Box"], method="smart_project", uv_map="Atlas")
    run("materials.create_pbr", name="M")
    run("materials.apply", objects=["Box"], material="M")
    data = run("materials.inspect", objects=["Box"])
    assert data["objects"][0]["slots"] == [{"index": 0, "material": "M", "faces": 6}]
    assert "Atlas" in data["objects"][0]["uv_maps"]
    assert run("materials.inspect", all=True)["materials"][0]["name"] == "M"


def test_non_power_of_two_textures_are_flagged(tmp_path: Path) -> None:
    files = textures(tmp_path, "base_color", size=(300, 200))
    data = run("materials.create_pbr", name="Odd", textures=files)
    tex = data["material"]["textures"][0]
    assert tex["size_px"] == [300, 200] and tex["power_of_two"] is False


# --- resolution ---------------------------------------------------------------------------------


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_resizing_writes_new_files_and_never_touches_the_originals(tmp_path: Path) -> None:
    source = write_png(tmp_path / "wall.png", 300, 200)
    before = sha(source)
    run("materials.create_pbr", name="Wall", textures={"base_color": str(source)})
    out = tmp_path / "small"
    plan = run("materials.set_resolution", materials=["Wall"], max_size=128, dry_run=True)
    assert plan["images"][0]["after_px"] == [128, 64] and not out.exists()
    data = run("materials.set_resolution", materials=["Wall"], max_size=128, directory=str(out))
    (entry,) = data["images"]
    written = Path(entry["path"])
    assert png_size(written) == (128, 64) and written.parent == out
    assert sha(source) == before and png_size(source) == (300, 200)
    tex = run("materials.inspect", materials=["Wall"])["materials"][0]["textures"][0]
    assert tex["path"] == str(written) and tex["size_px"] == [128, 64]
    assert tex["color_space"] == "sRGB"


def test_resizing_leaves_small_images_alone_and_refuses_clashes(tmp_path: Path) -> None:
    small = write_png(tmp_path / "tiny.png", 64, 64)
    run("materials.create_pbr", name="Tiny", textures={"roughness": str(small)})
    data = run(
        "materials.set_resolution", materials=["Tiny"], max_size=512, directory=str(tmp_path / "o")
    )
    assert data["images"][0]["changed"] is False and not (tmp_path / "o").exists()

    big = write_png(tmp_path / "big.png", 256, 256)
    run("materials.create_pbr", name="Big", textures={"roughness": str(big)})
    clash = tmp_path / "c"
    clash.mkdir()
    (clash / "big_128x128.png").write_bytes(b"precious")
    with pytest.raises(CommandError, match="refusing to overwrite"):
        run("materials.set_resolution", materials=["Big"], max_size=128, directory=str(clash))
    assert (clash / "big_128x128.png").read_bytes() == b"precious"
    assert png_size(big) == (256, 256)


def test_resizing_without_a_directory_is_refused_unless_dry_run(tmp_path: Path) -> None:
    run(
        "materials.create_pbr",
        name="M",
        textures={"base_color": str(write_png(tmp_path / "a.png", 64, 64))},
    )
    with pytest.raises(InvalidParams, match="directory is required"):
        run("materials.set_resolution", materials=["M"], max_size=32)


# --- library graph ------------------------------------------------------------------------------


def exported(tmp_path: Path, name: str = "Crate") -> dict[str, Any]:
    files = textures(tmp_path / "src", "base_color", "normal", "roughness")
    run(
        "materials.create_pbr",
        name=name,
        textures=files,
        normal_convention="directx",
        tiling=[2.0, 2.0],
    )
    return json.loads(
        json.dumps(run("materials.export_graph", material=name, textures_dir=str(tmp_path / "lib")))
    )


def test_a_textured_material_survives_export_and_import(tmp_path: Path) -> None:
    spec = exported(tmp_path)
    original = run("materials.inspect", materials=["Crate"])["materials"][0]
    bpy.data.materials.remove(bpy.data.materials["Crate"])
    for image in list(bpy.data.images):
        bpy.data.images.remove(image)
    data = run(
        "materials.import_graph", spec=spec, textures_dir=str(tmp_path / "lib"), name="Crate"
    )
    assert data["problems"] == 0 and data["fingerprint_matches_saved"] is True
    back = data["material"]
    assert back["fingerprint"] == original["fingerprint"]
    assert {t["slot"]: (t["color_space"], t["size_px"]) for t in back["textures"]} == {
        t["slot"]: (t["color_space"], t["size_px"]) for t in original["textures"]
    }
    assert all(Path(t["path"]).parent == tmp_path / "lib" for t in back["textures"])
    assert nodes_labelled("Crate", "forge:dx-flip-green")


def test_packed_and_generated_images_are_written_out_as_png(tmp_path: Path) -> None:
    run("materials.create_pbr", name="Gen")
    mat = bpy.data.materials["Gen"]
    node = mat.node_tree.nodes.new("ShaderNodeTexImage")
    node.image = bpy.data.images.new("noise", 8, 8)
    graph = run("materials.export_graph", material="Gen", textures_dir=str(tmp_path / "t"))
    (record,) = graph["textures"]
    assert record["origin"] == "generated" and png_size(tmp_path / "t" / record["filename"]) == (
        8,
        8,
    )
    assert record["sha256"] == sha(tmp_path / "t" / record["filename"])


def test_export_refuses_nodes_the_library_cannot_load(tmp_path: Path) -> None:
    run("materials.create_pbr", name="Scripted")
    bpy.data.materials["Scripted"].node_tree.nodes.new("ShaderNodeScript")
    with pytest.raises(UnsupportedFeature, match="ShaderNodeScript"):
        run("materials.export_graph", material="Scripted", textures_dir=str(tmp_path / "t"))
    assert not (tmp_path / "t").exists() or not list((tmp_path / "t").iterdir())


def hostile(spec: dict[str, Any], how: str) -> None:
    if how == "script":
        spec["nodes"][0]["state"]["type"] = "ShaderNodeScript"
    elif how == "group":
        spec["nodes"][0]["state"]["type"] = "ShaderNodeGroup"
    elif how == "version":
        spec["format_version"] = 99
    elif how == "traversal":
        spec["textures"][0]["filename"] = "../escape.png"
    elif how == "dotfile":
        spec["textures"][0]["filename"] = ".hidden.png"
    elif how == "colorspace":
        spec["textures"][0]["color_space"] = "Linear"
    elif how == "unknown_node_link":
        spec["links"].append(["ghost", "Out", spec["nodes"][0]["name"], "In"])
    elif how == "duplicate_names":
        spec["nodes"][1]["name"] = spec["nodes"][0]["name"]
    elif how == "too_many_nodes":
        spec["nodes"] = [{**spec["nodes"][0], "name": f"n{i}"} for i in range(401)]
        spec["links"] = []
    elif how == "unlisted_texture":
        spec["textures"] = []


@pytest.mark.parametrize(
    ("how", "error"),
    [
        ("script", UnsupportedFeature),
        ("group", UnsupportedFeature),
        ("version", UnsupportedFeature),
        ("traversal", InvalidParams),
        ("dotfile", InvalidParams),
        ("colorspace", InvalidParams),
        ("unknown_node_link", InvalidParams),
        ("duplicate_names", InvalidParams),
        ("too_many_nodes", InvalidParams),
        ("unlisted_texture", InvalidParams),
    ],
)
def test_hostile_library_data_is_rejected_before_anything_is_created(
    tmp_path: Path, how: str, error: type[Exception]
) -> None:
    spec = exported(tmp_path)
    bpy.data.materials.remove(bpy.data.materials["Crate"])
    before = state()
    hostile(spec, how)
    with pytest.raises(error):
        run("materials.import_graph", spec=spec, textures_dir=str(tmp_path / "lib"), name="Evil")
    assert state() == before
    assert not (tmp_path / "escape.png").exists()


def test_a_missing_library_texture_creates_nothing(tmp_path: Path) -> None:
    spec = exported(tmp_path)
    bpy.data.materials.remove(bpy.data.materials["Crate"])
    (tmp_path / "lib" / spec["textures"][0]["filename"]).unlink()
    before = state()
    with pytest.raises(TextureNotFound):
        run("materials.import_graph", spec=spec, textures_dir=str(tmp_path / "lib"), name="Crate")
    assert state() == before


def test_unknown_properties_are_reported_not_fatal(tmp_path: Path) -> None:
    spec = exported(tmp_path)
    bpy.data.materials.remove(bpy.data.materials["Crate"])
    spec["nodes"][0]["state"]["no_such_property"] = 3
    spec["nodes"][0]["state"]["bl_idname_override"] = "x"
    data, warnings = run_with_warnings(
        "materials.import_graph", spec=spec, textures_dir=str(tmp_path / "lib"), name="Crate"
    )
    assert data["problems"] >= 1 and any("no_such_property" in w for w in warnings)


# --- preview ------------------------------------------------------------------------------------


def leftovers() -> list[str]:
    names = [*bpy.data.objects.keys(), *bpy.data.meshes.keys(), *bpy.data.lights.keys()]
    names += [*bpy.data.cameras.keys(), *bpy.data.worlds.keys(), *bpy.data.scenes.keys()]
    return [n for n in names if "_forge_" in n]


def test_previews_are_non_blank_distinct_and_leave_the_scene_untouched(tmp_path: Path) -> None:
    cube()
    run("materials.create_procedural", name="Brick", preset="brick")
    run("materials.create_procedural", name="Glass", preset="glass")
    scene_before = (bpy.context.scene.name, len(bpy.data.objects), len(bpy.data.scenes))
    stats = {}
    for name in ("Brick", "Glass"):
        data = run(
            "materials.preview",
            path=str(tmp_path / f"{name}.png"),
            material=name,
            width=96,
            height=96,
            samples=4,
        )
        assert os.path.isfile(data["path"]) and png_size(Path(data["path"])) == (96, 96)
        assert data["image"]["nonblank"] is True
        stats[name] = data["image"]["mean_rgb"]
    assert stats["Brick"] != stats["Glass"]
    assert (bpy.context.scene.name, len(bpy.data.objects), len(bpy.data.scenes)) == scene_before
    assert leftovers() == []
    brick = bpy.data.materials["Brick"]
    assert brick.users - int(brick.use_fake_user) == 0  # the temporary mesh released it
    assert sorted(p.name for p in tmp_path.iterdir()) == ["Brick.png", "Glass.png"]  # no temp files


@pytest.mark.parametrize("shape", ["sphere", "cube", "plane"])
def test_every_preview_shape_renders(shape: str, tmp_path: Path) -> None:
    run("materials.create_procedural", name="W", preset="wood")
    data = run(
        "materials.preview",
        path=str(tmp_path / "p.png"),
        material="W",
        shape=shape,
        width=64,
        height=64,
        samples=2,
    )
    assert data["image"]["nonblank"] is True and data["shape"] == shape
    assert leftovers() == []


def test_preview_refuses_non_png_paths_and_unknown_materials(tmp_path: Path) -> None:
    run("materials.create_pbr", name="M")
    with pytest.raises(CommandError, match=r"must end with \.png"):
        run("materials.preview", path=str(tmp_path / "x.jpg"), material="M")
    with pytest.raises(MaterialNotFound):
        run("materials.preview", path=str(tmp_path / "x.png"), material="Nope")
    assert leftovers() == [] and list(tmp_path.iterdir()) == []


def test_a_failed_render_cleans_up_after_itself(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    run("materials.create_pbr", name="M")

    def boom(*_a: Any, **_k: Any) -> None:
        raise RuntimeError("lights exploded")

    # Fails after the temporary scene, mesh, camera and world already exist.
    monkeypatch.setattr(material_commands, "_add_lights", boom)
    with pytest.raises(RuntimeError, match="exploded"):
        run("materials.preview", path=str(tmp_path / "x.png"), material="M", width=32, height=32)
    assert leftovers() == []


def test_unapplied_materials_are_kept_alive_across_a_save(tmp_path: Path) -> None:
    """Blender drops zero-user datablocks on save; autosaves and snapshots must not lose them."""
    run("materials.create_pbr", name="Pending", roughness=0.3)
    run("materials.create_procedural", name="PendingWood", preset="wood")
    path = str(tmp_path / "scene.blend")
    bpy.ops.wm.save_as_mainfile(filepath=path)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    assert "Pending" not in bpy.data.materials
    bpy.ops.wm.open_mainfile(filepath=path)
    assert {"Pending", "PendingWood"} <= set(bpy.data.materials.keys())
    facts = run("materials.inspect", materials=["Pending"])["materials"][0]
    assert facts["users"] == 0 and facts["principled"]["roughness"] == 0.3
