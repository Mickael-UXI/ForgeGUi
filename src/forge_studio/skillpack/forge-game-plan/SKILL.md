---
name: forge-game-plan
description: Turns the idea for a game into a plan that one person can build, with the loop, the first minute, a small first version and a list of every model, sound, picture and script it needs. Use when someone says "I want to make a game", brings a big idea or asks what to do first, or when a project has many pieces and no order. Do not use for a single asset, or when a plan exists already and only the next piece is wanted.
license: MIT
metadata:
  version: "1.3.0"
  area: game
---

# A plan for a game

A first game fails because it is too big, not because it is too plain. The plan names the one thing the player does again and again, makes that good, and
leaves the rest for later, in writing.

## Procedure

1. **Read what is there.** The idea in the user's own words, the open folder, files of the project (`forge_list_assets`), notes in the vault. Do not ask
   what is written there.
2. **Ask at most three questions**, only those that change the plan: who plays it and on what, alone or together, how much time the user has. For
   everything else choose, and say that you chose.
3. **Write the loop** with the table below. If the action is not nice to do on its own, no reward saves it: change the action first.
4. **Write the first minute** second by second.
5. **Cut.** Everything goes into one of three lists: first version, next, perhaps never. The first version fits into the time that the user named, and
   half of it is kept free for what goes wrong.
6. **List the assets** of the first version only, with sizes, so that they can be made in a row. See the table.
7. **Order the work**: first a grey version that can be played, then what the player looks at most, then the rest.
8. **Build the first version**: for a tycoon or an obby, `forge_create_game_starter` writes the whole game, with saving and a shop; change its
   `Config` and `Texts` instead of writing it again. For another kind that it knows, the map with `forge_create_game_map`, else plain blocks; one figure, one
   object. Render it from the player's eye and show it.
9. **Save the plan** where the user works: a note (`vault_add_note`) or `PLAN.md` in the code folder (`code_add_file`). Then begin with number one.

## The loop

| Part | Question | A good answer | A weak one |
|---|---|---|---|
| Action | What do the hands do, every few seconds? | "swing a net at insects" | "have adventures" |
| Answer | What do they see and hear at once? | the net pops, a number flies up | a line in a menu |
| Reward | What do they have afterwards? | the insect, shown in their garden | experience points |
| Choice | What do they decide with it? | sell it, or keep it because it earns | nothing, the next one comes |
| Wish | What do they want tomorrow? | the moth that only flies at night | "more" |

Say the loop in one sentence: *catch insects, put them into your garden, they earn, buy a better net, reach the next meadow*. If it needs two
sentences, two games are in it.

## The first minute

| Second | What has to be true |
|---|---|
| 0 to 5 | The player moves. No video, no wall of text, no menu |
| 5 to 15 | They see where to go without reading: a light, an arrow, the only open way |
| 15 to 30 | They did the action once, with a small gift that makes it work the first time |
| 30 to 45 | They got something and saw it change |
| 45 to 60 | They see the next goal, and that it is close |

On Roblox it is easy to join and as easy to leave, so this minute decides more than the rest of the game. Players who know the kind of game expect its
habits; keep them, and spend the new idea on the action.

## The list of assets

| Name | Kind | Size | Budget | Skill | For |
|---|---|---|---|---|---|
| Net | tool | 1.2 m | 800 triangles | `forge-low-poly-style` | seen all the time, so first |
| Meadow | map | 60 x 60 m | 30 pieces, 8 materials | `forge-scenes-and-maps` | the place |
| Moth | creature | 0.4 m | 600 triangles | `forge-creatures-and-blocks` | the reward |
| Catch | sound | 0.3 s | one, plus two variants | `forge-sound-effects` | the answer |

Names in English, short, unique: scripts look for them. Look at the profile with `forge_recommend_pipeline` when the program is not Roblox.

## Order of the work

1. The action with grey blocks. Let somebody play it who does not know it, and say nothing while they do.
2. The answer: sound, movement, a number. It costs an evening and changes more than any model.
3. Saving the progress, before anybody has progress to lose (`forge-roblox-saves`).
4. The models that are on the screen longest.
5. The second place, the shop, the season. Only now.

## A run that works

The ugly version of the meadow: ground, a figure for the scale, the thing to collect, and a look at it.

```json
[
  {"tool": "forge_create_terrain", "arguments": {"name": "Meadow", "size": 40, "seed": 4}},
  {"tool": "forge_create_character", "arguments": {"kind": "humanoid", "name": "Player"}},
  {"tool": "forge_create_prop", "arguments": {"kind": "crate", "name": "Goal"}},
  {"tool": "forge_transform_object", "arguments": {"names": ["Goal"], "location": [3, 6, 0]}},
  {"tool": "forge_render_preview", "arguments": {"width": 320, "height": 200, "samples": 4}},
  {"tool": "forge_list_assets", "arguments": {}}
]
```

## Done means

- The loop is one sentence and the first minute is a table with seconds.
- The first version has a list of assets with sizes and budgets, and a list of what is left out on purpose.
- The plan is a file in the user's project, and work on number one has begun.
- What you chose without asking is marked as your choice.

## Do not

- Do not answer an idea with fifteen systems. Five parts are a first version; trading, clans and seasons are not among them.
- Do not promise players, money or a place in the charts.
- Do not copy the figures, names or maps of a known game. Its kind of game is free, its content is not.
- Do not plan that something is bought with real money that decides who wins.
- Do not name days and weeks as if they were certain. Say what they depend on.

## Examples

**"I want to make a pet game like the big ones."** One question: which animals would nobody else have? Loop in one sentence, one egg, six pets, one
place. Trading stands under "next", because it needs safe saving first.

**"I have 40 ideas in my notes."** Read the vault, mark which ones serve the same action, throw none away: they go into the third list with their names.

**"What do I do now?" in a folder full of files.** List what exists, find the action, say what is missing for one playable minute, begin with that.

## Sources

The order action, reward, progress, the short start and the test with grey blocks follow Roblox's own pages on
[core loops](https://create.roblox.com/docs/production/game-design/core-loops), [onboarding](https://create.roblox.com/docs/production/game-design/onboarding),
[design for Roblox](https://create.roblox.com/docs/production/game-design/design-for-roblox) and
[prototyping](https://create.roblox.com/docs/production/game-design/prototyping) (CC BY 4.0). The tables are our own.

## Changes

- 1.3.0: an obby starts from the ready game too.
- 1.2.0: a tycoon starts from the ready game.
- 1.1.0: the map comes from the game map builder.
- 1.0.0: first version.
