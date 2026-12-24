---
name: forge-rigging
description: Gives a figure a skeleton and proves that the mesh follows it. Use when someone asks to rig a character, add bones or joints, fix weights, or says that an arm does not move or the mesh tears. Do not use for things without joints such as doors and wheels; they move as whole objects. Do not use for facial rigs.
license: Part of Forge Studio, see its LICENSE
metadata:
  version: "1.0.0"
  area: animation
---

# Skeletons that hold

`forge_create_character` already brings a skeleton with weights. `forge_add_rig` is for a mesh made another way.

## Procedure

1. Finish the mesh. One object, transforms applied, feet at height zero, facing along negative Y as the ready-made figures do.
2. Which pose is it in? Arms out: `t_pose`. Arms at 45 degrees: `a_pose`. Arms down: `down`. This has to match the mesh.
3. `forge_add_rig` with `humanoid` or `quadruped`. Read the warnings: points without a bone will stay behind.
4. Prove it with a test clip through `forge_set_keyframes`: bend each elbow and knee by 90 degrees, turn the head by 60, one after the other.
5. Look at every pose with `forge_render_preview`, `clip` and `clip_time`.
6. If a part stays behind, it was a separate shell. Undo, join and `remesh`, add the rig again.
7. When all joints pass, delete the test clip with `forge_manage_animation`.

## Names of the joints

| Humanoid | For Left and Right |
|---|---|
| `Hips`, `Chest`, `Head` | `UpperArm`, `LowerArm`, `Hand`, `UpperLeg`, `LowerLeg`, `Foot` |

`LeftUpperArm` is the full form. The skeleton of `Hero` is called `Hero_Rig`. `forge_list_animations` tells which joints a figure has.

An engine that wants its own names, such as R15 in Roblox or Humanoid in Unity, needs a mapping on its side. Forge does not rename joints.

## A run that works

These calls run in this order in a new project. Change names and numbers, keep the order.

```json
[
  {"tool": "forge_create_character", "arguments": {"kind": "humanoid", "name": "Robot", "style": "blocky", "height": 1.2}},
  {"tool": "forge_list_animations", "arguments": {"target": "Robot"}},
  {"tool": "forge_set_keyframes", "arguments": {"target": "Robot", "name": "Test", "keyframes": [{"time": 0, "bone": "LeftLowerArm", "rotation_deg": [0, 0, 0]}, {"time": 0.5, "bone": "LeftLowerArm", "rotation_deg": [90, 0, 0]}, {"time": 1, "bone": "LeftLowerArm", "rotation_deg": [0, 0, 0]}]}},
  {"tool": "forge_render_preview", "arguments": {"width": 240, "height": 320, "samples": 4, "clip": "Robot_Test", "clip_time": 0.5}},
  {"tool": "forge_manage_animation", "arguments": {"clip": "Robot_Test", "action": "delete"}}
]
```

## Done means

- Every joint moved once, and each pose was looked at.
- No warning about points without a bone is left unexplained.
- The figure stands exactly as before when no clip plays.

## Do not

- Do not add a rig to a mesh whose scale was not applied.
- Do not edit the mesh afterwards. The weights belong to its points.
- Do not call a rig finished because the tool succeeded. Bend it.
- Do not promise fingers, face or cloth bones. There are none.

## Examples

**"Rig my robot."** Joined, arms down. `forge_add_rig` with `down`, test clip, all good, test clip deleted.

**"Can it be used in Unity?"** Yes as FBX with its skeleton; the Humanoid mapping has to be set there by hand, since our names differ.

**The left hand stays in the air.** It was not connected to the arm. Undo the rig, join, `remesh` with 0.02, rig again, test again.

## Changes

- 1.0.0: first version.
