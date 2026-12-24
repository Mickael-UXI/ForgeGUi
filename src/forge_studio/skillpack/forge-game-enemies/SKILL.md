---
name: forge-game-enemies
description: Makes enemies for a Roblox game from the model to the behaviour, so that they see, chase, warn, strike, rest and go home, are fair to fight and cheap to run. Use when someone wants an enemy, a monster, a mob, a boss or an NPC that attacks, or when enemies get stuck, hit without warning, glide or make the server slow. Do not use for villagers that only talk, for the player's own weapons, or for pets that follow.
license: Part of Forge Studio, see its LICENSE
metadata:
  version: "1.0.0"
  area: game
---

# Enemies that are fun to fight

A good enemy can be read: the player sees what comes, has time to get away, and is rewarded with a moment to hit back. The model shows the warning, the
code keeps the time. All of them think in one loop on the server; the clients only play the movements.

## Procedure

1. **One sentence** for each enemy: what does the player learn from it? "The boar runs straight on: step aside." No sentence, no enemy.
2. **Choose its numbers** with the table. The warning first.
3. **Make the model** with the skill `forge-creatures-and-blocks`: a ready one with `forge_create_creature`, an own one with `forge_build_creature`. Its
   outline has to show what it does: heavy in front charges, long arms reach far. Below 8,000 triangles.
4. **Its clips** come with it. In the folder `Clips` in Studio they are called `Idle`, `Walk`, `WindUp`, `Strike` and `Defeated`. `Strike` and `Slam` of Forge hold
   warning and blow in one: name that one `WindUp`, leave `Strike` out, and set `windUp` to the time of its mark `Hit`, which `forge_list_animations`
   and the answer of the creature tool give. For an R15 figure take the clips of `forge_export_roblox_clips`.
5. **Copy the code** with `skill_copy_files`: `assets/luau` of this skill into `src`. Put the numbers into `EnemyConfig.luau`.
6. **Prepare the model in Studio**: import, turn it to the front, name it as in the config, select it, run `scripts/prepare_enemy.luau` in the Command Bar. It
   adds what an imported model does not have: root part, Humanoid, Animator, joints, a folder for the clips.
7. **Connect it**: `Enemies.new` in the server's start script, `enemies.spawn` for each camp, `enemies.hurt` in the weapon.
8. **Say how to try it**: one player, then two, behind a wall, on a hill, running away, dying in front of it.

```lua
local enemies = Enemies.new({
	onDefeated = function(kind, position, helpers)
		for player, damage in helpers do
			local data = saves.get(player)
			if data and damage >= EnemyConfig.kinds[kind].health * Config.shareToCount then
				data.coins += Config.rewards[kind]
			end
		end
	end,
})
for _, camp in workspace.Camps:GetChildren() do
	enemies.spawn(camp.Name, camp:GetPivot()) -- a place on the ground
end
```

## Numbers that are fair

| | Small, many | Strong | Boss |
|---|---|---|---|
| Hits until it falls | 2 to 4 | 6 to 10 | one to three minutes for its group |
| Hits a player can take | 8 or more | 4 to 5 | 3 |
| Wind-up | 0.5 to 0.7 s | 0.8 to 1 s | 1 to 1.5 s |
| Rest after the strike | 1 s | 1.5 s | 2 s |
| Speed (players run 16) | 12 to 14 | 10 to 12 | 8 to 10 |

People need a quarter of a second to see something, a phone and its network as long again. A warning below 0.5 seconds is luck. The faster the enemy, the longer the
rest.

## How it behaves

`idle` sees a player in `sight` without a wall between, then `chase`. In `reach`: `windUp`, always finished, then the strike at whoever is **still** there, then
`recover`. Too far from its place, or nobody left: `home`, without letting itself be stopped, and it is well again. So nobody pulls it across the map and
nobody wins by running in and out.

The rules stand in `Brain.luau`, without a world: distances and time in, an order out. A new kind of enemy is a new line in the config. A new
behaviour, such as shooting or calling others, is a new state there, with a test, and then its order in `Enemies.luau`.

## What it costs

- One loop for all, eight thoughts a second. Who has nobody near does not think at all.
- Defeated ones are used again. Twenty to thirty awake at the same time are a good beginning; count with `forge-roblox-performance`.
- The server moves them (`SetNetworkOwner(nil)`), or the nearest player could.
- The clips run on the clients, and only near the camera.

## A run that works

A giant of the forest: the ready creature, its clips with their marks, a look at the middle of its blow, a file for Studio.

```json
[
  {"tool": "forge_create_creature", "arguments": {"kind": "mapinguari", "name": "Guardian", "height": 3.4}},
  {"tool": "forge_list_animations", "arguments": {}},
  {"tool": "forge_render_preview", "arguments": {"width": 256, "height": 256, "samples": 4, "turn": 30, "clip": "Guardian_Slam", "clip_time": 0.5}},
  {"tool": "forge_validate_asset", "arguments": {"objects": ["Guardian"], "profile": "game_mobile"}},
  {"tool": "forge_export_asset", "arguments": {"format": "fbx", "name": "guardian"}}
]
```

## Done means

- Each enemy has its sentence, a warning that can be seen and a rest.
- Damage, health and rewards are decided on the server; the client only plays clips.
- The model was looked at in the pose of its wind-up, small, as from ten metres away.
- The answer says what was not tried in Studio, and the list of tries for the user.

## Do not

- Do not let an enemy do harm by touching. `Touched` fires many times in a second, and nobody sees it coming.
- Do not make a boss hard with more health only. That is not hard, it is long. Give it a second pattern at half its health.
- Do not run one script in each enemy.
- Do not give the reward to the last hit alone. Children play together: everybody who helped gets something.
- Do not copy monsters of known games or films.

## Examples

**"A wolf for my forest."** "It comes in threes, and only one bites at a time." Speed 15, wind-up 0.5, rest 1.4. Model, five clips, three places in the camp.

**"The boss is unfair."** The strike comes 0.2 seconds after the pose. Wind-up 1.2, a mark on the ground of the same size as `reach`, rest 2.

**"They get stuck at the door."** The door is 4 studs wide and the root part 5. Make the root part narrower; the body may look through the frame.

**"200 zombies."** 25 awake around each group of players, the others come out of the used ones when somebody walks on.

## Tried how

The rules and the loop pass a strict type check and tests in a small simulated world outside of Roblox: coming nearer, warning, missing who got away, a way around a
wall, a giant, two hits in the same moment. Real physics, real paths and the clips were **not** tried: that needs Roblox Studio.

## Sources

Roblox's pages on [pathfinding](https://create.roblox.com/docs/characters/pathfinding),
[network ownership](https://create.roblox.com/docs/physics/network-ownership) and
[performance](https://create.roblox.com/docs/performance-optimization/improve) (CC BY 4.0). One loop and the visible wind-up are also advised by
[roblox-brain](https://github.com/TabooHarmony/roblox-brain) (MIT). Text and code are our own.

## Changes

- 1.0.0: first version.
