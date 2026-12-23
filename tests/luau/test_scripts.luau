local fs = require("@lune/fs")
local luau = require("@lune/luau")
local roblox = require("@lune/roblox")
local PACK = "src/forge_studio/skillpack/"
local SIMULATE = PACK .. "forge-game-economy/scripts/simulate.luau"
local COUNT = PACK .. "forge-roblox-performance/scripts/count.luau"

local function run(path, changes, globals)
	local source = fs.readFile(path)
	for old, new in changes do
		local at, last = source:find(old, 1, true)
		assert(at, `{old} is not in {path}`)
		source = source:sub(1, at - 1) .. new .. source:sub(last + 1)
	end
	local lines = {}
	local environment = table.clone(globals or {})
	environment.print = function(...)
		table.insert(lines, table.concat({ ... }, " "))
	end
	luau.load(source, { debugName = path, environment = environment })()
	return table.concat(lines, "\n")
end

local tests = {}

function tests.the_economy_that_is_shipped_starts_at_once()
	local text = run(SIMULATE, {})
	assert(not text:find("first purchase") and not text:find("never"), text)
	assert(text:find("10 h 0 min: ", 1, true), text)
end

function tests.a_broken_economy_is_named()
	assert(run(SIMULATE, { ["startCoins = 15"] = "startCoins = 5" }):find("nothing can ever be bought", 1, true))
	local cheap = run(SIMULATE, { ["most = 100 },\n\t} ::"] = "most = 3 },\n\t} ::", ["most = 100"] = "most = 3" })
	assert(cheap:find("everything is bought after", 1, true) == nil, "one of three goes on")
	local flat = run(SIMULATE, { ["growth = 1.12"] = "growth = 1", ["growth = 1.13"] = "growth = 1",
		["growth = 1.14"] = "growth = 1" })
	assert(flat:find("everything is bought after 7 min", 1, true), flat)
	local useless = run(SIMULATE, { ["perSecond = 9,"] = "perSecond = 0.0001," })
	assert(useless:find("Garden is never worth buying", 1, true), useless)
end

function tests.what_is_made_is_spent_or_still_there()
	-- One item with a flat price of 10 that makes 1: easy enough to know the answer.
	local text = run(SIMULATE, {
		["{ name = \"Basket\", base = 15, growth = 1.12, perSecond = 1, most = 100 }"] =
			"{ name = \"Basket\", base = 10, growth = 1, perSecond = 1, most = 2 }",
		["		{ name = \"Garden\", base = 220, growth = 1.13, perSecond = 9, most = 100 },\n"] = "",
		["		{ name = \"Workshop\", base = 3_600, growth = 1.14, perSecond = 85, most = 100 },\n"] = "",
		["startCoins = 15"] = "startCoins = 10",
		["hours = 10"] = "hours = 1",
	})
	-- 1.5 s, the first; 10 s more, the second; from 11.5 s on it makes 2 a second: 10 + 10 + 2 * 3588.5
	assert(text:find("everything is bought after 11 s", 1, true), text)
	assert(text:find("7.19K made, 20 spent (0% leaves", 1, true), text)
end

function tests.the_counter_names_what_is_heavy()
	local place = roblox.Instance.new("DataModel")
	local space = place:GetService("Workspace")
	local house = roblox.Instance.new("Model")
	house.Name, house.Parent = "House", space
	local function add(class, properties, parent)
		local object = roblox.Instance.new(class)
		for name, value in properties do
			object[name] = value
		end
		object.Parent = parent or house
		return object
	end
	local size = roblox.Vector3.new(8, 8, 8)
	local still = { Anchored = true, CanTouch = false, CastShadow = true, Transparency = 0, Size = size }
	local function with(more)
		local all = table.clone(still)
		for name, value in more do
			all[name] = value
		end
		return all
	end
	add("Part", with({ Name = "Wall" }))
	add("Part", with({ Name = "Glass", Transparency = 0.5 }))
	add("Part", with({ Name = "Zone", Transparency = 1 }))
	add("Part", with({ Name = "Pebble", Size = roblox.Vector3.new(1, 1, 1) }))
	add("Part", with({ Name = "Crate", Anchored = false }))
	add("Part", with({ Name = "Step", CanTouch = true }))
	for index = 1, 3 do
		add("MeshPart", with({ Name = `Tree{index}`, MeshId = "rbxassetid://1", TextureID = "",
			CanCollide = true, CollisionFidelity = roblox.Enum.CollisionFidelity.PreciseConvexDecomposition }))
	end
	local smoke = add("ParticleEmitter", { Name = "Smoke", Enabled = true, Rate = 100,
		Lifetime = roblox.NumberRange.new(1, 3) })
	add("PointLight", { Name = "Lamp", Enabled = true, Shadows = true })
	local selected = {}
	local game_ = { GetService = function(_, name)
		assert(name == "Selection")
		return { Get = function() return selected end }
	end }
	local globals = { game = game_, workspace = space, Enum = roblox.Enum }
	local text = run(COUNT, {}, globals)
	assert(text:find("9 parts, 3 of them meshes with 1 different looks (0 used only once), 300 particles alive", 1, true), text)
	for _, wanted in { "3 meshes with precise collision", "1 half transparent parts", "1 invisible parts with a shadow",
		"1 small parts with a shadow", "1 loose parts", "1 still parts that listen", "1 emitters with more than 100",
		"1 lights with shadows", " in Workspace.House", "Glass", "Pebble", "Crate" } do
		assert(text:find(wanted, 1, true), `{wanted}\n{text}`)
	end
	selected = { smoke }
	assert(run(COUNT, {}, globals):find("0 parts, 0 of them meshes", 1, true), "only what is selected")
end

return tests
