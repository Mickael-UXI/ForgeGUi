---
name: forge-roblox-performance
description: Finds what makes a Roblox game slow and repairs that first, with budgets for models from Forge, a script that counts a place, and the order in which to look. Use when someone says lag, low FPS, slow on the phone, heavy map, long loading or a server that gets slower, or before a map with many copies is built. Do not use for slow renders in Blender, for Unity or Unreal, or when only the number of triangles of one asset is asked.
license: Part of Forge Studio, see its LICENSE
metadata:
  version: "1.0.0"
  area: game
---

# Fast on a cheap phone

Measure, change one thing, measure again. Whoever repairs what they suspect usually makes the wrong thing pretty. At 60 pictures a second there are 16.7
thousandths of a second for everything: scripts, physics and drawing together.

## Procedure

1. **Ask what it feels like**: always slow, slow in one place, short stops, slow only after an hour, or long loading? Each has another cause, see the table.
2. **Ask for the device.** Take the weakest one that the players really have, and measure on it, not on the user's computer.
3. **Count the place** with `scripts/count.luau`: the user pastes it into the Command Bar and sends you the answer. It changes nothing and names five
   examples of each kind.
4. **Take the largest number first**, not the easiest one. Write down what it was before.
5. **Repair the source**: a model that comes from here is repaired here, exported again and put in once, then copied in Studio.
6. **Let the user measure again**, at the same place, looking the same way. No difference? Take the change back and take the next one.
7. **Stop when it is fast enough.** Say the numbers before and after.

## What it feels like, and where to look

| Feels like | Look at | With |
|---|---|---|
| Slow when looking at one spot | drawing: too many different things, half transparent ones over each other | Render Stats, Shift+F2 |
| Slow everywhere, more with more players | physics and scripts for each player | MicroProfiler, Ctrl+F6 |
| Short stops every few seconds | much made or destroyed at once, a large loop | MicroProfiler: the one tall frame |
| Good at first, bad after an hour | something that is never ended: connections, tables, figures | Developer Console, F9, Memory |
| Everybody lags at the same moment | the server: one loop for each enemy, too many messages | Developer Console, Server |
| Long loading | too much at the start, too large pictures, no streaming | how long until the first step |

## Budgets for what Forge makes

These are starting points for a game that has to run on phones, not limits of Roblox.

| Thing | Triangles | Also |
|---|---|---|
| Small thing that is there a hundred times | 50 to 300 | one mesh, one material |
| Tree, rock, crate | 300 to 1,000 | two or three kinds, turned and scaled, instead of twenty |
| Weapon, pet | 1,000 to 3,000 | |
| Figure, enemy | 3,000 to 8,000 | few parts, few bones |
| House | 2,000 to 6,000 | in pieces, so that what is hidden can be left out |
| All that is seen at once | below 1,000,000 | and below about 1,000 draw calls |

`forge_inspect_mesh` counts, `forge_validate_asset` with `game_mobile` complains, `forge_apply_modifier` with `decimate` makes less, `forge_create_map` repeats a few pieces
instead of making each one new.

**Copies cost little, kinds cost much.** The same mesh with the same look is drawn in one go, a thousand times. Import a tree **once** and copy it in Studio.
Whoever imports the whole map as one file gets a hundred different trees that only look the same.

## Repairs, by what they usually bring

1. **Streaming** on (`Workspace.StreamingEnabled`), so that a phone holds only what is near. Scripts of the client then have to wait for what they look for.
2. **Same mesh for same things**, one material instead of five.
3. **Transparency 0 or 1.** Leaves with holes in the picture, windows with 0, smoke with few and large particles.
4. **Shadows off** for everything small, and for almost every lamp.
5. **Anchor what stands.** Then collision: `Box` or `Hull`; off for what nobody touches; `CanTouch` and `CanQuery` off where no script asks.
6. **Figures**: only spawn where players are, use them again instead of making new ones, let the clients play the clips. A figure that only stands there
   gets an `AnimationController` instead of a Humanoid.
7. **Scripts**: one loop for all, not each frame what is enough four times a second; end what is no longer needed; keep a list instead of searching the
   whole Workspace.
8. **Messages**: send what has changed, not everything; what may be lost goes through an UnreliableRemoteEvent.

## A run that works

A tree that is there three hundred times: count, make lighter, check, export once.

```json
[
  {"tool": "forge_create_prop", "arguments": {"kind": "tree", "name": "Tree"}},
  {"tool": "forge_inspect_mesh", "arguments": {"objects": ["Tree"]}},
  {"tool": "forge_apply_modifier", "arguments": {"object": "Tree", "modifier": {"type": "decimate", "ratio": 0.6}}},
  {"tool": "forge_inspect_mesh", "arguments": {"objects": ["Tree"]}},
  {"tool": "forge_validate_asset", "arguments": {"objects": ["Tree"], "profile": "game_mobile"}},
  {"tool": "forge_export_asset", "arguments": {"objects": ["Tree"], "format": "fbx", "name": "tree_light"}}
]
```

## Done means

- There is a number from before and one from after, measured by the user in the same place.
- The changes are in the order of what they brought, and what brought nothing was taken back.
- The answer says what was not measured. You do not see the game running.

## Do not

- Do not promise a number of pictures per second.
- Do not begin with rewriting scripts because they look ugly. Ugly is not slow.
- Do not reduce what is seen from near and all the time. Take it from what is far away and often there.
- Do not turn off collision for the ground, or anchor what a script moves with physics.
- Do not install plugins that promise to "remove lag". Some of them put foreign code into the game.

## Examples

**"My map lags on phones."** The count says: 4,100 parts, 900 meshes with 870 different looks. The map was imported in one piece. Eleven kinds of things
exported once each, placed again by a script at the same spots.

**"It gets slow after an hour."** Memory grows with each round. `Connect` stands in the function that starts a round, and nobody ends it. A `Cleaner` for
the round, from `forge-roblox-scripts`.

**"Is my dragon too heavy?"** `forge_inspect_mesh` says 46,000 triangles, above the 20,000 that one mesh may have. Reduce to 9,000, bake the details into a
normal map, compare two renders.

## Tried how

The counting script passes a strict type check and a test with a small place outside of Roblox. It has not been run in Roblox Studio.

## Sources

Roblox's pages on [improving](https://create.roblox.com/docs/performance-optimization/improve),
[finding problems](https://create.roblox.com/docs/performance-optimization/identify) and
[designing for performance](https://create.roblox.com/docs/performance-optimization/design) (CC BY 4.0): draw calls, instancing, streaming, collision,
figures, and the example of 1,000 draw calls and 1,000,000 triangles. The budgets for single things are our own. Text and code are our own.

## Changes

- 1.0.0: first version.
