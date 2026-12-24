---
name: forge-asset-pipeline
description: Takes one asset from the request to a checked file for a game, stage by stage with a way back. Use when someone asks for a game-ready, finished or production asset, says "from start to finish", or wants a model exported for use and not only a look. Do not use for a sketch or placeholder, for sounds and sprites, or when only one stage such as UV or export is asked for.
license: Part of Forge Studio, see its LICENSE
metadata:
  version: "1.1.0"
  area: craft
---

# From a request to a finished asset

One asset, eight stages. Each stage ends with a look or a measurement. When a stage fails, go back one
stage with `forge_undo`; do not build on top of a fault.

## Procedure

1. **Brief.** Write one line: what it is, its size in metres, its triangle budget, its engine. Ask only for what
   changes the result; else take the default from the table and say so.
2. **Shape.** A ready-made one with `forge_create_prop`, or your own with `forge_build_model`: large parts first. Look with
   `forge_render_preview` before adding any detail.
3. **Detail.** `forge_bevel_edges`, `forge_boolean_operation`, `forge_edit_mesh`. Two or three changes, then look.
4. **One mesh, right origin.** `forge_join_objects` if the parts never move apart, `forge_apply_transforms`,
   then `forge_set_pivot` with `mode: bottom` for things that stand on the ground.
5. **UV.** `forge_generate_uv`, then `forge_inspect_uv` for overlap and stretch.
6. **Material.** At most two for a small prop. `forge_create_procedural_material` or `forge_create_pbr_material`.
   A procedural one has to be baked with `forge_bake_textures` before it can leave Blender.
7. **Check.** `forge_validate_asset` with the profile and the asset class. Repair errors, explain warnings.
8. **Deliver.** `forge_export_asset`, then `forge_qc_report`. Report what they say. An icon or cover comes from the finished model, not before.

## Budgets to start from

| Asset | Size | Triangles | Texture |
|---|---|---|---|
| Small prop (cup, potion) | 0.03 to 0.6 m | 300 to 1,000 | 512 |
| Prop (crate, chair) | 0.3 to 2.5 m | 500 to 3,000 | 1024 |
| Large prop (wagon, statue) | 1.5 to 8 m | 2,000 to 8,000 | 1024 or 2048 |
| Building | 3 to 150 m | 3,000 to 15,000 | 2048 |

The sizes are the ranges `forge_validate_scale` checks. The triangles are starting points, not limits of an engine.
The profile `game_mobile` warns above 10,000 for the whole asset, `game_desktop` above 100,000.

## A run that works

These calls run in this order in a new project. Change names and numbers, keep the order.

```json
[
  {"tool": "forge_create_3d_object", "arguments": {"primitive": "cube", "name": "Crate", "dimensions": [1, 1, 1], "pivot": "bottom"}},
  {"tool": "forge_bevel_edges", "arguments": {"objects": ["Crate"], "width": 0.03, "segments": 2}},
  {"tool": "forge_apply_transforms", "arguments": {"objects": ["Crate"]}},
  {"tool": "forge_generate_uv", "arguments": {"objects": ["Crate"], "overwrite": true, "margin_px": 4}},
  {"tool": "forge_create_pbr_material", "arguments": {"name": "Wood", "base_color": [0.45, 0.26, 0.12, 1], "roughness": 0.8}},
  {"tool": "forge_apply_material", "arguments": {"objects": ["Crate"], "material": "Wood"}},
  {"tool": "forge_validate_asset", "arguments": {"objects": ["Crate"], "profile": "game_desktop", "asset_class": "prop_medium", "expected_pivot": "bottom", "auto_fix": true}},
  {"tool": "forge_export_asset", "arguments": {"objects": ["Crate"], "format": "glb", "name": "crate"}}
]
```

## Done means

- The last render was taken after the last change.
- `forge_validate_asset` reports no error; every warning left is named with its reason.
- The export was read back, and its triangle count and size match the scene.
- The answer names the file, its size in metres, triangles, materials and texture sizes.

## Do not

- Do not start detail before the silhouette is right.
- Do not leave scale or rotation on the object. Apply it.
- Do not say that the file "will import perfectly". Name the engine settings it assumes.
- Do not overwrite a file. Without `overwrite` the export writes a new version by itself.

## Examples

**"A crate for my mobile game."** Brief: 1 m, 500 triangles, GLB, one material. Create, bevel, UV, material, check with
`game_mobile`, export. Answer with the numbers the export returned.

**"A lamp post, finished, for Unity."** Stages 1 to 7 here, then follow the Unity export skill for stage 8.

**The check fails.** `forge_validate_asset` reports overlapping UVs. Run `forge_generate_uv` again with
`overwrite: true` and a larger margin, look at `forge_inspect_uv`, then check again. Report both results.

## Changes

- 1.1.0: parts, covers and trailers in their stage.
- 1.0.0: first version.
