"""A rule-based planner: a goal in words becomes an ordered list of tools. No AI, no guessing.

Each rule adds one step when one of its words appears in the goal. The order of the rules is the
order of the work, so the plan is deterministic and easy to test. Words for things Forge cannot do
produce a note instead of a step.
"""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Step:
    tool: str
    why: str
    optional: bool = False


@dataclass(frozen=True)
class Rule:
    step: Step
    words: frozenset[str] = frozenset()  # empty: always part of the plan
    unless: frozenset[str] = frozenset()  # another rule knows better when one of these is there


@dataclass(frozen=True)
class PipelinePlan:
    steps: list[Step]
    matched: list[str]
    notes: list[str]


def _rule(
    tool: str, why: str, words: str = "", *, optional: bool = False, unless: str = ""
) -> Rule:
    return Rule(Step(tool, why, optional), frozenset(words.split()), frozenset(unless.split()))


SURFACE = (
    "game roblox unity unreal godot engine texture textures textured uv uvs bake baked baking "
    "lowpoly prop"
)
COLOUR = "color colour colored coloured red green blue yellow black white orange purple gray grey"
MATERIAL = "material materials metal metallic gold steel plastic rubber glass shiny matte glowing"
PATTERN = (
    "wood wooden marble brick bricks stone rock rusty rust scratched grunge noise pattern checker "
    "procedural"
)
GAMES = "steal roube simulator simulador tycoon obby arena bases plots lobby"
CHANGES = "cut hole holes window door carve bevel rounded edit extrude"

CHARACTER = "character characters person people hero villager enemy npc knight player animal dog cat wolf horse"

RULES: tuple[Rule, ...] = (
    _rule("forge_create_project", "Keep the files of this work together (or open an existing one)."),
    _rule("forge_import_model", "Bring in the file that you already have, then look at its size.",
          "import imported file files convert glb gltf fbx obj stl ply blend downloaded existing"),
    _rule("forge_create_game_map", "Build the whole map of the game, with its files for Roblox.", GAMES),
    _rule("forge_create_map", "Build ground, plants and buildings of a whole place in one step.",
          "map maps level world village island forest canyon landscape scene environment", unless=GAMES),
    _rule("forge_create_terrain", "Make only the ground, to fill it yourself.",
          "terrain hills mountains ground landscape", optional=True, unless=GAMES),
    _rule("forge_create_character", "Build a person or an animal that already has a skeleton.", CHARACTER),
    _rule("forge_create_prop", "Take a finished tree, rock, chest, house or weapon where one fits.",
          "tree trees pine palm bush rock mushroom crystal crate barrel chest fence lamp house tower "
          "bridge sword shield potion coin campfire table chair prop props village"),
    _rule("forge_create_creature", "Take a finished guardian, boss or block pet with its own clips.",
          "creature monster boss guardian pet dragon beast mascot"),
    _rule("forge_build_creature", "Build your own creature from described pieces.",
          "creature monster boss guardian pet beast mascot", optional=True),
    _rule("forge_create_block_prop", "Take trees, houses and floors made of studded blocks.",
          "block blocks brick bricks stud studs toy biome", optional=True),
    _rule("forge_create_3d_object", "Make each basic shape, with sizes in metres."),
    _rule("forge_transform_object", "Move, rotate and size the shapes until they fit together."),
    _rule("forge_duplicate_object", "Repeat a finished part instead of modelling it again.",
          "copy copies duplicate several many row rows forest crowd set legs wheels"),
    _rule("forge_snapshot", "Save a point to return to before changing the shape itself.",
          CHANGES, optional=True),
    _rule("forge_boolean_operation", "Cut one shape out of another, or merge two.",
          "cut hole holes window door carve hollow slot boolean subtract drill intersection union"),
    _rule("forge_apply_modifier", "Mirror, repeat, thicken or reduce the shape.",
          "mirror mirrored symmetric symmetrical array repeat thickness shell decimate reduce "
          "optimize remesh lod lowpoly screw"),
    _rule("forge_edit_mesh", "Pull, inset or delete single faces.",
          "extrude inset face faces edit panel panels detail details"),
    _rule("forge_bevel_edges", "Soften hard edges so they catch the light.",
          "bevel bevelled beveled rounded round soft smooth chamfer realistic"),
    _rule("forge_set_shading", "Smooth the look without adding geometry.",
          "smooth round rounded shading organic sphere"),
    _rule("forge_cleanup_mesh", "Remove doubles and loose parts.",
          "clean cleanup fix repair broken watertight print printing printable"),
    _rule("forge_join_objects", "Turn the parts into one object.",
          "join merge single one combine"),
    _rule("forge_generate_uv", "Textures need UVs.", f"{SURFACE} {PATTERN}"),
    _rule("forge_create_procedural_material", "Make the pattern without image files.", PATTERN),
    _rule("forge_create_pbr_material", "Set colour, metalness and roughness.",
          f"{COLOUR} {MATERIAL} {SURFACE}"),
    _rule("forge_apply_material", "Put the material on the objects.",
          f"{COLOUR} {MATERIAL} {PATTERN} {SURFACE}"),
    _rule("forge_bake_textures", "Turn the material into image maps an engine can read.",
          f"{PATTERN} bake baked baking"),
    _rule("forge_add_rig", "Give a mesh that you built yourself a skeleton.",
          "rig rigged rigging skeleton bones armature"),
    _rule("forge_animate_character", "Add walk, run, jump and other clips.",
          f"{CHARACTER} walk walking run running jump dance idle attack"),
    _rule("forge_animate_object", "Make an object spin, hover, swing or open.",
          "animate animated animation spin spinning hover floating door coin"),
    _rule("forge_set_keyframes", "Write a movement that the ready-made clips do not have.",
          "keyframe keyframes custom animate animated animation", optional=True),
    _rule("forge_create_vfx", "Draw an effect sheet for the engine's particles.",
          "vfx effect effects explosion fire smoke sparks magic slash portal lightning flipbook"),
    _rule("forge_create_sprite", "Draw icons and 2D pictures pixel by pixel.",
          "sprite sprites pixel pixelart icon icons 2d tile"),
    _rule("forge_create_ui_kit", "Draw the buttons, windows and icons in one style.",
          "ui gui ux hud interface button buttons menu inventory shop window"),
    _rule("forge_create_ui_screen", "Lay out each screen, read the findings and correct them.",
          "ui gui ux hud interface menu screen screens inventory shop leaderboard settings loading"),
    _rule("forge_create_sound", "Make the sound effects.",
          "sound sounds sfx audio noise explosion jump laser"),
    _rule("forge_create_ambience", "Make the background sound of the place.",
          "ambience ambient atmosphere forest rain storm cave ocean beach night dungeon"),
    _rule("forge_create_music", "Compose a tune that loops.", "music song tune soundtrack background"),
    _rule("forge_compose_song", "Write a theme of your own, note by note.",
          "theme melody leitmotif compose composed jingle score", optional=True),
    _rule("forge_create_thumbnail", "Put a render on a cover with a few large words, and read the findings.",
          "thumbnail thumbnails thumb cover banner capa miniatura advertising ad"),
    _rule("forge_render_video", "Film the scene with a moving camera, as a draft first.",
          "video videos trailer teaser film clip shot turntable cinematic camera"),
    _rule("forge_edit_video", "Put shots, titles, music and captions together.",
          "video videos trailer teaser film montage"),
    _rule("forge_set_pivot", "Put the origin where the engine will place the object.",
          "game roblox unity unreal godot engine door wheel prop", optional=True),
    _rule("forge_validate_scale", "Check the size against real-world or engine units.",
          "game roblox unity unreal godot engine scale size print printing printable",
          optional=True),
    _rule("forge_render_preview", "Look at the result before going on."),
    _rule("forge_validate_asset", "Find problems (holes, flipped faces, missing UVs) while they are "
          "cheap to fix."),
    _rule("forge_export_asset", "Write the file; it is re-imported and compared."),
)  # fmt: skip

MISSING: tuple[tuple[str, str], ...] = (
    ("voice voices speech singing", "Forge's sounds are synthesized; it makes no voices."),
    ("sculpt sculpted sculpting", "There is no sculpting; build organic shapes from primitives, "
     "subdivision and remesh."),
    ("photo image picture reference scan", "Forge cannot build a model from an image. Describe the "
     "shapes and their sizes instead."),
)  # fmt: skip
FORMATS = {
    "roblox": "Roblox Studio imports fbx, gltf and obj; use format='glb' or 'fbx'.",
    "unity": "Unity reads fbx without extra packages; use format='fbx'.",
    "unreal": "Unreal Engine reads fbx and glb; use format='fbx' or 'glb'.",
    "godot": "Godot reads glb directly; use format='glb'.",
    "web": "For the web, use format='glb'.",
    "print": "For 3D printing, use format='stl' (needs Blender 4.2 or newer).",
    "printing": "For 3D printing, use format='stl' (needs Blender 4.2 or newer).",
    "printable": "For 3D printing, use format='stl' (needs Blender 4.2 or newer).",
}


def recommend(goal: str) -> PipelinePlan:
    words = set(re.findall(r"[a-z0-9]+", goal.lower().replace("low-poly", "lowpoly")))
    steps: list[Step] = []
    matched: set[str] = set()
    for rule in RULES:
        hits = rule.words & words
        if (hits or not rule.words) and not rule.unless & words:
            steps.append(rule.step)
            matched |= hits
    notes = []
    for names, note in MISSING:
        missing = set(names.split()) & words
        if missing:
            matched |= missing
            notes.append(note)
    for word in sorted(FORMATS.keys() & words):
        matched.add(word)
        if FORMATS[word] not in notes:
            notes.append(FORMATS[word])
    if not matched:
        notes.append(
            "No special word was recognised, so this is the general plan. forge_search_tools finds "
            "more specific tools."
        )
    return PipelinePlan(steps, sorted(matched), notes)
