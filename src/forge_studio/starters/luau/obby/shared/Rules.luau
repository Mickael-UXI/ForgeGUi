--!strict
--[[
	The rules of the way and of the coins, with no Roblox in them. The server decides with them; the
	screen shows prices and times with the same functions.

	A player stands on the checkpoint of `stage` (1 is the start) and the next one is `stage + 1`. The
	goal comes after the last one.
]]
local Config = require(script.Parent.Config)

local Rules = {}

export type Data = {
	stage: number, -- the checkpoint the player continues from
	paid: number, -- the highest checkpoint that has paid in this run
	coins: number,
	wins: number,
	best: number, -- seconds of the fastest run without a skip and without leaving; 0 if none
	trails: { [string]: boolean }, -- the trails that were bought
	trail: string, -- the one that is worn, or ""
}

function Rules.newData(): Data
	return { stage = 1, paid = 1, coins = 0, wins = 0, best = 0, trails = {}, trail = "" }
end

function Rules.trail(id: string): Config.Trail?
	for _, one in Config.TRAILS do
		if one.id == id then
			return one
		end
	end
	return nil
end

-- A saved stage that the map does not have any more.
function Rules.clamp(data: Data, total: number)
	data.stage = math.clamp(math.floor(data.stage), 1, math.max(total, 1))
end

local function pay(data: Data, number: number)
	if number > data.paid then
		data.paid = number
		data.coins += Config.STAGE_COINS
	end
end

-- The next checkpoint of `total` was reached. False for any other one.
function Rules.reach(data: Data, number: number, total: number): boolean
	if number ~= data.stage + 1 or number > total then
		return false
	end
	data.stage = number
	pay(data, number)
	return true
end

-- The goal, which only counts from the last checkpoint. `seconds` is the time of a run that counts for
-- the record, or nil. The next run starts at the beginning.
function Rules.finish(data: Data, seconds: number?, total: number): boolean
	if data.stage ~= total then
		return false
	end
	data.wins += 1
	data.coins += Config.WIN_COINS
	if seconds then
		local rounded = math.floor(seconds * 100) / 100
		if data.best == 0 or rounded < data.best then
			data.best = rounded
		end
	end
	data.stage, data.paid = 1, 1
	return true
end

function Rules.restart(data: Data)
	data.stage = 1
end

-- "skipped", or why not: "last" or "money". The checkpoint that was skipped never pays.
function Rules.skip(data: Data, total: number): string
	if data.stage >= total then
		return "last"
	elseif data.coins < Config.SKIP_PRICE then
		return "money"
	end
	data.coins -= Config.SKIP_PRICE
	data.stage += 1
	data.paid = math.max(data.paid, data.stage)
	return "skipped"
end

-- "bought" (and worn at once), or why not: "unknown", "owned" or "money".
function Rules.buyTrail(data: Data, id: string): string
	local one = Rules.trail(id)
	if not one then
		return "unknown"
	elseif data.trails[id] then
		return "owned"
	elseif data.coins < one.price then
		return "money"
	end
	data.coins -= one.price
	data.trails[id] = true
	data.trail = id
	return "bought"
end

-- Wears a trail that was bought; "" takes it off. False when it was not bought.
function Rules.wear(data: Data, id: string): boolean
	if id ~= "" and not data.trails[id] then
		return false
	end
	data.trail = id
	return true
end

-- 83.456 is "1:23.45".
function Rules.clock(seconds: number): string
	local whole = math.floor(seconds * 100 + 0.5)
	return string.format("%d:%02d.%02d", whole // 6000, (whole // 100) % 60, whole % 100)
end

return Rules
