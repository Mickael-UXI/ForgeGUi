---
name: forge-smooth-forms
description: Keeps models, pets, creatures and objects round and alive instead of boxy, blocky or gridded. Use when someone asks for any model, character, creature, pet, prop or decoration, or says that a result looks cubic, square, like stacked blocks, cheap or like slop. Do not use when the user asks for voxel, block, toy brick or Minecraft style, or for flat architecture such as walls and floors.
license: MIT
metadata:
  version: "1.0.0"
  area: models
---

# Round forms, clear silhouettes

People dislike results that look cubic or checkered. A cube says nothing about the thing; its outline must. Every tool here now rounds
corners and shades softly on its own. Do not undo that.

## Procedure

1. Name the outline first: the two or three big shapes that a child would draw, and one thing that only this object has.
2. Pick the tool that already draws curves: `forge_create_creature` and `forge_build_creature` for pets and monsters,
   `forge_create_character` for people and animals, `forge_create_prop` for ready things, `forge_build_model` for the rest.
3. In `forge_build_model` choose by what the thing is: `lathe` for all that turns (bottles, eggs, columns, hats), `ball` for bodies and
   bulges, `tube` for what bends (tails, horns, handles, roots), `plate` with a curved outline for blades, wings and signs. A `box` is
   only for what is a box in life, such as a book or a crate, and its corners stay rounded.
4. Leave `bevel`, `smooth`, `sides` and `detail` out. Their defaults are round. `bevel: 0` is for a deliberate hard look only.
5. Vary the sizes: one large part, a few middle ones, a handful of small ones. Never a row of equal pieces in a grid.
6. Break the symmetry once: a tilted head, a bent tail, one ear down, a leaning post.
7. Look with `forge_render_preview` from `iso` and `front`. If it reads as boxes, replace the boxes, do not add more.

## Words that call for this

| The user says | Do |
|---|---|
| "quadrado", "cúbico", "bloco", "boxy", "blocky" about a result | Rebuild with lathe, ball and tube; `look: "smooth"` on creatures and props |
| "fofo", "cute", "pet" | Large head, big eyes, short round legs, few colours |
| "voxel", "Minecraft", "blocos", "studs" | This skill does not apply: `look: "blocks"` |

## A run that works

These calls run in this order in a new project. Change names and numbers, keep the order.

```json
[
  {"tool": "forge_build_model", "arguments": {"name": "Lantern", "height": 0.8, "parts": [
    {"name": "body", "shape": "lathe", "profile": [[0, 0], [0.12, 0.02], [0.19, 0.18], [0.16, 0.34], [0.07, 0.42], [0, 0.43]], "color": "#F2A93B", "roughness": 0.3},
    {"name": "cap", "shape": "lathe", "profile": [[0.12, 0.4], [0.05, 0.5], [0, 0.52]], "color": "#6B3E2E"},
    {"name": "hoop", "shape": "tube", "path": [[-0.09, 0, 0.45], [-0.08, 0, 0.6], [0, 0, 0.67], [0.08, 0, 0.6], [0.09, 0, 0.45]], "widths": [[0.022, 0.022]], "smooth_steps": 6, "color": "#6B3E2E"}
  ]}},
  {"tool": "forge_create_creature", "arguments": {"kind": "maned_wolf", "name": "Pup", "height": 0.6, "location": [1.2, 0, 0]}},
  {"tool": "forge_create_prop", "arguments": {"kind": "bush", "name": "Bush", "location": [-1.2, 0, 0]}},
  {"tool": "forge_render_preview", "arguments": {"width": 320, "height": 240, "samples": 4, "view": "front"}}
]
```

## Done means

- From the front, the outline is made of curves and is recognised as the thing.
- No group of equal cubes or boxes stands in a row or a stack.
- The findings of `forge_build_model` do not speak of stacked boxes.

## Do not

- Do not build a creature, a tree or a person out of cubes, not even as a first draft.
- Do not turn on `look: "blocks"` or call `forge_create_block_prop` unless the user asked for blocks.
- Do not use `forge_create_3d_object` with `cube` for the body of anything that is round in life.
- Do not repeat one shape at one size across a whole scene.

## Examples

**"Um pet de dragão fofo."** `forge_build_creature` with `ball` and `tube` shapes, big eyes, a tail that curls. Rendered from two sides.

**"Ficou tudo quadrado."** The boxes are replaced by lathe and tube parts with the same colours, not decorated with more boxes.

**"A potion for the shop."** `lathe` for the flask with a full belly and a narrow neck, a `tube` cork ring, one glowing drop.

## Changes

- 1.0.0: first version.
