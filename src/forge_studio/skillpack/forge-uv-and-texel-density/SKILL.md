---
name: forge-uv-and-texel-density
description: Unwraps meshes, measures the result and brings all parts to the same texture sharpness. Use when someone mentions UVs, unwrapping, seams, blurry or stretched textures, texel density, or when a check reports a uv rule. Do not use to choose colours or materials, or for models that only have plain colours and will never carry a texture.
license: Part of Forge Studio, see its LICENSE
metadata:
  version: "1.0.0"
  area: surfaces
---

# UVs that can be measured

An unwrap is good when four numbers are good: no overlap, little stretch, even density, enough padding. `forge_inspect_uv` measures all four.

## Procedure

1. `forge_apply_transforms` first. An object that is still scaled gets the wrong density.
2. Pick the method from the table and call `forge_generate_uv`.
3. Measure with `forge_inspect_uv`, with the texture size you will really use.
4. Density: decide pixels per metre (table) and pass it as `target_texel_density`. The answer says which texture size reaches it.
5. If one part stays blurry, give it a map of its own or a smaller share of other parts; do not only raise the resolution of everything.
6. Look at it: apply a material with a clear pattern, such as the preset `brick` with `coordinates: uv`, and render.

## Method

| Shape | `method` |
|---|---|
| Boxes, furniture, machines | `smart_project` |
| Bodies, cloth, bent shapes | `seams_unwrap` |
| Walls and floors with tiling textures | `box` |
| Bottles, pipes | `cylinder` |
| Balls, planets | `sphere` |

## Numbers

| Use | Pixels per metre |
|---|---|
| Seen from far, strategy game | 128 |
| Third person | 256 to 512 |
| First person, held in the hand | 1024 and more |

| Texture | `margin_px` |
|---|---|
| 512 and 1024 | 4 |
| 2048 | 8 |
| 4096 | 16 |

## A run that works

These calls run in this order in a new project. Change names and numbers, keep the order.

```json
[
  {"tool": "forge_create_3d_object", "arguments": {"primitive": "cube", "name": "Cabinet", "dimensions": [1, 0.5, 1.8], "pivot": "bottom"}},
  {"tool": "forge_bevel_edges", "arguments": {"objects": ["Cabinet"], "width": 0.01}},
  {"tool": "forge_apply_transforms", "arguments": {"objects": ["Cabinet"]}},
  {"tool": "forge_generate_uv", "arguments": {"objects": ["Cabinet"], "method": "smart_project", "overwrite": true, "texture_size": 1024, "margin_px": 4, "target_texel_density": 256}},
  {"tool": "forge_inspect_uv", "arguments": {"objects": ["Cabinet"], "texture_size": 1024}}
]
```

## Done means

- `forge_inspect_uv` reports no overlap that was not wanted, and nothing outside the square.
- Density differs by less than a third between parts that stand side by side.
- The pattern in the last render is even and not stretched.

## Do not

- Do not replace UVs that carry a finished texture. `overwrite` is off for that reason; ask first.
- Do not rotate islands when the texture has a direction, such as wood grain.
- Do not mirror islands on top of each other when a normal map or text will be baked.
- Do not judge an unwrap by eye alone. Read the numbers.

## Examples

**"My texture is stretched."** Inspect: stretch 6 on the slope. Unwrap again with `seams_unwrap`, 60 degrees: stretch 1.3.

**"Same sharpness on all props."** Target 512 for all; the crate needs 1024, the cup is content with 256.

**The unwrap is refused.** A map with this name exists. Ask whether the old one may go, or write to a second `uv_map`.

## Changes

- 1.0.0: first version.
