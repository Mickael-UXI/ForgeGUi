--!strict
-- Bridge to the save system of the game. This version keeps data in memory only, for tests in Studio.
-- In the real game, replace the bodies with calls to your DataService (session lock, UpdateAsync, migration).
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Forge = ReplicatedStorage:WaitForChild("Forge")
local PetLogic = require(Forge:WaitForChild("PetLogic")) :: any
local RewardLogic = require(Forge:WaitForChild("RewardLogic")) :: any

local TEST_MONEY = 25000 -- only for this in-memory version

local ProfileAdapter = {}
local memory: { [Player]: { claimed: number, lastDay: number } } = {}
local skills: { [Player]: { levels: { [string]: number }, money: number } } = {}

local pets: { [Player]: { bag: any, pity: { [string]: number }, seen: { [string]: boolean } } } = {}

-- nil while the profile is still loading or failed to load: the caller must refuse the request.
function ProfileAdapter.getReward(player: Player): { claimed: number, lastDay: number }?
	local profile = memory[player]
	if not profile then
		profile = RewardLogic.new()
		memory[player] = profile
	end
	return profile
end

-- Writes the progress and gives the item in one step, so a crash can not leave one without the other.
function ProfileAdapter.commitReward(player: Player, profile: { claimed: number, lastDay: number }, id: string, amount: number): boolean
	memory[player] = profile
	print(`[Forge] {player.Name} received {amount} x {id} (memory only)`)
	return true
end

function ProfileAdapter.getSkills(player: Player): ({ [string]: number }?, number)
	local profile = skills[player]
	if not profile then
		profile = { levels = {}, money = TEST_MONEY }
		skills[player] = profile
	end
	return profile.levels, profile.money
end

-- Takes the money and raises the level together.
function ProfileAdapter.commitSkills(player: Player, levels: { [string]: number }, price: number): boolean
	local profile = skills[player]
	if not profile or profile.money < price then
		return false
	end
	profile.money -= price
	profile.levels = levels
	return true
end

-- The bag, the eggs since the last rare pet, and the kinds this player already saw.
function ProfileAdapter.getPets(player: Player): { bag: any, pity: { [string]: number }, seen: { [string]: boolean } }?
	local profile = pets[player]
	if not profile then
		profile = { bag = PetLogic.new(), pity = {}, seen = {} }
		pets[player] = profile
	end
	return profile
end

function ProfileAdapter.commitPets(player: Player, bag: any): boolean
	local profile = pets[player]
	if not profile then
		return false
	end
	profile.bag = bag
	return true
end

-- Takes the money and gives the pet together: a crash in the middle can not leave one without the other.
function ProfileAdapter.commitHatch(player: Player, bag: any, pity: { [string]: number }, kind: string, price: number): boolean
	local profile, wallet = pets[player], skills[player]
	if not profile or not wallet or wallet.money < price then
		return false
	end
	wallet.money -= price
	profile.bag, profile.pity, profile.seen[kind] = bag, pity, true
	return true
end

-- Rules of the game about abilities. Here everyone owns every summon and players do not hurt each other.
function ProfileAdapter.owns(_player: Player, _summon: string): boolean
	return true
end
function ProfileAdapter.canHurt(_player: Player, target: Model): boolean
	return Players:GetPlayerFromCharacter(target) == nil
end

function ProfileAdapter.release(player: Player)
	memory[player] = nil
	skills[player] = nil
	pets[player] = nil
end

return ProfileAdapter
