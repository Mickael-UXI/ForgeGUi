---
name: forge-game-maps
description: Makes the map of a Roblox game that people play on, from the wish to the files, with creatures standing where they belong. Use when someone wants a map, lobby or world for a "Steal a ..." or brainrot game, a pet or clicker simulator, a tycoon, an obby or parkour, or an arena for two teams, or when a game map looks empty, cheap or made of single shapes. Do not use for the block look with studs or a run with lands (forge-slop-stud-maps, forge-slop-lane-maps), for a landscape to look at, for a picture, or for scripts.
license: MIT
metadata:
  version: "1.1.0"
  area: scenes
---

# Maps for games

A player judges a map in the first look: is there a place I know, a way to go, and something I want? The builder answers the first two. Your work is the
third: the creatures, the names, and the one thing that only this game has.

## Procedure

1. **Choose the kind of game** with the table. No kind named? Take the closest one, say which, and go on.
2. **One call** of `forge_create_game_map`. Give `theme`, `title` in the user's language, `language`, and only the numbers that the user named. The
   others have good values already. Do not build ground, bases, shops or trees yourself, and do not call it once per area.
3. **Look** at it with `forge_render_preview`, `view` iso and the `look` from the answer, which is the light of the theme. Another theme, size or seed is one more call with `replace`.
4. **Read `places`** in the answer. Each has a name and four numbers: x, y, z in metres, and the turn. They are where things belong: pass the first three
   as `location` and the fourth as `rotation_deg`. Never guess a position.
5. **Make what the game is about**, three to six pieces, with the table below. Each gets a body of its own. The same body in another colour is what
   people call slop. Heights stay inside of the table, so that nothing stands in a wall or in the next one.
6. **Look again, close**: `forge_render_preview` with `objects` set to one creature, `turn` its own `rotation_deg` plus 20, `rise` 12. So the camera
   stands in front of its face. Any other `turn` may end behind a wall.
7. **Hand over**: name the two files of the answer (the model, and the place that opens in Roblox Studio), the count of parts, and the tags that the
   scripts need. In the app the area Roblox puts the map into the open game.

## Kinds

| The wish says | `game` | `places` are | `slots` are | What is missing after the call |
|---|---|---|---|---|
| steal, roube, brainrot | `steal` | bases, 8 | pedestals in each, 8 | creatures: `Base1Slot1` to `Base1Slot3`, and on the belt between `BeltStart` and `BeltEnd` |
| simulator, pets, clicker | `simulator` | zones, 5 | things to break in each, 8 | pets at `Zone1Egg1`, `Zone1Egg2`; `zones` sets the themes in order |
| tycoon, factory, farm | `tycoon` | plots, 6 | things to buy, 8 | the goods that the droppers make |
| obby, parkour, tower of jumps | `obby` | stages, 10 | jumps in each, 8 | a mascot beside `Spawn`, a prize at the finish |
| arena, battle, two teams | `arena` | zones to capture, 3 | hiding places per team, 8 | the weapons, a champion for the stage |
| speed, race, escape, corrida | `lane` | lands along the way, 6 | places along each land, 8 | follow `forge-slop-lane-maps` |

An RPG, tower defense or a town has no kind of its own yet. Say so. Take `forge_create_map` or `forge_create_terrain` for the ground, make
one place complete, show it, and only then the next one.

## Sizes

| Where | Height of a creature | Beside it |
|---|---|---|
| pedestal of a base (`slot` in `steal`) | 1 to 1.6 m | 2.5 m to the next one |
| belt | 1.2 to 2 m | 5 m between two |
| egg stand (`egg`) | 0.8 to 1.2 m, half a metre in front of it | |
| landmark of your own | 6 to 10 m | on open ground, never on a way |

The player is about 1.4 m tall, runs 4.5 m in a second and jumps 2 m high. Ways stay at least 3 m wide.

## A run that works

These calls run in this order in a new project. Change names and numbers, keep the order.

```json
[
  {"tool": "forge_create_game_map", "arguments": {"game": "steal", "theme": "dragon", "title": "Roube um Dragão", "language": "pt", "name": "Map"}},
  {"tool": "forge_create_creature", "arguments": {"kind": "lily_dragon", "name": "Lily", "height": 1.4, "location": [-12.4, 10.64, 0.54], "rotation_deg": 270}},
  {"tool": "forge_create_creature", "arguments": {"kind": "armadillo", "name": "Shellback", "height": 1.1, "location": [-19.8, 10.64, 0.54], "rotation_deg": 90}},
  {"tool": "forge_create_creature", "arguments": {"kind": "capybara", "name": "Orange", "height": 1.4, "location": [-6, 0, 0.2], "rotation_deg": 90}},
  {"tool": "forge_render_preview", "arguments": {"width": 480, "height": 300, "samples": 4, "view": "iso", "look": "sunset"}},
  {"tool": "forge_render_preview", "arguments": {"width": 320, "height": 240, "samples": 4, "turn": 290, "rise": 12, "look": "sunset", "objects": ["Lily"]}}
]
```

## Done means

- The whole map comes from one call, and its title is on the sign.
- Three or more creatures with different outlines stand at places from the answer and look at the way.
- Nothing that you added stands on a way, in a gate or in a wall.
- You looked at the map as a whole and at one creature close.
- The user has the paths of both files, the number of parts and the names of the tags.

## Do not

- Do not lay out bases, discs or paths from cylinders and boxes. That is the map that nobody wants to play on.
- Do not ask for studs, numbers of trees or colours. The builder knows them, and the user should decide what the game is about.
- Do not repaint one creature three times. Another body, another posture, another joke.
- Do not fill the free ground. It is there to run on.
- Do not say that the game can be played now. The files hold the map; scripts give it rules.

## Examples

**"Crie um mapa para Roube um Dragão."** `steal`, `dragon`, title "Roube um Dragão", language `pt`. Then four dragons with four bodies: one on four
legs, one snake, one that sits, one with wings only. Two on pedestals of base 1, two on the belt.

**"Um simulador de pets com terra de doce e neve."** `simulator`, theme `meadow`, `zones` `["candy", "snow"]`, `places` 2. A small pet stands at each egg.

**"My obby should be easy, for my little brother."** `obby`, `places` 6, `slots` 5, `size` compact. Say that every jump was measured, and that the last
stage is still the hardest.

**"The map looks empty."** Look first. If creatures are missing, make them. If the ground is bare, call it again with `density` 1.4 and `replace`, not
with fifty rocks by hand.

**"Make an RPG world."** Say that no kind fits. A village first, with `forge_create_map`, then ask whether the look is right before the second land.

## Changes

- 1.1.0: runs with lands have a kind of their own, and the block look has its own skills.
- 1.0.0: first version.
