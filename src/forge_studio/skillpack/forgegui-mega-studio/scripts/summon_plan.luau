-- lune run scripts/summon_plan.luau <out.json> <Summon> <t1> [t2 ...]   state of the creature and of every effect at those moments
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local process = require("@lune/process")
local roblox = require("@lune/roblox")
local serde = require("@lune/serde")

local cache: { [string]: any } = {}
local function load(name: string): any
	if cache[name] == nil then
		cache[name] = luau.load(fs.readFile(`luau/shared/{name}.luau`), { debugName = name, environment = { CFrame = roblox.CFrame, Vector3 = roblox.Vector3, Color3 = roblox.Color3, require = load, script = { Parent = setmetatable({}, { __index = function(_, key) return key end }) } } })()
	end
	return cache[name]
end

local Config, Maths, Sampler, Effects = load("SummonConfig"), load("SummonMath"), load("VfxSampler"), load("VfxConfig")
local summon = Config[process.args[2]] or error(`unknown summon {process.args[2]}`)
local durations = serde.decode("json", process.args[3])
local frames = {}
for i = 4, #process.args do
	local t = tonumber(process.args[i]) :: number
	local state = Maths.at(summon, durations, t)
	local items = {}
	for _, entry in summon.effects do
		local effect = Effects[entry.effect] or error(`unknown effect {entry.effect}`)
		local age = t - entry.at
		if age >= 0 and age < effect.duration then
			local at = roblox.Vector3.new(table.unpack(entry.offset or { 0, 0, 0 }))
			if entry.follow then
				at += Maths.at(summon, durations, entry.at).place
			end
			for _, item in Sampler.sample(effect, age, 1, {}) do
				table.insert(items, { item.shape, { (roblox.CFrame.new(at) * item.cf):GetComponents() }, { item.size.X, item.size.Y, item.size.Z }, item.color, item.transparency, item.matte, item.face })
			end
		end
	end
	table.insert(frames, { t = t, place = { state.place.X, state.place.Y, state.place.Z }, act = state.act, actTime = state.actTime, seen = state.seen, items = items })
end
fs.writeFile(process.args[1], serde.encode("json", { creature = summon.creature, size = summon.size, frames = frames }))
