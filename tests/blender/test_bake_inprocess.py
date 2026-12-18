"""Baking runs directly in a bpy process and is judged by the pixels it wrote.

Every expectation comes from a value the test put into the scene (a base colour, a roughness, a
pocket that must be darker) and is read back from the saved file, so a wrong colour space, a
flipped channel or a map written from the wrong UV layer fails here even when the report looks
right. The tool layer is covered by test_bake_tools.py.
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

bpy = pytest.importorskip("bpy")
np = pytest.importorskip("numpy")

import blender_runtime.commands  # noqa: E402,F401  (registers every command)
from blender_runtime import fsguard  # noqa: E402
from blender_runtime.commands import bake as bake_commands  # noqa: E402
from blender_runtime.commands import uv as uv_commands  # noqa: E402
from blender_runtime.registry import (  # noqa: E402
    Cancelled,
    CommandContext,
    CommandError,
    ForbiddenPath,
    InvalidParams,
    LimitExceeded,
    MissingUV,
    NotFound,
    dispatch,
)
from tests.helpers import png_size  # noqa: E402

pytestmark = pytest.mark.blender

ALL_MAPS = ["diffuse", "normal", "ao", "roughness", "metallic", "emission", "curvature"]


@pytest.fixture(autouse=True)
def empty_scene() -> Iterator[None]:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    yield
    os.environ.pop("FORGE_ALLOWED_ROOTS", None)
    fsguard.configure_from_env()


def run(command: str, **params: Any) -> dict[str, Any]:
    return dispatch(command, params, CommandContext())["data"]


def run_ctx(command: str, ctx: CommandContext | None = None, **params: Any) -> tuple[Any, Any]:
    ctx = ctx or CommandContext()
    return dispatch(command, params, ctx)["data"], ctx


def make_cube(
    name: str, *, uv_size: int = 128, dims: tuple[float, float, float] = (1, 1, 1)
) -> None:
    run("modeling.create_primitive", primitive="cube", name=name, dimensions=list(dims))
    run("uv.generate", objects=[name], texture_size=uv_size, margin_px=4, overwrite=True)


def paint(obj: str, material: str, **values: Any) -> None:
    run("materials.create_pbr", name=material, **values)
    run("materials.apply", objects=[obj], material=material)


def bake(tmp_path: Path, obj: str = "Crate", maps: Any = ("diffuse",), **kw: Any) -> dict[str, Any]:
    params: dict[str, Any] = {
        "object": obj,
        "maps": list(maps),
        "directory": str(tmp_path / "bake"),
        "prefix": "crate",
        "resolution": 128,
        "samples": 4,
    }
    params.update(kw)
    return run("bake.run", **params)


def by_map(data: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {m["map"]: m for m in data["maps"]}


def pixels(path: str) -> Any:
    """The saved file as (height, width, 4) floats, row 0 at the bottom (Blender's order)."""
    image = bpy.data.images.load(path, check_existing=False)
    try:
        w, h = image.size
        buf = np.empty(w * h * 4, dtype=np.float32)
        image.pixels.foreach_get(buf)
        return buf.reshape(h, w, 4)
    finally:
        bpy.data.images.remove(image)


def snapshot_state() -> dict[str, Any]:
    scene = bpy.context.scene
    layer = bpy.context.view_layer
    objects = list(bpy.data.objects)
    return {
        "engine": scene.render.engine,
        "cycles": (scene.cycles.samples, scene.cycles.device, scene.cycles.use_denoising),
        "bake": {a: getattr(scene.render.bake, a) for a in bake_commands.BAKE_ATTRS},
        "selected": sorted(o.name for o in objects if o.select_get()),
        "active": layer.objects.active.name if layer.objects.active else None,
        "hidden": {o.name: o.hide_get() for o in objects},
        "materials": sorted(bpy.data.materials.keys()),
        "images": sorted(bpy.data.images.keys()),
        "nodes": {
            m.name: sorted(n.name for n in m.node_tree.nodes)
            for m in bpy.data.materials
            if m.node_tree
        },
        "links": {
            m.name: sorted(
                (
                    lk.from_node.name,
                    lk.from_socket.identifier,
                    lk.to_node.name,
                    lk.to_socket.identifier,
                )
                for lk in m.node_tree.links
            )
            for m in bpy.data.materials
            if m.node_tree
        },
        "slots": {
            o.name: [s.material.name if s.material else None for s in o.material_slots]
            for o in objects
            if o.type == "MESH"
        },
        "uv_active": {
            o.name: o.data.uv_layers.active.name if o.data.uv_layers.active else None
            for o in objects
            if o.type == "MESH"
        },
    }


# --- what each map contains ------------------------------------------------------------------


def test_every_map_measures_what_the_material_holds(tmp_path: Path) -> None:
    make_cube("Crate")
    paint(
        "Crate", "Paint", base_color=[0.8, 0.2, 0.1, 1.0], metallic=0.9, roughness=0.3,
        emission_color=[1.0, 0.5, 0.0], emission_strength=1.0,
    )  # fmt: skip
    ctx = CommandContext()
    data, _ = run_ctx(
        "bake.run", ctx, object="Crate", maps=ALL_MAPS, directory=str(tmp_path / "out"),
        prefix="crate", resolution=128, samples=4,
    )  # fmt: skip
    maps = by_map(data)
    assert list(maps) == ALL_MAPS
    expected = {
        "diffuse": (
            0.8,
            0.2,
            0.1,
        ),  # a metal keeps its colour (Blender's own Diffuse pass would not)
        "roughness": (0.3, 0.3, 0.3),
        "metallic": (0.9, 0.9, 0.9),
        "emission": (1.0, 0.5, 0.0),
        "normal": (0.5, 0.5, 1.0),  # flat faces: the normal map is a constant
        "ao": (1.0, 1.0, 1.0),  # a lone cube has nothing to occlude it
    }
    for name, want in expected.items():
        stats = maps[name]["stats"]
        assert stats["measured"] is True
        assert stats["mean_rgb"] == pytest.approx(want, abs=0.02), name
        assert stats["covered_fraction"] > 0.2, name
    assert maps["normal"]["stats"]["uniform"] is True
    assert maps["diffuse"]["color_space"] == "sRGB"
    assert maps["emission"]["color_space"] == "sRGB"
    assert {maps[m]["color_space"] for m in ("normal", "ao", "roughness", "metallic")} == {
        "Non-Color"
    }
    assert [a["kind"] for a in ctx.artifacts] == [f"bake_{m}" for m in ALL_MAPS]
    for entry in maps.values():
        assert os.path.getsize(entry["path"]) == entry["size_bytes"] > 0
        assert png_size(Path(entry["path"])) == (128, 128)
    assert maps["ao"]["samples"] == 4 and maps["diffuse"]["samples"] == 1


@pytest.mark.parametrize("metallic", [0.0, 0.25, 0.9])
@pytest.mark.parametrize("roughness", [0.2, 0.75])
def test_roughness_map_is_the_input_whatever_the_metallic_value(
    tmp_path: Path, metallic: float, roughness: float
) -> None:
    # Blender 4.0's own Roughness pass returns 0.39 for 0.75 and drifts with metallic.
    make_cube("Crate")
    paint("Crate", "Paint", metallic=metallic, roughness=roughness)
    stats = by_map(bake(tmp_path, maps=["roughness"], resolution=64))["roughness"]["stats"]
    assert stats["mean_rgb"][0] == pytest.approx(roughness, abs=0.02)


def test_diffuse_follows_a_texture_that_drives_the_base_colour(tmp_path: Path) -> None:
    from tests.helpers import write_png

    make_cube("Crate")
    texture = write_png(tmp_path / "tint.png", 32, 32, (51, 153, 230, 255))
    run("materials.create_pbr", name="Tinted", textures={"base_color": str(texture)})
    run("materials.apply", objects=["Crate"], material="Tinted")
    data = bake(tmp_path, maps=["diffuse"])
    assert by_map(data)["diffuse"]["stats"]["mean_rgb"] == pytest.approx((0.2, 0.6, 0.9), abs=0.02)


def test_ambient_occlusion_darkens_a_pocket(tmp_path: Path) -> None:
    make_cube("Plain")
    plain = bake(tmp_path / "a", obj="Plain", maps=["ao"], resolution=128)
    make_cube("Block")
    run("modeling.create_primitive", primitive="cube", name="Cutter", dimensions=[0.4, 0.4, 0.8],
        location=[0, 0, 0.5])  # fmt: skip
    run("modeling.boolean", target="Block", cutters=["Cutter"], operation="difference")
    run("uv.generate", objects=["Block"], texture_size=128, margin_px=4, overwrite=True)
    pocket = bake(tmp_path / "b", obj="Block", maps=["ao"], resolution=128, samples=16)
    plain_ao = by_map(plain)["ao"]["stats"]
    pocket_ao = by_map(pocket)["ao"]["stats"]
    assert plain_ao["mean_rgb"][0] > 0.99
    assert pocket_ao["mean_rgb"][0] < plain_ao["mean_rgb"][0] - 0.03
    assert pocket_ao["min_rgb"][0] < 0.6, "the bottom of the pocket is clearly occluded"


def test_curvature_is_neutral_on_flats_bright_on_convex_and_dark_in_concave(
    tmp_path: Path,
) -> None:
    run("modeling.create_primitive", primitive="plane", name="Flat", dimensions=[1, 1, 0])
    run("modeling.modifier", object="Flat", action="add", type="subdivision",
        settings={"levels": 3})  # fmt: skip
    run("uv.generate", objects=["Flat"], texture_size=128, margin_px=4, overwrite=True)
    flat = by_map(bake(tmp_path / "flat", obj="Flat", maps=["curvature"]))["curvature"]["stats"]
    assert flat["mean_rgb"][0] == pytest.approx(0.5, abs=0.01)
    assert flat["uniform"] is True

    make_cube("Block")
    run("modeling.create_primitive", primitive="cube", name="Cutter", dimensions=[0.4, 0.4, 0.8],
        location=[0, 0, 0.5])  # fmt: skip
    run("modeling.boolean", target="Block", cutters=["Cutter"], operation="difference")
    run("modeling.modifier", object="Block", action="add", type="subdivision",
        settings={"levels": 2})  # fmt: skip
    run("uv.generate", objects=["Block"], texture_size=256, margin_px=4, overwrite=True)
    raw = bake(
        tmp_path / "raw", obj="Block", maps=["curvature"], curvature_gain=1.0, resolution=256
    )
    boosted = bake(tmp_path / "gain", obj="Block", maps=["curvature"], curvature_gain=4.0,
                   resolution=256)  # fmt: skip
    r = by_map(raw)["curvature"]["stats"]
    g = by_map(boosted)["curvature"]["stats"]
    assert r["min_rgb"][0] < 0.48 and r["max_rgb"][0] > 0.52, "concave is darker, convex brighter"
    raw_spread = r["max_rgb"][0] - r["min_rgb"][0]
    assert (g["max_rgb"][0] - g["min_rgb"][0]) > 3.0 * raw_spread
    assert g["min_rgb"][0] < 0.35 and g["max_rgb"][0] > 0.65
    assert raw["curvature_gain"] == 1.0 and boosted["curvature_gain"] == 4.0


def test_high_poly_normals_add_detail_a_flat_bake_does_not(tmp_path: Path) -> None:
    run("modeling.create_primitive", primitive="uv_sphere", name="Low", dimensions=[1, 1, 1],
        segments=12, rings=6, smooth=False)  # fmt: skip
    run("modeling.create_primitive", primitive="uv_sphere", name="High", dimensions=[1, 1, 1],
        segments=64, rings=32, smooth=True)  # fmt: skip
    run("uv.generate", objects=["Low"], texture_size=256, margin_px=4, overwrite=True)
    flat = bake(tmp_path / "flat", obj="Low", maps=["normal"], resolution=256)
    detailed = bake(tmp_path / "high", obj="Low", sources=["High"], maps=["normal"], resolution=256)
    flat_stats = by_map(flat)["normal"]["stats"]
    detail_stats = by_map(detailed)["normal"]["stats"]
    assert max(flat_stats["std_rgb"]) < 0.005
    assert max(detail_stats["std_rgb"][:2]) > 0.02, "the smooth sphere bends the faceted normals"
    assert detailed["sources"] == ["High"]
    assert detailed["cage_extrusion_m"] > 0, "a default cage is derived from the object's size"


def test_directx_normals_flip_green_and_nothing_else(tmp_path: Path) -> None:
    run("modeling.create_primitive", primitive="uv_sphere", name="Low", dimensions=[1, 1, 1],
        segments=12, rings=6, smooth=False)  # fmt: skip
    run("modeling.create_primitive", primitive="uv_sphere", name="High", dimensions=[1, 1, 1],
        segments=64, rings=32, smooth=True)  # fmt: skip
    run("uv.generate", objects=["Low"], texture_size=128, margin_px=4, overwrite=True)
    files = {}
    for convention in ("opengl", "directx"):
        data = bake(
            tmp_path / convention, obj="Low", sources=["High"], maps=["normal"],
            normal_convention=convention,
        )  # fmt: skip
        files[convention] = pixels(by_map(data)["normal"]["path"])
    gl, dx = files["opengl"], files["directx"]
    mask = uv_commands.coverage_mask(bpy.data.objects["Low"], "UVMap", 128)
    assert np.abs(gl[..., 0] - dx[..., 0])[mask].max() < 0.02
    assert np.abs(gl[..., 2] - dx[..., 2])[mask].max() < 0.02
    assert np.abs((gl[..., 1] + dx[..., 1]) - 1.0)[mask].max() < 0.02
    assert np.abs(gl[..., 1] - 0.5)[mask].max() > 0.05, "the green channel actually varies"


# --- formats ---------------------------------------------------------------------------------


@pytest.mark.parametrize("fmt", ["png", "tga", "exr"])
def test_every_format_is_written_and_readable(tmp_path: Path, fmt: str) -> None:
    make_cube("Crate")
    paint("Crate", "Paint", base_color=[0.8, 0.2, 0.1, 1.0])
    data = bake(tmp_path, maps=["diffuse", "roughness"], format=fmt)
    for entry in data["maps"]:
        assert entry["path"].endswith("." + fmt)
        image = bpy.data.images.load(entry["path"], check_existing=False)
        try:
            assert tuple(image.size) == (128, 128)
            assert image.is_float is (fmt == "exr")
        finally:
            bpy.data.images.remove(image)
    diffuse = by_map(data)["diffuse"]["stats"]["mean_rgb"]
    if fmt == "exr":  # EXR holds linear light, so the sRGB input comes back as its linear value
        assert diffuse == pytest.approx((0.604, 0.033, 0.010), abs=0.01)
    else:
        assert diffuse == pytest.approx((0.8, 0.2, 0.1), abs=0.02)


def test_files_are_never_overwritten(tmp_path: Path) -> None:
    make_cube("Crate")
    target = tmp_path / "bake"
    target.mkdir()
    (target / "crate_diffuse.png").write_bytes(b"precious")
    with pytest.raises(CommandError, match="refusing to overwrite"):
        bake(tmp_path, maps=["diffuse", "ao"])
    assert (target / "crate_diffuse.png").read_bytes() == b"precious"
    assert sorted(p.name for p in target.iterdir()) == ["crate_diffuse.png"]


# --- UV map choice and UV quality ---------------------------------------------------------------


def test_bake_uses_the_requested_uv_map_and_restores_the_active_one(tmp_path: Path) -> None:
    make_cube("Crate")
    paint("Crate", "Paint", base_color=[0.8, 0.2, 0.1, 1.0])
    mesh = bpy.data.objects["Crate"].data
    original = np.empty(len(mesh.loops) * 2, dtype=np.float32)
    mesh.uv_layers["UVMap"].uv.foreach_get("vector", original)
    corner = mesh.uv_layers.new(name="Corner")
    corner.uv.foreach_set("vector", original * 0.25)
    mesh.uv_layers.active = mesh.uv_layers["UVMap"]
    data = bake(tmp_path, maps=["diffuse"], uv_map="Corner", margin_px=0)
    assert data["uv_map"] == "Corner"
    image = pixels(by_map(data)["diffuse"]["path"])
    quarter = 128 // 4
    assert image[quarter + 2 :, :, :3].max() == 0, "nothing above the lower-left quarter"
    assert image[:, quarter + 2 :, :3].max() == 0, "nothing right of the lower-left quarter"
    assert image[:quarter, :quarter, :3].max() > 0.1, "the quarter itself holds the bake"
    assert mesh.uv_layers.active.name == "UVMap"


def raw_quads(name: str, uvs: list[list[tuple[float, float]]]) -> bpy.types.Object:
    verts: list[tuple[float, float, float]] = []
    faces: list[tuple[int, ...]] = []
    for i in range(len(uvs)):
        verts += [(i * 2, 0, 0), (i * 2 + 1, 0, 0), (i * 2 + 1, 1, 0), (i * 2, 1, 0)]
        faces.append(tuple(range(i * 4, i * 4 + 4)))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    layer = mesh.uv_layers.new(name="UVMap")
    layer.uv.foreach_set(
        "vector", np.array([c for quad in uvs for uv in quad for c in uv], np.float32)
    )
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


FULL = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]


def test_coverage_mask_matches_the_uv_layout() -> None:
    quarter = [(0.0, 0.0), (0.5, 0.0), (0.5, 0.5), (0.0, 0.5)]
    obj = raw_quads("Q", [quarter])
    mask = uv_commands.coverage_mask(obj, "UVMap", 64)
    assert mask.shape == (64, 64)
    assert mask.mean() == pytest.approx(0.25, abs=0.02)
    assert mask[:30, :30].all() and not mask[34:, :].any() and not mask[:, 34:].any()


def test_uv_problems_become_warnings(tmp_path: Path) -> None:
    raw_quads("Overlap", [FULL, FULL])
    _, ctx = run_ctx(
        "bake.run", object="Overlap", maps=["ao"], directory=str(tmp_path / "o"), prefix="o",
        resolution=64, dry_run=True,
    )  # fmt: skip
    assert any("overlap" in w for w in ctx.warnings), ctx.warnings
    shifted = [(u + 1.5, v) for u, v in FULL]
    raw_quads("Outside", [shifted])
    _, ctx = run_ctx(
        "bake.run", object="Outside", maps=["ao"], directory=str(tmp_path / "p"), prefix="p",
        resolution=64, dry_run=True,
    )  # fmt: skip
    assert any("outside 0-1" in w for w in ctx.warnings), ctx.warnings


# --- the scene is left as it was ---------------------------------------------------------------


def test_the_scene_is_restored_after_a_bake(tmp_path: Path) -> None:
    make_cube("Crate")
    paint("Crate", "Paint", base_color=[0.8, 0.2, 0.1, 1.0], metallic=0.5)
    make_cube("Bare")  # no material at all: a temporary grey one must come and go
    make_cube("Hidden")
    bpy.data.objects["Hidden"].hide_set(True)
    bpy.context.scene.render.engine = "BLENDER_WORKBENCH"
    bpy.context.scene.render.bake.margin = 3
    bpy.context.scene.render.bake.use_selected_to_active = True
    for obj in bpy.context.view_layer.objects:
        obj.select_set(obj.name == "Bare")
    bpy.context.view_layer.objects.active = bpy.data.objects["Crate"]
    before = snapshot_state()
    # Its own material is rewired for diffuse/metallic/roughness/curvature: it must come back.
    own = bake(tmp_path / "own", maps=ALL_MAPS)
    assert len(own["maps"]) == len(ALL_MAPS)
    assert snapshot_state() == before
    # Material-less and hidden sources get a temporary grey material that must disappear again.
    from_sources = bake(tmp_path / "src", maps=ALL_MAPS, sources=["Hidden", "Bare"])
    assert len(from_sources["maps"]) == len(ALL_MAPS)
    assert snapshot_state() == before
    assert bake_commands.TEMP_MATERIAL not in bpy.data.materials


def test_a_bake_without_any_material_still_works_and_leaves_none_behind(tmp_path: Path) -> None:
    make_cube("Bare")
    before = snapshot_state()
    data = bake(tmp_path, obj="Bare", maps=["diffuse", "ao", "metallic"])
    assert by_map(data)["diffuse"]["stats"]["mean_rgb"][0] > 0.4, "the grey default surface"
    assert snapshot_state() == before
    assert len(bpy.data.objects["Bare"].material_slots) == 0


def test_materials_without_nodes_keep_their_viewport_look(tmp_path: Path) -> None:
    make_cube("Crate")
    mat = bpy.data.materials.new("Legacy")
    mat.diffuse_color = (0.1, 0.5, 0.9, 1.0)
    mat.metallic, mat.roughness = 0.25, 0.75
    from blender_runtime.commands._common import nodes_enabled

    if nodes_enabled(mat):
        pytest.skip("this Blender gives every new material a node tree, so there is no legacy path")
    bpy.data.objects["Crate"].data.materials.append(mat)
    data, ctx = run_ctx(
        "bake.run", object="Crate", maps=["diffuse", "metallic", "roughness"], directory=str(tmp_path / "n"),
        prefix="n", resolution=128,
    )  # fmt: skip
    # The viewport colour is linear light; the sRGB map holds its encoded value.
    encoded = tuple(
        c * 12.92 if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055 for c in (0.1, 0.5, 0.9)
    )
    assert by_map(data)["diffuse"]["stats"]["mean_rgb"] == pytest.approx(encoded, abs=0.03)
    assert by_map(data)["metallic"]["stats"]["mean_rgb"][0] == pytest.approx(0.25, abs=0.03)
    assert by_map(data)["roughness"]["stats"]["mean_rgb"][0] == pytest.approx(0.75, abs=0.03)
    assert nodes_enabled(mat) is False
    assert any("does not use nodes" in w for w in ctx.warnings)


def test_a_failure_restores_the_scene_and_removes_partial_output(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    make_cube("Crate")
    paint("Crate", "Paint", metallic=0.5)
    before = snapshot_state()
    real = bake_commands._write
    calls: list[str] = []

    def flaky(image: Any, path: str, file_format: str) -> None:
        calls.append(path)
        if len(calls) == 2:
            raise CommandError("disk full")
        real(image, path, file_format)

    monkeypatch.setattr(bake_commands, "_write", flaky)
    with pytest.raises(CommandError, match="disk full"):
        bake(tmp_path, maps=["diffuse", "metallic", "ao"])
    assert snapshot_state() == before
    assert not (tmp_path / "bake").exists(), "the first map's file and the new folder are gone"


def test_cancelling_between_maps_stops_cleanly(tmp_path: Path) -> None:
    make_cube("Crate")
    paint("Crate", "Paint", metallic=0.5)
    before = snapshot_state()
    checks: list[int] = []

    def cancel() -> bool:
        checks.append(1)
        return len(checks) >= 2

    with pytest.raises(Cancelled):
        run_ctx(
            "bake.run", CommandContext(cancel_check=cancel), object="Crate",
            maps=["diffuse", "ao", "roughness"], directory=str(tmp_path / "c"), prefix="c",
            resolution=128,
        )  # fmt: skip
    assert snapshot_state() == before
    assert not (tmp_path / "c").exists()


def test_dry_run_plans_without_touching_anything(tmp_path: Path) -> None:
    make_cube("Crate")
    paint("Crate", "Paint", metallic=0.5)
    before = snapshot_state()
    data = bake(tmp_path, maps=["diffuse", "normal", "curvature"], dry_run=True)
    assert data["dry_run"] is True
    assert [(m["map"], m["bake_type"]) for m in data["maps"]] == [
        ("diffuse", "EMIT"), ("normal", "NORMAL"), ("curvature", "EMIT"),
    ]  # fmt: skip
    assert all(m["path"].endswith(".png") for m in data["maps"])
    assert not (tmp_path / "bake").exists()
    assert snapshot_state() == before


def test_statistics_are_skipped_not_invented_for_huge_maps(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    make_cube("Crate")
    monkeypatch.setattr(bake_commands, "STATS_MAX_PX", 64)
    stats = by_map(bake(tmp_path, maps=["ao"]))["ao"]["stats"]
    assert stats["measured"] is False and "not read back" in stats["reason"]


# --- bad requests ------------------------------------------------------------------------------


def test_a_mesh_without_uvs_is_refused_with_a_clear_code(tmp_path: Path) -> None:
    make_cube("Crate")
    run("uv.manage", object="Crate", action="remove", name="UVMap")
    with pytest.raises(MissingUV) as info:
        bake(tmp_path)
    assert info.value.forge_code == "UV_MISSING"
    assert not (tmp_path / "bake").exists()


@pytest.mark.parametrize(
    ("kwargs", "error"),
    [
        ({"obj": "Nope"}, NotFound),
        ({"sources": ["Nope"]}, NotFound),
        ({"sources": ["Crate"]}, InvalidParams),
        ({"uv_map": "Missing"}, InvalidParams),
        ({"maps": []}, InvalidParams),
        ({"maps": ["height"]}, InvalidParams),
        ({"resolution": 4096, "max_resolution": 1024}, LimitExceeded),
        ({"resolution": 8}, InvalidParams),
        ({"format": "jpg"}, InvalidParams),
        ({"normal_convention": "vulkan"}, InvalidParams),
    ],
)
def test_bad_requests_fail_before_anything_is_written(
    tmp_path: Path, kwargs: dict[str, Any], error: type[Exception]
) -> None:
    make_cube("Crate")
    before = snapshot_state()
    with pytest.raises(error):
        bake(tmp_path, **kwargs)
    assert snapshot_state() == before
    assert not (tmp_path / "bake").exists()


def test_only_mesh_objects_can_be_baked(tmp_path: Path) -> None:
    bpy.context.scene.collection.objects.link(bpy.data.objects.new("Marker", None))
    with pytest.raises(InvalidParams, match="not mesh objects"):
        bake(tmp_path, obj="Marker")


def test_the_output_folder_must_be_inside_the_allowed_roots(tmp_path: Path) -> None:
    make_cube("Crate")
    allowed = tmp_path / "allowed"
    allowed.mkdir()
    fsguard.set_roots([str(allowed)])
    with pytest.raises(ForbiddenPath):
        bake(tmp_path, directory=str(tmp_path / "elsewhere"))
    assert not (tmp_path / "elsewhere").exists()
    data = bake(tmp_path, directory=str(allowed / "fine"))
    assert os.path.isfile(by_map(data)["diffuse"]["path"])
