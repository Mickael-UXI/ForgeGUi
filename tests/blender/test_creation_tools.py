"""Characters, animation, props and maps against a real Blender."""

from __future__ import annotations

import pytest

from forge_studio.context import AppContext
from tests.helpers import call, skip_if_the_addon_is_incomplete

pytestmark = pytest.mark.blender


async def test_a_character_walks_and_keeps_its_clips_in_the_export(app: AppContext) -> None:
    made = await call(
        app, "forge_create_character", name="Hero", height=1.8, colors={"top": "#00FF00"}
    )
    assert made.ok, made.summary
    hero = made.data
    assert hero.object.name == "Hero" and hero.rig.kind == "humanoid"
    assert hero.object.dimensions_m[2] == pytest.approx(1.8, abs=0.08)
    assert "Head" in hero.rig.bones and hero.rig.meshes == ["Hero"]

    moved = await call(app, "forge_animate_character", target="Hero", clips=["idle", "walk"])
    assert moved.ok, moved.summary
    assert len(moved.data.clips) == 2 and [c.active for c in moved.data.clips] == [False, True]
    assert moved.data.snapshot_id
    listed = await call(app, "forge_list_animations", target="Hero")
    assert {c.name for c in listed.data.clips} == {c.name for c in moved.data.clips}
    assert (await call(app, "forge_list_animations", target="Nobody")).data.clips == []

    result = await call(app, "forge_export_asset", format="glb", name="hero")
    skip_if_the_addon_is_incomplete(result)
    assert result.ok, result.summary
    assert result.data.roundtrip.ok and len(result.data.animations) == 2
    still = await call(app, "forge_export_asset", format="glb", name="still", animations=False)
    assert still.ok and still.data.animations == []


async def test_a_render_can_show_a_moment_of_a_clip(app: AppContext) -> None:
    await call(app, "forge_create_character", name="Dog", kind="quadruped", height=0.7)
    clip = (await call(app, "forge_animate_character", target="Dog", clips=["jump"])).data.clips[0]
    small = {"width": 64, "height": 64, "samples": 1, "clip": clip.name}
    first = await call(app, "forge_render_preview", **small)
    later = await call(app, "forge_render_preview", clip_time=clip.seconds / 2, **small)
    assert first.ok and later.ok, later.summary
    assert first.data.image.mean_rgb != later.data.image.mean_rgb
    unknown = await call(app, "forge_render_preview", **{**small, "clip": "Nothing"})
    assert not unknown.ok


async def test_own_keyframes_and_what_a_quadruped_cannot_do(app: AppContext) -> None:
    await call(app, "forge_create_character", name="Hero")
    nod = [
        {"time": t, "bone": "Head", "rotation_deg": [x, 0, 0]}
        for t, x in ((0, 0), (0.5, 20), (1, 0))
    ]
    made = await call(
        app, "forge_set_keyframes", target="Hero", name="Nod", keyframes=nod, loop=True
    )
    assert made.ok, made.summary
    clip = made.data.clips[0]
    assert clip.seconds == pytest.approx(1.0, abs=0.05) and clip.loop

    wrong = [{**k, "bone": "Tail9"} for k in nod]
    refused = await call(app, "forge_set_keyframes", target="Hero", name="Bad", keyframes=wrong)
    assert not refused.ok
    names = {c.name for c in (await call(app, "forge_list_animations")).data.clips}
    assert names == {clip.name}, "a refused clip must leave nothing behind"

    await call(app, "forge_create_character", name="Cat", kind="quadruped", height=0.4)
    assert not (await call(app, "forge_animate_character", target="Cat", clips=["wave"])).ok

    renamed = await call(
        app, "forge_manage_animation", clip=clip.name, action="rename", new_name="Yes"
    )
    assert renamed.ok and "Yes" in {c.name for c in renamed.data.clips}
    assert (await call(app, "forge_manage_animation", clip="Yes", action="delete")).data.clips == []


async def test_a_clip_can_be_read_changed_and_written_again(app: AppContext) -> None:
    await call(app, "forge_create_character", name="Hero")
    turned = {
        "time": 0.5,
        "bone": "LeftUpperArm",
        "rotation_deg": [10, 20, 30],
        "location": [0, 0, 0.1],
    }
    keys = [
        {"time": 0, "bone": "LeftUpperArm", "rotation_deg": [0, 0, 0], "location": [0, 0, 0]},
        turned,
    ]
    made = await call(
        app,
        "forge_set_keyframes",
        target="Hero",
        name="Lift",
        keyframes=keys,
        interpolation="linear",
    )
    assert made.ok, made.summary
    read = (await call(app, "forge_list_animations", keyframes_of="Hero_Lift")).data.keys
    assert (read.target, read.interpolation, read.loop) == ("Hero_Rig", "linear", False)
    assert [k.time for k in read.keyframes] == [0, 0.5]
    last = read.keyframes[1]
    assert last.bone == "LeftUpperArm"
    assert last.rotation_deg == pytest.approx([10, 20, 30], abs=0.01)
    assert last.location == pytest.approx([0, 0, 0.1], abs=0.001)

    made = await call(app, "forge_animate_character", target="Hero", clips=["walk"])
    name = made.data.clips[0].name
    walk = (await call(app, "forge_list_animations", keyframes_of=name)).data.keys
    again = await call(app, "forge_set_keyframes", target="Hero", name="mine", loop=True, interpolation=walk.interpolation,
                       keyframes=[k.model_dump(exclude_none=True) for k in walk.keyframes])  # fmt: skip
    assert again.ok, again.summary
    mine = (await call(app, "forge_list_animations", keyframes_of="Hero_mine")).data.keys
    for a, b in zip(walk.keyframes, mine.keyframes, strict=True):
        assert a.bone == b.bone and a.rotation_deg == pytest.approx(b.rotation_deg, abs=0.05)


async def test_a_mesh_without_bones_gets_a_skeleton(app: AppContext) -> None:
    for name, size, place in (
        ("Body", [0.5, 0.3, 0.7], [0, 0, 1.15]), ("Skull", [0.3, 0.3, 0.3], [0, 0, 1.65]),
        ("ArmL", [0.6, 0.15, 0.15], [0.55, 0, 1.4]), ("ArmR", [0.6, 0.15, 0.15], [-0.55, 0, 1.4]),
        ("LegL", [0.18, 0.2, 0.8], [0.14, 0, 0.4]), ("LegR", [0.18, 0.2, 0.8], [-0.14, 0, 0.4]),
    ):  # fmt: skip
        await call(
            app, "forge_create_3d_object", primitive="cube", name=name, dimensions=size,
            location=place,
        )  # fmt: skip
    joined = await call(
        app, "forge_join_objects", names=["Body", "Skull", "ArmL", "ArmR", "LegL", "LegR"]
    )
    assert joined.ok, joined.summary
    rigged = await call(app, "forge_add_rig", object="Body", kind="humanoid")
    assert rigged.ok, rigged.summary
    assert rigged.data.weights in {"heat", "distance"}
    assert (await call(app, "forge_animate_character", target="Body", clips=["walk"])).ok
    # Deleting the mesh takes its skeleton along.
    assert (await call(app, "forge_delete_object", names=["Body"])).ok
    assert (await call(app, "forge_list_animations")).data.rigs == []


async def test_moving_a_character_moves_its_skeleton(app: AppContext) -> None:
    await call(app, "forge_create_character", name="Hero")
    moved = await call(app, "forge_transform_object", names=["Hero"], location=[3, 0, 0])
    assert moved.ok, moved.summary
    await call(app, "forge_animate_character", target="Hero", clips=["walk"])
    seen = await call(app, "forge_inspect_asset", names=["Hero"])
    hero = seen.data.objects[0]
    middle = (hero.bounds_world["min"][0] + hero.bounds_world["max"][0]) / 2
    assert middle == pytest.approx(3.0, abs=0.4)


async def test_props_terrain_and_scattering(app: AppContext) -> None:
    coin = await call(app, "forge_create_prop", kind="coin", name="Coin", height=0.5)
    assert coin.ok and coin.data.object.dimensions_m[2] == pytest.approx(0.5, abs=0.02)
    spin = await call(app, "forge_animate_object", target="Coin", clip="spin", seconds=2)
    assert spin.ok and spin.data.clips[0].seconds == pytest.approx(2, abs=0.1)

    rock = await call(app, "forge_create_prop", kind="rock", name="Rock", seed=3)
    ground = await call(app, "forge_create_terrain", kind="hills", size=30, height=2, detail=20)
    assert rock.ok and ground.ok, ground.summary
    placed = await call(
        app, "forge_scatter_objects", sources=["Rock"], surface="Terrain", count=20, gap=2
    )
    assert placed.ok, placed.summary
    assert 5 <= placed.data.placed <= 20 and placed.data.snapshot_id


async def test_a_map_is_the_same_for_the_same_seed(app: AppContext) -> None:
    first = await call(app, "forge_create_map", kind="forest", size=30, seed=5, density=0.5)
    assert first.ok, first.summary
    second = await call(
        app, "forge_create_map", kind="forest", size=30, seed=5, density=0.5, name="Again"
    )
    assert first.data.counts == second.data.counts and first.data.tris == second.data.tris
    assert first.data.collection != second.data.collection
