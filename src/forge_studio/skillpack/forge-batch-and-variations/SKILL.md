---
name: forge-batch-and-variations
description: Makes sets of related assets that differ in a controlled way, names them, checks each and exports each. Use when someone asks for several versions, "ten different rocks", variations, a set, or many files at once. Do not use for one asset, or for spreading copies over a landscape; the environment skill does that.
license: Part of Forge Studio, see its LICENSE
metadata:
  version: "1.0.0"
  area: craft
---

# Sets and variations

A set works when the pieces clearly belong together and are clearly not copies. Decide what stays the same, what changes, and
use a seed for the change so that every piece can be made again.

## Procedure

1. Write the plan as a table before the first call: name, seed, what differs. Show it when there are more than five pieces.
2. Fix what they share: height range, one or two materials, pivot, triangle budget.
3. Make one piece completely and look at it. The others follow only when this one is right.
4. Make the others. `forge_create_prop` takes a `seed`, a `color` and a `height`. For your own mesh use
   `forge_duplicate_object`, then change the copy with `forge_transform_object` or `forge_edit_mesh`.
5. Place them in a row with a gap and take one picture of all of them with `forge_render_preview`.
6. Check and export piece by piece: `forge_validate_asset`, then `forge_export_asset` with one object and its own `name`.
7. Report as a table: piece, triangles, result, file. A piece that failed stays in the table.

## Names

| Part | Rule | Example |
|---|---|---|
| Kind | One word | `Rock` |
| Form | What makes it special | `Rock_Flat` |
| Number | Two digits | `Rock_Flat_02` |

Only letters, digits and `_`. The profiles for games report other characters.

## A run that works

These calls run in this order in a new project. Change names and numbers, keep the order.

```json
[
  {"tool": "forge_create_prop", "arguments": {"kind": "rock", "name": "Rock_01", "seed": 1, "height": 0.4, "location": [0, 0, 0]}},
  {"tool": "forge_create_prop", "arguments": {"kind": "rock", "name": "Rock_02", "seed": 2, "height": 0.6, "location": [1.5, 0, 0]}},
  {"tool": "forge_create_prop", "arguments": {"kind": "rock", "name": "Rock_03", "seed": 3, "height": 0.9, "location": [3.2, 0, 0]}},
  {"tool": "forge_render_preview", "arguments": {"width": 320, "height": 240, "samples": 4}},
  {"tool": "forge_export_asset", "arguments": {"objects": ["Rock_01"], "format": "glb", "name": "rock_01"}},
  {"tool": "forge_export_asset", "arguments": {"objects": ["Rock_02"], "format": "glb", "name": "rock_02"}},
  {"tool": "forge_export_asset", "arguments": {"objects": ["Rock_03"], "format": "glb", "name": "rock_03"}}
]
```

## Done means

- Every planned piece exists or is reported as missing.
- One picture shows all of them together.
- Each file holds one piece, with its origin where the set's plan says.

## Do not

- Do not vary everything at once. Two properties are enough: form and colour, or size and wear.
- Do not deliver mere size changes as different pieces.
- Do not stop the whole set because one piece fails. Finish, then return to it.
- Do not make more than twenty without asking whether the first ones are right.

## Examples

**"Three rocks for a river."** Seeds 1, 2 and 3, heights 0.4, 0.6 and 0.9 m, the same colour. Row, picture, check, three files.

**"The same crate in four colours."** The mesh stays. Make four materials and four exports; share the mesh by saying so in the report.

**One of eight fails.** `Rock_05` has a zero-area face. Deliver seven, repair the eighth with `forge_cleanup_mesh`, export it, and say
that it was repaired.

## Changes

- 1.0.0: first version.
