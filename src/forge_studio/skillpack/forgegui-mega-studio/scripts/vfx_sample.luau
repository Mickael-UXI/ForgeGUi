-- lune run scripts/vfx_sample.luau <out.json> <Effect> <t1> [t2 ...]   writes the shapes of an effect at those moments
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local process = require("@lune/process")
local roblox = require("@lune/roblox")
local serde = require("@lune/serde")

local env: { [string]: any } = { CFrame = roblox.CFrame, Vector3 = roblox.Vector3, Color3 = roblox.Color3 }
local cache: { [string]: any } = {}
local function load(name: string): any
	if cache[name] == nil then
		local own = table.clone(env)
		own.script = { Parent = setmetatable({}, { __index = function(_, key) return key end }) }
		own.require = load
		cache[name] = luau.load(fs.readFile(`luau/shared/{name}.luau`), { debugName = name, environment = own })()
	end
	return cache[name]
end

local Sampler, Config = load("VfxSampler"), load("VfxConfig")
local effect = Config[process.args[2]] or error(`unknown effect {process.args[2]}`)
local frames = {}
for i = 3, #process.args do
	local items = {}
	for _, item in Sampler.sample(effect, tonumber(process.args[i]), 1, {}) do
		table.insert(items, { item.shape, { item.cf:GetComponents() }, { item.size.X, item.size.Y, item.size.Z }, item.color, item.transparency, item.matte, item.face })
	end
	table.insert(frames, items)
end
fs.writeFile(process.args[1], serde.encode("json", { frames = frames }))
print(`{process.args[2]}: {#frames} frames, up to {Sampler.count(effect, 1)} shapes`)
