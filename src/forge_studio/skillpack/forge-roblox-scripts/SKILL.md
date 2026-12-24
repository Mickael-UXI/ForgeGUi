---
name: forge-roblox-scripts
description: Sets up and writes the Luau code of a Roblox game, with a folder structure for Rojo, one start script on each side, strict types, numbers and words in one place, and connections that end. Use when someone starts a Roblox project, asks where a script belongs, wants existing code tidied, or has an error such as "attempt to index nil", "infinite yield possible" or a server that gets slower by the hour. Do not use for remotes, saving or selling alone, which have skills of their own, or for other engines.
license: Part of Forge Studio, see its LICENSE
metadata:
  version: "1.0.0"
  area: game
---

# The code of a Roblox game

The server knows what is true. The client shows it and asks. Every number, word and name stands in one place. With these three rules most errors of
Roblox games cannot happen.

`assets/project` is a small game that can be played: it earns, sells upgrades, saves, and pays for the time away. Start from it and not from an empty
folder.

## Procedure

1. **Look first**: `code_list_files`, then the start scripts. Existing code keeps its structure; bring only what is missing.
2. **For a new game** copy the project and the modules it needs, each with `skill_copy_files` into the same folder:

   | Skill | Files | Into |
   |---|---|---|
   | `forge-roblox-scripts` | `assets/project` | the folder itself |
   | `forge-roblox-remotes` | `assets/luau` | `src` |
   | `forge-roblox-saves` | `assets/luau` | `src` |
   | `forge-game-economy` | `assets/luau` | `src` |

3. **Change `Config.luau` and `Texts.luau`** to the user's game. Then the type `PlayerData`, then the rules in a module like `Production.luau`.
4. **Write a rule as a function that waits for nothing** and gets data and time handed in. It can then be tried without a player.
5. **Connect it** in `Main.server.luau`, one line for each thing. Modules do not call each other in a circle: what two of them need goes into a third.
6. **Read every changed file again**, with the list of common errors below next to it.
7. **Tell how to try it**: `rojo serve`, connect the plugin in Studio, Test with two players. You did not run it; say so.

## Where a script belongs

| What | Where | Because |
|---|---|---|
| Prices, chances, damage, saving | `src/server`, in ServerScriptService | nobody can read or change it there |
| Configuration, types, sums for both sides | `src/shared`, in ReplicatedStorage | both sides show and count the same |
| Screens, sounds, effects, input | `src/client`, in StarterPlayerScripts | it answers at once |
| Models the server hands out | ServerStorage | the client does not load what it does not see |
| Secrets, admin lists, the odds of a secret | never in `src/shared` | everything there can be read by every player |

With Rojo, `Name.server.luau` becomes a Script, `Name.client.luau` a LocalScript and `Name.luau` a ModuleScript.

## Habits

- `--!strict` in the first line. Types that both sides use stand in `Types.luau`.
- `task.wait`, `task.spawn`, `task.delay`; never `wait`, `spawn`, `delay`.
- One loop for all players or all enemies, which counts the time that passed. Not one loop for each.
- Time is `os.time()` of the server for what is saved, `os.clock()` for what is measured.
- What belongs to one player, one round or one window goes into a `Cleaner`, which ends all of it together.
- `PascalCase` for modules, services and types, `camelCase` for functions and variables, `UPPER_CASE` for constants.
- A comment says why. What it does stands in the name.

## Common errors

| What the user sees | Usual reason | Repair |
|---|---|---|
| "attempt to index nil with ..." | `FindFirstChild` found nothing, the character is not there yet | ask for nil; on the client `WaitForChild` |
| "Infinite yield possible on ..." | the name is different, or only the other side makes it | compare the names letter by letter; the server makes remotes |
| Works alone, not with two players | something stands in a variable instead of a table by player | a table with the player as key, emptied in `PlayerRemoving` |
| The first player to join gets nothing | `PlayerAdded` was connected too late | after connecting, go through `Players:GetPlayers()` too |
| Slower by the hour | connections or tables that nobody ends | `Cleaner`; look which list only grows |
| Everything happens twice after dying | the GUI is made anew at each spawn | `ResetOnSpawn = false`, connect once |
| A number is right in Studio, wrong online | the client counts it by itself | the server counts, the client shows |
| "Requested module experienced an error" | the real error is above it in the Output | read the first red line, not the last |

## What Forge brings

`forge_list_assets` gives the files, `forge_list_animations` the exact names and lengths of clips, `forge_create_ui_screen` a first layout as Luau. Put
names and asset numbers into a config module. The number of an uploaded asset is known only to the user: leave a named place for it, never make one up.

## Done means

- The project has one start script on each side, and every module does one thing.
- No number that the game is balanced with, and no text for players, stands outside of `Config` and `Texts`.
- The files were read again after the change.
- The answer says what was not run, and the steps to try it.

## Do not

- Do not write "the rest stays the same" or `TODO` into a file. A file is whole or it is not changed.
- Do not trust anything that comes from a client, also not from the user's own LocalScript.
- Do not use `_G`, `shared`, `loadstring`, or a `require` with a number that you did not check.
- Do not say that it works. Say what you read and what the user has to try.
- Do not invent names of functions of the engine. If you are not sure, look into the documentation or say so.

## Examples

**"Start a tycoon for me."** The four copies, then three upgrades with names and prices of the user's idea, the words in Portuguese in `Texts.luau`, and
the steps to try it.

**"My coins jump back."** The LocalScript adds them itself and the server overwrites it. Take the sum out of the client, let the server send the view.

**"Tidy my scripts."** 14 scripts lie in parts. Search `Touched` with `code_search`, move the rule into one module with a list of parts by tag, leave the
names of the parts as they are, one script at a time.

**"infinite yield possible on ReplicatedStorage:WaitForChild("Remote")".** The server script that makes it has an error in its first line. Repair that one.

## Tried how

The project was started in a simulation of a server with players, time and a data store, outside of Roblox: buying, refusing, leaving, coming back. It
passes a strict type check. It has not been opened in Roblox Studio.

## Sources

Roblox's documentation on [scripts](https://create.roblox.com/docs/scripting), the
[client-server model](https://create.roblox.com/docs/projects/client-server) and [performance](https://create.roblox.com/docs/performance-optimization/improve)
(CC BY 4.0), and [Rojo](https://rojo.space/docs). Text and code are our own.

## Changes

- 1.0.0: first version.
