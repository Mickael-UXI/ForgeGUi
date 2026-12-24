---
name: forge-game-economy
description: Balances the money of a game, with prices that grow, production, time away, odds of random items and a simulation of many hours in a moment. Use when someone asks what things should cost, says it is too easy, too slow or boring after an hour, wants eggs, crates, luck or pity, or fears inflation. Do not use for selling with real money, which belongs to forge-roblox-shop, or for the damage of weapons alone.
license: Part of Forge Studio, see its LICENSE
metadata:
  version: "1.0.0"
  area: game
---

# Prices, odds and time

Players do not feel numbers, they feel waiting. So balance the time until the next nice thing, and let the prices follow from it. Then play ten hours in a
second and look where it gets boring.

## Procedure

1. **Read the numbers that exist**, from the config of the game with `code_search`. Write them into one table: what makes money, what takes it away.
2. **Write the waits you want** before any price: the first purchase within a minute, then 1, 3, 10 minutes, half an hour at the end of the first day.
3. **Prices from waits**: price = what is made per second at that point x seconds. Then the growth with the table below.
4. **Copy `Economy.luau`** with `skill_copy_files`: `assets/luau` of this skill into `src`. Server and client use the same sums.
5. **Simulate**: put the numbers into `PLAN` of `scripts/simulate.luau`. Run it with Lune, or let the user paste it into the Command Bar of Studio. No way to
   run it? Then work out the first ten purchases by hand, and say that it is only that.
6. **Repair the first problem it names**, one number at a time, and run it again.
7. **Show the user the curve in words**: "first purchase after 6 seconds, the first Garden after a minute, the longest wait of the first hour is 9 minutes".

## How fast prices grow

| Growth for each one owned | Feels like | Good for |
|---|---|---|
| 1.07 | many purchases, hardly slower | cheap things that one buys by the dozen |
| 1.12 to 1.15 | the usual | upgrades of a tycoon or a clicker |
| 1.25 to 1.5 | soon a wall | slots, areas, things of which there are ten |

The next kind of thing costs 10 to 15 times the one before and makes 8 to 10 times as much. If it makes as many times more as it costs, the older ones are
dead; if it makes much less, nobody buys the new one.

## Money in, money out

| Comes in | Goes out |
|---|---|
| production, time away, quests, selling | prices, upgrades, fees of a market, fusing, starting over for a bonus |

Whatever comes in for ever has to go out for ever. If everything is bought, money is worth nothing and trading dies first. Money that comes from selling
between players is not new money: take a part of it away, 10 % is usual.

**Time away** is paid by `Economy.away`, with a limit, 8 hours for example. It uses the time of the server.

## Odds

```lua
local EGG: Economy.Table = {
	outcomes = {
		{ id = "Common", weight = 60, tier = 1 },
		{ id = "Uncommon", weight = 25, tier = 2 },
		{ id = "Rare", weight = 10, tier = 3 },
		{ id = "Epic", weight = 4, tier = 4 },
		{ id = "Legendary", weight = 0.9, tier = 5 },
		{ id = "Mythic", weight = 0.1, tier = 6 },
	},
	pity = { { id = "epic", tier = 4, after = 50 } },
}
local id, misses = Economy.roll(EGG, random:NextNumber(), luck, data.misses)
```

- `Economy.chances` and `Economy.roll` use the same sum, so what the window shows is what is rolled. `Economy.percentages` makes texts of it that add up to
  exactly 100.
- **Luck** multiplies all weights above the first tier. A luck of 2 does not double the 0.1 %: it becomes 0.14 %, because the others grow too. Say the
  new number, not the word "double".
- **Pity** promises something after a number of tries. Save `misses` for each player. After 50 tries at 5 % one in thirteen players still has nothing; for them
  the promise is there.
- Expected tries = 1 / chance. A 0.1 % means 1,000 on average, and one in three players needs more than that.
- The value of an egg = the sum of chance x what it makes. That number belongs into the simulation as `perSecond`.

If any of it can be bought with real money, also in a roundabout way, read the chapter on random items in `forge-roblox-shop`.

## Reading the simulation

| It says | Do |
|---|---|
| nothing can ever be bought | more start money, or a first price below it |
| the first purchase takes long | the same. A minute is the most |
| everything is bought after ... | higher growth, one more kind of thing, or a way to start over with a bonus |
| waits are longer than ... | something small to buy in between, or the next kind of thing earlier |
| ... is never worth buying | it makes too little for its price; compare price / perSecond with its neighbours |

It plays somebody who never sleeps and never errs. Real players need two to four times as long. With slots, such as five pets that work and the rest that
does not, use the best five as one item, or the numbers are far too good.

`forge_create_ui_screen` makes a first shop window; long numbers go through `Economy.short`, which never rounds up: 999,999 is shown as 999K, so nobody
thinks they can pay a million.

## Done means

- The table of waits stands in the answer, wished and simulated side by side.
- All numbers are in the config, and the shown odds come out of the same function as the roll.
- The simulation ran for ten hours, or the answer says that it did not and why.
- What it cannot know is said: how long real people wait gladly.

## Do not

- Do not balance by feeling, and do not change three numbers at once.
- Do not repair boredom with a shop for real money.
- Do not hide bad odds. Say them in the window.
- Do not let the client count money. It shows what the server says.
- Do not take away from players what they have because it was too cheap. Change the prices from now on.

## Examples

**"It's boring after half an hour."** The simulation says that everything is bought after 27 minutes. Growth from 1.05 to 1.13 and a fourth kind of upgrade:
now there is something to buy for all ten hours, and 94 % of the money leaves the game again instead of 2 %.

**"What should my eggs cost?"** Value of the egg: 0.6 x 1 + 0.25 x 3 + 0.1 x 10 + 0.04 x 40 + 0.009 x 200 + 0.001 x 1,000 = 6.75 a second on average. It
should pay back within five minutes: about 2,000.

**"Do 200 % luck."** The table before and after, side by side: Mythic 0.1 % to 0.14 %, Epic 4 % to 5.7 %. The window shows the second while it lasts.

## Tried how

The module passes a strict type check and its tests outside of Roblox: 200,000 rolls compared with the shown odds, 300 random tables that add up to 100, a due
pity with the worst luck. The simulator was compared with a case that can be worked out by hand.

## Sources

Roblox's pages on [balancing an economy](https://create.roblox.com/docs/production/game-design/balance-virtual-economies) and
[core loops](https://create.roblox.com/docs/production/game-design/core-loops) (CC BY 4.0). The numbers for growth are the custom of the genre, not a law.
Text and code are our own.

## Changes

- 1.0.0: first version.
