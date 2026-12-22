---
name: forge-animation
description: Makes figures and objects move with ready-made cycles or own keyframes, and checks loops and timing. Use when someone asks for walk, run, idle, attack, dance, a spinning coin, an opening door, or says that a movement slides, jumps or looks stiff. Do not use to build the skeleton, or for effects such as smoke and fire.
license: MIT
metadata:
  version: "1.0.0"
  area: animation
---

# Movement

Timing makes a movement believable, more than the poses do. Take a ready-made clip where one exists, then change speed and strength.

## Procedure

1. Look what exists: `forge_list_animations` for the figure.
2. A figure: `forge_animate_character` with one or more of idle, walk, run, jump, attack, wave, dance, sit, fall.
3. An object: `forge_animate_object` with spin, hover, swing, pulse, bounce, shake or open. Set the pivot first: a door turns on its hinge,
   so `forge_set_pivot` with `location` at the hinge.
4. Your own movement: `forge_set_keyframes`. Write the main poses first, two or three. Then the times. Then the poses between.
5. For a loop the last key equals the first, and `loop: true`.
6. Look at three moments: start, widest pose, end. For a loop compare the first and the last picture.
7. Export with `animations: true` as `glb` or `fbx`. OBJ and STL carry no movement.

## Timing in seconds

| Movement | Length | Notes |
|---|---|---|
| Idle | 2 to 4 | Small: 1 to 3 degrees, 1 to 2 cm |
| Walk | 1.0 to 1.2 | Arms against legs |
| Run | 0.6 to 0.7 | Both feet leave the ground |
| Jump | 0.8 to 1.0 | A crouch of 0.15 before it |
| Attack | 0.4 to 0.7 | Wind up slowly, strike in 0.1 |
| Door | 0.6 to 1.0 | Fast start, soft end |
| Coin | 1.5 to 3 | `spin` together with `hover` |

## Walking speed

The clip moves on the spot. The engine moves the figure. For a figure of 1.7 m one walk cycle covers about 1.4 m. If the feet slide in the game,
change the speed of the figure and not the clip.

## A run that works

These calls run in this order in a new project. Change names and numbers, keep the order.

```json
[
  {"tool": "forge_create_character", "arguments": {"kind": "humanoid", "name": "Hero"}},
  {"tool": "forge_animate_character", "arguments": {"target": "Hero", "clips": ["idle", "walk", "wave"]}},
  {"tool": "forge_list_animations", "arguments": {"target": "Hero"}},
  {"tool": "forge_create_3d_object", "arguments": {"primitive": "cube", "name": "Door", "dimensions": [1, 0.06, 2.1], "location": [3, 0, 0], "pivot": "bottom"}},
  {"tool": "forge_set_pivot", "arguments": {"objects": ["Door"], "mode": "location", "location": [2.5, 0, 0]}},
  {"tool": "forge_animate_object", "arguments": {"target": "Door", "clip": "open", "axis": "z", "amount": 95, "seconds": 0.8}},
  {"tool": "forge_export_asset", "arguments": {"objects": ["Hero"], "format": "glb", "name": "hero"}}
]
```

## Done means

- Each clip was seen at three moments.
- A loop has no jump: first and last pose are the same.
- The answer lists each clip with its full name and its length.

## Do not

- Do not key every joint at every moment. Few keys look better and can be changed.
- Do not move all joints at the same time. Hips lead, hands follow a tenth of a second later.
- Do not turn a joint by more than 120 degrees between two keys.
- Do not promise motion capture or cloth that flows.

## Examples

**"Make my hero walk and wave."** Two clips in one call. Full names `Hero_Walk` and `Hero_Wave`, seen at three moments each.

**"The chest should open."** Origin at the hinge of the lid, clip `open`, axis x, 100 degrees, 0.8 seconds.

**The door turns around its middle.** The pivot was in the centre. Set it to the hinge, delete the clip, make it again.

## Changes

- 1.0.0: first version.
