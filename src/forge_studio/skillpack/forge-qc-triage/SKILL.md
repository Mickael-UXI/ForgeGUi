---
name: forge-qc-triage
description: Reads a quality report, orders the findings and repairs them one by one until only accepted warnings are left. Use when someone asks "is this ready?", "what is wrong with my model?", when a validation shows errors or many warnings, or before a delivery. Do not use to build something new, or for faults of the program itself; troubleshooting fits those.
license: Part of Forge Studio, see its LICENSE
metadata:
  version: "1.0.0"
  area: craft
---

# Working through a quality report

A report is a list of measurements, not a mark. Repair causes first: one wrong scale can produce five other findings.

## Procedure

1. Pick the profile: `game_mobile`, `game_desktop`, `web_gltf`, `print_3d`, else `generic`. Say which one you used.
2. Run `forge_validate_asset` with `auto_fix: false`, the profile and the asset class. Read everything before you change anything.
3. Sort: blocker, error, warning, info. Within a level go through scale, geometry, UV, material, naming, in that order.
4. Show what the safe repairs would do: `forge_validate_asset` with `auto_fix: true` and `dry_run: true`. Then run it without `dry_run`.
5. Repair the rest by hand with the table. One rule at a time, then check that rule again.
6. Stop when no error is left. Decide on each warning: repair it, or accept it and write down why.
7. `forge_qc_report` saves the report beside the project. Give the person a summary of three lines.

## From a finding to a repair

| Rule | Usual cause | Repair |
|---|---|---|
| `scale.unapplied_transforms` | Scaled in object mode | `forge_apply_transforms` |
| `scale.dimensions` | Centimetres taken for metres | `forge_transform_object`, then apply |
| `scale.pivot` | Origin in the middle or far off | `forge_set_pivot` |
| `geometry.non_manifold` | Inner faces, open booleans | `forge_cleanup_mesh`, then `forge_inspect_mesh` |
| `geometry.flipped_normals` | Mirrored or merged by hand | `forge_cleanup_mesh` with `recalc_normals` |
| `geometry.ngons` | Boolean cuts | `forge_apply_modifier` with `triangulate` |
| `geometry.triangle_budget` | Too many segments | Fewer segments; else `decimate` |
| `uv.missing`, `uv.overlap` | Never unwrapped, or copied | `forge_generate_uv` |
| `uv.margin` | Padding too small | `forge_generate_uv` with a larger `margin_px` |
| `material.colour_space` | A data map read as colour | `forge_assign_texture` with `non_color` |
| `material.oversized_textures` | 4K on a small prop | `forge_set_texture_resolution` |
| `naming.duplicate_suffix` | Names such as `Leg.001` | Give the parts names when you create them |

## A run that works

These calls run in this order in a new project. Change names and numbers, keep the order.

```json
[
  {"tool": "forge_create_3d_object", "arguments": {"primitive": "cylinder", "name": "Stool", "dimensions": [0.4, 0.4, 0.45], "pivot": "bottom"}},
  {"tool": "forge_transform_object", "arguments": {"names": ["Stool"], "scale": [1.2, 1.2, 1]}},
  {"tool": "forge_validate_asset", "arguments": {"objects": ["Stool"], "profile": "game_mobile", "asset_class": "furniture"}},
  {"tool": "forge_validate_asset", "arguments": {"objects": ["Stool"], "profile": "game_mobile", "asset_class": "furniture", "auto_fix": true, "dry_run": true}},
  {"tool": "forge_create_pbr_material", "arguments": {"name": "Paint", "base_color": [0.2, 0.4, 0.7, 1]}},
  {"tool": "forge_apply_material", "arguments": {"objects": ["Stool"], "material": "Paint"}},
  {"tool": "forge_apply_modifier", "arguments": {"object": "Stool", "modifier": {"type": "triangulate", "min_vertices": 5}}},
  {"tool": "forge_validate_asset", "arguments": {"objects": ["Stool"], "profile": "game_mobile", "asset_class": "furniture", "auto_fix": true}},
  {"tool": "forge_qc_report", "arguments": {"format": "markdown"}}
]
```

## Done means

- No blocker and no error in the last report, and that report is newer than the last change.
- Every warning that stays has one sentence saying why.
- The summary names the profile, the findings before and after, and what stayed.

## Do not

- Do not switch to a softer profile to make a finding go away.
- Do not fill holes in a mesh that is meant to be open, such as a leaf or a flag. Accept the warning.
- Do not decimate a mesh with a skeleton without looking at it in motion afterwards.
- Do not call an asset ready when a check was skipped. Name the skipped check.

## Examples

**"Is my chair ready for mobile?"** Validate with `game_mobile` and `furniture`. Two errors: scale not applied, no UVs. The safe
repairs mend both. Validate again and report: 2 errors before, 0 after, 1 warning about a texture that was kept.

**"Why does it look dark in the engine?"** Look at `geometry.flipped_normals` and `material.colour_space` first.

**A repair makes it worse.** After `forge_cleanup_mesh` a thin handle is gone, because the merge distance was larger than the
handle. `forge_undo`, use a tenth of the distance, look again.

## Changes

- 1.0.0: first version.
