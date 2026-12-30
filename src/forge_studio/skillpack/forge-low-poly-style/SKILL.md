---
name: forge-low-poly-style
description: Gives models a consistent low-poly look with few triangles, flat faces and a small palette. Use when someone says low poly, stylised, simple, cartoon, faceted, cosy, or wants assets that match in a small or mobile game. Do not use for realistic assets or for reducing the triangles of a finished detailed model; the LOD skill does that.
license: MIT
metadata:
  version: "1.2.0"
  area: models
---

# Low poly on purpose

Low poly is a style and not a lack. Few faces only look good when every one of them helps the silhouette and the colours belong together.

## Procedure

1. Choose the palette first: four to six colours. One dark, one light, one accent. Write them down as hex values and use nothing else.
2. Look whether `forge_create_prop` has it; call it with `look: "faceted"` for this style.
3. Else use `forge_build_model` with few corners: `sides: 6` to `10` for round things, `detail: 1` for balls, `smooth: false`. With single
   primitives it is `segments` and `subdivisions: 1`.
4. Break the regularity: move a few points with `forge_edit_mesh`, turn copies, make one side larger. Nature is never even.
5. `forge_set_shading` with `flat`. The facets are the look.
6. One material for each colour with `forge_create_pbr_material`, roughness 0.8 to 1, metallic 0. No textures.
7. Exaggerate: a trunk thicker than real, a roof that hangs over, a head that is too large. Then compare silhouettes in a render.

## Triangles

| Thing | Aim for |
|---|---|
| Bush, rock, crate | 20 to 150 |
| Tree, lamp, barrel | 80 to 400 |
| House | 300 to 1,500 |
| Character | 600 to 3,000 |

## A run that works

These calls run in this order in a new project. Change names and numbers, keep the order.

```json
[
  {"tool": "forge_create_3d_object", "arguments": {"primitive": "cone", "name": "Pine_Top", "dimensions": [1.4, 1.4, 2.0], "location": [0, 0, 0.6], "segments": 7, "pivot": "bottom"}},
  {"tool": "forge_create_3d_object", "arguments": {"primitive": "cylinder", "name": "Pine_Trunk", "dimensions": [0.3, 0.3, 0.7], "segments": 6, "pivot": "bottom"}},
  {"tool": "forge_set_shading", "arguments": {"objects": ["Pine_Top", "Pine_Trunk"], "mode": "flat"}},
  {"tool": "forge_create_pbr_material", "arguments": {"name": "Leaf", "base_color": "#3f8a55", "roughness": 0.9}},
  {"tool": "forge_create_pbr_material", "arguments": {"name": "Bark", "base_color": "#7a4a2b", "roughness": 0.95}},
  {"tool": "forge_apply_material", "arguments": {"objects": ["Pine_Top"], "material": "Leaf"}},
  {"tool": "forge_apply_material", "arguments": {"objects": ["Pine_Trunk"], "material": "Bark"}},
  {"tool": "forge_join_objects", "arguments": {"names": ["Pine_Top", "Pine_Trunk"], "name": "Pine"}},
  {"tool": "forge_render_preview", "arguments": {"width": 64, "height": 64, "samples": 4}}
]
```

## Done means

- The palette has at most six colours, and all assets of the set share it.
- The thing is recognised at 64 pixels: rendered at that size and looked at.
- Shading is flat everywhere, or smooth everywhere, by decision.

## Do not

- Do not decimate a detailed model and call it low poly. The triangles fall in the wrong places.
- Do not mix flat and smooth pieces in one set.
- Do not add a noise texture to hide a dull shape. Change the shape.

## Examples

**"A cosy campfire scene."** Props: campfire, two pines, a rock, all with three greens and two browns. One picture of all.

**"A low poly mountain."** `forge_create_terrain` with `mountains` and `detail: 24`, flat shading, snow as a second material.

**It looks like plastic.** Roughness was 0.3 and the colours were fully saturated. Set roughness to 0.9, take a fifth of the saturation away, look again.

## Changes

- 1.2.0: ready props are soft unless `look: "faceted"` is asked for.
- 1.1.0: points to building from parts.
- 1.0.0: first version.
