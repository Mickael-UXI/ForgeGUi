"""Props, terrain, scattering and whole maps."""

from __future__ import annotations

from pathlib import Path

from forge_studio.context import AppContext
from forge_studio.models.common import ToolOutput
from forge_studio.models.creation import (
    BuildModelInput,
    CreateMapInput,
    CreatePropInput,
    CreateTerrainInput,
    MapData,
    ModelData,
    PropData,
    ScatterData,
    ScatterInput,
    TerrainData,
)
from forge_studio.models.maps import CreateGameMapInput, GameMapData
from forge_studio.models.starters import CreateGameStarterInput, GameStarterData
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
    name="forge_build_model",
    title="Build a model from parts",
    group="world",
    what="Builds one mesh out of up to 200 shaped parts that you describe: beveled boxes, balls, turned profiles, tubes along a path and plates cut from an outline, each with its colour, place and copies (mirrored, in a circle, in a row). It says which parts hang in the air, flicker because they share a plane, or have raw edges.",
    when="For anything that forge_create_prop does not have: weapons, furniture, vehicles, machines, eggs, buildings. Think in silhouettes first: large parts, then the ones that tell what it is, then small ones. Look at a render, change the parts and call it again with replace.",
    returns="The object, the triangles of every part and the findings.",
    input_model=BuildModelInput,
    data_model=ModelData,
    hints=ToolHints(),
    engine="procedural",
    requires_blender=True,
    units=True,
    example={
        "name": "Dagger", "height": 0.45,
        "parts": [
            {"name": "blade", "shape": "plate", "outline": [[-0.03, 0], [0.03, 0], [0.026, 0.2], [0, 0.3], [-0.026, 0.2]],
             "thickness": 0.012, "edge": 0.012, "color": "#C9D1DB", "metallic": 1, "roughness": 0.3, "at": [0, 0, 0.13]},
            {"name": "guard", "shape": "box", "size": [0.13, 0.03, 0.022], "bevel": 0.006, "color": "#C8963C",
             "metallic": 1, "at": [0, 0, 0.13]},
            {"name": "grip", "shape": "lathe", "profile": [[0.012, 0], [0.016, 0.04], [0.013, 0.12]], "sides": 10,
             "smooth": True, "color": "#5A3420", "at": [0, 0, 0.01]},
            {"name": "pommel", "shape": "ball", "size": [0.036, 0.036, 0.036], "detail": 1, "color": "#B0304A", "at": [0, 0, 0.012]},
        ],
    },
)  # fmt: skip
async def build_model(
    app: AppContext, params: BuildModelInput, ctx: ToolCallContext
) -> ToolOutput[ModelData]:
    data, warnings = await app.creation.model(params)
    state = f"{len(data.findings)} thing(s) to look at" if data.findings else "nothing to correct"
    return ToolOutput(
        summary=f"Built '{data.object.name}' from {len(data.parts)} parts with {data.object.tris} triangles; {state}.",
        data=data, warnings=warnings,
        next_steps=["forge_render_preview", "forge_build_model", "forge_validate_asset"],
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
    name="forge_create_game_map",
    title="Create a map for a game",
    group="world",
    what="Builds the whole map of a Roblox game in one step, in the scale of a player: 'Steal a ...' games with a belt and bases, simulators with zones behind gates, tycoons with plots, obbies with stages of jumps, arenas for two teams, and stud-block lanes for speed, race and escape games. Each has a start, a shop, boards, landmarks, cliffs and the plants of its theme, and ways that were measured with the walk and the jump of a player. It is built in Blender and written as a model and as a place for Roblox Studio. Scripts find things by tags: LockPad and BaseGate (steal), ZoneGate, EggStand and Breakable (simulator), Plot, BuyPad and Machine (tycoon), Checkpoint, Stage, Kill, Mover, Spinner, Vanish and Fake (obby), Castle, Flag, TeamSpawn, TeamDoor, CaptureZone and Boost (arena), Checkpoint and Finish (lane), and Shop, Spawn and Leaderboard everywhere; attributes such as PlotId, Slot, Zone, Stage and Team tell which one it is.",
    when="First choice for a map that people will play on, such as 'Steal a Dragon' or '+1 Speed'. Do not build such a map from single shapes. Call it again with replace to try another theme, size or seed. For a landscape without a game use forge_create_map.",
    returns="Where everything belongs (starts, shops, bases and pedestals, zones, pads, checkpoints, teams), what it costs, and the two files for Roblox.",
    input_model=CreateGameMapInput,
    data_model=GameMapData,
    hints=ToolHints(),
    engine="procedural",
    requires_blender=True,
    units=True,
    example={"game": "steal", "theme": "dragon", "title": "Steal a Dragon"},
)
async def create_game_map(
    app: AppContext, params: CreateGameMapInput, ctx: ToolCallContext
) -> ToolOutput[GameMapData]:
    data, artifacts, warnings = await app.game_maps.create(params)
    wide, deep = data.size_studs
    return ToolOutput(
        summary=f"Built the {params.theme} map '{data.collection}' ({params.game}), {wide:g} x {deep:g} studs, with {data.tris} triangles; {data.roblox_parts} parts in Roblox. Its light in forge_render_preview is look '{data.look}'.",
        data=data, artifacts=artifacts, warnings=warnings,
        next_steps=["forge_render_preview", "forge_create_creature", "forge_create_character"],
    )  # fmt: skip


@forge_tool(
    name="forge_create_game_starter",
    title="Start a new game",
    group="world",
    what="Writes a whole Roblox game to start from, not only its map: progress that is saved, a shop, boards of the best, requests that the server checks and screens made for phones. It is a Rojo project (Config and Texts hold every number and word) and a place file that Roblox Studio opens with a double click. The kinds are the tycoon (factories, rebirth, money while away) and the obby (stages, checkpoints, coins, trails, skipping).",
    when="When someone wants a new game, such as 'make me a tycoon' or 'make me an obby'. Change it afterwards through its Config and Texts. For only a map use forge_create_game_map. It never writes over an earlier game.",
    returns="The folder of the project and the place file.",
    input_model=CreateGameStarterInput,
    data_model=GameStarterData,
    hints=ToolHints(),
    engine="procedural",
    example={"game": "tycoon", "theme": "candy", "title": "Doce Fábrica"},
)
async def create_game_starter(
    app: AppContext, params: CreateGameStarterInput, ctx: ToolCallContext
) -> ToolOutput[GameStarterData]:
    data, place = await app.game_starters.create(params)
    return ToolOutput(
        summary=f"Wrote the {params.game} '{data.name}' ({data.files} files) to {data.folder}. Open {Path(data.place_file).name} in Roblox Studio and press Play; README.md says what to check.",
        data=data, artifacts=[place],
    )  # fmt: skip


@forge_tool(
    name="forge_create_map",
    title="Create a map",
    group="world",
    what="Builds a whole small landscape in one step: an island, forest, village, mountains or canyon with ground, water, plants, stones and buildings, all in one collection.",
    when="For a landscape or a backdrop. For the map of a game with bases, shops and starts use forge_create_game_map. The same seed gives the same map. Large and dense maps cost triangles; the answer says how many.",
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
