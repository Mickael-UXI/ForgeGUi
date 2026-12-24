--!strict
-- Opens a place file the way a program outside of Forge does, and prints what is in it as JSON.
local fs = require("@lune/fs")
local process = require("@lune/process")
local roblox = require("@lune/roblox")
local serde = require("@lune/serde")

local place = roblox.deserializePlace(fs.readFile(process.args[1]))
local found = {}
for _, wanted in serde.decode("json", process.args[2]) do
	local instance: any = place
	for _, name in string.split(wanted[1], ".") do
		instance = instance:FindFirstChild(name)
	end
	local value = if wanted[2] == "@tags" then table.concat(instance:GetTags(), ",")
		elseif string.sub(wanted[2], 1, 1) == "@" then instance:GetAttribute(string.sub(wanted[2], 2))
		else instance[wanted[2]]
	table.insert(found, tostring(value))
end
print(serde.encode("json", found))
