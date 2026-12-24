---
name: forge-roblox-shop
description: Sells game passes, products and random items for Robux in a Roblox game, so that everything paid for arrives exactly once and the rules of Roblox are kept. Use when someone wants a shop, a game pass, a developer product, a VIP, eggs or crates for Robux, or says "I paid and got nothing". Do not use for prices in the game's own coins, which belong to forge-game-economy, or to push children into buying.
license: Part of Forge Studio, see its LICENSE
metadata:
  version: "1.0.0"
  area: game
---

# Selling without trouble

Somebody paid real money. It has to arrive once, also if the server dies in that second, and the player has to know before what they get. Both are rules of
Roblox, and both are decent.

## Procedure

1. **Is saving safe?** Selling needs `forge-roblox-saves`: without it a purchase can be lost. Bring it in first.
2. **Choose what is sold** with the table. Prefer things that look nice or save time over things that win.
3. **Copy the module** with `skill_copy_files`: `assets/luau` of this skill into `src`.
4. **The user makes the products** in the Creator Hub and tells you the numbers. You cannot know them: write named places into the config, and say which.
5. **Connect it** in the server's start script, once. There can be only one receiver of receipts in a game.
6. **Random items?** Read the next chapter before you write a price.
7. **Pictures** for passes and products with `forge_create_thumbnail`, the window with `forge_create_ui_screen`.
8. **Say how to try it**: in a test in Studio the window says that it is a test purchase; read it before you press. Buy, leave at once, join again.

| Kind | Good for | The code asks |
|---|---|---|
| Game pass | forever: a second slot, a trail, auto-collect | `shop.hasPass(player, id)` each time it matters |
| Developer product | again and again: coins, a boost of 30 minutes | nothing; the receipt gives it |
| Subscription | each month something | its own page in the documentation; this module does not cover it |

```lua
local shop = Shop.new({
	saves = saves,
	products = {
		[Config.products.CoinsSmall] = function(data)
			data.coins += Config.coinsSmall
		end,
		[Config.products.Luck30] = function(data)
			data.luckUntil = math.max(data.luckUntil, os.time()) + Config.luckSeconds
		end,
	},
	onGranted = function(player, productId)
		Remotes.Bought:FireClient(player, productId)
	end,
})
```

The function of a product only changes the table: it does not wait and does not fail. Two boosts add their time, none is lost.

## What the module takes care of

- A receipt is answered with "given" only after the gift is **saved**. If saving fails, Roblox brings the receipt again, now or when they join the next time.
- The same receipt twice, also on two servers, gives once.
- An unknown product stays open and is written into the log, instead of taking money for nothing.
- `hasPass` asks Roblox again after a minute: a pass can be bought outside of the game, and a **free trial** ends without telling the server.
- `boughtPass` says whether the pass is truly theirs. Give things that stay, such as 1,000 coins once, only if it says yes; during a trial `hasPass` says
  yes already.

The window that closes (`PromptProductPurchaseFinished`) proves nothing. Never give anything there.

## Random items

Eggs, crates and wheels count as paid random items if Robux buys them, **also in a roundabout way**: with coins that can be bought, with a luck boost, by
fusing. For these:

1. Before the purchase the player sees **every** possible result with its chance as a number. `Economy.percentages` of `forge-game-economy` gives texts
   that add up to exactly 100. A small "(i)" alone is not enough.
2. If luck or a guarantee changes the chances, the shown ones change too. `Economy.chances` counts for both, so they cannot differ.
3. `shop.mayBuyRandom(player)` has to say yes. In some countries it is not allowed. For these players offer another way: earn it, choose it directly for a
   fair price, or a fixed order that is shown.
4. `shop.mayTradePaid(player)` before anything that was paid for can be traded.

Without an answer from Roblox both say no. That is meant so.

## A fair shop

Say the price and the content in the same place. No countdown that starts again, no "last chance" that is not true, no sad animal when the window is closed.
Nothing that others can only beat by paying. Many players are children: a shop that a parent would understand in ten seconds is a good one.

## Done means

- One receiver of receipts, all products in the config, no number made up.
- Each product was thought through for: bought twice, left at once, saving fails.
- Random items show all chances in numbers before the purchase, and have another way for those who may not buy them.
- The answer names what the user has to make in the Creator Hub, and that nothing was tried with a real purchase.

## Do not

- Do not give something because the client says "bought".
- Do not answer "given" before it is saved, and do not answer it for something unknown.
- Do not write chances into a label by hand. They will be wrong after the next change.
- Do not ask for the user's account, cookie or key.
- Do not promise income. Do not give legal advice: name the page of Roblox and let the user read it.

## Examples

**"I paid and got nothing."** `code_search` for `ProcessReceipt`. It says yes before it saves, and the player left. Bring in both modules; the user can see
the purchases in the Creator Hub and give those by hand.

**"Sell a VIP pass."** A pass with a trail and a second slot. `hasPass` at the slot, not only when they join: it can be bought while playing.

**"Eggs for 99 Robux."** The table of the egg, the window with all chances, `mayBuyRandom`, and for those who may not: the same egg for coins that are earned
only by playing and cannot be bought.

**"2x luck for 30 minutes."** The shown chances change while it lasts. `Economy.chances(egg, 2)` for the window and for the roll.

## Tried how

The module passes a strict type check and its tests in a simulation outside of Roblox: a receipt twice, on two servers, while loading, while the store
fails, unknown products, a trial that ends. It has not been run in Roblox Studio, and no real purchase was made.

## Sources

Roblox's pages on [developer products](https://create.roblox.com/docs/production/monetization/developer-products),
[passes](https://create.roblox.com/docs/production/monetization/passes) and
[paid random items](https://create.roblox.com/docs/production/monetization/paid-random-items) (CC BY 4.0), read on 23 December
2026. The rules change: compare before you publish. Text and code are our own.

## Changes

- 1.0.0: first version.
