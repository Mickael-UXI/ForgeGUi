---
name: forge-visual-effects
description: Makes animated effect sheets such as explosions, fire, smoke, magic and hits for particle systems. Use when someone asks for VFX, an effect, a flipbook, sparks, a muzzle flash or a portal. Do not use for sound, for light in a 3D scene, or for simulated fluids and real fire.
license: Part of Forge Studio, see its LICENSE
metadata:
  version: "1.1.0"
  area: 2d
---

# Effect sheets

An effect here is a grid of pictures with transparency that the engine plays in order. It is computed, needs no camera and starts and ends empty.

## Procedure

1. What does it say? Hit, heal, danger, magic. Pick the effect nearest to it with `forge_create_vfx`.
2. Colours: `color` is the bright core, `second_color` the edge. Keep the same pair for all effects of one kind of magic.
3. Frames: 16 are enough for most. 36 for smoke that stays, 9 for a muzzle flash.
4. Size: 128 pixels a frame. 256 only for something that fills the screen.
5. Look at the sheet. The strongest picture should come in the first third.
6. Give the person the grid: columns, rows, frames in a second.
7. A large spell is more than one sheet: ground, body, sparks and light, each with its own time. On Roblox that is code and not a picture;
   the skill `roblox-vfx-pro` brings it ready.
8. Offer the matching sound: the effect sells half, the sound the other half.

## Playing it

| Effect | Seconds | Frames | Blend |
|---|---|---|---|
| Muzzle flash | 0.08 | 4 or 9 | Add |
| Hit, sparks | 0.3 | 16 | Add |
| Explosion | 0.8 | 16 or 36 | Add, then smoke normal |
| Smoke | 1.5 | 36 | Normal |
| Heal, magic | 1.0 | 16 | Add |
| Portal | Loop, 2 s | 36 | Add |

| Engine | Where |
|---|---|
| Unity | Particle System, Texture Sheet Animation: columns and rows |
| Unreal | Niagara, SubUV: columns and rows |
| Roblox | ParticleEmitter, flipbook: 2 x 2, 4 x 4 or 8 x 8, so 4, 16 or 64 frames |

## A run that works

These calls run in this order in a new project. Change names and numbers, keep the order.

```json
[
  {"tool": "forge_create_vfx", "arguments": {"effect": "explosion", "name": "boom", "color": "#bfe6ff", "second_color": "#2456ff", "frames": 16, "frame_px": 64}},
  {"tool": "forge_create_vfx", "arguments": {"effect": "heal", "name": "heal", "frames": 16, "frame_px": 64, "seed": 3}},
  {"tool": "forge_create_sound", "arguments": {"preset": "explosion", "name": "boom"}},
  {"tool": "forge_list_media", "arguments": {"kind": "vfx"}}
]
```

## Done means

- Grid, frame size and speed stand in the answer.
- First and last frame are empty, except for loops.
- For Roblox the grid is one of the three that it plays.

## Do not

- Do not use pure white everywhere. Then nothing is bright.
- Do not make an effect longer than the event it belongs to.
- Do not call it a simulation.

## Examples

**"A blue explosion."** `explosion`, `#bfe6ff` and `#2456ff`, 16 frames, sound `explosion` offered.

**"Healing for Roblox."** `heal`, 64 frames of 128 pixels in an 8 x 8 grid.

**It looks like a square.** The engine drew it without transparency. Name the blend setting and not a new picture.

## Changes

- 1.1.0: the sizes that Roblox plays, and where code makes the stronger effect.
- 1.0.0: first version.
