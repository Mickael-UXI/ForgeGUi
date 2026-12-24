---
name: forge-roblox-remotes
description: Builds the door between client and server in a Roblox game, so that a cheater can ask for anything and gets only what is allowed. Use when a RemoteEvent or RemoteFunction is written or read, when someone says exploit, hacker, cheat, "they give themselves money" or "is my game safe", or when a hit, purchase, trade or teleport is decided. Do not use for BindableEvents between scripts of the same side, or to help anybody cheat in a game.
license: Part of Forge Studio, see its LICENSE
metadata:
  version: "1.0.0"
  area: game
---

# Remotes that nobody can abuse

A player's computer belongs to the player. A changed client can fire every remote, with any arguments, a thousand times in a second, and it can read every
script that is not on the server. So a remote is a wish, never a fact. "I hit him for 50" is a fact and wrong; "I swung" is a wish.

## Procedure

1. **List every remote** with `code_search`: `OnServerEvent`, `OnServerInvoke`. For each write what it sends and what the server believes without a look.
2. **Copy `Guard`** with `skill_copy_files`: `assets/luau` of this skill into `src`.
3. **Make the arguments smaller.** What the server can look up is not sent: price, damage, reward, whether they own it, the time.
4. **Give each remote its checks and its limit** with `Guard.event` or `Guard.answer`. The table below has usual limits.
5. **Ask four questions in the handler**, in this order: Is this player loaded? Is it theirs? Is it allowed now, by state, distance, time? Is there enough?
   Only then change something, everything at once and without waiting in between.
6. **`oneAtATime`** for a handler that waits. While it waits, the same call can come again: this is how things are doubled.
7. **Try it as a cheater** on paper: negative number, half number, `0/0`, a table, nothing, too much, twice at once, for something of somebody else.

## With the module

```lua
Guard.event(Remotes.Equip, {
	checks = { Guard.text(36), Guard.whole(1, Config.slots) },
	limit = { burst = 5, perSecond = 3 },
}, function(player: Player, petId: string, slot: number)
	local data = saves.get(player)
	local pet = data and data.pets[petId]
	if not data or not pet or pet.busy then -- not loaded, not theirs, or away on a trip
		return
	end
	data.equipped[slot] = petId
end)
```

| Check | Lets pass |
|---|---|
| `Guard.text(longest, shortest?)` | text with a length, valid UTF-8, so that it can be saved |
| `Guard.number(low, high)`, `Guard.whole(low, high)` | real numbers in a range; no NaN, no infinity |
| `Guard.oneOf(words)` | one of these words |
| `Guard.flag` | true or false |
| `Guard.optional(check)` | nothing, or what the check wants |
| `Guard.list(check, most)`, `Guard.shape(fields)` | lists and tables without gaps, extra fields or surprises |
| `Guard.position(farthest)` | a Vector3 that is a real place |
| `Guard.instance(class, inside)` | something of this class inside of this folder |

More arguments than checks are refused. `Guard.onRefused` tells you about each refusal: count, look, and only then act.

## Usual limits

| Remote | burst | per second | Also |
|---|---|---|---|
| Open a window, change a setting | 5 | 2 | |
| Buy, sell, open an egg | 5 | 3 | `oneAtATime` if the handler waits |
| Swing a weapon | 3 | 1 / cooldown | the server keeps its own cooldown too |
| Aim, look | 30 | 20 | UnreliableRemoteEvent; losing one does no harm |
| Trade, redeem a code, claim a reward | 2 | 0.5 | `oneAtATime`, and `once` of the skill `forge-roblox-saves` |

## What else is not true

- **`Touched`, `ProximityPrompt`, `ClickDetector`** can be fired from anywhere. Check the distance on the server, and the time since the last one.
- **The place of a character**: the client moves it. Compare how far it came with how fast it may run. For races, let the checkpoints count in order.
- **A loose part near a player** is moved by that player's computer. Anchor it, or `SetNetworkOwner(nil)`.
- **Hits**: the client says where it aimed. The server looks who is in reach, whether a wall is between, and how much it does.
- **Modules in ReplicatedStorage** are read by everybody. Nothing secret stands there.

## When somebody cheats

Make cheating useless first; that catches everybody and hurts nobody. Then count strange things for each player. One is a bad connection; twenty different
ones are not. Begin quietly: put them back, give no reward, write it down. `Players:BanAsync` comes last and by the decision of a person, because a rule
that bans by itself also bans somebody with a slow phone.

## What Forge adds

An effect is played by each client; the server sends only which one and where. Names of clips come from `forge_list_animations`, names of effects from
`forge_list_media`: make them the words of `Guard.oneOf`.

## Done means

- There is a list of all remotes, with what each sends, checks and limits.
- No price, reward, damage or time of a client is used anywhere.
- Each handler that waits is safe against a second call.
- The list of tries as a cheater is in the answer, with what the server does at each.

## Do not

- Do not hide a remote behind a strange name or a password in a script. Everybody can read it.
- Do not put the check into the LocalScript. There it is only politeness: good for a quick answer, useless as protection.
- Do not kick at the first wrong call.
- Do not call a game "safe from hackers". Say which doors were checked.
- Do not write a cheat, also not "to test". Fire the remote from the client's side of the Command Bar during a test in Studio.

## Examples

**"People give themselves money."** `code_search` finds `AddCoins:FireServer(amount)`. The remote is removed: the server knows itself when a quest is done.
Then the other eleven remotes, one line for each.

**"Write a sword."** The client sends "swung" and a direction. The server knows the weapon, checks its own cooldown, looks for figures in the box in front of
it, tests for walls, and takes the damage from the config.

**"Somebody doubled a pet by trading."** The trade waited for a save between taking and giving. Both changes happen in one step, both players are marked
as busy, and a second call is refused.

## Tried how

The module passes a strict type check and its tests in a simulation outside of Roblox, among them wrong values of all kinds, a flood of calls and a handler
that breaks. It has not been run in Roblox Studio.

## Sources

Roblox's pages on [security](https://create.roblox.com/docs/scripting/security/security-tactics) and
[remote events](https://create.roblox.com/docs/scripting/events/remote) (CC BY 4.0). The list of what clients can change was compared with
[roblox-brain](https://github.com/TabooHarmony/roblox-brain) (MIT). Text and code are our own.

## Changes

- 1.0.0: first version.
