---
name: forge-organic-and-characters
description: Makes people, animals and soft, rounded forms with believable proportions and a mesh that can bend. Use when someone asks for a character, a hero, an NPC, a creature, an animal, or an organic shape such as a plush toy. Do not use for clothes design, faces with expressions, likenesses of real people, or for things with hard edges.
license: MIT
metadata:
  version: "1.0.0"
  area: models
---

# Characters and organic forms

`forge_create_character` gives a clean stylised body with a skeleton. That is the right start for almost every figure. A
realistic sculpted human is outside of what these tools do; say so early.

## Procedure

1. Settle the figure: person or animal, height, build from 0 (thin) to 1 (heavy), size of the head, colours.
2. Create it with `forge_create_character`. `rounded` suits most games, `blocky` suits voxel worlds.
3. Look from the front and the side with `forge_render_preview`. Correct the proportions by creating it again; parameters beat editing.
4. Add what makes it special as separate objects: hat, sword, backpack. `forge_create_prop` has a sword and a shield.
5. For a body of your own: build it from capsules and spheres, `forge_join_objects`, then `forge_apply_modifier` with `remesh`,
   then `decimate` to the budget, then `forge_add_rig`.
6. Try it in motion before adding detail: `forge_animate_character` with `walk` and a render in the middle of the step.

## Proportions

| Style | Height in heads | `head_scale` |
|---|---|---|
| Cute, chibi | 3 to 4 | 1.8 to 2.2 |
| Stylised hero | 5 to 6 | 1.2 to 1.4 |
| Close to real | 7 to 7.5 | 0.9 to 1.0 |

## What `remesh` can and cannot do

It makes one closed skin out of many parts. It does not place loops around elbows or eyes. For a figure that only has to walk and wave
that is enough. For close-ups of a face, a person has to do the topology by hand.

## A run that works

These calls run in this order in a new project. Change names and numbers, keep the order.

```json
[
  {"tool": "forge_create_character", "arguments": {"kind": "humanoid", "name": "Hero", "height": 1.7, "build": 0.6, "head_scale": 1.3, "colors": {"top": "#3a6ea5", "bottom": "#2f3440"}}},
  {"tool": "forge_inspect_mesh", "arguments": {"objects": ["Hero"]}},
  {"tool": "forge_animate_character", "arguments": {"target": "Hero", "clips": ["walk"]}},
  {"tool": "forge_render_preview", "arguments": {"width": 320, "height": 400, "samples": 4, "clip": "Hero_Walk", "clip_time": 0.25}},
  {"tool": "forge_create_character", "arguments": {"kind": "quadruped", "name": "Deer", "height": 1.3, "horns": true, "location": [2.5, 0, 0]}}
]
```

## Done means

- The figure reads as what it is in black, as a silhouette from the front.
- It stands on the ground: its lowest point is at height zero.
- `forge_inspect_mesh` shows a triangle count inside the budget.
- One clip was rendered in the middle of its movement, and no joint tears.

## Do not

- Do not model a real person or a character that belongs to somebody else.
- Do not add fingers, eyelids or teeth when the figure will be 100 pixels high.
- Do not change the mesh after adding the skeleton. Finish the form first.
- Do not promise expressions or lip movement. There are no face bones.

## Examples

**"A small blue robot."** `blocky`, 1.1 m, build 0.7, head 1.6, blue top and bottom. Add an antenna and an emissive material for the eyes.

**"A deer for my forest."** `quadruped` with `horns: true` and 1.3 m, brown skin, then `idle` and `walk`.

**The skeleton does not follow.** `forge_add_rig` on a joined figure warns about points without a bone. The arms were separate shells.
`forge_undo`, run `remesh` once, add the rig again.

## Changes

- 1.0.0: first version.
