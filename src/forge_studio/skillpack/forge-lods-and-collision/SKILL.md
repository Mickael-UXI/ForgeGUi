---
name: forge-lods-and-collision
description: Makes lower-detail versions and simple collision shapes for a finished model. Use when someone asks for LODs, a cheaper version, fewer triangles, better frame rate, hitboxes, colliders or collision meshes. Do not use to give a model a low-poly look, or before the model itself is finished.
license: Part of Forge Studio, see its LICENSE
metadata:
  version: "1.0.0"
  area: models
---

# Lower detail and collision

Forge has no single button for this. A level of detail is a copy with a `decimate` modifier; a collision shape is a primitive that you place.
Both are quick, and both have to be looked at.

## Procedure

1. Finish the model first: transforms applied, UVs and materials done. Every level inherits them.
2. Rename in your plan: the original is level 0. Copy it with `forge_duplicate_object` once for each level.
3. Reduce each copy from the original, never from the last level: `forge_apply_modifier` with `{"type": "decimate", "ratio": 0.5}`.
4. Compare: render each level at the size at which it will be seen. When the silhouette changes there, raise the ratio.
5. Collision: put the fewest primitives around the model that a player would accept. One box beats a perfect hull.
6. Name them for the engine (table), check with `forge_inspect_mesh`, export together or one by one as the engine wants.

## Ratios to begin with

| Level | Of the original | Seen from about |
|---|---|---|
| 0 | 100 % | Close |
| 1 | 50 % | 10 times its size away |
| 2 | 20 % | 25 times |
| 3 | 8 % | 50 times |

Below 300 triangles a further level saves nothing.

| Engine | Levels | Collision |
|---|---|---|
| Unity | `Crate_LOD0`, `Crate_LOD1` in one FBX become an LOD Group | Add colliders in Unity |
| Unreal | Import further levels in the mesh editor | `UBX_Crate_00` box, `UCX_Crate_00` convex, in the same FBX |
| Roblox | Studio has its own automatic detail setting | `CollisionFidelity` in Studio |

Unity's rule is in its [manual](https://docs.unity3d.com/Manual/importing-lod-meshes.html), Unreal's in its
[FBX pipeline](https://dev.epicgames.com/documentation/unreal-engine/fbx-static-mesh-pipeline-in-unreal-engine). Read 22 December 2026.

## A run that works

These calls run in this order in a new project. Change names and numbers, keep the order.

```json
[
  {"tool": "forge_create_3d_object", "arguments": {"primitive": "uv_sphere", "name": "Boulder_LOD0", "dimensions": [1.2, 1, 0.9], "segments": 32, "rings": 16, "pivot": "bottom"}},
  {"tool": "forge_duplicate_object", "arguments": {"names": ["Boulder_LOD0"], "name": "Boulder_LOD1"}},
  {"tool": "forge_apply_modifier", "arguments": {"object": "Boulder_LOD1", "modifier": {"type": "decimate", "ratio": 0.5}}},
  {"tool": "forge_duplicate_object", "arguments": {"names": ["Boulder_LOD0"], "name": "Boulder_LOD2"}},
  {"tool": "forge_apply_modifier", "arguments": {"object": "Boulder_LOD2", "modifier": {"type": "decimate", "ratio": 0.2}}},
  {"tool": "forge_create_3d_object", "arguments": {"primitive": "cube", "name": "UBX_Boulder_LOD0_00", "dimensions": [1.1, 0.9, 0.85], "pivot": "bottom"}},
  {"tool": "forge_inspect_mesh", "arguments": {"objects": ["Boulder_LOD0", "Boulder_LOD1", "Boulder_LOD2"]}}
]
```

## Done means

- Each level has the triangle count you report, read from `forge_inspect_mesh`.
- Every level has the same origin and the same materials as level 0.
- Collision shapes are closed, convex and cover the parts a player touches.

## Do not

- Do not decimate below the point where the UVs tear. Look at the texture and not only at the shape.
- Do not use the visible mesh as collision for anything that moves.
- Do not reduce a mesh that depends on its skeleton without playing a clip afterwards.

## Examples

**"LODs for this statue."** 8,000 triangles become 4,000, 1,600 and 640. Four renders at falling sizes, one FBX with `_LOD0` to `_LOD3`.

**"Collision for a table."** Two boxes: the top, and one block for the legs. Nobody crawls under it in this game; ask if that is wrong.

**The copy has holes.** At 8 % the thin railing vanished. Use 15 % for that level, or leave the railing out on purpose, and say which.

## Changes

- 1.0.0: first version.
