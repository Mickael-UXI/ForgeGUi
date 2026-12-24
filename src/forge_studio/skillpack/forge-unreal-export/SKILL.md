---
name: forge-unreal-export
description: Prepares files for Unreal Engine with collision names, normal maps in its dialect and the usual prefixes, and writes the import steps. Use when someone mentions Unreal, UE5, Nanite, a static mesh, UCX collision or sockets. Do not use for Unity, Roblox or Godot, or to make Blueprints.
license: Part of Forge Studio, see its LICENSE
metadata:
  version: "1.0.0"
  area: export
---

# To Unreal

Unreal counts in centimetres, turns the green channel of normal maps around, and finds collision by name. Its
[FBX page](https://dev.epicgames.com/documentation/unreal-engine/fbx-static-mesh-pipeline-in-unreal-engine) was read on 22 December 2026.
Forge has not opened a file in Unreal.

## Procedure

1. Work in metres here. FBX carries the unit, so the importer converts.
2. Name the mesh `SM_Crate` for a static mesh, `SK_Hero` for one with a skeleton. Materials `M_`, textures `T_`.
3. Collision: put simple shapes around the mesh and name them after the whole name of the mesh: `UCX_SM_Crate_00` for a convex shape,
   `UBX_SM_Crate_00` for a box. Export them in the same file.
4. One asset with collision in each file. Unreal's page says that with several only the first keeps its collision.
5. `forge_bake_textures` with `normal_convention: directx` for normal maps.
6. `forge_validate_asset` with `game_desktop`, then `forge_export_asset` as `fbx`.
7. Write the import list.

## Collision

| Shape | Prefix | Rule |
|---|---|---|
| Box | `UBX_` | Do not move its points |
| Sphere | `USP_` | A plain ball |
| Capsule | `UCP_` | A plain capsule |
| Any closed convex form | `UCX_` | No dents; use several for an L-shape |

## Maps

Unreal projects often keep occlusion, roughness and metallic in one picture, red, green, blue. Forge does not pack channels yet. Hand over three grey maps
and say so; Unreal can read them one by one.

## Import list for the person

1. Import the FBX. Turn off Auto Generate Collision when the file brings its own.
2. Compare the size: 1 m here is 100 units there.
3. Data maps, which are roughness, metallic and occlusion: turn off sRGB.
4. Check the collision in the mesh editor with Simple Collision shown.
5. Skeleton: let Unreal make a new one at the first import.

## A run that works

These calls run in this order in a new project. Change names and numbers, keep the order.

```json
[
  {"tool": "forge_create_prop", "arguments": {"kind": "crate", "name": "SM_Crate", "height": 1}},
  {"tool": "forge_create_3d_object", "arguments": {"primitive": "cube", "name": "UBX_SM_Crate_00", "dimensions": [1, 1, 1], "pivot": "bottom"}},
  {"tool": "forge_validate_asset", "arguments": {"objects": ["SM_Crate"], "profile": "game_desktop", "asset_class": "prop_medium", "auto_fix": true}},
  {"tool": "forge_export_asset", "arguments": {"objects": ["SM_Crate", "UBX_SM_Crate_00"], "format": "fbx", "name": "SM_Crate"}}
]
```

## Done means

- The collision names match the mesh name in full, `SM_` included.
- The normal map was baked for DirectX, or the answer tells the person to flip green.
- The answer has the import list and says that the file was not opened in Unreal.

## Do not

- Do not name collision `UCX_Crate` when the mesh is `SM_Crate`. It will not be found.
- Do not bevel or cut a `UBX_` box.
- Do not promise Nanite results. That is a switch in Unreal and depends on the project.

## Examples

**"A crate with collision for UE5."** `SM_Crate`, one `UBX_SM_Crate_00`, FBX, import list.

**"An arch."** Three convex blocks: left, right, top. One convex hull would close the opening.

**Light falls from the wrong side on the bricks.** The normal map was OpenGL. Bake again with `directx`, or flip green in the texture's settings.

## Changes

- 1.0.0: first version.
