---
name: forge-covers-and-trailers
description: Makes the picture and the film that bring people into a game - Roblox icon and thumbnail, YouTube cover, banner, short trailer for Shorts, Reels and TikTok. Use when someone asks for a thumbnail, cover, icon of the game, banner, trailer, teaser, gameplay clip or a video with music and captions. Do not use for pictures that only check a model, or for icons inside a game's interface.
license: Part of Forge Studio, see its LICENSE
metadata:
  version: "1.0.0"
  area: scenes
---

# Covers and trailers

A cover is seen for less than a second at the size of a stamp. One subject, one feeling, at most four words. A trailer has two seconds to show
why someone should stay.

## Procedure for a cover

1. Say the promise in one line: "you hatch a dragon". The picture shows exactly this.
2. Give the subject a pose. A figure that stands straight says nothing: take a clip at its most open moment, with `clip` and `clip_time`.
3. Render it alone: `forge_render_preview` with `transparent: true`, `look: hero`, `turn` 20 to 35, `rise` -8 to 10, `lens` 35, `floor: false`.
4. `forge_create_thumbnail` with the `template` that fits, the render in `subjects`, a title of 1 to 4 words.
5. Look at it, then think of it at 150 pixels. Still clear? If not: larger subject, fewer words, stronger light behind it.
6. Make two that differ in one thing, so that the person can compare them in the game's page.

## Procedure for a trailer

1. Six lines before the first render: second, what is seen, which move, which words, which sound.
2. Best moment first. Name of the game last.
3. Shots with `forge_render_video`: 1.5 to 3 seconds each, `quality: draft` first. Use one move for one feeling:

   | Feeling | Move |
   |---|---|
   | Look at this | `orbit` |
   | Something is coming | `push_in` |
   | How large it is | `pull_out`, `flyover` |
   | Impact | `shake` |

4. Music with `forge_create_music`, `form: full`, about as long as the film. Cut on the beat: at 120 beats a bar lasts 2 seconds.
5. `forge_edit_video` with `scenes`, short captions, `music` and `sounds`. `shape: vertical` for phones, `wide` for YouTube and Roblox.
6. Only when cut and words are right, render the shots again in `high`. A frame takes seconds, so say how long it will take.

## A run that works

These calls run in this order in a new project. Change names and numbers, keep the order.

```json
[
  {"tool": "forge_create_character", "arguments": {"name": "Hero", "role": "hero"}},
  {"tool": "forge_animate_character", "arguments": {"target": "Hero", "clips": ["pouso_heroico"]}},
  {"tool": "forge_render_preview", "arguments": {"name": "hero_cut", "width": 256, "height": 256, "samples": 4, "look": "hero", "turn": 25, "rise": 0, "floor": false, "transparent": true, "objects": ["Hero"], "clip": "Hero_Pouso_heroico", "clip_time": 0.6}},
  {"tool": "forge_create_thumbnail", "arguments": {"name": "cover", "format": "roblox", "template": "hero", "title": "Lenda viva", "subjects": [{"picture": "hero_cut"}]}},
  {"tool": "forge_render_video", "arguments": {"name": "landing", "move": "push_in", "seconds": 0.5, "rate": 8, "quality": "draft", "samples": 1, "clips": ["Hero_Pouso_heroico"]}},
  {"tool": "forge_create_music", "arguments": {"mood": "heroic", "name": "trailer", "form": "loop", "bars": 4}},
  {"tool": "forge_edit_video", "arguments": {"name": "teaser", "shape": "vertical", "quality": "draft", "scenes": [{"source": "landing"}, {"card": {"title": "Lenda viva"}, "seconds": 0.6}], "music": {"name": "trailer"}}}
]
```

## Done means

- Cover: one subject, at most four words, clear at 150 pixels, checked by you in the picture.
- Trailer: something happens in the first two seconds; captions of at most six words; the name at the end.
- It shows only what the game has. The answer names files, sizes and length.

## Do not

- Do not promise a feature that is not in the game; Roblox takes such pictures down.
- Do not put words into the lower corner, where the length of a video covers them.
- Do not use logos, characters or music of others.
- Do not start with a black screen and a logo.

## Examples

**"A thumbnail for my pet game."** Pet at two thirds of the height, looking at the title "Choque o ovo!", template `reward`, warm light. Second one with
another background colour.

**"A trailer for TikTok."** 9 seconds, `vertical`: egg shakes, light bursts, dragon turns, three pets, name. Music 120 beats, a cut on each bar.

**It takes too long.** Three shots in `high` are several minutes. Show the draft cut first and ask; then `wait: false`.

## Changes

- 1.0.0: first version.
