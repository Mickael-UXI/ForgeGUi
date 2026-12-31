--!strict
--[[
	The rules of the money, with no Roblox in them. The server decides with them and the screen shows
	prices with the same functions, so the two never disagree.
]]
local Config = require(script.Parent.Config)
local Economy = require(script.Parent.Economy)

local Rules = {}

export type Data = {
	cash: number,
	till: number, -- made and not yet collected
	bought: number, -- machines, in the order of the plot
	rebirths: number,
	earned: number, -- all that was ever made, for the board
	seen: number, -- os.time() when the server last saw the player; 0 before the first time
	upgrades: { [string]: number },
}

function Rules.newData(): Data
	return { cash = 0, till = 0, bought = 0, rebirths = 0, earned = 0, seen = 0, upgrades = {} }
end

local function machine(kind: string): Config.Machine
	return Config.MACHINES[kind] or Config.OTHER_MACHINE
end

local function upgrade(id: string): Config.Upgrade?
	for _, one in Config.UPGRADES do
		if one.id == id then
			return one
		end
	end
	return nil
end

function Rules.level(data: Data, id: string): number
	return data.upgrades[id] or 0
end

-- What a machine costs: `order` is its place in the plot, dearer after each rebirth.
function Rules.price(order: number, rebirths: number): number
	if order <= 1 then
		return 0
	end
	local first = Economy.price(Config.SECOND_PRICE, Config.PRICE_GROWTH, order - 2)
	return math.floor(first * (1 + Config.REBIRTH_PRICE * rebirths))
end

-- Money per second: the machines that are bought, then the rebirths and the boost on top.
function Rules.income(kinds: { string }, data: Data): number
	local adds, times = 0, 1
	for order = 1, math.min(data.bought, #kinds) do
		local one = machine(kinds[order])
		adds += one.adds or 0
		times *= one.times or 1
	end
	local rebirth = 1 + Config.REBIRTH_BONUS * data.rebirths
	local boost = 1 + Config.BOOST_PER_LEVEL * Rules.level(data, "Boost")
	return adds * times * rebirth * boost
end

-- How often the till empties itself, or nil when somebody has to walk over.
function Rules.collectsEvery(kinds: { string }, data: Data): number?
	local every = if Rules.level(data, "AutoCollect") > 0 then Config.COLLECTS_EVERY else nil
	for order = 1, math.min(data.bought, #kinds) do
		local own = machine(kinds[order]).collectsEvery
		if own then
			every = math.min(every or own, own)
		end
	end
	return every
end

function Rules.earn(data: Data, amount: number)
	data.till += amount
	data.earned += amount
end

function Rules.collect(data: Data): number
	local got = data.till
	data.cash += got
	data.till = 0
	return got
end

-- What the factory made while its owner was away. The server puts it into the till.
function Rules.away(kinds: { string }, data: Data, now: number): number
	if data.seen <= 0 or data.bought <= 0 then
		return 0
	end
	local hours = Config.OFFLINE_HOURS
	for order = 1, math.min(data.bought, #kinds) do
		hours += machine(kinds[order]).offlineHours or 0
	end
	local speed = Rules.income(kinds, data) * Config.OFFLINE_SHARE
	return Economy.away(data.seen, now, speed, hours * 3600)
end

-- Buys the next machine of `total`. False when the money is not there or all are bought.
function Rules.buy(data: Data, total: number): boolean
	local order = data.bought + 1
	local price = Rules.price(order, data.rebirths)
	if order > total or data.cash < price then
		return false
	end
	data.cash -= price
	data.bought = order
	return true
end

-- What the next level of an upgrade costs, or nil when there is none.
function Rules.upgradePrice(id: string, level: number): number?
	local one = upgrade(id)
	if not one or level >= one.levels then
		return nil
	end
	return Economy.price(one.base, one.growth, level)
end

-- "bought", or why not: "unknown", "most" or "money".
function Rules.upgrade(data: Data, id: string): string
	if not upgrade(id) then
		return "unknown"
	end
	local price = Rules.upgradePrice(id, Rules.level(data, id))
	if not price then
		return "most"
	elseif data.cash < price then
		return "money"
	end
	data.cash -= price
	data.upgrades[id] = Rules.level(data, id) + 1
	return "bought"
end

function Rules.canRebirth(data: Data, total: number): boolean
	return total > 0 and data.bought >= total
end

-- Starts the factory again with a bonus. Upgrades stay.
function Rules.rebirth(data: Data, total: number): boolean
	if not Rules.canRebirth(data, total) then
		return false
	end
	data.rebirths += 1
	data.bought, data.cash, data.till = 0, 0, 0
	return true
end

return Rules
