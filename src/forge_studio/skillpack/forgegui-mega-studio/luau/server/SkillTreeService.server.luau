--!strict
-- Upgrades on the server: the client sends only the name of a skill. Price, level and unlock are worked out here.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Forge = ReplicatedStorage:WaitForChild("Forge")
local Remotes = require(Forge:WaitForChild("Remotes")) :: any
local Logic = require(Forge:WaitForChild("SkillTreeLogic")) :: any
local ProfileAdapter = require(script.Parent:WaitForChild("ProfileAdapter")) :: any

local COOLDOWN = 0.12 -- seconds between purchases accepted from one player
local lastRequest: { [Player]: number } = {}
local working: { [Player]: true } = {}

Remotes.SkillStatus.OnServerInvoke = function(player: Player)
	local levels, money = ProfileAdapter.getSkills(player)
	return levels, money
end

Remotes.SkillBuy.OnServerInvoke = function(player: Player, id: unknown)
	local now = os.clock()
	if working[player] or now - (lastRequest[player] or -math.huge) < COOLDOWN then
		return nil, nil
	end
	lastRequest[player] = now
	working[player] = true
	local ok, levels, money = pcall(function()
		local current, balance = ProfileAdapter.getSkills(player)
		if not current then
			return nil, nil
		end
		local after, price = Logic.buy(current, id, balance)
		if not after or not ProfileAdapter.commitSkills(player, after, price) then
			return nil, nil
		end
		return ProfileAdapter.getSkills(player)
	end)
	working[player] = nil
	if not ok then
		warn(`[Forge] skill of {player.Name} failed: {levels}`)
		return nil, nil
	end
	return levels, money
end

Players.PlayerRemoving:Connect(function(player)
	lastRequest[player] = nil
	working[player] = nil
end)
