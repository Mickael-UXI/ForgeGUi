--!strict
-- The only Script of the server. It connects the modules, in this order, and holds the one loop.
local DataStoreService = game:GetService("DataStoreService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Config = require(ReplicatedStorage.Shared.Config)
local Guard = require(script.Parent.Guard)
local Production = require(script.Parent.Production)
local Remotes = require(ReplicatedStorage.Shared.Remotes)
local Saves = require(script.Parent.Saves)
local Texts = require(ReplicatedStorage.Shared.Texts)
local Types = require(ReplicatedStorage.Shared.Types)

local saves = Saves.new({
	store = DataStoreService:GetDataStore("Players"),
	template = function(): Types.PlayerData
		return { coins = Config.startCoins, owned = {}, paidAt = os.time() }
	end,
	steps = {},
	onProblem = function(player, problem)
		player:Kick(Texts.kicked[problem])
	end,
})

local function show(player: Player, data: Types.PlayerData)
	Remotes.View:FireClient(player, Production.view(data))
end

local names: { string } = {}
for name in Config.upgrades do
	table.insert(names, name)
end

Guard.answer(Remotes.Buy, {
	checks = { Guard.oneOf(names), Guard.whole(1, Config.buy.most) },
	limit = { burst = Config.buy.burst, perSecond = Config.buy.perSecond },
}, function(player: Player, name: string, count: number): (boolean, string?)
	local data = saves.get(player)
	if not data then
		return false, "not loaded"
	end
	Production.pay(data, os.time())
	local bought, why = Production.buy(data, name, count)
	show(player, data)
	return bought, why
end)

-- One loop for everybody. It counts time and not turns, so a slow server pays the same.
while true do
	for _, player in Players:GetPlayers() do
		local data = saves.get(player)
		if data then
			Production.pay(data, os.time())
			show(player, data)
		end
	end
	task.wait(Config.secondsBetweenPayments)
end
