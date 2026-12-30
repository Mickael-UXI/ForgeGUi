---
name: forge-slop-lane-maps
description: Makes the long run of a slop Roblox game in the look of toy bricks with studs, with a checkered lane between cliffs, one themed land after another (meadow, blossom, desert, jade, canyon, neon), coloured flags, striped posts, stepped mountains and a lobby with shops. Use when someone wants a speed run, "+1 speed", race, escape, "corrida" or "mapa slop" map with zones, or shows pictures of such maps. Do not use for maps of bases, plots or jumps (forge-slop-stud-maps), for a smooth or realistic world, or for characters, pets or scripts.
license: MIT
metadata:
  version: "1.0.0"
  area: scenes
---

# Slop maps with a run

The popular run games look alike on purpose: a player sees at once where to go and what comes next. One long lane, cliffs on both sides, a new colour
every few seconds, everything built from studded blocks. The builder makes all of that. You choose the lands, the name and what the run is for.

## Procedure

1. **Read the wish or the pictures** for three things: the lands and their order, the name, and what the run is for. A land that is not in the table takes the closest one, and you say which.
2. **One call** of `forge_create_game_map` with `game` `lane`. `theme` is the first land, `zones` the lands in order, `title` the name in the user's language, `language`. Without `zones`,
   `places` takes that many lands from the theme on. Do not build floors, cliffs, trees or flags yourself.
3. **Look twice** with `forge_render_preview`, with the `look` from the answer: once down the lane (`turn` 0, `rise` 15, `zoom` 2.4, `lens` 35) and once from above (`turn` 0, `rise` 40). Each land must be told apart from the next one at a glance.
4. **Read `places`** in the answer: `Spawn`, `Gate1` at the start of each land, `Zone1Slot1` and so on along the way, `Finish`, `Shop` and `Sell`.
5. **Add what the game is about**: pets or creatures at the slots with `forge_create_creature`, one or two in each land, each with its own body. Pass the first three numbers of a place as `location` and the fourth as `rotation_deg`. Look at one close: `objects` set to its name, `turn` its `rotation_deg` plus 20, `rise` 12.
6. **Hand over**: the two files, the count of parts, and what scripts will need: the parts tagged `Checkpoint` with the attribute `Zone`, and `Finish`, `Shop`, `Sell` and `Leaderboard`.
   Say that the studs and the light are seen for certain only after opening the place file in Roblox Studio.

## The lands

| `zones` | Floor and walls | Beside the lane |
|---|---|---|
| `meadow` | green, brown earth | oaks, birches, a windmill |
| `blossom` | lime, with pink and yellow hanging over | trees in blossom, a giant flower tree |
| `desert` | sand, sandy walls | cacti with pink tops, a watchtower |
| `jade` | teal, a blue river on the left | dark pines, a pagoda |
| `canyon` | orange, red walls with grass on top | pines, a rock arch |
| `neon` | night blue, glowing drips | glowing mushrooms |
| `candy`, `snow`, `jungle`, `dragon`, `haunted` | as in their themes | as in their themes |

The whole map has the light of `theme`. A `neon` land after the meadow is lit by day. For a night run make `neon` the `theme`; for a change on the way a script has to change the light when the player arrives.

## A run that works

These calls run in this order in a new project. Change names and numbers, keep the order.

```json
[
  {"tool": "forge_create_game_map", "arguments": {"game": "lane", "theme": "meadow", "places": 3, "title": "Corrida da Alegria", "language": "pt", "name": "Map"}},
  {"tool": "forge_create_creature", "arguments": {"kind": "capybara", "name": "Runner", "height": 1.2, "location": [1.68, -37.1, 0.03], "rotation_deg": 180}},
  {"tool": "forge_render_preview", "arguments": {"width": 480, "height": 300, "samples": 4, "turn": 0, "rise": 15, "zoom": 2.4, "lens": 35, "look": "day"}},
  {"tool": "forge_render_preview", "arguments": {"width": 320, "height": 240, "samples": 4, "turn": 200, "rise": 12, "look": "day", "objects": ["Runner"]}}
]
```

## Done means

- The whole map came from one call, with the lands in the order of the wish.
- The picture down the lane shows flags, posts, two floor colours and the cliffs.
- Nothing that you added stands in the middle of the way.
- You looked down the lane and from above.
- The user has the paths of both files, the count of parts and the names of the tags.

## Do not

- Do not smooth, round or soften a slop map. Blocks with studs are the look the user asked for. Pets and characters stay round.
- Do not build lands yourself from blocks, and do not call the builder once per land.
- Do not copy the name, the logo or the mascots of a game in a picture. Its layout and colours are fair to learn from; its brand is not.
- Do not say that the game can be played now. The files hold the map; scripts give it rules.

## Examples

**"Faz um mapa slop igual essas fotos."** `lane`, `theme` `meadow`, `zones` `["meadow", "blossom", "desert", "jade", "canyon", "neon"]`, `language` `pt`. Look down the lane and from above before you say it is done.

**"+1 speed, cinco mundos, começando no doce."** `lane`, `theme` `candy`, `places` 5.

**"Uma corrida para fugir do dragão."** `lane`, `theme` `dragon`, `zones` `["dragon", "canyon", "haunted"]`, and one dragon beside `Finish`, not on the way.

**"A mesma pista, mas de noite."** The same call with `theme` `neon`, `neon` first in `zones`, and `replace`.

## Changes

- 1.0.0: first version.
