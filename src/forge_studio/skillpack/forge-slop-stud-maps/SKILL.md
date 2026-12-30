---
name: forge-slop-stud-maps
description: Makes the maps of slop Roblox games of bases, plots, zones and jumps in the look of toy bricks with studs, such as steal a brainrot or a dragon, pet simulator, tycoon, obby and arena. Use when someone asks for a "mapa slop" or a map "com studs" for one of these, or shows pictures of studded block maps. Do not use for a run with one land after another (forge-slop-lane-maps), for a soft smooth look (forge-game-maps), or for characters, pets or scripts.
license: MIT
metadata:
  version: "1.0.0"
  area: scenes
---

# Slop maps with studs

The same builder as for other game maps, in the look of the popular block games: every block and wedge in plastic with studs, bright lands and places that a player sees at once. You choose the kind of game, the theme, the name and what the game is about.

## Procedure

1. **Choose `game`** with the table. A run from the start to the finish with lands is another skill, `forge-slop-lane-maps`.
2. **One call** of `forge_create_game_map` with `studs` true, `theme`, `title` in the user's language and `language`. A simulator takes `zones`, its lands in order. Give only the numbers that the user named.
3. **Look** with `forge_render_preview`, `view` iso and the `look` from the answer: the studs must show on floors and walls, and the places must be easy to tell apart.
4. **Read `places`** in the answer, each four numbers: x, y, z in metres and the turn. Pass the first three as `location` and the fourth as `rotation_deg`.
5. **Make what the game is about** with `forge_create_creature`, three to six pieces, each with its own body. Look at one of them close: `objects` set to its name, `turn` its `rotation_deg` plus 20, `rise` 12.
6. **Hand over** the two files, the count of parts and the tags that scripts need. Say that the studs and the light are seen for certain only after opening the place file in Roblox Studio.

| The wish says | `game` | What to add |
|---|---|---|
| steal, roube, brainrot | `steal` | creatures on the pedestals `Base1Slot1` to `Base1Slot3` and on the way from `BeltStart` to `BeltEnd` |
| simulator, pets, clicker | `simulator` | pets at `Zone1Egg1` and `Zone1Egg2` |
| tycoon, factory, farm | `tycoon` | the goods that the droppers make |
| obby, parkour | `obby` | a mascot beside `Spawn`, a prize at the finish |
| arena, two teams | `arena` | the weapons and a champion on the stage |

## A run that works

These calls run in this order in a new project. Change names and numbers, keep the order.

```json
[
  {"tool": "forge_create_game_map", "arguments": {"game": "steal", "theme": "candy", "studs": true, "size": "compact", "title": "Roube um Doce", "language": "pt", "name": "Map"}},
  {"tool": "forge_create_creature", "arguments": {"kind": "capybara", "name": "Caramel", "height": 1.3, "location": [-10.25, 10.64, 0.54], "rotation_deg": 270}},
  {"tool": "forge_render_preview", "arguments": {"width": 480, "height": 300, "samples": 4, "view": "iso", "look": "day"}},
  {"tool": "forge_render_preview", "arguments": {"width": 320, "height": 240, "samples": 4, "turn": 290, "rise": 12, "look": "day", "objects": ["Caramel"]}}
]
```

## Done means

- The map came from one call with `studs` true, and its title is on the sign.
- Three or more creatures with different outlines stand at places from the answer and look at the way.
- Nothing that you added stands on a way, in a gate or in a wall.
- You looked at the map as a whole and at one creature close.
- The user has the paths of both files, the count of parts and the names of the tags.

## Do not

- Do not leave `studs` out. Without it the map has the soft look of another skill.
- Do not make the creatures of blocks because the map is. Pets and characters stay round.
- Do not build bases, discs or paths from your own blocks. The builder lays them out.
- Do not copy the name, the logo or the characters of a game in a picture.
- Do not say that the game can be played now. The files hold the map; scripts give it rules.

## Examples

**"Mapa slop de Roube um Dragão."** `steal`, `theme` `dragon`, `studs` true, title "Roube um Dragão", then four dragons with four bodies.

**"Simulador slop com mundo de doce e de neve."** `simulator`, `theme` `meadow`, `zones` `["candy", "snow"]`, `places` 2, `studs` true, a small pet at each egg.

**"Um tycoon com aquela cara de studs."** `tycoon`, `theme` `jungle`, `studs` true, and the goods that the droppers make.

**"Tira os studs, ficou estranho."** The same call with `studs` false and `replace`, and say that this is the soft look.

## Changes

- 1.0.0: first version.
