--!strict
--[[
	Economy: the sums of a game with coins, upgrades and random rewards. Only sums: nothing here knows a
	player, waits or saves, so the server, the client and a simulation can all use the same numbers.

	The odds that a player sees and the odds that are rolled come out of the same function. Never write
	odds into a label by hand.
]]
local Economy = {}

-- One thing that can come out. `tier` counts up from 1, the commonest.
export type Outcome = { id: string, weight: number, tier: number }
-- After `after` tries without at least this tier, the next one is at least of this tier.
export type Pity = { id: string, tier: number, after: number }
export type Table = { outcomes: { Outcome }, pity: { Pity }? }
export type Chance = { id: string, tier: number, chance: number }
export type Misses = { [string]: number } -- tries since the last hit, for each pity; save it

type Part = { index: number, whole: number, rest: number }

local SUFFIXES = { "K", "M", "B", "T", "Qa", "Qi", "Sx", "Sp", "Oc", "No", "Dc" }

-- Prices ----------------------------------------------------------------------------------------------

-- The price of the next one when you own this many: base, then `growth` times as much for each.
function Economy.price(base: number, growth: number, owned: number): number
	return math.floor(base * growth ^ owned)
end

-- How many you can buy with this money, and what they cost together.
function Economy.mostFor(base: number, growth: number, owned: number, money: number, limit: number): (number, number)
	local count, cost = 0, 0
	while count < limit do
		local nextCost = cost + Economy.price(base, growth, owned + count)
		if nextCost > money then
			break
		end
		count, cost = count + 1, nextCost
	end
	return count, cost
end

-- What was made while they were away. Both times are `os.time()` of a server.
function Economy.away(leftAt: number, now: number, perSecond: number, longest: number): number
	return math.floor(math.clamp(now - leftAt, 0, longest) * perSecond)
end

-- Chance ----------------------------------------------------------------------------------------------

-- The true chances of the next try. `luck` of 1.5 makes everything above the first tier 1.5 times as
-- heavy. A pity that is due takes away all that is below its tier.
function Economy.chances(from: Table, luck: number?, misses: Misses?): { Chance }
	local more = math.max(luck or 1, 1)
	local lowest = 1
	for _, pity in from.pity or {} do
		if misses and (misses[pity.id] or 0) >= pity.after then
			lowest = math.max(lowest, pity.tier)
		end
	end
	local total = 0
	local chances: { Chance } = {}
	for _, outcome in from.outcomes do
		if outcome.tier >= lowest then
			local weight = if outcome.tier > 1 then outcome.weight * more else outcome.weight
			total += weight
			table.insert(chances, { id = outcome.id, tier = outcome.tier, chance = weight })
		end
	end
	assert(total > 0, "nothing can come out of this table")
	for _, chance in chances do
		chance.chance /= total
	end
	return chances
end

-- Rolls on the server. `number` is from `Random:NextNumber()`. Gives the id and the new misses, which
-- have to be saved together with the reward.
function Economy.roll(from: Table, number: number, luck: number?, misses: Misses?): (string, Misses)
	local chances = Economy.chances(from, luck, misses)
	local got = chances[#chances]
	local sum = 0
	for _, chance in chances do
		sum += chance.chance
		if number < sum then
			got = chance
			break
		end
	end
	local after: Misses = {}
	for _, pity in from.pity or {} do
		after[pity.id] = if got.tier >= pity.tier then 0 else (misses and misses[pity.id] or 0) + 1
	end
	return got.id, after
end

-- The chances as text for the window with the odds. They add up to exactly 100, and a small chance is
-- never shown as zero: `digits` grows until the smallest one has two digits of its own.
function Economy.percentages(chances: { Chance }): { { id: string, text: string } }
	local smallest = 1
	for _, chance in chances do
		if chance.chance > 0 then
			smallest = math.min(smallest, chance.chance)
		end
	end
	local digits = math.clamp(1 - math.floor(math.log10(smallest * 100) + 1e-9), 1, 9)
	local unit = 10 ^ digits
	local left = math.round(100 * unit)
	local parts: { Part } = {}
	for index, chance in chances do
		local exact = chance.chance * 100 * unit
		local whole = math.floor(exact + 1e-6)
		left -= whole
		parts[index] = { index = index, whole = whole, rest = exact - whole }
	end
	local byRest = table.clone(parts)
	table.sort(byRest, function(a: Part, b: Part)
		return if a.rest == b.rest then a.index < b.index else a.rest > b.rest
	end)
	for place = 1, left do -- what rounding took away goes to those that lost most
		byRest[(place - 1) % #byRest + 1].whole += 1
	end
	local texts = {}
	for index, chance in chances do
		local text = string.format(`%.{digits}f`, parts[index].whole / unit)
		table.insert(texts, { id = chance.id, text = `{(text:gsub("%.?0+$", ""))}%` })
	end
	return texts
end

-- Text ------------------------------------------------------------------------------------------------

-- 1234567 is "1.23M". Rounds down, so that nobody sees a price that they cannot pay as payable.
function Economy.short(value: number): string
	local size = math.abs(value)
	if size < 1000 then
		return tostring(math.floor(value))
	end
	local step = math.min(math.floor(math.log10(size) / 3 + 1e-12), #SUFFIXES)
	if size >= 1000 ^ (step + 1) and step < #SUFFIXES then
		step += 1
	end
	local scaled = size / 1000 ^ step
	local digits = if scaled >= 100 then 0 elseif scaled >= 10 then 1 else 2
	local cut = math.floor(scaled * 10 ^ digits + 1e-9) / 10 ^ digits
	local text = string.format(`%.{digits}f`, cut)
	if digits > 0 then
		text = text:gsub("%.?0+$", "")
	end
	return (if value < 0 then "-" else "") .. text .. SUFFIXES[step]
end

return Economy
