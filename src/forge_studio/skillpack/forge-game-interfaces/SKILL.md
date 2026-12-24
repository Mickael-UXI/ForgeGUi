---
name: forge-game-interfaces
description: Designs the screens of a game - menu, HUD, shop, inventory, settings, quests, reward - in one style, checks them for touch and reading, and gives sprites and code. Use when someone asks for a GUI, UI, HUD, menu, button, window or icon set, or says that a screen is ugly, crowded or hard to use. Do not use for web pages of a company or for the look of Forge itself.
license: Part of Forge Studio, see its LICENSE
metadata:
  version: "1.0.0"
  area: 2d
---

# Screens of a game

A player opens a screen to do one thing. Find it, make it the largest part, and let everything else step back.

## Procedure

1. Finish the sentence "the player opens this to ...". What stands there is the one main action.
2. Fix the style once for the game: `forge_create_ui_kit` with `style` and two or three `colors`. It draws the parts as pictures with
   their 9-slice borders and measures the contrast of the words on them.
3. Start each screen from the nearest template: `forge_create_ui_screen` with `template`, the same `style` and `colors`, `texts` in the
   person's language and `device: phone_landscape`.
4. Read the findings and repair every one that is `wrong`. Then look at the picture for three things that no rule finds: is the main action
   seen first, are groups apart, is anything there that nobody needs?
5. Make it again for `desktop`. A screen that only works on one of both is not finished.
6. Try the worst case in `texts`: the longest name, the price 999,999, an empty list.
7. Hand over: the module in Luau or the web page from the folder, `kit.json` with the borders, and which button sends which wish to the server.

## What belongs where

| Screen | Largest | Leave out |
|---|---|---|
| HUD | Health, one skill row | Titles, frames, anything over the middle |
| Shop | Picture and price of the chosen thing | A second currency that it does not need |
| Inventory | The grid | More than one row of filters |
| Reward | The thing that was won | Other buttons than "Take" |
| Settings | Sound, quality, language | Everything that nobody changes |

## Numbers

| Rule | Value |
|---|---|
| Finger target | 44 units or more, 8 apart |
| Words | 13 or larger; three sizes for each screen |
| Contrast | 4.5 to 1 for words |
| Space | Steps of 4; more between groups than inside |
| Answer to a touch | Within a tenth of a second |

## A run that works

These calls run in this order in a new project. Change names and numbers, keep the order.

```json
[
  {"tool": "forge_create_ui_kit", "arguments": {"name": "forest_ui", "style": "cartoon", "colors": {"primary": "#7AC74F"}}},
  {"tool": "forge_create_ui_screen", "arguments": {"name": "egg_shop", "template": "shop", "style": "cartoon", "colors": {"primary": "#7AC74F"}, "language": "pt", "device": "phone_landscape"}},
  {"tool": "forge_create_ui_screen", "arguments": {"name": "egg_shop_pc", "template": "shop", "style": "cartoon", "colors": {"primary": "#7AC74F"}, "language": "pt", "device": "desktop"}},
  {"tool": "forge_list_media", "arguments": {"kind": "ui"}}
]
```

## Done means

- No finding is `wrong`, on the phone and on the computer.
- One main action; lists have a state for loading, empty and error.
- All screens share kit, colours and sizes of words.
- The answer says that prices and rewards are decided by the server.

## Do not

- Do not trust a price or a reward that the screen sends.
- Do not use emoji as icons; the kit has 50 that belong together.
- Do not give two buttons of one screen the loudest colour.
- Do not copy the interface of a known game.

## Examples

**"A shop for my pets."** Template `shop`, `cartoon`, the names of the pets in `texts`, phone first. Findings: price too small. Larger, made
again, clean.

**"My HUD is in the way."** Bars into the upper left corner, skills to the lower right by the thumb, middle free, opacity 0.85.

**"For Roblox, with animation."** The layout here, then the skill `roblox-gui-pro`: its kit has moving buttons, themes and list states in Luau.

## Changes

- 1.0.0: first version.
