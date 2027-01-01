# {name}

An obby to start from: a way of 10 stages that is ready, saved progress, coins, trails, skipping a
stage, boards for best times and wins, requests checked on the server and screens for phones.

## Open

- Fastest: double click `{place}` (it opens in Roblox Studio) and press Play.
- To work on the code: run `rojo serve` in this folder and connect with the Rojo plugin in Studio.
  The file `{place}` does not change by itself when you edit `src/`.

## Saving progress

Publish the game and turn on Game Settings > Security > Enable Studio Access to API Services.
Without it the game runs, but progress lasts only until it is closed (the Output says so).

## How it works

- Each checkpoint counts only in order and not before a very fast player could get there, so someone who
  teleports does not get on faster than that. Lava, turning bars and the pit send you back to the last
  checkpoint.
- Coins: a checkpoint pays once in each run (restarting does not pay again), the goal pays each time.
  They buy trails and skip stages. A best time only counts for a run without a skip and without leaving.
- A trail is bought once. After you own them all, coins are only for skipping stages.

## Change the game

- `src/shared/Config.luau`: coins, the price of skipping, trails, the reach of checkpoints.
- `src/shared/Texts.luau`: everything the player reads.
- `map/Map.rbxmx`: the map. The scripts use the names and tags of the models, so keep them.

## What to check in Studio

- Stand on a moving platform: it must carry the character.
- The turning bar: touching it sends you back; jumping over it does not.
- Fake panes let you fall and real ones hold; a plate that vanishes comes back after 3 s.
- Test > Local Server with 2 players: each has their own stage, coins and trail.
- Leave and join again: you continue from the last checkpoint (with saving on).
- In the phone emulator: stage and coins at the top, three buttons at the bottom.
