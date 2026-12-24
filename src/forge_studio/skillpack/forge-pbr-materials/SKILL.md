---
name: forge-pbr-materials
description: Sets up believable materials with correct metal, roughness and colour values and the right colour space for each map. Use when someone asks for a material, texture set, metal, wood, glass, glow, or says that something looks like plastic, too dark or too shiny. Do not use for unwrapping or for baking from a detailed model.
license: Part of Forge Studio, see its LICENSE
metadata:
  version: "1.0.0"
  area: surfaces
---

# Materials that hold up in any light

Two questions decide most of a material: is it metal, and how rough is it? Colour comes third.

## Procedure

1. Is there a recipe? `forge_material_library_list` shows saved ones; `forge_create_procedural_material` has 13 presets.
2. Plain colour or own maps: `forge_create_pbr_material`. Metallic is 0 or 1. Values between are only for dirt and paint that wears off.
3. Maps: `forge_assign_texture`, one call for each slot. Leave `color_space: auto`. Colour and glow are sRGB; everything else is data.
4. Normal maps have two dialects. `opengl` for Blender, glTF and Unity; `directx` for maps made for Unreal.
5. Look at the material alone with `forge_render_material_preview` on a sphere, then on the object.
6. Put it on with `forge_apply_material`. For one part of a mesh use `mode: faces` with a `selector`.
7. A procedural material exists only in Blender. Bake it with `forge_bake_textures` before the export.
8. Keep good ones: `forge_material_library_save`.

## Values

| Material | Metallic | Roughness | Colour |
|---|---|---|---|
| Polished steel | 1 | 0.15 to 0.3 | `#c4c7c7` |
| Worn iron | 1 | 0.5 to 0.7 | `#8a8582` |
| Gold | 1 | 0.2 to 0.35 | `#ffd98a` |
| Painted wood | 0 | 0.5 to 0.7 | Any |
| Raw wood | 0 | 0.7 to 0.9 | `#8a5a33` |
| Stone, concrete | 0 | 0.8 to 0.95 | `#8c8a85` |
| Plastic | 0 | 0.3 to 0.5 | Any |
| Skin | 0 | 0.5 to 0.6 | with `subsurface` 0.1 |
| Glass | 0 | 0 to 0.05 | with `alpha` 0.2 and `blend` |

No colour of a surface that is not metal is darker than about `#1e1e1e` or lighter than about `#f0f0f0`.

## A run that works

These calls run in this order in a new project. Change names and numbers, keep the order.

```json
[
  {"tool": "forge_create_3d_object", "arguments": {"primitive": "uv_sphere", "name": "Orb", "dimensions": [0.4, 0.4, 0.4], "smooth": true}},
  {"tool": "forge_create_pbr_material", "arguments": {"name": "Steel", "base_color": "#c4c7c7", "metallic": 1, "roughness": 0.25}},
  {"tool": "forge_create_procedural_material", "arguments": {"name": "Old_Wood", "preset": "wood", "wear": 0.4}},
  {"tool": "forge_render_material_preview", "arguments": {"material": "Old_Wood", "width": 128, "height": 128, "samples": 4}},
  {"tool": "forge_apply_material", "arguments": {"objects": ["Orb"], "material": "Steel"}},
  {"tool": "forge_inspect_material", "arguments": {"materials": ["Steel"]}}
]
```

## Done means

- The preview shows the difference between lit side, edge and shadow.
- `forge_inspect_material` lists no missing file and no map in the wrong colour space.
- The number of materials fits the profile: two for `game_mobile`, four for `game_desktop`.

## Do not

- Do not paint shadows or light into the colour map.
- Do not set metallic to 0.5 to make something "a bit metal".
- Do not make a new material for each object of the same wood. Share it.
- Do not promise that a procedural look survives an export without baking.

## Examples

**"Make the sword look real."** Blade: steel, 0.25. Guard: worn iron. Grip: preset `leather`. Three materials, one preview each.

**"It should glow."** `emission_color` and `emission_strength: 3`. Say that the halo around it is made by the engine and not by the model.

**It is black in the engine.** The roughness map was read as sRGB. `forge_inspect_material` shows it; assign it again with `non_color`.

## Changes

- 1.0.0: first version.
