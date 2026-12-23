local World = require("./world")
local ECONOMY = "src/forge_studio/skillpack/forge-game-economy/assets/luau/shared/Economy.luau"
local EGG = {
	outcomes = {
		{ id = "Common", weight = 60, tier = 1 },
		{ id = "Uncommon", weight = 25, tier = 2 },
		{ id = "Rare", weight = 10, tier = 3 },
		{ id = "Epic", weight = 4, tier = 4 },
		{ id = "Legendary", weight = 0.9, tier = 5 },
		{ id = "Mythic", weight = 0.1, tier = 6 },
	},
	pity = { { id = "epic", tier = 4, after = 50 }, { id = "legendary", tier = 5, after = 500 } },
}

local function load()
	return World.new().server().load(ECONOMY)
end

local tests = {}

function tests.prices_grow_and_most_for_never_overspends()
	local e = load()
	assert(e.price(100, 1.15, 0) == 100 and e.price(100, 1.15, 10) == 404)
	for _, money in { 0, 99, 100, 5000, 1e9 } do
		local count, cost = e.mostFor(100, 1.15, 3, money, 1000)
		assert(cost <= money and cost + e.price(100, 1.15, 3 + count) > money)
	end
	assert(e.mostFor(1, 1, 0, 1e9, 25) == 25)
	assert(e.away(1000, 1000 + 3600, 2, 1800) == 3600)
	assert(e.away(2000, 1000, 2, 1800) == 0, "a clock that goes back pays nothing")
end

function tests.what_is_shown_is_what_is_rolled()
	local e = load()
	math.randomseed(7)
	for _, luck in { 1, 1.5 } do
		local count, tries = {}, 200_000
		for _ = 1, tries do
			local id = e.roll({ outcomes = EGG.outcomes }, math.random(), luck)
			count[id] = (count[id] or 0) + 1
		end
		for _, chance in e.chances(EGG, luck) do
			local seen = (count[chance.id] or 0) / tries
			assert(math.abs(seen - chance.chance) < 0.004, `{chance.id} {seen} {chance.chance}`)
		end
	end
	assert(e.roll(EGG, 0) == "Common" and e.roll(EGG, 0.9999999) == "Mythic")
	assert(e.chances(EGG, 0.2)[1].chance == e.chances(EGG)[1].chance, "luck never does harm")
end

function tests.a_pity_that_is_due_is_kept()
	local e = load()
	local misses = {}
	for try = 1, 51 do
		local id
		id, misses = e.roll(EGG, 0, 1, misses) -- the worst luck there is
		assert(id == (if try <= 50 then "Common" else "Epic"), `{try} {id}`)
	end
	assert(misses.epic == 0 and misses.legendary == 51)
	local due = e.chances(EGG, 1, { epic = 50, legendary = 0 })
	assert(#due == 3 and due[1].id == "Epic" and math.abs(due[1].chance - 0.8) < 1e-9)
	assert(e.chances(EGG, 1, { epic = 50, legendary = 500 })[1].id == "Legendary")
end

function tests.the_percentages_add_up_to_exactly_100()
	local e = load()
	math.randomseed(3)
	local function check(chances)
		local sum = 0
		for index, entry in e.percentages(chances) do
			local number = entry.text:match("^([%d%.]+)%%$")
			assert(number, entry.text)
			assert(tonumber(number) > 0 or chances[index].chance == 0, "a real chance is not shown as 0")
			sum += tonumber(number)
		end
		assert(math.abs(sum - 100) < 1e-6, tostring(sum))
	end
	check(e.chances(EGG))
	for _ = 1, 300 do
		local outcomes = {}
		for index = 1, math.random(1, 12) do
			outcomes[index] = { id = `o{index}`, weight = 10 ^ (math.random() * 6 - 3), tier = index }
		end
		check(e.chances({ outcomes = outcomes }, math.random() * 3))
	end
	local texts = e.percentages(e.chances(EGG))
	assert(texts[1].text == "60%" and texts[5].text == "0.9%" and texts[6].text == "0.1%")
end

function tests.big_numbers_are_short_and_never_rounded_up()
	local e = load()
	local wanted = {
		[0] = "0", [7.9] = "7", [999] = "999", [1000] = "1K", [1234] = "1.23K", [12345] = "12.3K",
		[999950] = "999K", [999999] = "999K", [1e6] = "1M", [1234567] = "1.23M", [-1500] = "-1.5K",
		[4e7] = "40M", [1e15] = "1Qa", [1e36] = "1000Dc",
	}
	for number, text in wanted do
		assert(e.short(number) == text, `{number}: {e.short(number)} and not {text}`)
	end
end

return tests
