---
name: forge-print-3d
description: "Prepares a model for a 3D printer: closed, thick enough, the right size, flat on the bed. Use when someone wants to print something, mentions STL, PLA, resin, a slicer, wall thickness or watertight. Do not use for game assets or renders; textures and colours do not matter here."
license: Part of Forge Studio, see its LICENSE
metadata:
  version: "1.0.0"
  area: export
---

# For the 3D printer

A printer needs a solid and not a surface. Every gap, inner wall and thin edge shows up in plastic.

## Procedure

1. Ask for the largest measure in millimetres, or propose one. Work in metres here: 80 mm is 0.08.
2. Make one solid: `forge_boolean_operation` with `union` for parts that touch. Joining alone leaves walls inside.
3. Give every surface a thickness: `forge_apply_modifier` with `solidify`.
4. Flat underside: cut a little away with `forge_edit_mesh`, `bisect_plane`, `clear: below`.
5. Check with `forge_validate_asset` and the profile `print_3d`. Open edges are errors here.
6. Export `stl`. If this Blender cannot write it, use `obj`; slicers read both.
7. Tell the person the size in millimetres. STL files carry no unit, and slicers take the numbers as millimetres: export at 1,000 times the size or
   scale in the slicer.

## Measures

| Detail | Filament, 0.4 mm nozzle | Resin |
|---|---|---|
| Thinnest wall | 1.2 mm | 0.6 mm |
| Thinnest pin | 3 mm | 1 mm |
| Raised letters | 0.6 mm high, 1 mm wide | 0.3 mm |
| Gap between moving parts | 0.4 mm | 0.2 mm |
| Overhang without support | 45 degrees | 30 degrees |

These are common starting values, not promises about a certain printer.

## A run that works

These calls run in this order in a new project. Change names and numbers, keep the order.

```json
[
  {"tool": "forge_create_3d_object", "arguments": {"primitive": "cube", "name": "Tag", "dimensions": [0.06, 0.02, 0.003], "pivot": "bottom"}},
  {"tool": "forge_create_3d_object", "arguments": {"primitive": "cylinder", "name": "Hole", "dimensions": [0.004, 0.004, 0.02], "location": [-0.025, 0, -0.005], "segments": 24, "pivot": "bottom"}},
  {"tool": "forge_boolean_operation", "arguments": {"target": "Tag", "cutters": ["Hole"]}},
  {"tool": "forge_validate_asset", "arguments": {"objects": ["Tag"], "profile": "print_3d"}},
  {"tool": "forge_export_asset", "arguments": {"objects": ["Tag"], "format": "obj", "name": "key_tag"}}
]
```

## Done means

- `print_3d` reports no error.
- The thinnest place is named and is above the table's value.
- The size in millimetres stands in the answer, with the note about units.

## Do not

- Do not leave parts that only touch at a line or a point.
- Do not deliver a model for food, toys for small children or load-bearing parts as safe.
- Do not send weapons parts.

## Examples

**"A key ring with my name."** Text 4 mm high, a plate of 3 mm, both united, a hole of 4 mm, size 60 x 20 mm.

**"Print my character."** Join by `union`, thicken the arms to 3 mm, a plate under the feet, 100 mm tall.

**Open edges after the union.** Two faces lay exactly on each other. Push one part 0.1 mm into the other and unite again.

## Changes

- 1.0.0: first version.
