--!strict
-- Bag and eggs on the server. The client sends the name of an egg or the uid of a pet; chance, price and result are worked out here.
local HttpService = game:GetService("HttpService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Forge = ReplicatedStorage:WaitForChild("Forge")
local PetConfig = require(Forge:WaitForChild("PetConfig")) :: any
local PetLogic = require(Forge:WaitForChild("PetLogic")) :: any
local Remotes = require(Forge:WaitForChild("Remotes")) :: any
local ProfileAdapter = require(script.Parent:WaitForChild("ProfileAdapter")) :: any

local COOLDOWN = 0.12 -- seconds between requests accepted from one player
local LUCK = 1 -- event or game pass: read it here, never from the client
local random = Random.new()
local lastRequest: { [Player]: number } = {}
local working: { [Player]: true } = {}

-- One request at a time for each player; an error never leaves the door closed.
local function guarded(player: Player, work: () -> any): any
	local now = os.clock()
	if working[player] or now - (lastRequest[player] or -math.huge) < COOLDOWN then
		return nil
	end
	lastRequest[player], working[player] = now, true
	local ok, answer = pcall(work)
	working[player] = nil
	if not ok then
		warn(`[Forge] pets of {player.Name} failed: {answer}`)
		return nil
	end
	return answer
end

Remotes.PetStatus.OnServerInvoke = function(player: Player)
	local profile = ProfileAdapter.getPets(player)
	return if profile then profile.bag else nil
end

local ACTIONS: { [string]: (bag: any, uid: unknown) -> any } = { equip = PetLogic.equip, lock = PetLogic.lock, release = PetLogic.release, best = PetLogic.best }
Remotes.PetChange.OnServerInvoke = function(player: Player, action: unknown, uid: unknown)
	local rule = if type(action) == "string" then ACTIONS[action] else nil
	if not rule then
		return nil
	end
	return guarded(player, function()
		local profile = ProfileAdapter.getPets(player)
		local after = if profile then rule(profile.bag, uid) else nil
		return if after and ProfileAdapter.commitPets(player, after) then after else nil
	end)
end

Remotes.EggHatch.OnServerInvoke = function(player: Player, eggId: unknown)
	return guarded(player, function()
		local profile = ProfileAdapter.getPets(player)
		local _, money = ProfileAdapter.getSkills(player)
		if not profile then
			return nil
		end
		local hatched, pity = PetLogic.roll(eggId, profile.pity, LUCK, function()
			return random:NextNumber()
		end)
		if not hatched or not pity then
			return nil
		end
		local price = PetConfig.eggs[eggId :: string].price
		local bag = PetLogic.add(profile.bag, HttpService:GenerateGUID(false), hatched)
		if not bag or money < price then
			return nil
		end
		local new = not profile.seen[hatched.kind]
		if not ProfileAdapter.commitHatch(player, bag, pity, hatched.kind, price) then
			return nil
		end
		return { kind = hatched.kind, rarity = hatched.rarity, mutation = hatched.mutation, new = new }
	end)
end

Players.PlayerRemoving:Connect(function(player)
	lastRequest[player] = nil
	working[player] = nil
end)
