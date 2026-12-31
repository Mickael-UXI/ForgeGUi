# Ready games

A ready game is a whole Roblox game to build on, not only its map. In the 3D studio choose **Create something**, then **Start a game**,
or ask the agents for one ("make me a tycoon"). Agents use `forge_create_game_starter`.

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

## What is checked and what is not

Tests play the generated game in a stand-in for Roblox (`tests/luau/play.luau`, run with [Lune](https://github.com/lune-org/lune)):
claiming, buying, the till, the shop, rebirth, saving and coming back, money earned while away, requests that a client makes up, and
ten hours of play without a runaway economy (about 44 rebirths, the first after about 22 minutes of a player who never rests). Rojo
builds the project.

**It has not been tried in Roblox Studio.** Before publishing, try with *Test, Local Server* and 2 players: each takes a factory, buys,
collects, tries to buy without money, leaves and joins again; and look at the screen in the phone emulator. The kinds of games that are
planned next are the pet simulator, the obby and the RPG.
