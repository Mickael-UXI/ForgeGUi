# Ready games

A ready game is a whole Roblox game to build on, not only its map. In the 3D studio choose **Create something**, then **Start a game**,
or ask the agents for one ("make me a tycoon", "make me an obby"). Agents use `forge_create_game_starter`.

The game is written into `exports/games/<name>` of the open project. An earlier game with the same name is never replaced: the new one
gets a number.

```
default.project.json   for Rojo
<name>.rbxlx           the whole game in one file that Roblox Studio opens
map/                   the map and the effects of its light
src/shared/            Config (every number), Texts (every word), rules, remotes
src/server/            saving, checks of requests, the game itself
src/client/            the screens
README.md              how to open it and what to try
```

## Open it

- Double click `<name>.rbxlx` and press **Play**.
- To work on the code, run `rojo serve` in the folder and connect with the Rojo plugin of Studio. The `.rbxlx` does not change by itself.

To keep progress between visits, publish the game and turn on *Game Settings, Security, Enable Studio Access to API Services*. Without
it the game runs and says in the Output that nothing is saved.

## The tycoon

Six players, a factory each. Step on a free factory to take it, on its pads to buy the machines in turn (the first one is free), and on
the cash pad to take the money of the till. A shop sells upgrades that are kept (more money, faster walking, a till that empties
itself). With every machine bought, a rebirth starts again with more money per second and dearer machines. The factory earns at half
speed while its owner is away, for at most 2 hours, 4 with the vault. A board names the richest and the most reborn of the server.

Limit the server to 6 players. Change prices, what machines make and everything else in `src/shared/Config.luau`, and the words in
`src/shared/Texts.luau` (Portuguese or English, as chosen).

## The obby

Ten stages over the sea, each with another obstacle: rocks, crates, mushroom caps, lava, pillars, hoops, plates that vanish, platforms
that slide, glass where only one pane holds and turning bars. A checkpoint counts in order, and not before the way to it could be run
(30 studs a second). Lava, a turning bar and the sea send the player back to the last checkpoint.

A checkpoint pays 15 coins once in each run, the goal pays 100 and starts the next run, so a full run pays 235. The coins buy six trails
(200 to 10,000; 19,500 together, about 5.5 hours of play) and skip a stage for 150; a run with a skip does not count for the best time.
Two boards name the fastest and those with the most wins. The progress is saved.

Change coins, the price of skipping and the trails in `src/shared/Config.luau`, and the words in `src/shared/Texts.luau`.

## What is checked and what is not

Tests play the generated games in a stand-in for Roblox (`tests/luau/play.luau`, run with [Lune](https://github.com/lune-org/lune)),
and Rojo builds the projects.

- Tycoon: claiming, buying, the till, the shop, rebirth, saving and coming back, money earned while away, requests that a client makes
  up, and ten hours of play without a runaway economy (about 44 rebirths, the first after about 22 minutes of a player who never rests).
- Obby: checkpoints in order and in time, coins once per run, lava, falling, turning bars, the glass, the moving and vanishing platforms,
  skipping, trails, boards, saving and coming back, made-up requests, the screen while the data loads, and ten hours of runs of four
  minutes (every trail after about 5.5 hours, none of them in the first hour).

**Neither has been tried in Roblox Studio.** Before publishing, try with *Test, Local Server* and 2 players, and look at the screen in
the phone emulator. Each `README.md` in the game's folder lists what to try; on the obby, check above all that a sliding platform
carries the character. The kinds of games planned next are the pet simulator and the RPG.

**Known limits of the obby.** An exploiter still sees which pane holds, can ignore a turning bar or a vanishing plate (both are judged
on the player's device) and can teleport once the minimum time has passed, so the board of best times can hold runs that were never
run, though none faster than that minimum. Stopping this needs a server-side movement check, which is not there.
