"""Characters, skeletons and animation."""

from __future__ import annotations

from forge_studio.context import AppContext
from forge_studio.models.common import ToolOutput
from forge_studio.models.creation import (
    AddRigInput,
    AnimateCharacterInput,
    AnimateObjectInput,
    AnimationsData,
    CharacterData,
    ClipsData,
    CreateCharacterInput,
    ExportRobloxClipsInput,
    ListAnimationsInput,
    ManageAnimationInput,
    RobloxClipsData,
    SetKeyframesInput,
)
from forge_studio.tools.registry import ToolCallContext, ToolHints, forge_tool


def _named(data: ClipsData) -> str:
    return ", ".join(f"{c.name} ({c.seconds:g} s)" for c in data.clips)


@forge_tool(
    name="forge_create_character",
    title="Create a character",
    group="animation",
    what="Builds a stylised person or animal as one coloured low-poly mesh that is already tied to a skeleton, ready for animation. It stands on the ground and faces -Y. Height, build, head size, hair, horns and colours can be set.",
    when="For a player, a villager, an enemy or an animal. Then add clips with forge_animate_character. It is a simple stylised body, not a likeness of a person; add armour or tools as separate objects.",
    returns="The mesh, its skeleton with the bone names, and the clips that fit it.",
    input_model=CreateCharacterInput,
    data_model=CharacterData,
    hints=ToolHints(),
    engine="procedural",
    requires_blender=True,
    units=True,
    example={"name": "Hero", "height": 1.7, "colors": {"top": "#8A2BE2"}, "hair": "short"},
)
async def create_character(
    app: AppContext, params: CreateCharacterInput, ctx: ToolCallContext
) -> ToolOutput[CharacterData]:
    data, warnings = await app.creation.character(params)
    return ToolOutput(
        summary=f"Created the {params.kind.value} '{data.object.name}' with {data.object.tris} triangles and {len(data.rig.bones)} bones.",
        data=data, warnings=warnings,
        next_steps=["forge_animate_character", "forge_render_preview", "forge_export_asset"],
    )  # fmt: skip


@forge_tool(
    name="forge_add_rig",
    title="Give a mesh a skeleton",
    group="animation",
    what="Fits a humanoid or quadruped skeleton to a mesh by its size and ties the mesh to it with Blender's automatic weights. Where those fail, the nearest bones are used and a warning says so.",
    when="To animate a model that was built or imported without a skeleton. The mesh has to stand upright, face -Y and be symmetric; the fit is an estimate, so look at a walk before you rely on it.",
    returns="The mesh, the skeleton, how the weights were made and the snapshot id.",
    input_model=AddRigInput,
    data_model=CharacterData,
    hints=ToolHints(),
    engine="procedural",
    requires_blender=True,
    example={"object": "Robot", "kind": "humanoid", "arms": "t_pose"},
)
async def add_rig(
    app: AppContext, params: AddRigInput, ctx: ToolCallContext
) -> ToolOutput[CharacterData]:
    data, warnings = await app.creation.add_rig(params)
    return ToolOutput(
        summary=f"'{data.object.name}' now has the skeleton '{data.rig.name}' with {len(data.rig.bones)} bones (weights by {data.weights}).",
        data=data, warnings=warnings,
        next_steps=["forge_animate_character", "forge_render_preview", "forge_undo"],
    )  # fmt: skip


@forge_tool(
    name="forge_animate_character",
    title="Animate a character",
    group="animation",
    what="Adds ready-made clips to a character that has a Forge skeleton: idle, walk, run, jump, attack, wave, dance, sit and fall, and 27 made for Roblox's R15 body: drawing, swinging and sheathing a katana, greatsword or pistol, block, parry, dodge, dash, a spell, a hero landing. Feet stay on the ground. Every clip is kept next to the others and exported with the model; a clip of the same name is replaced.",
    when="After forge_create_character or forge_add_rig. For your own movement use forge_set_keyframes.",
    returns="The clips with their length, the skeleton and the snapshot id.",
    input_model=AnimateCharacterInput,
    data_model=ClipsData,
    hints=ToolHints(),
    engine="procedural",
    requires_blender=True,
    example={"target": "Hero", "clips": ["idle", "walk", "run", "jump"]},
)
async def animate_character(
    app: AppContext, params: AnimateCharacterInput, ctx: ToolCallContext
) -> ToolOutput[ClipsData]:
    data, warnings = await app.creation.animate_character(params)
    return ToolOutput(
        summary=f"Added {_named(data)}.", data=data, warnings=warnings,
        next_steps=["forge_manage_animation", "forge_render_preview", "forge_export_asset"],
    )  # fmt: skip


@forge_tool(
    name="forge_export_roblox_clips",
    title="Export clips for Roblox",
    group="animation",
    what="Writes R15 clips as KeyframeSequence files (.rbxmx) with their markers (Grab, Hit, Whoosh, Store and others) into the project's exports. With kit it adds the Luau code that plays them without publishing: player, weapon rig, server-side hits and a Rojo project.",
    when="For a game on Roblox. The same clips can be seen here first with forge_animate_character. They work on any R15 avatar; look at them in Studio with a tall and a small one.",
    returns="The files with length, loop and markers, and the files of the kit.",
    input_model=ExportRobloxClipsInput,
    data_model=RobloxClipsData,
    hints=ToolHints(idempotent=True),
    engine="procedural",
    example={"clips": ["katana_sacar", "combo_1", "combo_2", "combo_3"], "kit": True},
)
async def export_roblox_clips(
    app: AppContext, params: ExportRobloxClipsInput, ctx: ToolCallContext
) -> ToolOutput[RobloxClipsData]:
    data, artifacts, warnings = await app.media.roblox_clips(params)
    more = f" and {len(data.kit)} files of the kit" if data.kit else ""
    return ToolOutput(
        summary=f"Wrote {len(data.files)} clip(s){more} to {data.folder}. In Studio: right-click a rig's AnimSaves, Insert from File, then publish it from the Animation Editor.",
        data=data, artifacts=artifacts, warnings=warnings,
        next_steps=["forge_animate_character"],
    )  # fmt: skip


@forge_tool(
    name="forge_animate_object",
    title="Animate an object",
    group="animation",
    what="Adds a ready-made clip to an object without a skeleton: spin, hover, swing, pulse, bounce, shake or open.",
    when="For coins, pickups, doors, chests, lamps and hits. The turning clips turn around the object's origin.",
    returns="The clip with its length and the snapshot id.",
    input_model=AnimateObjectInput,
    data_model=ClipsData,
    hints=ToolHints(),
    engine="procedural",
    requires_blender=True,
    example={"target": "Coin", "clip": "spin", "seconds": 2},
)
async def animate_object(
    app: AppContext, params: AnimateObjectInput, ctx: ToolCallContext
) -> ToolOutput[ClipsData]:
    data, warnings = await app.creation.animate_object(params)
    return ToolOutput(
        summary=f"Added {_named(data)}.", data=data, warnings=warnings,
        next_steps=["forge_render_preview", "forge_export_asset"],
    )  # fmt: skip


@forge_tool(
    name="forge_set_keyframes",
    title="Write an animation by hand",
    group="animation",
    what="Makes a clip from your own keyframes: location, rotation and scale of an object, or of the bones of a skeleton, at given seconds. All keyframes are checked before anything changes.",
    when="For movements that the ready-made clips do not have. Ask forge_list_animations for the bone names. A limb turns forward with a negative x rotation.",
    returns="The clip with its length, the skeleton and the snapshot id.",
    input_model=SetKeyframesInput,
    data_model=ClipsData,
    hints=ToolHints(),
    engine="procedural",
    requires_blender=True,
    units=True,
    example={
        "target": "Hero", "name": "Nod", "loop": True,
        "keyframes": [
            {"time": 0, "bone": "Head", "rotation_deg": [0, 0, 0]},
            {"time": 0.4, "bone": "Head", "rotation_deg": [18, 0, 0]},
            {"time": 0.8, "bone": "Head", "rotation_deg": [0, 0, 0]},
        ],
    },
)  # fmt: skip
async def set_keyframes(
    app: AppContext, params: SetKeyframesInput, ctx: ToolCallContext
) -> ToolOutput[ClipsData]:
    data, warnings = await app.creation.keyframes(params)
    return ToolOutput(
        summary=f"Wrote {_named(data)} from {len(params.keyframes)} keyframes.",
        data=data, warnings=warnings,
        next_steps=["forge_manage_animation", "forge_render_preview", "forge_undo"],
    )  # fmt: skip


@forge_tool(
    name="forge_list_animations",
    title="List animations",
    group="animation",
    what="Lists the skeletons of the scene with their bones and meshes, and every clip with its length.",
    when="Before writing keyframes, before an export, or to find a clip's exact name. To change a clip, ask for its keyframes with keyframes_of, change them and give them to forge_set_keyframes.",
    returns="Skeletons, clips and frames per second; with keyframes_of also that clip's keyframes.",
    input_model=ListAnimationsInput,
    data_model=AnimationsData,
    hints=ToolHints(read_only=True, idempotent=True),
    engine="procedural",
    requires_blender=True,
    example={"target": "Hero"},
)
async def list_animations(
    app: AppContext, params: ListAnimationsInput, ctx: ToolCallContext
) -> ToolOutput[AnimationsData]:
    data = await app.creation.animations(params)
    return ToolOutput(
        summary=f"{len(data.clips)} clip(s) and {len(data.rigs)} skeleton(s).", data=data,
        next_steps=["forge_animate_character", "forge_set_keyframes"],
    )  # fmt: skip


@forge_tool(
    name="forge_manage_animation",
    title="Show, rename or delete an animation",
    group="animation",
    what="Shows a clip at a given second, so that the next render has that pose, or renames or deletes the clip.",
    when="To clean up before an export, or to leave a pose in the scene. To look at a movement, give forge_render_preview the clip and a time instead.",
    returns="All clips afterwards and, for changes, the snapshot id.",
    input_model=ManageAnimationInput,
    data_model=ClipsData,
    hints=ToolHints(destructive=True),
    engine="procedural",
    requires_blender=True,
    example={"clip": "Hero_Walk", "action": "rename", "new_name": "Walk"},
)
async def manage_animation(
    app: AppContext, params: ManageAnimationInput, ctx: ToolCallContext
) -> ToolOutput[ClipsData]:
    data, warnings = await app.creation.manage(params)
    done = {
        "show": f"The scene shows '{params.clip}' at {params.time:g} s.",
        "rename": f"Renamed '{params.clip}' to '{params.new_name}'.",
        "delete": f"Deleted '{params.clip}'.",
    }[params.action]
    return ToolOutput(
        summary=done, data=data, warnings=warnings,
        next_steps=["forge_render_preview", "forge_export_asset"],
    )  # fmt: skip
