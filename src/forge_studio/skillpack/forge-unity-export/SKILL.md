---
name: forge-unity-export
description: Prepares files for Unity with the right scale, level names, maps and skeleton, and writes the import steps. Use when someone mentions Unity, URP, HDRP, a prefab, LOD Group, mask map or Humanoid. Do not use for Roblox, Unreal or Godot, or to write C# scripts.
license: Part of Forge Studio, see its LICENSE
metadata:
  version: "1.0.0"
  area: export
---

# To Unity

Unity counts in metres like Forge, which removes most trouble. What is left is axes, map packing and names. Forge has not opened a file in Unity.

## Procedure

1. `forge_apply_transforms`, pivot at the bottom for things on the ground.
2. Names: letters, digits, `_`. Levels of detail end in `_LOD0`, `_LOD1` and so on; Unity then
   [makes the LOD Group itself](https://docs.unity3d.com/Manual/importing-lod-meshes.html). Read 22 December 2026.
3. Choose the format: `fbx` works without extra packages. `glb` needs a glTF package in the project.
4. Maps: bake `diffuse`, `normal`, `roughness`, `metallic`, `ao`. Normal maps stay `opengl`.
5. Check with `game_desktop` or `game_mobile`.
6. `forge_export_asset` with `y_up: true`, which is the default.
7. Write the import list.

## Maps

Unity's lit materials read smoothness, the opposite of roughness, from the alpha channel of another map. Forge does not pack channels. Tell the
person to invert the roughness map and pack it in Unity or an image program, or to set the smoothness as one number:
`smoothness = 1 - roughness`.

| Our map | URP Lit |
|---|---|
| `diffuse` | Base Map |
| `normal` | Normal Map, imported with the type Normal map |
| `metallic` with inverted roughness in alpha | Metallic Map |
| `ao` | Occlusion Map |
| `emission` | Emission Map |

## Import list for the person

1. Drop the file into `Assets`. Scale factor stays at 1.
2. Compare the size with a cube, which is one metre.
3. Mark the normal map as Normal map and let Unity correct the colour space.
4. Figure: Rig, Animation Type, Generic. For Humanoid, set the joints by hand; our names differ from the usual ones.
5. Clips: turn on Loop Time for idle, walk and run.
6. Add colliders. Primitive ones first, a mesh collider only for ground.

## A run that works

These calls run in this order in a new project. Change names and numbers, keep the order.

```json
[
  {"tool": "forge_create_prop", "arguments": {"kind": "lamp", "name": "Lamp_LOD0", "height": 3.2}},
  {"tool": "forge_duplicate_object", "arguments": {"names": ["Lamp_LOD0"], "name": "Lamp_LOD1"}},
  {"tool": "forge_apply_modifier", "arguments": {"object": "Lamp_LOD1", "modifier": {"type": "decimate", "ratio": 0.5}}},
  {"tool": "forge_validate_asset", "arguments": {"objects": ["Lamp_LOD0"], "profile": "game_desktop", "auto_fix": true}},
  {"tool": "forge_export_asset", "arguments": {"objects": ["Lamp_LOD0", "Lamp_LOD1"], "format": "fbx", "name": "lamp"}}
]
```

## Done means

- The size in metres is in the answer and was measured.
- The levels carry the right endings and share an origin.
- The answer has the import list and says that the file was not opened in Unity.

## Do not

- Do not scale by 100 "because Unity needs it". Measure instead.
- Do not hand over a roughness map as smoothness without a word.
- Do not put all assets of a scene into one file. One file for each prefab.

## Examples

**"A lamp for my URP project."** FBX, 3.2 m, one material, metallic 1 for the post, emission for the bulb, import list.

**"With LODs."** Follow the LOD skill, names `Lamp_LOD0` to `Lamp_LOD2`, all three in one FBX.

**It is shiny like a mirror in Unity.** The roughness map went into the smoothness slot. Invert it, or use one number.

## Changes

- 1.0.0: first version.
