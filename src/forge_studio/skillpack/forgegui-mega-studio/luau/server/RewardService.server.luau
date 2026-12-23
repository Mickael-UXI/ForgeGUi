--!strict
-- Daily reward on the server: the client sends no arguments, so there is nothing to forge.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Forge = ReplicatedStorage:WaitForChild("Forge")
local Remotes = require(Forge:WaitForChild("Remotes")) :: any
local RewardConfig = require(Forge:WaitForChild("RewardConfig")) :: any
local RewardLogic = require(Forge:WaitForChild("RewardLogic")) :: any
local ProfileAdapter = require(script.Parent:WaitForChild("ProfileAdapter")) :: any

local lastRequest: { [Player]: number } = {}
local working: { [Player]: true } = {}

local function limited(player: Player): boolean
	local now = os.clock()
	if now - (lastRequest[player] or -math.huge) < RewardConfig.claimCooldown then
		return true
	end
	lastRequest[player] = now
	return false
end

Remotes.RewardStatus.OnServerInvoke = function(player: Player)
	local profile = ProfileAdapter.getReward(player)
	return if profile then RewardLogic.status(profile, os.time()) else nil
end

Remotes.RewardClaim.OnServerInvoke = function(player: Player)
	if working[player] or limited(player) then
		return nil
	end
	working[player] = true
	local ok, status = pcall(function()
		local profile = ProfileAdapter.getReward(player)
		if not profile then
			return nil
		end
		local after, reward = RewardLogic.claim(profile, os.time())
		if not after or not reward or not ProfileAdapter.commitReward(player, after, reward.id, reward.amount) then
			return nil
		end
		return RewardLogic.status(after, os.time())
	end)
	working[player] = nil
	if not ok then
		warn(`[Forge] reward of {player.Name} failed: {status}`)
		return nil
	end
	return status
end

Players.PlayerRemoving:Connect(function(player)
	lastRequest[player] = nil
	working[player] = nil
	ProfileAdapter.release(player)
end)
