"""The QC measurement commands on hand-built scenes with known answers.

Topology counts themselves are tested in test_meshstats_inprocess.py; this file covers what
``qc.collect`` and ``inspect.mesh`` add: transform and pivot facts, object selection and caps,
UV, material and texture facts, and that every payload validates against the server's fact
models (the contract between the worker and the rules). It runs ``bpy`` in the test process and
is skipped when it is not installed.
"""

from __future__ import annotations

import math
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

bpy = pytest.importorskip("bpy")
bmesh = pytest.importorskip("bmesh")

import blender_runtime.commands  # noqa: E402,F401  (registers every command)
from blender_runtime.commands.qc import MAX_OBJECTS  # noqa: E402
from blender_runtime.registry import (  # noqa: E402
    CommandContext,
    CommandError,
    InvalidParams,
    dispatch,
)
from forge_studio.models.qc import MeshInspection  # noqa: E402
from forge_studio.qc.facts import AssetFacts  # noqa: E402
from tests.helpers import write_png  # noqa: E402

pytestmark = pytest.mark.blender


@pytest.fixture(autouse=True)
def empty_scene() -> Iterator[None]:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    yield


def run(command: str, **params: Any) -> dict[str, Any]:
    return dispatch(command, params, CommandContext())["data"]


def cube(name: str, *, size: float = 1.0, z_offset: float = 0.0) -> Any:
    """A closed cube of ``size`` metres centred on its origin (shifted along Z in mesh space)."""
    bm = bmesh.new()
    result = bmesh.ops.create_cube(bm, size=size)
    bmesh.ops.translate(bm, verts=result["verts"], vec=(0.0, 0.0, z_offset))
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def facts_of(name: str, **params: Any) -> dict[str, Any]:
    out = run("qc.collect", objects=[name], **params)
    assert [o["name"] for o in out["objects"]] == [name]
    return out["objects"][0]


# --- transforms and pivots ----------------------------------------------------------------------


def test_a_plain_cube_has_exact_transform_facts() -> None:
    cube("Crate")
    f = facts_of("Crate")
    assert f["dimensions_m"] == pytest.approx([1, 1, 1])
    assert f["bounds_min"] == pytest.approx([-0.5, -0.5, -0.5])
    assert f["bounds_max"] == pytest.approx([0.5, 0.5, 0.5])
    assert f["scale"] == f["world_scale"] == [1.0, 1.0, 1.0]
    assert f["mirrored"] is False and f["parent"] is None
    assert f["origin_offset_m"] == pytest.approx([0, 0, 0])
    assert f["origin_above_bottom_m"] == pytest.approx(0.5)
    assert f["health"]["closed"] is True and f["health"]["triangulated"] == 12
    assert f["uv"]["maps"] == [] and f["uv"]["active_map"] is None and f["uv"]["metrics"] is None
    assert f["slots"] == [] and f["materials"] == []
    assert f["modifiers"] == [] and f["shape_keys"] == 0


def test_location_rotation_and_scale_are_reported_in_the_right_space() -> None:
    obj = cube("Crate")
    obj.location = (1, 2, 3)
    obj.rotation_euler = (0, 0, math.radians(90))
    obj.scale = (2, 1, 1)
    f = facts_of("Crate")
    assert f["location"] == pytest.approx([1, 2, 3])
    assert f["rotation_deg"] == pytest.approx([0, 0, 90])
    assert f["scale"] == pytest.approx([2, 1, 1])
    assert f["dimensions_m"] == pytest.approx([2, 1, 1]), "object-axis size, scale included"
    # turned a quarter: the 2 m side now runs along world Y
    assert f["bounds_min"] == pytest.approx([0.5, 1.0, 2.5])
    assert f["bounds_max"] == pytest.approx([1.5, 3.0, 3.5])
    assert f["origin_offset_m"] == pytest.approx([0, 0, 0])


def test_a_float_noise_scale_is_distinguishable_from_one() -> None:
    obj = cube("Crate")
    obj.scale = (1.0000002, 1.0, 1.0)
    f = facts_of("Crate")
    assert f["scale"][0] != 1.0, "the drift is kept so the float-drift rule can see it"
    assert f["scale"][0] == pytest.approx(1.0, abs=1e-6)


def test_parent_scale_shows_up_in_world_scale_and_size() -> None:
    parent = bpy.data.objects.new("Rig", None)
    bpy.context.scene.collection.objects.link(parent)
    parent.scale = (3, 3, 3)
    child = cube("Wheel")
    child.parent = parent
    f = facts_of("Wheel")
    assert f["parent"] == "Rig"
    assert f["scale"] == [1.0, 1.0, 1.0] and f["world_scale"] == pytest.approx([3, 3, 3])
    assert f["dimensions_m"] == pytest.approx([3, 3, 3]), "Blender sizes include the parent's scale"


def test_a_negative_scale_marks_the_object_mirrored() -> None:
    obj = cube("Crate")
    obj.scale = (-1, 1, 1)
    f = facts_of("Crate")
    assert f["mirrored"] is True and f["scale"] == pytest.approx([-1, 1, 1])


def test_pivot_facts_tell_a_bottom_origin_from_a_centred_one() -> None:
    cube("Sits", z_offset=0.5)  # mesh spans z 0..1, so the origin is on the floor
    sits = facts_of("Sits")
    assert sits["origin_above_bottom_m"] == pytest.approx(0.0, abs=1e-6)
    assert sits["origin_offset_m"] == pytest.approx([0, 0, -0.5])
    cube("Floats", z_offset=-0.5)  # origin on top
    assert facts_of("Floats")["origin_above_bottom_m"] == pytest.approx(1.0)


def test_the_unit_settings_of_the_scene_are_reported() -> None:
    out = run("qc.collect", objects=None)
    assert out["unit_system"] == "METRIC" and out["unit_scale"] == pytest.approx(1.0)
    bpy.context.scene.unit_settings.scale_length = 0.01
    assert run("qc.collect", objects=None)["unit_scale"] == pytest.approx(0.01)


# --- selecting objects ------------------------------------------------------------------------


def test_default_selection_is_every_mesh_and_nothing_else() -> None:
    cube("A")
    cube("B")
    camera = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    bpy.context.scene.collection.objects.link(camera)
    empty = bpy.data.objects.new("Pivot", None)
    bpy.context.scene.collection.objects.link(empty)
    out = run("qc.collect", objects=None)
    assert sorted(o["name"] for o in out["objects"]) == ["A", "B"]
    assert set(out["scene_object_names"]) == {"A", "B", "Cam", "Pivot"}


def test_unknown_and_non_mesh_objects_are_refused_by_name() -> None:
    cube("A")
    camera = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    bpy.context.scene.collection.objects.link(camera)
    with pytest.raises(CommandError, match="Nope") as lost:
        run("qc.collect", objects=["A", "Nope"])
    assert lost.value.forge_code == "OBJECT_NOT_FOUND"
    with pytest.raises(CommandError, match="Cam"):
        run("qc.collect", objects=["Cam"])
    with pytest.raises(CommandError, match="Nope"):
        run("inspect.mesh", objects=["Nope"])


def test_more_than_the_cap_is_refused_not_truncated() -> None:
    shared = bpy.data.meshes.new("Shared")
    for index in range(MAX_OBJECTS + 1):
        bpy.context.scene.collection.objects.link(bpy.data.objects.new(f"O{index}", shared))
    with pytest.raises(InvalidParams, match=str(MAX_OBJECTS)):
        run("qc.collect", objects=None)
    with pytest.raises(InvalidParams):
        run("qc.collect", objects=[f"O{i}" for i in range(MAX_OBJECTS + 1)])
    assert len(run("qc.collect", objects=[f"O{i}" for i in range(MAX_OBJECTS)])["objects"]) == (
        MAX_OBJECTS
    )


def test_transform_only_leaves_out_the_slow_measurements() -> None:
    obj = cube("Crate")
    obj.scale = (2, 1, 1)
    f = facts_of("Crate", transform_only=True)
    assert f["scale"] == pytest.approx([2, 1, 1]) and f["dimensions_m"] == pytest.approx([2, 1, 1])
    for slow in ("health", "uv", "slots", "materials"):
        assert slow not in f
    parsed = AssetFacts.model_validate(run("qc.collect", objects=["Crate"], transform_only=True))
    assert parsed.objects[0].health is None and parsed.objects[0].uv is None, "None = not measured"


# --- UVs, materials, textures --------------------------------------------------------------------


def textured(tmp_path: Path) -> Any:
    """A cube with a generated UV map and a PBR material whose base colour file is deleted."""
    obj = cube("Crate")
    run("uv.generate", objects=["Crate"], texture_size=256, margin_px=4)
    good = write_png(tmp_path / "good.png", 64, 64)
    gone = write_png(tmp_path / "gone.png", 64, 64)
    run(
        "materials.create_pbr",
        name="Paint",
        textures={"base_color": str(good), "roughness": str(gone)},
    )
    run("materials.apply", objects=["Crate"], material="Paint")
    gone.unlink()
    return obj


def test_uv_material_and_texture_facts_reflect_the_scene(tmp_path: Path) -> None:
    textured(tmp_path)
    f = facts_of("Crate", texture_size=256, margin_px=4)
    assert [m["name"] for m in f["uv"]["maps"]] == ["UVMap"] and f["uv"]["active_map"] == "UVMap"
    assert f["uv"]["texture_size"] == 256 and f["uv"]["margin_px"] == 4
    assert f["uv"]["metrics"]["islands"] >= 1 and f["uv"]["metrics"]["faces"] == 6
    assert [s["material"] for s in f["slots"]] == ["Paint"] and f["slots"][0]["faces"] == 6
    [mat] = f["materials"]
    assert mat["name"] == "Paint" and mat["uses_nodes"] is True
    by_slot = {t["slot"]: t for t in mat["textures"]}
    assert by_slot["base_color"]["file_exists"] is True and by_slot["base_color"]["size_px"] == [
        64,
        64,
    ]
    assert by_slot["base_color"]["power_of_two"] is True
    assert by_slot["roughness"]["file_exists"] is False, "the deleted file is reported missing"
    assert by_slot["roughness"]["color_space"] == "Non-Color"
    assert by_slot["base_color"]["color_space"] in ("sRGB", "Utility - sRGB - Texture")


def test_an_object_without_uvs_or_materials_says_so() -> None:
    cube("Bare")
    f = facts_of("Bare")
    assert f["uv"]["maps"] == [] and f["uv"]["metrics"] is None and f["slots"] == []


def test_the_worker_payload_matches_the_server_fact_models(tmp_path: Path) -> None:
    """The contract: what the worker measures must parse into what the rules read, unchanged."""
    textured(tmp_path)
    cube("Bare")
    raw = run("qc.collect", objects=None, texture_size=256, margin_px=4)
    parsed = AssetFacts.model_validate(raw)
    assert [o.name for o in parsed.objects] == [o["name"] for o in raw["objects"]]
    crate = next(o for o in parsed.objects if o.name == "Crate")
    assert crate.health is not None and crate.health.closed is True
    assert crate.uv is not None and crate.uv.metrics is not None and crate.uv.metrics.islands >= 1
    assert crate.materials[0].textures[0].node
    assert parsed.unit_system == "METRIC"
    for key in ("health", "uv", "slots", "materials"):
        assert key in raw["objects"][0], f"the worker stopped reporting {key}"


# --- inspect.mesh ---------------------------------------------------------------------------------


def test_inspect_mesh_measures_the_modifier_result_or_the_raw_mesh() -> None:
    cube("Row")
    run(
        "modeling.modifier",
        **{"object": "Row", "action": "add", "name": "Row", "apply": False},
        type="array",
        settings={"count": 3, "relative_offset": [1, 0, 0]},
        max_tris=100000,
    )
    live = run("inspect.mesh", objects=["Row"])["results"][0]
    raw = run("inspect.mesh", objects=["Row"], evaluated=False)["results"][0]
    assert live["evaluated"] is True and raw["evaluated"] is False
    assert live["modifiers"] == raw["modifiers"] == 1
    assert (raw["health"]["faces"], raw["health"]["triangulated"]) == (6, 12)
    assert (live["health"]["faces"], live["health"]["triangulated"]) == (18, 36)
    # size and bounds follow the same choice as the health block, so the numbers agree
    assert raw["dimensions_m"] == pytest.approx([1, 1, 1])
    assert live["dimensions_m"] == pytest.approx([3, 1, 1])
    assert raw["bounds_world"]["min"] == pytest.approx([-0.5, -0.5, -0.5])
    assert raw["bounds_world"]["max"] == pytest.approx([0.5, 0.5, 0.5])
    assert live["bounds_world"]["min"] == pytest.approx([-0.5, -0.5, -0.5])
    assert live["bounds_world"]["max"] == pytest.approx([2.5, 0.5, 0.5])


def test_raw_size_includes_object_scale_and_placement() -> None:
    obj = cube("Crate")
    obj.scale = (2, 1, 3)
    obj.location = (10, 0, 0)
    raw = run("inspect.mesh", objects=["Crate"], evaluated=False)["results"][0]
    assert raw["dimensions_m"] == pytest.approx([2, 1, 3])
    assert raw["bounds_world"]["min"] == pytest.approx([9, -0.5, -1.5])
    assert raw["bounds_world"]["max"] == pytest.approx([11, 0.5, 1.5])
    live = run("inspect.mesh", objects=["Crate"])["results"][0]
    assert (
        live["dimensions_m"] == raw["dimensions_m"] and live["bounds_world"] == raw["bounds_world"]
    )


def test_an_empty_mesh_is_measured_as_zero_size() -> None:
    mesh = bpy.data.meshes.new("Nothing")
    bpy.context.scene.collection.objects.link(bpy.data.objects.new("Nothing", mesh))
    raw = run("inspect.mesh", objects=["Nothing"], evaluated=False)["results"][0]
    assert raw["dimensions_m"] == [0.0, 0.0, 0.0] and raw["health"]["verts"] == 0


def test_inspect_mesh_can_skip_the_intersection_heuristic() -> None:
    cube("A")
    cube("B")
    out = run("inspect.mesh", objects=["A", "B"], check_intersections=False)
    assert [r["object"] for r in out["results"]] == ["A", "B"]
    for result in out["results"]:
        assert MeshInspection.model_validate(result).health.self_intersecting_face_pairs == 0
