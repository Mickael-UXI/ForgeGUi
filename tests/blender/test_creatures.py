"""Creatures and block props against a real Blender."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, get_args

import pytest

from forge_studio.context import AppContext
from forge_studio.models.creatures import BlockProp, ReadyCreature
from tests.helpers import call, skip_if_the_addon_is_incomplete

pytestmark = pytest.mark.blender

CHICK: dict[str, Any] = {
    "name": "Chick", "height": 0.72, "cell": 0.08, "motion": "quadruped",
    "pieces": [
        {"name": "Torso", "pivot": [0, 0, 0.24], "shapes": [
            {"shape": "block_ball", "at": [0, 0, 4.5], "size": [6, 6, 5], "square": 4,
             "colors": ["#FFD23F", "#FFC928"]}]},
        {"name": "Head", "pivot": [0, -0.08, 0.48], "parent": "Torso", "shapes": [
            {"shape": "blocks", "at": [-2, -4, 6], "size": [4, 4, 3], "colors": ["#FFD23F"]}]},
        {"name": "RightFrontLeg", "pivot": [-0.12, 0, 0.24], "parent": "Torso", "mirror": True,
         "shapes": [{"shape": "blocks", "at": [-2, -1, 0], "size": [1, 2, 3], "colors": ["#F08A24"],
                     "surface": "plain"}]},
    ],
}  # fmt: skip


def test_the_names_are_those_of_the_engine() -> None:
    creatures = pytest.importorskip("blender_runtime.forgekit.creatures")
    blocks = pytest.importorskip("blender_runtime.forgekit.blocks")
    assert set(get_args(ReadyCreature)) == set(creatures.NAMES)
    assert set(get_args(BlockProp)) == set(blocks.IDS)
    assert set(blocks.IDS.values()) == set(blocks.PROPS)


@pytest.mark.parametrize("part", range(3))
async def test_the_ready_creatures_stand_and_move(app: AppContext, part: int) -> None:
    for kind in get_args(ReadyCreature)[part::3]:
        made = await call(app, "forge_create_creature", kind=kind, name=kind, height=2)
        assert made.ok, made.summary
        beast = made.data
        assert beast.object.dimensions_m[2] == pytest.approx(2, rel=0.2), kind  # it breathes
        assert beast.rig.kind == "creature" and beast.rig.meshes == [kind]
        assert 5 < len(beast.rig.bones) < 60 and beast.object.tris < 40_000, kind
        if kind == "cowboy_outfit":
            assert beast.clips == []
            continue
        assert "Idle" in {c.name.rsplit("_", 1)[-1] for c in beast.clips}, kind
        assert sum(c.active for c in beast.clips) == 1
        for clip in beast.clips:
            assert all(0 <= at <= clip.seconds + 0.05 for _, at in clip.marks), (kind, clip)


@pytest.mark.parametrize(
    ("tool", "wish"),
    [
        ("forge_create_creature", {"kind": "lily_dragon"}),
        ("forge_build_creature", CHICK),
        ("forge_create_character", {"role": "ninja"}),
    ],
)
async def test_what_is_made_looks_where_it_is_told_to(
    app: AppContext, tool: str, wish: dict[str, Any]
) -> None:
    made = await call(app, tool, **wish, location=[1, 2, 0.5], rotation_deg=90)
    assert made.ok, made.summary
    scene = (await call(app, "forge_inspect_scene")).data
    rig = next(o for o in scene.objects if o.name == made.data.rig.name)
    assert rig.location == pytest.approx([1, 2, 0.5]) and rig.rotation_deg[2] == pytest.approx(90)


async def test_a_creature_keeps_its_clips_and_marks(app: AppContext) -> None:
    made = await call(app, "forge_create_creature", kind="maned_wolf", name="Wolf", hue=120)
    assert made.ok, made.summary
    strike = next(c for c in made.data.clips if c.name.endswith("Strike"))
    assert {"Hit"} <= {name for name, _ in strike.marks}
    small = {"width": 64, "height": 64, "samples": 1, "clip": strike.name}
    first = await call(app, "forge_render_preview", **small)
    later = await call(app, "forge_render_preview", clip_time=dict(strike.marks)["Hit"], **small)
    assert first.data.image.mean_rgb != later.data.image.mean_rgb
    refused = await call(app, "forge_animate_character", target="Wolf", clips=["walk"])
    assert not refused.ok and "its own clips" in refused.summary

    result = await call(app, "forge_export_asset", format="glb", name="wolf")
    skip_if_the_addon_is_incomplete(result)
    assert result.ok, result.summary
    assert result.data.roundtrip.ok and len(result.data.animations) == len(made.data.clips)


async def test_an_own_creature_gets_bones_mirrors_and_motions(app: AppContext) -> None:
    made = await call(app, "forge_build_creature", **CHICK)
    assert made.ok, made.summary
    assert set(made.data.rig.bones) == {"Root", "Torso", "Head", "RightFrontLeg", "LeftFrontLeg"}
    assert {c.name for c in made.data.clips} >= {"Chick_Idle", "Chick_Walk"}
    box = made.data.object
    assert box.dimensions_m[2] == pytest.approx(0.72, abs=0.02)
    facts = await call(app, "forge_inspect_scene")
    chick = next(o for o in facts.data.objects if o.name == "Chick")
    assert chick.tris == box.tris


async def test_smooth_shapes_melt_and_wear_leaves(app: AppContext) -> None:
    pieces = [
        {"name": "Torso", "pivot": [0, 0, 0.6], "fuse": 400, "shapes": [
            {"shape": "ball", "at": [0, 0, 0.7], "size": [0.5, 0.8, 0.5], "colors": ["#3E8F5A"]},
            {"shape": "tube", "path": [[0, -0.2, 0.8], [0, -0.5, 1.1]], "radii": [0.18, 0.12],
             "colors": ["#3E8F5A", "#E8D9A0"]}]},
        {"name": "Head", "pivot": [0, -0.5, 1.1], "parent": "Torso", "shapes": [
            {"shape": "box", "at": [0, -0.65, 1.15], "size": [0.3, 0.4, 0.25], "taper": 0.8,
             "colors": ["#3E8F5A"]},
            {"shape": "horn", "path": [[0.1, -0.6, 1.25], [0.2, -0.5, 1.6]], "radii": [0.05],
             "colors": ["#F2E6C8", "#8A6B3A"]},
            {"shape": "eye", "path": [[0.16, -0.75, 1.2], [0.3, -0.85, 1.2]], "radii": [0.05],
             "colors": ["#101010", "#7CFFB0"]},
            {"shape": "crystal", "path": [[0, -0.6, 1.27], [0, -0.6, 1.5]], "radii": [0.05],
             "colors": ["#62F5FF"], "surface": "glow"}]},
        {"name": "Tail", "pivot": [0, 0.35, 0.7], "parent": "Torso", "shapes": [
            {"shape": "tube", "path": [[0, 0.3, 0.7], [0, 0.8, 0.9], [0, 1.2, 0.8]],
             "radii": [0.12, 0.08, 0.03], "colors": ["#3E8F5A"], "cover": "leaves",
             "cover_colors": ["#2F7A49", "#58B06F"]},
            {"shape": "leaf", "path": [[0, 1.2, 0.8], [0, 1.5, 1]], "radii": [0.1],
             "colors": ["#58B06F"]}]},
    ]  # fmt: skip
    made = await call(app, "forge_build_creature", name="Sprout", height=1.6, pieces=pieces)
    assert made.ok, made.summary
    assert made.data.clips == [] and 400 < made.data.object.tris < 6000
    glow = [m for m in made.data.object.materials if m.startswith("Forge_Neon")]
    assert len(glow) == 2


async def test_a_flat_skin_is_one_closed_surface(app: AppContext) -> None:
    pillow = {"shape": "pillow", "at": [-4, -3, 3], "size": [8, 6, 7], "colors": ["#8A5A34"]}
    torso = {"name": "Torso", "pivot": [0, 0, 0.3], "shapes": [pillow]}
    flat = await call(
        app, "forge_build_creature", name="Flat", height=1, pieces=[torso], skin="flat"
    )
    assert flat.ok, flat.summary
    studs = await call(app, "forge_build_creature", name="Studs", height=1, pieces=[torso])
    assert studs.ok, studs.summary
    checked = await call(app, "forge_validate_asset", objects=["Flat"], profile="game_mobile")
    rules = {f.rule_id for f in checked.data.findings}
    assert checked.data.counts.error == 0 and "geometry.open_edges" not in rules, rules


async def test_what_cannot_be_built_is_said(app: AppContext) -> None:
    orphan = [{**CHICK["pieces"][1], "parent": "Nobody"}]
    missing = await call(app, "forge_build_creature", name="A", pieces=orphan)
    assert not missing.ok and "Nobody" in missing.summary
    ring = [{**CHICK["pieces"][0], "name": a, "parent": b} for a, b in (("A", "B"), ("B", "A"))]
    circle = await call(app, "forge_build_creature", name="A", pieces=ring)
    assert not circle.ok and "each other's parents" in circle.summary
    wall = {"shape": "blocks", "at": [0, 0, 0], "size": [90, 90, 90], "colors": ["#FFFFFF"]}
    huge = [{"name": "Torso", "pivot": [0, 0, 0], "shapes": [wall]}]
    large = await call(app, "forge_build_creature", name="A", pieces=huge)
    assert not large.ok and "too many blocks" in large.summary
    assert (await call(app, "forge_inspect_scene")).data.objects == []


@pytest.mark.parametrize("part", range(4))
async def test_block_props_keep_one_size_of_stud(app: AppContext, part: int) -> None:
    for kind in get_args(BlockProp)[part::4]:
        made = await call(app, "forge_create_block_prop", kind=kind)
        assert made.ok, (kind, made.summary)
        assert 0 < made.data.object.tris < 20_000, kind
    house = await call(app, "forge_create_block_prop", kind="house_blue", name="H", height=5)
    assert house.data.object.dimensions_m[2] == pytest.approx(5, rel=0.01)


@pytest.mark.parametrize("name", ["toucan", "lantern-fox"])
async def test_the_creatures_that_a_skill_shows_can_be_built(app: AppContext, name: str) -> None:
    folder = Path(__file__).parents[2] / "src/forge_studio/skillpack/forge-creatures-and-blocks"
    example = json.loads((folder / f"references/{name}.json").read_text(encoding="utf-8"))
    made = await call(app, "forge_build_creature", **example)
    assert made.ok, made.summary
    assert made.warnings == [] or "project" in made.warnings[0]
    low, high = made.data.object.bounds_world["min"][2], made.data.object.dimensions_m[2]
    assert low == pytest.approx(0, abs=0.02) and high == pytest.approx(example["height"], rel=0.25)


@pytest.mark.parametrize(
    "kind", ["eclipse_jaguar", "macaw", "golden_tamarin", "pink_dolphin", "anteater"]
)
async def test_a_ready_creature_has_no_errors_in_the_quality_check(
    app: AppContext, kind: str
) -> None:
    assert (await call(app, "forge_create_creature", kind=kind, name="Beast")).ok
    checked = await call(app, "forge_validate_asset", objects=["Beast"], profile="game_desktop")
    assert checked.ok, checked.summary
    assert checked.data.counts.error == checked.data.counts.blocker == 0
    # One stud repeats over every face on purpose: no complaint, and no gigabytes to find that out.
    assert not [f for f in checked.data.findings if f.rule_id.startswith("uv.")]


def test_every_block_prop_is_closed_and_far_ones_hang_together() -> None:
    np = pytest.importorskip("numpy")
    blocks = pytest.importorskip("blender_runtime.forgekit.blocks")
    voxel = pytest.importorskip("blender_runtime.forgekit.voxel")
    for name, mesh in blocks.meshes(["Cerca", "Canoa", "Lampiao"]).items():
        sides: dict[tuple[int, int], int] = {}
        for face in mesh.f:
            for a, b in zip(face, (*face[1:], face[0]), strict=True):
                sides[min(a, b), max(a, b)] = sides.get((min(a, b), max(a, b)), 0) + 1
        assert set(sides.values()) == {2}, name
    # A trunk of two cells across a corner of the coarse grid used to vanish in the middle.
    tree = voxel.Vox(1.0)
    tree.box(-1, 0, -1, 2, 16, 2, "#6B4522").box(-5, 16, -5, 10, 6, 10, "#3E8F42")
    far = tree.coarse(2)
    assert len(voxel._touching(far.d)) == 1
    assert {y for _, y, _ in far.d} == set(range(11))
    assert np.isclose(far.cell, 2.0)


@pytest.mark.parametrize("kind", ["golden_tamarin", "pink_dolphin", "anteater", "maned_wolf"])
def test_no_two_faces_of_a_creature_flicker(kind: str) -> None:
    creatures = pytest.importorskip("blender_runtime.forgekit.creatures")
    assert creatures.build(kind).flicker() == []
