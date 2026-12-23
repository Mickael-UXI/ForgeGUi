--!strict
-- The rules of earning and buying. It changes the data it is given and nothing else, so it can be tried
-- without a player. Times come from outside for the same reason.
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Config = require(ReplicatedStorage.Shared.Config)
local Economy = require(ReplicatedStorage.Shared.Economy)
local Types = require(ReplicatedStorage.Shared.Types)

local Production = {}

function Production.perSecond(data: Types.PlayerData): number
	local sum = 0
	for name, count in data.owned do
		local upgrade = Config.upgrades[name]
		if upgrade then -- one that was taken out of the game may still be in an old record
			sum += upgrade.perSecond * count
		end
	end
	return sum
end

-- Pays for the time since the last payment, also for the time away. One rule for both.
function Production.pay(data: Types.PlayerData, now: number)
	data.coins += Economy.away(data.paidAt, now, Production.perSecond(data), Config.longestAway)
	data.paidAt = now
end

function Production.buy(data: Types.PlayerData, name: string, count: number): (boolean, string?)
	local upgrade = Config.upgrades[name]
	local owned = data.owned[name] or 0
	if not upgrade or owned + count > upgrade.most then
		return false, "sold out"
	end
	local cost = 0
	for index = 0, count - 1 do
		cost += Economy.price(upgrade.base, upgrade.growth, owned + index)
	end
	if data.coins < cost then
		return false, "too expensive"
	end
	data.coins -= cost
	data.owned[name] = owned + count
	return true, nil
end

function Production.view(data: Types.PlayerData): Types.View
	return { coins = data.coins, perSecond = Production.perSecond(data), owned = data.owned }
end

return Production
