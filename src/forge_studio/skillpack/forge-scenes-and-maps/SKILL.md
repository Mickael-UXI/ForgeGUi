---
name: forge-scenes-and-maps
description: Turns a paragraph into a landscape with ground, plants, buildings, a path and a point to look at. Use when someone asks for an island, village, forest, mountains, diorama or backdrop, or wants many things spread over a surface. Do not use for the map of a game with bases, shops, zones, stages or teams (forge-game-maps), for a single prop, for the inside of a building made of grid pieces, or only to set up a render.
license: MIT
metadata:
  version: "1.3.0"
  area: scenes
---

# Landscapes and maps

A map works when the eye knows where to go: one large thing, a way to it, and calm around it. Start with that, then fill.

## Procedure

1. Read the paragraph and write five lines: ground, one main thing, path, plants, mood. Ask nothing that a default can answer.
2. Is it for a game that people play, such as "Steal a ...", a simulator, a tycoon, an obby or an arena? Stop here and take the
   skill `forge-game-maps`: `forge_create_game_map` plans and builds all of it in one call.
   Is it an island, forest, village, mountains or canyon to look at? `forge_create_map` makes it. Then change what is special.
3. Else make the ground with `forge_create_terrain`. `size` in metres, `height` about a tenth of the size for hills, a third for mountains.
4. Set the main thing first, at a third of the picture and not in the middle. It should be at least twice as tall as anything near it.
5. Make two or three kinds of plants and rocks away from the map, then `forge_scatter_objects` over the ground. `lowest` keeps
   trees out of the water, `max_slope_deg` keeps them off cliffs.
6. Add something of known size, such as a door, a fence or a figure of 1.7 m. Without it nobody can read the scale.
   For a world of studded blocks take `forge_create_block_prop` for all of it, ground included: the skill
   `forge-creatures-and-blocks` has the rules. The two looks do not mix.
7. Look from above for the layout and from `iso` for the mood. Take away before you add.

## Numbers

| Map of 60 m | Count | `gap` |
|---|---|---|
| Trees, loose | 30 to 60 | 3 |
| Trees, dense | 120 to 200 | 1.5 |
| Bushes | 60 to 120 | 1 |
| Rocks | 15 to 40 | 2 |

`detail` of the ground: 60 to 100 for a map to walk on, 24 to 40 for low poly.
Copies share one mesh, so 200 trees cost memory once. They still cost triangles when drawn.

## A run that works

These calls run in this order in a new project. Change names and numbers, keep the order.

```json
[
  {"tool": "forge_create_terrain", "arguments": {"kind": "island", "name": "Island", "size": 40, "height": 6, "detail": 40, "seed": 4, "water": true}},
  {"tool": "forge_create_prop", "arguments": {"kind": "palm", "name": "Palm", "height": 3.5, "location": [60, 0, 0]}},
  {"tool": "forge_create_prop", "arguments": {"kind": "rock", "name": "Stone", "height": 0.7, "location": [64, 0, 0]}},
  {"tool": "forge_scatter_objects", "arguments": {"sources": ["Palm"], "surface": "Island", "count": 15, "gap": 2, "lowest": 0.6, "seed": 2}},
  {"tool": "forge_scatter_objects", "arguments": {"sources": ["Stone"], "surface": "Island", "count": 10, "gap": 1.5, "seed": 3}},
  {"tool": "forge_render_preview", "arguments": {"width": 320, "height": 240, "samples": 4, "view": "iso"}},
  {"tool": "forge_inspect_scene", "arguments": {}}
]
```

## Done means

- From the start point one can see where to go.
- No tree stands in water, in a wall or in the air.
- The size of a door, a person and a tree fit each other.
- `forge_inspect_scene` gives the count of objects and triangles that you report.

## Do not

- Do not spread everything evenly. Leave clearings.
- Do not use one kind of tree at one size. Two kinds and a scale from 0.8 to 1.2 are enough.
- Do not put a thousand objects down before looking at fifty.
- Do not promise a navigation mesh or water that moves. Those belong to the engine.

## Examples

**"A small island with a lighthouse."** Terrain `island`, 60 m, water on. Tower on the highest point, palms with `lowest: 0.5`, rocks at the shore.

**"A village in the forest."** `forge_create_map` with `village`, `density` 1.5. Then clear the main square and set a well there.

**The scatter puts down only 12 of 80.** The answer says so: gap and slope left no room. Lower `gap` or raise `max_slope_deg`, or accept 12 and say it.

## Changes

- 1.3.0: maps for games have a skill of their own.
- 1.2.0: a map for a game comes from one call.
- 1.1.0: names the props for block worlds.
- 1.0.0: first version.
