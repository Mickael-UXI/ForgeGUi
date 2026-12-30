"""Creatures and props in studs."""

from __future__ import annotations

from forge_studio.context import AppContext
from forge_studio.models.common import ToolOutput
from forge_studio.models.creation import PropData
from forge_studio.models.creatures import (
    BuildCreatureInput,
    CreateBlockPropInput,
    CreateCreatureInput,
    CreatureData,
)
from forge_studio.tools.registry import ToolCallContext, ToolHints, forge_tool


def _said(verb: str, data: CreatureData) -> str:
    clips = ", ".join(c.name.rsplit("_", 1)[-1] for c in data.clips) or "no clips"
    return (
        f"{verb} '{data.object.name}' with {data.object.tris} triangles, "
        f"{len(data.rig.bones)} bones and {clips}."
    )


@forge_tool(
    name="forge_create_creature",
    title="Create a creature",
    group="animation",
    what="Builds one of 17 finished creatures in studs for Roblox: guardians, bosses, pets, a hero and an R6 outfit, rounded unless look is 'blocks'. Each is one coloured mesh on a skeleton with its own clips (Idle, Walk, attacks, roars) and marks such as Windup and Hit.",
    when="For a boss, a guardian or a pet with a finished look, or to see how a good one is built before you make your own with forge_build_creature. Another hue is the same creature in another colour, not a new one.",
    returns="The mesh, its skeleton, and the clips with their marks in seconds.",
    input_model=CreateCreatureInput,
    data_model=CreatureData,
    hints=ToolHints(),
    engine="procedural",
    requires_blender=True,
    units=True,
    example={"kind": "maned_wolf", "name": "Wolf"},
)
async def create_creature(
    app: AppContext, params: CreateCreatureInput, ctx: ToolCallContext
) -> ToolOutput[CreatureData]:
    data, warnings = await app.creation.creature(params)
    return ToolOutput(
        summary=_said("Created", data), data=data, warnings=warnings,
        next_steps=["forge_render_preview", "forge_manage_animation", "forge_export_asset"],
    )  # fmt: skip


@forge_tool(
    name="forge_build_creature",
    title="Build your own creature",
    group="animation",
    what="Builds a creature from pieces that you describe: shapes on a grid (rounded unless look is 'blocks'), tubes with leaves, feathers or scales, horns, crystals, eyes. Every piece gets a bone at its joint, one side can be mirrored, shapes can melt into one skin, and ready motions for two or four legs move it at once.",
    when="For a pet, monster or boss that nobody has. Write its one idea in a sentence first, then the big shapes, then layers, then small things. Render it, change the pieces, delete the old one and call it again.",
    returns="The mesh, its skeleton, and the clips with their marks in seconds.",
    input_model=BuildCreatureInput,
    data_model=CreatureData,
    hints=ToolHints(),
    engine="procedural",
    requires_blender=True,
    units=True,
    example={
        "name": "Chick", "height": 0.72, "cell": 0.08, "motion": "quadruped",
        "pieces": [
            {"name": "Torso", "pivot": [0, 0, 0.24], "shapes": [
                {"shape": "block_ball", "at": [0, 0, 4.5], "size": [6, 6, 5], "square": 4, "colors": ["#FFD23F", "#FFC928"]}]},
            {"name": "Head", "pivot": [0, -0.08, 0.48], "parent": "Torso", "shapes": [
                {"shape": "blocks", "at": [-2, -4, 6], "size": [4, 4, 3], "colors": ["#FFD23F", "#FFDB66"]},
                {"shape": "blocks", "at": [-1, -5, 6], "size": [2, 1, 1], "colors": ["#F08A24"], "surface": "plain"},
                {"shape": "blocks", "at": [-3, -3, 7], "size": [1, 1, 1], "colors": ["#1C1220"], "surface": "plain"},
                {"shape": "blocks", "at": [2, -3, 7], "size": [1, 1, 1], "colors": ["#1C1220"], "surface": "plain"}]},
            {"name": "RightFrontLeg", "pivot": [-0.12, 0, 0.24], "parent": "Torso", "mirror": True, "shapes": [
                {"shape": "blocks", "at": [-2, -1, 0], "size": [1, 2, 3], "colors": ["#F08A24"], "surface": "plain"}]},
        ],
    },
)  # fmt: skip
async def build_creature(
    app: AppContext, params: BuildCreatureInput, ctx: ToolCallContext
) -> ToolOutput[CreatureData]:
    data, warnings = await app.creation.own_creature(params)
    return ToolOutput(
        summary=_said("Built", data), data=data, warnings=warnings,
        next_steps=["forge_render_preview", "forge_set_keyframes", "forge_export_asset"],
    )  # fmt: skip


@forge_tool(
    name="forge_create_block_prop",
    title="Create a block prop",
    group="world",
    what="Only for who wants a toy-brick or voxel world. Builds one of 107 map props made of studded blocks: trees, light versions of them for the far view, cacti, flowers, houses, a windmill, fences, gates, clouds, and floors, banks, peaks and rivers of six biomes. All blocks have one size, so everything fits together.",
    when="For Roblox maps in the look of toy bricks. For smooth low-poly props use forge_create_prop; do not mix the two in one map.",
    returns="The object with its size, triangles and materials.",
    input_model=CreateBlockPropInput,
    data_model=PropData,
    hints=ToolHints(),
    engine="procedural",
    requires_blender=True,
    units=True,
    example={"kind": "house_blue", "location": [4, 0, 0]},
)
async def create_block_prop(
    app: AppContext, params: CreateBlockPropInput, ctx: ToolCallContext
) -> ToolOutput[PropData]:
    data, warnings = await app.creation.block_prop(params)
    return ToolOutput(
        summary=f"Created {params.kind} '{data.object.name}' with {data.object.tris} triangles.",
        data=data, warnings=warnings,
        next_steps=["forge_scatter_objects", "forge_duplicate_object", "forge_render_preview"],
    )  # fmt: skip
