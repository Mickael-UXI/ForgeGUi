---
name: forge-build-from-parts
description: Builds a finished stylised model in one call out of shaped parts, with bevels, colours and mirrored sides, and reads the findings. Use when someone wants a weapon, furniture, vehicle, machine, egg, trophy, toy or building that is not a ready-made prop, or says that a model looks like stacked cubes. Do not use for people and animals, or for one body that needs cuts.
license: MIT
metadata:
  version: "1.1.0"
  area: models
---

# One model from many parts

Stacked cubes look like stacked cubes because the cube chose the outline. Here every part that shows at the border is drawn: a blade has an
outline, a wheel a profile, a horn a path. `forge_build_model` takes all of them at once and gives one mesh.

## Procedure

1. Write 5 to 8 marks without which the thing is not itself. "Axe: curved edge, thin neck, thick back, bent handle, leather, metal band."
2. Sizes in metres: the whole, then each part as a share of it.
3. **Large parts only**, 3 to 5 of them. Call `forge_build_model`, look with `forge_render_preview` from the front and from `iso`. Is it
   recognised as a black shape? If not, change outlines and proportions now.
4. **Parts that tell what it is:** guard, hinge, band, spout. Call again with the whole list and `replace: true`.
5. **Small parts** last and few: rivets with `around`, planks with `repeat`. Put them where the eye should go.
6. Read the findings. A part that hangs in the air reaches further into its neighbour; two that flicker move apart by 2 mm; raw edges get a bevel.
7. `forge_validate_asset`, then export.

## Which shape

| Part | Shape | Hint |
|---|---|---|
| Blade, axe head, wing, sign | `plate` | `edge` makes the border thin; about a third of the width |
| Wheel, bottle, handle, column, egg | `lathe` | Radius 0 at an end closes it to a point |
| Tyre, ring, crown band | `lathe` | First and last pair equal |
| Horn, cable, hoop, bent handle | `tube` | `smooth_steps` 4 to 6, `widths` from thick to `[0, 0]` |
| Board, block, body of a machine | `box` | Rounded on its own; `taper` 0.8 to 0.95 takes the stiffness away |
| Jewel | `ball` with `detail: 1`, or `lathe` with 5 to 8 sides | `smooth: false`, roughness 0.1 |
| Turned wheel on a cart | `lathe` with `turn: [90, 0, 0]` | `repeat` 2 with a `step` across |

## Numbers that look right

| Size of the thing | Bevel | How far parts reach into each other |
|---|---|---|
| In the hand, 0.2 to 1 m | 2 to 6 mm | 3 to 10 mm |
| Furniture, 1 to 2 m | 8 to 20 mm | 1 to 3 cm |
| Vehicle, 2 to 6 m | 2 to 5 cm | 3 to 8 cm |

Four to six colours: a dark, a middle, a light, one accent. Metal gets `metallic: 1` and roughness 0.3 to 0.5, wood 0.8, stone 0.9.

## A run that works

These calls run in this order in a new project. Change names and numbers, keep the order.

```json
[
  {"tool": "forge_build_model", "arguments": {"name": "Axe", "height": 0.9, "parts": [
    {"name": "handle", "shape": "tube", "path": [[0, 0, 0], [0.02, 0, 0.35], [0, 0, 0.85]], "widths": [[0.05, 0.04], [0.036, 0.03], [0.04, 0.034]], "smooth_steps": 5, "sides": 8, "smooth": true, "color": "#7A4C2A", "roughness": 0.8},
    {"name": "head", "shape": "plate", "outline": [[-0.05, 0.62], [0.05, 0.64], [0.2, 0.53], [0.25, 0.7], [0.2, 0.87], [0.05, 0.78], [-0.05, 0.8]], "thickness": 0.05, "edge": 0.022, "color": "#AEB8C4", "metallic": 1, "roughness": 0.35},
    {"name": "band", "shape": "lathe", "profile": [[0.02, -0.02], [0.034, -0.02], [0.034, 0.02], [0.02, 0.02], [0.02, -0.02]], "sides": 8, "bevel": 0.003, "color": "#C8963C", "metallic": 1, "at": [0.015, 0, 0.56]}
  ]}},
  {"tool": "forge_render_preview", "arguments": {"width": 256, "height": 256, "samples": 4, "view": "front"}},
  {"tool": "forge_build_model", "arguments": {"name": "Stool", "location": [1.5, 0, 0], "parts": [
    {"name": "seat", "shape": "lathe", "profile": [[0, 0], [0.19, 0], [0.2, 0.05], [0, 0.06]], "sides": 16, "bevel": 0.008, "color": "#A8713F", "at": [0, 0, 0.42]},
    {"name": "leg", "shape": "tube", "path": [[0.17, 0, 0], [0.11, 0, 0.44]], "widths": [[0.035, 0.035], [0.05, 0.05]], "sides": 8, "bevel": 0.004, "color": "#7A4C2A", "around": 3}
  ]}},
  {"tool": "forge_validate_asset", "arguments": {"objects": ["Axe"], "profile": "game_desktop"}}
]
```

## Done means

- The findings are empty, or the answer says why one stays.
- It was rendered from two sides after the last call, and is recognised as a black shape.
- Triangles and size in metres stand in the answer.

## Do not

- Do not send fifty parts at the first call. You cannot see which one is wrong.
- Do not use a `box` where the border of the thing is round or bent.
- Do not let parts end exactly where the next begins. Let them reach into each other.
- Do not copy the weapon or vehicle of a known brand or game.

## Examples

**"A magic sword."** Blade `plate` with 7 corners and `edge`, guard `plate` with horns, grip `lathe`, a gem in the guard with roughness 0.1.
Second call: a groove as a thin darker plate that stands out by 2 mm.

**"A market cart."** Tray, two sides with `mirror`, front board with a bent top, wheels as `lathe` rings, spokes, a `tube` handle.

**"It looks boring."** The outline is a rectangle. Bend the handle, make the top wider than the foot, turn one plank by 3 degrees, then look
again. More detail would not have helped.

## Changes

- 1.1.0: corners are rounded and shading is soft without being asked; `bevel: 0` gives hard corners.
- 1.0.0: first version.
