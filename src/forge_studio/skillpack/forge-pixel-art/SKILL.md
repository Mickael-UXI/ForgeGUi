---
name: forge-pixel-art
description: Draws pixel-art icons, items and small animated figures as sprite sheets. Use when someone asks for a sprite, pixel art, an icon, a tile, a 2D character or an animation in frames. Do not use for photos, large illustrations, logos of others, or renders of 3D models.
license: Part of Forge Studio, see its LICENSE
metadata:
  version: "1.0.0"
  area: 2d
---

# Pixel art

You draw with letters: every letter is a colour, every line a row of pixels. Small pictures succeed; at 16 x 16 every pixel is a decision.

## Procedure

1. Size: 8 x 8 for an icon in a line, 16 x 16 for an item, 16 x 24 or 24 x 32 for a figure. Not larger without a reason.
2. Palette: three to six colours. For each thing one dark, one middle, one light tone. `.` is empty.
3. Silhouette first: fill the outline with the dark tone. Can one tell what it is? If not, start again here.
4. Add the middle tone inside, then the light from the upper left.
5. Symmetric things: draw the left half and set `mirror: true`.
6. Animation: copy the frame and move only what moves. Two frames are enough for idle, four for walking. Every frame has the same size.
7. `forge_create_sprite` writes the sheet, one frame after the other. Keep `scale: 1` for the engine and 8 or more for showing.
8. Look at the picture the tool returns and correct single rows.

## Rules that help

| Problem | Do |
|---|---|
| Lines look like stairs | Steps of equal length: 3, 3, 3 and not 3, 1, 4 |
| Looks flat | One light and one shadow tone, moved a little in hue |
| Lost on dark ground | `outline` with a light or dark colour |
| Restless | Fewer single pixels |

| Movement | Frames | `fps` |
|---|---|---|
| Idle | 2 | 3 |
| Walk | 4 | 8 |
| Coin turning | 4 to 6 | 10 |
| Hit | 2 | 12 |

## A run that works

These calls run in this order in a new project. Change names and numbers, keep the order.

```json
[
  {"tool": "forge_create_sprite", "arguments": {"name": "heart", "palette": {"a": "#7a1220", "b": "#d8324a", "c": "#ff8a94"}, "mirror": true, "scale": 8, "frames": [[".aa.", "abba", "acbb", "abbb", ".abb", "..ab", "...a", "...."]]}},
  {"tool": "forge_create_sprite", "arguments": {"name": "blink", "palette": {"a": "#26304a", "b": "#f2f4ff"}, "fps": 3, "frames": [["aaaa", "abba", "abba", "aaaa"], ["aaaa", "aaaa", "abba", "aaaa"]]}},
  {"tool": "forge_list_media", "arguments": {"kind": "sprite"}}
]
```

## Done means

- All rows are equally long, and all frames equally large.
- It was looked at in its real size, not only enlarged.
- The answer names frame size, count and speed; the engine needs them.

## Do not

- Do not draw figures of known games or brands.
- Do not use more colours to repair a weak silhouette.
- Do not mix pixels of different size in one game.

## Examples

**"A heart for the life bar."** 8 x 8, three reds, half drawn and mirrored. A second, empty heart in grey.

**"A slime that breathes."** 16 x 16, two frames: high and narrow, low and wide. 3 frames a second.

**The tool refuses the drawing.** Row 5 had seven letters instead of eight. Count, correct that row, send again.

## Changes

- 1.0.0: first version.
