---
name: forge-hard-surface-modeling
description: Builds machines, weapons, furniture, crates and other things with flat faces and clean edges. Use when the request names something manufactured, asks for bevels, panels, holes, screws, sci-fi or industrial parts, or when a boolean left a bad mesh. Do not use for bodies, animals, plants or cloth.
license: Part of Forge Studio, see its LICENSE
metadata:
  version: "1.1.0"
  area: models
---

# Hard surfaces

Things people make have flat faces, repeated parts and edges that are never quite sharp. Get those three right and the rest is detail.

## Procedure

1. Block out. A thing of many parts goes into one call of `forge_build_model`, with bevels and mirrored sides; the skill
   `forge-build-from-parts` has the recipes. For one body with cuts begin with `forge_create_3d_object`. Real sizes, in metres.
2. Use symmetry: model one side, then `forge_apply_modifier` with `mirror`. Use `array` for repeated parts such as slats.
3. Cut with `forge_boolean_operation`. Let the cutter go through the target by at least 1 cm; faces that only touch give bad cuts.
4. Panels: `forge_edit_mesh` with `inset_faces`, a small `thickness` and a negative `depth`. Choose faces with `selector.normal`.
5. Run `forge_cleanup_mesh`, then bevel with `forge_bevel_edges`. Always bevel after the cuts.
6. `forge_set_shading` with `smooth_by_angle`, 30 degrees. Flat faces stay flat, round ones become round.
7. `forge_inspect_mesh`: no open edges, no edge with three faces, triangles inside the budget.

## Sizes that look right

| Thing | Bevel width | Segments |
|---|---|---|
| Hand-held tool | 1 to 3 mm | 2 |
| Furniture, crate | 5 to 20 mm | 2 |
| Machine, vehicle | 10 to 40 mm | 2 or 3 |
| Concrete, building | 20 to 60 mm | 1 or 2 |

| Round part | Segments |
|---|---|
| Screw, bolt | 8 |
| Pipe, handle | 12 to 16 |
| Wheel, barrel | 24 to 32 |

## A run that works

These calls run in this order in a new project. Change names and numbers, keep the order.

```json
[
  {"tool": "forge_create_3d_object", "arguments": {"primitive": "cube", "name": "Box", "dimensions": [0.8, 0.5, 0.4], "pivot": "bottom"}},
  {"tool": "forge_create_3d_object", "arguments": {"primitive": "cylinder", "name": "Hole", "dimensions": [0.12, 0.12, 0.9], "location": [0, 0, 0.25], "rotation_deg": [0, 90, 0], "segments": 16}},
  {"tool": "forge_boolean_operation", "arguments": {"target": "Box", "cutters": ["Hole"], "operation": "difference"}},
  {"tool": "forge_edit_mesh", "arguments": {"object": "Box", "operation": "inset_faces", "selector": {"normal": [0, 0, 1]}, "thickness": 0.05, "depth": -0.015}},
  {"tool": "forge_cleanup_mesh", "arguments": {"objects": ["Box"]}},
  {"tool": "forge_bevel_edges", "arguments": {"objects": ["Box"], "width": 0.006, "segments": 2}},
  {"tool": "forge_set_shading", "arguments": {"objects": ["Box"], "mode": "smooth_by_angle", "angle_deg": 30}},
  {"tool": "forge_inspect_mesh", "arguments": {"objects": ["Box"]}},
  {"tool": "forge_render_preview", "arguments": {"width": 320, "height": 320, "samples": 4}}
]
```

## Done means

- `forge_inspect_mesh` reports a closed mesh, or the opening is meant to be there.
- Every edge a hand could touch has a bevel.
- No part floats or sinks into another without reason; checked in a render from two sides.

## Do not

- Do not bevel before a boolean. The cut destroys the bevel.
- Do not use a width larger than half of the smallest part; the edges would run into each other.
- Do not model screws and rivets that end up smaller than a pixel. Put them in the texture.
- Do not scale a finished part. Its bevels would change; make it again at the right size.

## Examples

**"A metal supply box."** Cube 0.8 x 0.5 x 0.4 m, inset on the front, two cylinder cuts for handles, clean up, bevel 8 mm, two materials.

**"A sci-fi door."** Slab of 1.2 x 0.12 x 2.2 m, half of it modelled and mirrored, three inset panels, the preset `scifi_panel`.

**The cut fails.** `forge_boolean_operation` returns a mesh with open edges, because the cutter ended exactly on the surface. `forge_undo`, move the
cutter 2 cm further through, cut again, inspect.

## Changes

- 1.1.0: models from parts as the first choice.
- 1.0.0: first version.
