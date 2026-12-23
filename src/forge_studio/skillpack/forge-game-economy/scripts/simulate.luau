--!strict
--[[
	Plays an economy for some hours in a moment and says where it is boring or broken.

	Change PLAN to the numbers of the game, then run it:
	- with Lune, outside of Roblox:  lune run simulate.luau
	- or in Roblox Studio: paste all of it into the Command Bar (Ctrl+9) and press Run. The bar has to take
	  more than one line: File, Beta Features, Multi-line Command Bar.

	The player it plays is always there and always buys what pays back first. A real one is slower: read the
	times as the fastest that somebody can be.
]]
type Item = {
	name: string,
	base: number, -- the price of the first one
	growth: number, -- each next one costs so many times more
	perSecond: number, -- what one of them makes; of an egg, the average of what is in it
	most: number,
	after: number?, -- can be bought once so much was made in total
}
type Wait = { at: number, seconds: number, name: string }

local PLAN = {
	hours = 10,
	startCoins = 15,
	secondsPerPurchase = 1.5, -- nobody buys faster than this
	longestWait = 10 * 60, -- tell of every wait that is longer
	firstPurchaseWithin = 60,
	items = {
		{ name = "Basket", base = 15, growth = 1.12, perSecond = 1, most = 100 },
		{ name = "Garden", base = 220, growth = 1.13, perSecond = 9, most = 100 },
		{ name = "Workshop", base = 3_600, growth = 1.14, perSecond = 85, most = 100 },
	} :: { Item },
}

local function clock(seconds: number): string
	if seconds < 60 then
		return `{math.floor(seconds)} s`
	elseif seconds < 3600 then
		return `{math.floor(seconds / 60)} min`
	end
	return `{math.floor(seconds / 3600)} h {math.floor(seconds % 3600 / 60)} min`
end

local function short(value: number): string
	if value < 1000 then
		return tostring(math.floor(value * 10) / 10)
	end
	local power = math.floor(math.log10(value) / 3)
	local suffix = ({ "K", "M", "B", "T" })[power]
	return if suffix then `{math.floor(value / 1000 ^ power * 100) / 100}{suffix}` else string.format("%.2e", value)
end

local owned: { [string]: number } = {}
local coins, made, spent, now = PLAN.startCoins, PLAN.startCoins, 0, 0
local finish = PLAN.hours * 3600
local purchases, firstAt, soldOutAt = 0, nil :: number?, nil :: number?
local waits: { Wait } = {}
local marks = { 60, 300, 900, 1800, 3600, 2 * 3600, 5 * 3600, 10 * 3600, 24 * 3600 }
local lines: { string } = {}

local function income(): number
	local sum = 0
	for _, item in PLAN.items do
		sum += item.perSecond * (owned[item.name] or 0)
	end
	return sum
end

local function note()
	while marks[1] and marks[1] <= math.min(now, finish) do
		local at = table.remove(marks, 1) :: number
		table.insert(lines, `{clock(at)}: {short(income())} a second, {purchases} bought, {short(made)} made`)
	end
end

-- What pays back first, counting the time until it can be paid.
local function best(perSecond: number): (Item?, number, number)
	local chosen: Item? = nil
	local chosenPrice, chosenWait, score = 0, 0, math.huge
	for _, item in PLAN.items do
		local count = owned[item.name] or 0
		if count < item.most then
			local price = math.floor(item.base * item.growth ^ count)
			local missing = math.max(price - coins, (item.after or 0) - made, 0)
			local wait = if missing == 0 then 0 else missing / perSecond -- without income: for ever
			local value = wait + price / item.perSecond
			if value < score then
				chosen, chosenPrice, chosenWait, score = item, price, wait, value
			end
		end
	end
	return chosen, chosenPrice, chosenWait
end

while now < finish do
	local perSecond = income()
	local item, price, wait = best(perSecond)
	local step = math.min(if item then math.max(wait, PLAN.secondsPerPurchase) else math.huge, finish - now)
	now += step
	coins += perSecond * step
	made += perSecond * step
	note()
	if item and wait <= step and now < finish then
		coins -= price
		spent += price
		owned[item.name] = (owned[item.name] or 0) + 1
		purchases += 1
		firstAt = firstAt or now
		if wait > PLAN.longestWait then
			table.insert(waits, { at = now - wait, seconds = wait, name = `{item.name} {owned[item.name]}` })
		end
	elseif not item then
		soldOutAt = soldOutAt or now - step
	end
end

print(`An economy after {PLAN.hours} hours`)
for _, line in lines do
	print(`  {line}`)
end
local problems = 0
local function problem(text: string)
	problems += 1
	print(`PROBLEM {text}`)
end
if not firstAt then
	problem("nothing can ever be bought: the start money is too little")
elseif firstAt > PLAN.firstPurchaseWithin then
	problem(`the first purchase takes {clock(firstAt)}`)
end
if soldOutAt then
	problem(`everything is bought after {clock(soldOutAt)}: from there money has no use`)
end
if #waits > 0 then
	table.sort(waits, function(a: Wait, b: Wait)
		return a.seconds > b.seconds
	end)
	local long = waits[1]
	problem(`{#waits} waits are longer than {clock(PLAN.longestWait)}; the longest, for {long.name}, `
		.. `begins after {clock(long.at)} and takes {clock(long.seconds)}`)
end
for _, item in PLAN.items do
	if not owned[item.name] then
		problem(`{item.name} is never worth buying`)
	end
end
print(`{short(made)} made, {short(spent)} spent ({math.floor(spent / made * 100)}% leaves the game again)`)
print(if problems == 0 then "No problem found" else `{problems} problem(s)`)
