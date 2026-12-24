---
name: forge-roblox-saves
description: Saves the progress of players of a Roblox game so that nothing is lost, doubled or overwritten with nothing. Use when a game needs DataStore, ProfileStore-like session locks, autosave, codes or daily rewards, when the form of saved data changes, or when someone says "I lost my progress", "it reset" or "items are duplicated". Do not use for leaderboards of a single round, for settings that may be lost, or for saving Forge's own project files.
license: Part of Forge Studio, see its LICENSE
metadata:
  version: "1.0.0"
  area: game
---

# Progress that is never lost

Three things destroy progress: two servers that hold the same player, an empty record written over a full one after an error, and a reward that was
given but not saved. The module `Saves` closes all three. Use it instead of `SetAsync` in a loop.

## Procedure

1. **Look for what exists**: `code_search` for `GetDataStore`, `SetAsync`, `UpdateAsync`. Is a game with real players already saving? Then read
   "A game that already has data" before you change a line.
2. **Copy the module** with `skill_copy_files`: `assets/luau` of this skill into `src`.
3. **Write the template**: the data of a new player. Numbers, texts, true or false, and tables of these. No Instance, no Vector3, no function.
4. **Connect it** as below. Change the data in place; nothing else has to be called.
5. **Everything that may happen only once** goes through `once` with an id: purchases, codes, the reward of a day.
6. **Write what each problem tells the player**, in their language, and let them leave. Playing on without saving is worse than waiting.
7. **Say how to try it** in Studio: File, Experience Settings, Security, "Enable Studio Access to API Services", in a
   separate test game and never in the live one: Studio writes into the same stores.

```lua
local saves = Saves.new({
	store = DataStoreService:GetDataStore("Players"),
	template = function(): Types.PlayerData
		return { coins = 0, pets = {}, joined = os.time() }
	end,
	steps = {},
	onProblem = function(player, problem)
		player:Kick(Texts.kicked[problem])
	end,
})

local data = saves.get(player) -- nil while it loads; `saves.wait` waits for it
if data then
	data.coins += 5
end

local first = saves.once(player, `code_{code}`, function(own)
	own.coins += Config.codes[code]
end)
```

## What it promises

| Case | What happens |
|---|---|
| The player changes servers quickly | the new server waits until the old one has saved, up to a minute |
| The old server crashed | its lock counts for five minutes, then the next one takes over |
| The data store does not answer | it tries five times, with longer and longer pauses, then `offline`. Nothing is written |
| The record cannot be read | `broken`. It stays as it is, and nobody plays over it |
| Another server took the record | `lost`. This one never writes again |
| The server closes | all players are saved side by side, within the 30 seconds that Roblox gives |
| A save is answered with an error but arrived | `once` sees its id in the record and does not do it twice |
| Something that cannot be saved is in the data | a warning with the place, such as `pets.12.owner`, and the last good state stays |

The player loses at most what happened since the last save, two minutes, and only if the server dies without a word.

## When the form changes

Old records come back after months. So a change of the form is a step, and the steps stay for ever:

```lua
steps = {
	function(old) -- 1 to 2: pets were a list of names, now each has an id
		local pets = {}
		for index, name in old.pets :: { string } do
			pets[`old_{index}`] = { species = name, level = 1 }
		end
		old.pets = pets
		return old
	end,
}
```

A new field with a fixed start value needs no step: missing ones are filled in from the template. A step may not wait, not fail on strange data, and is
never edited after it was published.

## A game that already has data

Never change the name of the store or the keys "to tidy up": all players would begin at zero. Read how the old code names its key and what it writes.
Then either keep the old store and convert its form in the first step, or read the old store once for a player whose new record is empty. Try it with the
copy of a real record, and tell the user to keep the old store for good.

## Limits of Roblox

A key has at most 50 characters and a value 4,194,304. All requests of a server together have a budget that grows with its players, and one key
takes only a few megabytes a minute. One record for each player, and not one for each pet, stays far below. Save ids and numbers: what an item is called,
looks like and earns stands in the config, where it can be changed for everybody. `forge_list_assets` names the files; the id in the record is your own.

## Done means

- One module opens, saves and closes records. No other place in the code writes to that store.
- All five problems have a text for the player.
- Everything that is given once has an id that is the same when it is tried again.
- The answer says that it was not run in Studio, and how to try leaving, joining quickly and closing the server.

## Do not

- Do not write an empty record because reading failed. This is how games lose players' progress.
- Do not save on every change. The budget runs out, and then nothing is saved.
- Do not put a purchase into the data and save "later". `once` saves before it says yes.
- Do not save names that players read, or the text of the shop.
- Do not write personal things into a record: no real names, no chat, no age. If a player asks Roblox for deletion, their key has to go.
- Do not test with the live store.

## Examples

**"I lost everything after the update."** Compare the key and the name of the store before and after. If only the name is new, the old data is still there:
go back first, explain then.

**"Add codes."** A table in the config, a text box, a remote with `Guard.text(20)` and `limit = { burst = 3, perSecond = 0.2 }`, on the server
`saves.once(player, "code_" .. code, ...)`.

**"A daily reward."** The day is `math.floor(os.time() / 86400)` on the server and part of the id. A changed clock on the phone changes nothing.

**"Items are doubled when people hop servers."** No lock between two servers. Bring in `Saves`, keep the store, one step for the form.

## Tried how

The module passes a strict type check and 17 tests in a simulated data store outside of Roblox: failing before and after writing, two servers for one
player, a server that dies, a closing one, a purchase that comes twice. Its rules were also broken on purpose, to see whether the tests notice. It has
not been run in Roblox Studio.

## Sources

Roblox's pages on [data stores](https://create.roblox.com/docs/cloud-services/data-stores),
[their limits](https://create.roblox.com/docs/cloud-services/data-stores/error-codes-and-limits) and
[best practices](https://create.roblox.com/docs/cloud-services/data-stores/best-practices) (CC BY 4.0). Text and code are our own.

## Changes

- 1.0.0: first version.
