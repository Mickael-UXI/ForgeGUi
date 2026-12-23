"""Models from parts and the R15 clips, against a real Blender."""

from __future__ import annotations

from typing import Any

import pytest

from forge_studio import roblox_clips
from forge_studio.context import AppContext
from forge_studio.models.creation import CharacterClip
from tests.helpers import call

pytestmark = pytest.mark.blender

BLADE = [[-0.03, 0], [0.03, 0], [0.026, 0.2], [0, 0.3], [-0.026, 0.2]]
STEEL = "#C9D1DB"


def box(name: str, at: list[float], **more: Any) -> dict[str, Any]:
    return {"name": name, "shape": "box", "size": [1, 1, 1], "at": at, "bevel": 0.05, **more}


async def test_every_shape_is_closed_and_stands_on_the_ground(app: AppContext) -> None:
    parts = [
        {"name": "base", "shape": "lathe", "profile": [[0.5, 0], [0.5, 0.2], [0, 0.3]], "sides": 8,
         "bevel": 0.02},
        {"name": "ring", "shape": "lathe", "sides": 16, "at": [0, 0, 0.2],
         "profile": [[0.4, -0.1], [0.55, -0.1], [0.55, 0.1], [0.4, 0.1], [0.4, -0.1]]},
        {"name": "horn", "shape": "tube", "path": [[0.2, 0, 0.1], [0.5, 0, 0.6], [0.4, 0, 1]],
         "widths": [[0.2, 0.2], [0.1, 0.1], [0, 0]], "smooth_steps": 4, "mirror": True},
        {"name": "blade", "shape": "plate", "outline": BLADE, "thickness": 0.02, "edge": 0.012,
         "at": [0, 0, 0.2], "color": STEEL},
        {"name": "core", "shape": "ball", "size": [0.3, 0.3, 0.3], "at": [0, 0, 0.3]},
        {"name": "foot", "shape": "box", "size": [0.2, 0.2, 0.2], "at": [0.4, 0, 0], "around": 4,
         "taper": 0.5, "bevel": 0.02, "bevel_steps": 2},
    ]  # fmt: skip
    made = await call(app, "forge_build_model", name="Totem", parts=parts, height=2)
    assert made.ok, made.summary
    assert made.data.object.dimensions_m[2] == pytest.approx(2, abs=0.01)
    assert made.data.findings == []
    assert {p.name: p.pieces for p in made.data.parts}["foot"] == 4
    assert sum(p.tris for p in made.data.parts) == made.data.object.tris
    facts = (await call(app, "forge_inspect_mesh", objects=["Totem"])).data
    health = facts.results[0].health
    assert health.boundary_edges == 0 and health.non_manifold_edges == 0


async def test_what_looks_wrong_is_named(app: AppContext) -> None:
    parts = [
        box("body", [0, 0, 0]), box("lost", [0, 0, 3]), box("raw", [0.4, 0, 0.8], bevel=0),
        box("skin", [0.5, 0, 0], color="red"),
    ]  # fmt: skip
    made = await call(app, "forge_build_model", name="Bad", parts=parts)
    assert made.ok, made.summary
    said = " ".join(made.data.findings)
    assert "lost hangs in the air" in said and "body and skin lie in the same plane" in said
    assert "raw." in said and "body hangs" not in said


async def test_a_model_is_replaced_only_when_it_was_built_here(app: AppContext) -> None:
    await call(app, "forge_create_3d_object", primitive="cube", name="Mine")
    refused = await call(
        app, "forge_build_model", name="Mine", parts=[box("a", [0, 0, 0])], replace=True
    )
    assert not refused.ok and "not built with this tool" in refused.summary
    first = await call(app, "forge_build_model", name="Box", parts=[box("a", [0, 0, 0])],
                       location=[3, 0, 0])  # fmt: skip
    again = await call(app, "forge_build_model", name="Box", replace=True,
                       parts=[box("a", [0, 0, 0]), box("b", [0, 0, 0.7])])  # fmt: skip
    assert first.ok and again.ok, again.summary
    assert again.data.object.name == "Box" and again.data.object.location[0] == 3
    assert again.data.snapshot_id


async def test_an_edge_that_does_not_fit_says_which_part(app: AppContext) -> None:
    blade = {"name": "blade", "shape": "plate", "outline": BLADE, "edge": 0.2}
    bad = await call(app, "forge_build_model", name="Knife", parts=[blade])
    assert not bad.ok and "part blade" in bad.summary and "too wide" in bad.summary


async def test_r15_clips_move_a_humanoid_and_its_weapon(app: AppContext) -> None:
    assert {c.value for c in CharacterClip} >= set(roblox_clips.names())
    made = await call(
        app, "forge_create_character", name="Ninja", role="ninja", right_hand="katana"
    )
    assert made.ok and "RightItem" in made.data.rig.bones
    moved = await call(
        app,
        "forge_animate_character",
        target="Ninja",
        clips=["walk", "katana_sacar", "katana_idle"],
    )
    assert moved.ok, moved.summary
    draw, idle = moved.data.clips[1:]
    assert draw.name == "Ninja_Katana_sacar" and draw.seconds == pytest.approx(0.95, abs=0.05)
    assert not draw.loop and idle.loop
    await call(app, "forge_create_character", name="Dog", kind="quadruped")
    assert not (await call(app, "forge_animate_character", target="Dog", clips=["dash"])).ok
