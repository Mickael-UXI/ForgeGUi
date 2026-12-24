---
name: forge-baking-high-to-low
description: Moves the detail of a dense or procedural model into textures for a light one. Use when someone wants a normal map from a high-poly model, ambient occlusion, a procedural material turned into image files, or asks why a bake shows black spots or waves. Do not use when plain colours are enough, or for lighting baked into a whole scene.
license: Part of Forge Studio, see its LICENSE
metadata:
  version: "1.0.0"
  area: surfaces
---

# Baking detail into textures

A bake compares two surfaces by sending rays from the light mesh. Nearly every fault is a ray that started in the wrong place.

## Procedure

1. The light mesh: transforms applied, one clean unwrap without overlap, padding for the resolution.
2. The dense mesh: same place, same size, no scale left on it. Both sit exactly on top of each other.
3. Where the light mesh has a hard edge, its UVs need a seam. Else shade it smooth. This rule removes most dark lines.
4. Ask first: `forge_bake_textures` with `dry_run: true` lists problems without writing.
5. Bake small: 512, `normal` and `ao`, and look at the files. Then bake at the final size.
6. Order for a full set: `normal`, `ao`, `curvature`, `diffuse`, `roughness`, `metallic`.
7. Make a new material, put the maps in with `forge_assign_texture`, apply it to the light mesh, render both side by side.

## Reading a bad bake

| You see | Cause | Do |
|---|---|---|
| Black or missing patches | Rays start inside the dense mesh | Raise `cage_extrusion` |
| Detail from another part | Rays travel too far | Set `max_ray_distance` |
| Dark lines on edges | Hard edge without a seam | Seam there, or smooth shading |
| Waves on round parts | Light mesh too coarse | More segments on the outline |
| Light and dark swapped | Other normal dialect | `normal_convention: directx` for Unreal |
| Seams visible from far | Padding too small | `margin_px` 8 for 1024, 16 for 2048 |
| Grain in the shadows | Too few samples | `samples` 64 for `ao` |

## A run that works

These calls run in this order in a new project. Change names and numbers, keep the order.

```json
[
  {"tool": "forge_create_3d_object", "arguments": {"primitive": "cube", "name": "Panel", "dimensions": [1, 0.1, 1]}},
  {"tool": "forge_generate_uv", "arguments": {"objects": ["Panel"], "overwrite": true}},
  {"tool": "forge_create_procedural_material", "arguments": {"name": "Bricks", "preset": "brick"}},
  {"tool": "forge_apply_material", "arguments": {"objects": ["Panel"], "material": "Bricks"}},
  {"tool": "forge_bake_textures", "arguments": {"object": "Panel", "maps": ["diffuse", "roughness"], "resolution": 128, "samples": 4, "dry_run": true}},
  {"tool": "forge_bake_textures", "arguments": {"object": "Panel", "maps": ["diffuse", "roughness"], "resolution": 128, "samples": 4}}
]
```

## Done means

- The files exist at the size that was asked for, and the paths come from the tool's answer.
- The light mesh with maps and the dense mesh look the same at the distance at which it is seen.
- `forge_validate_asset` finds no missing file and no wrong colour space.

## Do not

- Do not bake at 4096 to try something out.
- Do not bake with overlapping UVs. The last island wins and the others are wrong.
- Do not bake lighting into the colour map.
- Do not claim support for a height map; there is no such bake here.

## Examples

**"Normal map from my detailed rock."** Dense copy 20,000 triangles, light one 500. Dry run, 512 trial, 1024 final, side by side render.

**"Export this brick wall to Unity."** The bricks are procedural. Unwrap, bake `diffuse`, `roughness` and `normal`, new material, export.

**Black patches on the handle.** The default cage is 2 % of the size and the handle sticks out further. Set `cage_extrusion` to 0.03 and bake that map again.

## Changes

- 1.0.0: first version.
