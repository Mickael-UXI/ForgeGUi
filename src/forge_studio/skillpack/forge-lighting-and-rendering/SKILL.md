---
name: forge-lighting-and-rendering
description: Takes pictures of models and scenes that show what matters, from quick checks to a transparent icon or shop picture. Use when someone wants a render, preview, thumbnail, icon, turnaround or a nicer picture, or when a render is black, grainy or slow. Do not use to change the model or its materials.
license: MIT
metadata:
  version: "1.0.0"
  area: scenes
---

# Pictures of the work

The light in Forge is fixed: an even light that shows form. Mood comes from the material, the view and what is left out of the frame. Say so
when someone asks for sunset or neon light; there is no tool that places lamps yet.

## Procedure

1. What is the picture for? A check needs 512 pixels and 16 samples. A shop picture needs 2048 and 128.
2. Pick the view: `iso` shows form, `front` proportions, `side` the profile, `top` the layout of a map.
3. Show only what matters: `objects` limits the frame to them.
4. Take a small one first. Judge the frame, then raise the size.
5. For an icon use `transparent: true`, a square size, and one object.
6. For something animated give `clip` and `clip_time`. Choose the most open pose, usually a quarter into the step.
7. Pictures that take long: `wait: false`, then `forge_get_job_status`.

## Settings

| Purpose | Size | Samples | Engine |
|---|---|---|---|
| Check while working | 512 x 512 | 8 to 16 | `cycles_cpu` |
| Icon | 512 x 512, transparent | 64 | `cycles_cpu` |
| Shop, portfolio | 1920 x 1080 and more | 128 to 256 | `cycles_cpu` |
| Shape only, very fast | 512 x 512 | any | `workbench` |

`workbench` and `eevee` need a display or a graphics driver. `cycles_cpu` always works and is slower.

## A turnaround

Four calls with `front`, `side`, `back` and `iso`, same size, same objects. There is no camera that you can place freely.

## A run that works

These calls run in this order in a new project. Change names and numbers, keep the order.

```json
[
  {"tool": "forge_create_prop", "arguments": {"kind": "potion", "name": "Potion"}},
  {"tool": "forge_render_preview", "arguments": {"name": "potion_icon", "width": 128, "height": 128, "samples": 4, "transparent": true, "objects": ["Potion"]}},
  {"tool": "forge_render_preview", "arguments": {"width": 128, "height": 128, "samples": 4, "view": "front"}},
  {"tool": "forge_render_preview", "arguments": {"width": 128, "height": 128, "samples": 4, "view": "side"}}
]
```

## Done means

- The thing fills between half and four fifths of the frame.
- You looked at the picture yourself before giving it to the person.
- Size, samples and engine are named when they matter.

## Do not

- Do not answer that a render looks good without having seen it.
- Do not raise samples to repair a dark picture. Look at normals and materials.
- Do not render at 4096 to check a shape.

## Examples

**"An icon of the potion."** 512 square, transparent, 64 samples, only `Potion`, view `iso`.

**"Show me the character from all sides."** Four renders, put side by side in the answer, each with its view named.

**It takes too long.** The call returned a job. Say what is running, look at `forge_get_job_status`, and offer half the size.

## Changes

- 1.0.0: first version.
