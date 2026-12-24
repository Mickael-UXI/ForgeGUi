---
name: forge-modular-kits
description: Plans and builds sets of pieces that snap together on a grid, such as walls, floors, pipes and roads. Use when someone wants a modular kit, building blocks, tiles, a dungeon set, or pieces to assemble levels from. Do not use for one building in one piece, or for natural landscapes.
license: Part of Forge Studio, see its LICENSE
metadata:
  version: "1.0.0"
  area: models
---

# Kits that fit together

The grid is the product. When every piece keeps to it, a level designer never has to look at a gap.

## Procedure

1. Choose the grid step: 1 m for detailed rooms, 2 or 3 m for buildings, 4 m for roads. All widths are multiples of it.
2. Choose one origin rule for all pieces. Good for walls: the middle of the bottom edge. Set it with `forge_set_pivot`.
3. List the smallest useful set first: floor, wall, wall with door, corner. Build those four completely.
4. Model each piece from the grid outwards. Ends that touch a neighbour are flat, carry no bevel and lie exactly on the grid.
5. Test before making more: copy the pieces with `forge_duplicate_object` and exact offsets into a small room, and render it.
6. Look for gaps, flickering double faces and pattern jumps. Mend the piece, not the room.
7. Delete the test room, export each piece by itself with its origin at zero.

## Measures for a house kit

| Piece | Size on a 2 m grid |
|---|---|
| Wall | 2 x 0.2 x 3 m |
| Door opening | 1 x 2.1 m |
| Window opening | 1 x 1.2 m, sill at 0.9 m |
| Floor | 2 x 2 x 0.1 m |
| Stairs | 2 m wide, step 0.17 m high and 0.28 m deep |

## A run that works

These calls run in this order in a new project. Change names and numbers, keep the order.

```json
[
  {"tool": "forge_create_3d_object", "arguments": {"primitive": "cube", "name": "Wall", "dimensions": [2, 0.2, 3], "pivot": "bottom"}},
  {"tool": "forge_create_3d_object", "arguments": {"primitive": "cube", "name": "Wall_Door", "dimensions": [2, 0.2, 3], "location": [2, 0, 0], "pivot": "bottom"}},
  {"tool": "forge_create_3d_object", "arguments": {"primitive": "cube", "name": "Opening", "dimensions": [1, 0.6, 2.2], "location": [2, 0, -0.1], "pivot": "bottom"}},
  {"tool": "forge_boolean_operation", "arguments": {"target": "Wall_Door", "cutters": ["Opening"]}},
  {"tool": "forge_create_3d_object", "arguments": {"primitive": "cube", "name": "Floor", "dimensions": [2, 2, 0.1], "location": [0, 1, -0.1], "pivot": "bottom"}},
  {"tool": "forge_duplicate_object", "arguments": {"names": ["Floor"], "count": 1, "offset": [2, 0, 0]}},
  {"tool": "forge_render_preview", "arguments": {"width": 320, "height": 240, "samples": 4}}
]
```

## Done means

- A test room of at least six pieces shows no gap and no flicker.
- `forge_inspect_scene` gives sizes that are exact multiples of the step.
- All pieces have the same origin rule and the same materials.

## Do not

- Do not bevel the edges where pieces meet. The bevel shows as a groove.
- Do not give a piece decoration that crosses the grid line.
- Do not scale pieces in the test room to make them fit. That hides the fault.

## Examples

**"A dungeon kit."** 2 m grid: floor, wall, corner, door, pillar. Preset `stone` on all of them. Test room of 3 x 3.

**"Pipes."** 1 m grid, one radius, straight, bend and end cap. The joint sits exactly on the grid line.

**Walls flicker.** Two walls overlap in the corner by their thickness. Make a corner piece and end the walls at the grid line.

## Changes

- 1.0.0: first version.
