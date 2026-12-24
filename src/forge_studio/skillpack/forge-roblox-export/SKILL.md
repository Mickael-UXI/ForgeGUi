---
name: forge-roblox-export
description: Prepares meshes for Roblox Studio within its published limits and writes the import steps. Use when someone mentions Roblox, Studio, MeshPart, studs, SurfaceAppearance, or wants a Roblox map, prop or character file. Do not use for Unity, Unreal or web, for Luau scripts, or to upload anything to an account.
license: Part of Forge Studio, see its LICENSE
metadata:
  version: "1.1.0"
  area: export
---

# To Roblox Studio

The limits below were read in [Roblox's own documentation](https://create.roblox.com/docs/art/modeling/specifications) on
22 December 2026. They change; ask the person to compare when something is refused. Forge has not opened a file in Studio.

## Procedure

1. One mesh stays below 20,000 triangles. Aim for 5,000 or less for props that appear often. Read it with `forge_inspect_mesh`.
2. The mesh is closed, without holes or faces of zero thickness. Leaves and flags get a real thickness: `solidify`.
3. Faces are quads or triangles. After booleans use `triangulate` with `min_vertices: 5`.
4. `forge_apply_transforms`, pivot at the bottom, letters, digits and `_` in names.
5. Large things: split them with `forge_separate_objects`, so that each piece keeps its limit and Studio can leave out what is not seen.
6. Material: one for each mesh. Bake the maps apart: `diffuse`, `normal`, `roughness`, `metallic`. A SurfaceAppearance takes them one by one.
7. Check with `game_mobile`, since many play on phones. Its 10,000 triangles count for everything you validate together.
8. Export as `fbx` for anything with a skeleton or movement, else `glb` or `fbx`. Give the person the import list.

## The rest of the game

| Wanted | From |
|---|---|
| Drawing, combos, block, dash on R15 | `forge_export_roblox_clips`, skill `roblox-animacao-pro` |
| Shop, inventory, HUD in Luau | skill `roblox-gui-pro`; a first layout with `forge_create_ui_screen` |
| Spells, auras, hits | skill `roblox-vfx-pro` |
| Weapons and pets with baked textures | skill `roblox-modelagem-pro` |
| Icon and pictures of the page | `forge_create_thumbnail` with `roblox_icon` and `roblox` |

## Limits to respect

| What | Limit | Where it is written |
|---|---|---|
| Triangles of a mesh | 20,000 | General specifications |
| Bones that pull at one point | 4 | General specifications |
| Animations in one file | 1 | General specifications |
| Maps of a SurfaceAppearance | colour, normal, roughness, metalness, emissive | Surface appearance |

Because only one animation fits into a file, export a figure once for each clip: delete the other clips on a copy of the project, or import the clips one by one.

## Size

Studio asks for the unit of the file when it imports. Work in metres here and choose metres there. Then compare: a figure should be about as tall as a
standard character. If it is not, correct the scale in the importer and write the number down.

## Import list for the person

1. Open Studio, Import 3D, choose the file.
2. Check the size against a character; correct the unit.
3. Anchor what does not move.
4. Set `CollisionFidelity`: `Box` for small things, `Hull` for simple ones, `Default` where a player walks through an opening.
5. Add a SurfaceAppearance and the maps, if there are any.

## A run that works

These calls run in this order in a new project. Change names and numbers, keep the order.

```json
[
  {"tool": "forge_create_prop", "arguments": {"kind": "chest", "name": "Chest", "height": 0.8}},
  {"tool": "forge_inspect_mesh", "arguments": {"objects": ["Chest"]}},
  {"tool": "forge_apply_modifier", "arguments": {"object": "Chest", "modifier": {"type": "triangulate", "min_vertices": 5}}},
  {"tool": "forge_apply_transforms", "arguments": {"objects": ["Chest"]}},
  {"tool": "forge_set_pivot", "arguments": {"objects": ["Chest"], "mode": "bottom"}},
  {"tool": "forge_validate_asset", "arguments": {"objects": ["Chest"], "profile": "game_mobile", "asset_class": "prop_medium", "auto_fix": true}},
  {"tool": "forge_export_asset", "arguments": {"objects": ["Chest"], "format": "fbx", "name": "chest_roblox"}}
]
```

## Done means

- Each mesh is below its limit; the numbers are in the answer.
- `forge_validate_asset` shows no error with `game_mobile`.
- The answer has the file, the size in metres, the import list and the sentence that it was not opened in Studio.

## Do not

- Do not claim that Roblox accepts the file. It checks uploads itself.
- Do not deliver an R15 body. It needs 15 parts, cages and names that Forge does not make.
- Do not ask for an account, a cookie or a key. Nothing is uploaded from here.
- Do not copy characters or brands of others; such uploads are taken down.

## Examples

**"A tree for my Roblox game."** Prop `tree`, 6 m, closed trunk, 400 triangles, `glb`, import list.

**"My map is too heavy."** Split into ground, houses and plants. The ground had 38,000 triangles; make it again with `detail: 90`.

**Studio refuses the leaf mesh.** The leaves were single faces. `solidify` with 1 cm, validate again, export a new version.

## Changes

- 1.1.0: where interfaces, effects and movements for Roblox come from.
- 1.0.0: first version.
