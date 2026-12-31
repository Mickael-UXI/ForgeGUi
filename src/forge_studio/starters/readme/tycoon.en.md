# {name}

A factory game (tycoon) to start from: a map, saved progress, a shop, rebirth, player requests that
the server checks and screens for phones. Each player takes a factory, steps on buttons to buy
machines, collects the money at the till and is reborn once everything is bought.

## Open it

- Fastest: double click `{place}` (it opens in Roblox Studio) and press Play.
- To work on the code: run `rojo serve` in this folder and connect from the Rojo plugin in Studio.
  The file `{place}` does not change by itself when you edit `src/`.

## Saving progress

Publish the game and turn on Game Settings > Security > Enable Studio Access to API Services.
Without it the game runs, but progress lasts only until it is closed (the Output says so).

## Players per server

The map has 6 factories. Limit the server to 6 players in the settings of the place.

## Change the game

- `src/shared/Config.luau`: prices, what each machine makes, upgrades, rebirth, time away.
- `src/shared/Texts.luau`: every word that a player reads.
- `map/Map.rbxmx`: the map. The scripts use the names and tags of its models, so keep them.

## What to check in Studio

- Test > Local Server with 2 players: each takes a factory; buy, collect and try to buy without money.
- Leave and join again: the machines come back and the time away is in the till (with saving on).
- In the phone emulator: money at the top corner, the Shop and Rebirth buttons at the bottom.
