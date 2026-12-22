"""Props, terrain, scattering and whole maps."""

from __future__ import annotations

from forge_studio.context import AppContext
from forge_studio.models.common import ToolOutput
from forge_studio.models.creation import (
    CreateMapInput,
    CreatePropInput,
    CreateTerrainInput,
    MapData,
    PropData,
    ScatterData,
    ScatterInput,
    TerrainData,
)
from forge_studio.tools.registry import ToolCallContext, ToolHints, forge_tool


@forge_tool(
    name="forge_create_prop",
    title="Create a prop",
    group="world",
    what="Builds a finished, coloured low-poly prop as one mesh that stands on the ground: trees, rocks, crystals, crates, chests, houses, towers, bridges, swords, shields, potions, coins, furniture and more. A seed varies the natural ones.",
    when="When the wanted thing is in the list; it is faster and cleaner than building it from primitives. Change it afterwards like any other mesh.",
    returns="The object with its size, triangles and materials.",
    input_model=CreatePropInput,
    data_model=PropData,
    hints=ToolHints(),
    engine="procedural",
    requires_blender=True,
    units=True,
    example={"kind": "chest", "name": "TreasureChest", "location": [1, 0, 0]},
)
async def create_prop(
    app: AppContext, params: CreatePropInput, ctx: ToolCallContext
) -> ToolOutput[PropData]:
    data, warnings = await app.creation.prop(params)
    return ToolOutput(
        summary=f"Created the {params.kind.value} '{data.object.name}' with {data.object.tris} triangles.",
        data=data, warnings=warnings,
        next_steps=["forge_scatter_objects", "forge_animate_object", "forge_render_preview"],
    )  # fmt: skip


@forge_tool(
    name="forge_create_terrain",
    title="Create terrain",
    group="world",
    what="Builds a coloured low-poly landscape from noise: hills, mountains, island, canyon or plains, with grass, rock, sand and snow by height and slope, and water if wanted.",
    when="As the ground of a level. For a finished place with trees and buildings use forge_create_map.",
    returns="The ground, and the water when it was asked for.",
    input_model=CreateTerrainInput,
    data_model=TerrainData,
    hints=ToolHints(),
    engine="procedural",
    requires_blender=True,
    units=True,
    example={"kind": "island", "size": 60, "height": 9, "water": True, "seed": 4},
)
async def create_terrain(
    app: AppContext, params: CreateTerrainInput, ctx: ToolCallContext
) -> ToolOutput[TerrainData]:
    data, warnings = await app.creation.terrain(params)
    return ToolOutput(
        summary=f"Created {params.kind} of {params.size:g} m with {data.objects[0].tris} triangles.",
        data=data, warnings=warnings,
        next_steps=["forge_create_prop", "forge_scatter_objects", "forge_render_preview"],
    )  # fmt: skip


@forge_tool(
    name="forge_scatter_objects",
    title="Scatter objects over a surface",
    group="world",
    what="Places many copies of one or more meshes on a surface, with a smallest distance, a limit for the slope and the height, and random turns and sizes. The copies share their mesh, so files stay small.",
    when="For forests, stones, grass and rubble on terrain. The sources stay where they are; move or delete them afterwards.",
    returns="How many fit, the collection that holds them and the snapshot id.",
    input_model=ScatterInput,
    data_model=ScatterData,
    hints=ToolHints(),
    engine="procedural",
    requires_blender=True,
    units=True,
    example={"sources": ["Pine", "Rock"], "surface": "Terrain", "count": 80, "gap": 2},
)
async def scatter_objects(
    app: AppContext, params: ScatterInput, ctx: ToolCallContext
) -> ToolOutput[ScatterData]:
    data, warnings = await app.creation.scatter(params)
    return ToolOutput(
        summary=f"Placed {data.placed} of {params.count} copies on '{params.surface}'.",
        data=data, warnings=warnings, next_steps=["forge_render_preview", "forge_undo"],
    )  # fmt: skip


@forge_tool(
    name="forge_create_map",
    title="Create a map",
    group="world",
    what="Builds a whole small place in one step: an island, forest, village, mountains or canyon with ground, water, plants, stones and buildings, all in one collection.",
    when="For a first playable level or a backdrop. The same seed gives the same map. Large and dense maps cost triangles; the answer says how many.",
    returns="The ground, what was placed and how often, the total of objects and triangles, and the snapshot id.",
    input_model=CreateMapInput,
    data_model=MapData,
    hints=ToolHints(),
    engine="procedural",
    requires_blender=True,
    units=True,
    example={"kind": "village", "size": 60, "seed": 7},
)
async def create_map(
    app: AppContext, params: CreateMapInput, ctx: ToolCallContext
) -> ToolOutput[MapData]:
    data, warnings = await app.creation.map(params)
    placed = ", ".join(f"{n} {kind}" for kind, n in data.counts.items())
    return ToolOutput(
        summary=f"Built the {params.kind} '{data.collection}' with {data.tris} triangles: {placed}.",
        data=data, warnings=warnings,
        next_steps=["forge_render_preview", "forge_create_character", "forge_export_asset"],
    )  # fmt: skip
