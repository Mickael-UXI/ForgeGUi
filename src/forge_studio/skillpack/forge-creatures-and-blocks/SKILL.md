---
name: forge-creatures-and-blocks
description: Makes creatures, bosses, guardians and pets that move, and maps of studded blocks, from ready ones or from described pieces with joints and ready motions. Use when someone wants a monster, dragon, boss, pet, mascot, voxel or brick animal, or trees, houses and floors in the look of toy bricks. Do not use for people, weapons or furniture, or for smooth low-poly maps.
license: MIT
metadata:
  version: "1.2.0"
  area: models
---

# Creatures that move, and block worlds

A creature here is a set of rigid pieces on joints. Each piece gets a bone, the names of the pieces decide which ready motion moves them, and
the mesh comes out coloured. So the work is in the idea and the outline, not in weights and keyframes.

## Procedure

1. **Write a card of five lines** before any call: what it is, its one idea, the palette, the way it is made, how it moves. "A toucan that is all
   beak." If the idea needs two sentences, the creature will look like every other.
2. **See the level first.** Build the nearest ready one with `forge_create_creature` and render it: `maned_wolf` for blocks, `lily_dragon` for a
   soft pet, `golden_tamarin`, `pink_dolphin` or `anteater` for a pet of large flat faces, `teju_jagua` or `mapinguari` for a boss. If it is what the user wants, change `hue` and `height` and stop here.
3. **Own creature:** read `references/toucan.json` for blocks or `references/lantern-fox.json` for a smooth body, then write yours the same way.
4. **Only the big shapes** at first: Torso, Head, legs, tail. Call `forge_build_creature`, then `forge_render_preview` with `turn` 30, 110 and 200.
   Is it known as a black shape? Change proportions now. `forge_delete_object` removes the old one before the next call.
5. **Then layers:** leaves, feathers or scales on necks and tails, a light belly, stripes. **Then small things:** claws, horns, nose, one glow.
6. **Watch it move.** Render `Walk` and `Strike` with `clip` and `clip_time` at three moments. A gap at a joint means that the pivot is not inside
   both pieces.
7. `forge_validate_asset`, then `forge_export_asset` as FBX or GLB. Give the marks (`Windup`, `Hit`) with the answer: sounds and damage belong there.

## Names that move

| Motion | Pieces it knows |
|---|---|
| `quadruped` | `Torso`, `Head`, `Jaw`, `Tail`, `Tail2`, `Tail3`, `RightFrontLeg`, `RightBackLeg`, `RightWing`, and the Left ones |
| `biped` | the same without front and back legs, and `RightUpperArm`, `RightLowerArm`, `RightHand`, `RightUpperLeg`, `RightLowerLeg` |

Any other name is a bone that stays still until `forge_set_keyframes` moves it. A bird uses `quadruped` with front legs only. Wings add `Fly`.

## Blocks or smooth

Block shapes come out **rounded** (`look: "smooth"`, the default): the cells are melted into soft bodies, and near colours are
made one. Set `look: "blocks"` only when the user asks for voxel, toy brick or studded pets.

| | Blocks | Smooth |
|---|---|---|
| Shapes | `blocks`, `block_ball` with `square: 4` | `tube`, `ball`, `box` with `fuse`; `horn`, `leaf`, `crystal`, `eye` on top |
| Unit | cells of the grid | metres |
| Height | 10 to 24 cells | 1 to 3 m |
| Colours | two or three near tones per shape: one is drawn per cell | skin first, belly second |
| Eye | 2 by 3 cells, dark, with one white cell in the outer upper corner | `eye` with radius of a sixth of the head |
| Triangles | 1 000 to 5 000 | pet 3 000 to 7 000, boss 8 000 to 20 000 |

An even width is centred with `at` from minus the half: width 6 begins at -3.

**Blocks with flat faces.** `skin: flat` joins the cells into large plain faces with a raised stud here and there and none on the face, as the
pets of many simulators are made. Use small cells, about the height divided by 30, and `pillow` for every large shape: a block whose edges
go down in steps. The face is one plate of darker cells; eyes are large and stand far apart. The skin is one closed surface.

## Block maps

`forge_create_block_prop` has trees, flowers, houses, a windmill, fences and the floors, banks, peaks and rivers of six biomes. Every block has one
size, 0.28 m, one stud. Keep it: do not set `height` unless a thing stands alone. Turn in steps of 90. Plants stand in tufts with empty grass
between them, the path stays free, and each biome has one tall thing that is seen from the last one. Behind the border of the map stand the
light ones, `far_ipe_yellow`, `far_araucaria` and the others with `far_`: the same trees from larger blocks, with far fewer triangles.
`forge_scatter_objects` fills the grass.

## A run that works

These calls run in this order in a new project. Change names and numbers, keep the order.

```json
[
  {"tool": "forge_create_creature", "arguments": {"kind": "maned_wolf", "name": "Example", "height": 1.2, "location": [1.5, 0, 0]}},
  {"tool": "forge_build_creature", "arguments": {"name": "Chick", "height": 0.72, "cell": 0.08, "motion": "quadruped", "weight": 0.8, "pieces": [
    {"name": "Torso", "pivot": [0, 0, 0.24], "shapes": [{"shape": "block_ball", "at": [0, 0, 4.5], "size": [6, 6, 5], "square": 4, "colors": ["#FFD23F", "#FFC928"]}]},
    {"name": "Head", "pivot": [0, -0.08, 0.48], "parent": "Torso", "shapes": [
      {"shape": "blocks", "at": [-2, -4, 6], "size": [4, 4, 3], "colors": ["#FFD23F", "#FFDB66"]},
      {"shape": "blocks", "at": [-1, -5, 6], "size": [2, 1, 1], "colors": ["#F08A24"], "surface": "plain"},
      {"shape": "blocks", "at": [-2, -5, 7], "size": [1, 1, 1], "colors": ["#1C1220"], "surface": "plain"},
      {"shape": "blocks", "at": [1, -5, 7], "size": [1, 1, 1], "colors": ["#1C1220"], "surface": "plain"}]},
    {"name": "RightWing", "pivot": [-0.24, 0, 0.5], "parent": "Torso", "mirror": true, "shapes": [{"shape": "blocks", "at": [-4, -1, 3], "size": [1, 3, 3], "colors": ["#F5B921"]}]},
    {"name": "RightFrontLeg", "pivot": [-0.12, 0, 0.24], "parent": "Torso", "mirror": true, "shapes": [{"shape": "blocks", "at": [-2, -1, 0], "size": [1, 2, 3], "colors": ["#F08A24"], "surface": "plain"}]}
  ]}},
  {"tool": "forge_render_preview", "arguments": {"width": 256, "height": 256, "samples": 4, "turn": 30, "clip": "Chick_Walk", "clip_time": 0.3}},
  {"tool": "forge_delete_object", "arguments": {"names": ["Example", "Example_Rig"]}},
  {"tool": "forge_create_block_prop", "arguments": {"kind": "sunflower", "location": [-1.2, 0.4, 0]}},
  {"tool": "forge_validate_asset", "arguments": {"objects": ["Chick"], "profile": "game_mobile"}}
]
```

## Done means

- The one idea is seen at 128 pixels, and from behind.
- It was rendered standing from two sides and in two clips, and no joint shows a hole.
- The feet are on the ground, one colour glows at most, and triangles, height and marks stand in the answer.

## Do not

- Do not sell the same creature in three colours as three creatures. Change the body and one part of the face.
- Do not send sixty shapes at the first call. You cannot see which one is wrong.
- Do not put a dark creature on a dark floor to check it. Studs do not show on black: use a deep blue or brown.
- Do not mix block props with the smooth props of `forge_create_prop` in one map.
- Do not rebuild a character that belongs to a game or film. Take the idea of the technique, not the figure.

## Examples

**"A pet for my simulator."** Card: a toucan that is all beak. Blocks, 16 cells tall, `motion: quadruped`, wings. The beak is as long as the body;
everything else is small. `Strike` opens the `Jaw`, which sells the idea.

**"A forest guardian."** Card: a fox that carries its own lantern. Fused body, neck and tail with `cover: leaves` in three near greens, tail in three
pieces so that it lags behind, one glowing crystal at its end. Nothing else glows.

**"Make a brick village."** Floor tiles of one biome, a path, three houses turned by 90 degrees, the windmill as the tall thing, trees at the
border, tufts by `forge_scatter_objects` with a gap of 1.5 m.

**"The boss looks weak."** Its shoulders are as wide as its hips. Move the arms out, make the head smaller, and set `weight` 1.6 so that it moves slowly.

## Changes

- 1.2.0: block shapes are rounded unless `look: "blocks"` is asked for.
- 1.1.0: flat faces, pillows, three pets made of them, and trees for the far view.
- 1.0.0: first version.
