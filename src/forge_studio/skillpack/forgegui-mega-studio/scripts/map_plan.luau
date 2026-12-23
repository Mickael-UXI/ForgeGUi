-- lune run scripts/map_plan.luau <out.json>    writes the pieces of the map, for scripts/map.py
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local process = require("@lune/process")
local serde = require("@lune/serde")

local cache: { [string]: any } = {}
local function load(name: string): any
	if cache[name] == nil then
		cache[name] = luau.load(fs.readFile(`luau/shared/{name}.luau`), { debugName = name, environment = { require = load, script = { Parent = setmetatable({}, { __index = function(_, key) return key end }) } } })()
	end
	return cache[name]
end

local plan = load("MapPlan").build()
local out = { props = {}, paint = {}, solids = #plan.solids }
for _, p in plan.props do
	table.insert(out.props, { p.name, p.x, p.y, p.z, p.turn, p.scale })
end
for _, p in plan.paint do
	table.insert(out.paint, { p.x, p.y, p.z, p.w, p.h, p.d, p.color })
end
fs.writeFile(process.args[1], serde.encode("json", out))
print(`{#plan.props} pieces, {#plan.solids} solid blocks, {#plan.stages} stages, {plan.length} studs`)
