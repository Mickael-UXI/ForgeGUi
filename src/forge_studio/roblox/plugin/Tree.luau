--!strict
-- Finds things in the open game by a path such as "ReplicatedStorage/Shared/Config", and tells
-- what is there. A path begins at a service; "Workspace" is one of them.

local Tree = {}

export type Told = { name: string, class: string, children: { Told }?, more: number?, lines: number? }

-- The services a person sees in the Explorer.
Tree.PLACES = {
	"Workspace",
	"Lighting",
	"ReplicatedFirst",
	"ReplicatedStorage",
	"ServerScriptService",
	"ServerStorage",
	"StarterGui",
	"StarterPack",
	"StarterPlayer",
	"SoundService",
	"Teams",
}

local function names(path: string): { string }
	local found = {}
	for name in path:gmatch("[^/]+") do
		table.insert(found, name)
	end
	return found
end

local function service(name: string): Instance?
	if name:lower() == "workspace" then
		return game:GetService("Workspace")
	end
	if not table.find(Tree.PLACES, name) then
		return nil
	end
	return game:GetService(name :: any)
end

-- What stands at a path, or nil and the part of the path that is missing.
function Tree.at(path: string): (Instance?, string?)
	local parts = names(path)
	local here: Instance? = if parts[1] then service(parts[1]) else nil
	if not here then
		return nil, parts[1] or ""
	end
	for index = 2, #parts do
		local child = (here :: Instance):FindFirstChild(parts[index])
		if not child then
			return nil, table.concat(parts, "/", 1, index)
		end
		here = child
	end
	return here, nil
end

-- The same, but folders that are missing are made. A path that starts nowhere is an error.
function Tree.need(path: string): Instance
	local parts = names(path)
	local here: Instance? = if parts[1] then service(parts[1]) else nil
	if not here then
		error(`{parts[1] or "an empty path"} is no place of a game; begin with one of: {table.concat(Tree.PLACES, ", ")}`, 0)
	end
	local now = here :: Instance
	for index = 2, #parts do
		local child = now:FindFirstChild(parts[index])
		if not child then
			child = Instance.new("Folder")
			child.Name = parts[index]
			child.Parent = now
		end
		now = child :: Instance
	end
	return now
end

function Tree.pathOf(instance: Instance): string
	local parts = {}
	local here: Instance? = instance
	while here and not here:IsA("DataModel") do
		table.insert(parts, 1, here.Name)
		here = here.Parent
	end
	return table.concat(parts, "/")
end

function Tree.isScript(instance: Instance): boolean
	return instance:IsA("LuaSourceContainer")
end

-- Instances and what is in them, at most `most` of them. `more` counts those left out.
function Tree.look(instance: Instance, depth: number, most: number): Told
	local left = most
	local function tell(one: Instance, deep: number): Told
		left -= 1
		local told: Told = { name = one.Name, class = one.ClassName }
		local children = one:GetChildren()
		if #children == 0 then
			return told
		end
		local shown = {}
		if deep > 0 then
			for _, child in children do
				if left <= 0 then
					break
				end
				table.insert(shown, tell(child, deep - 1))
			end
		end
		if #shown > 0 then
			told.children = shown
		end
		if #shown < #children then
			told.more = #children - #shown
		end
		return told
	end
	return tell(instance, depth)
end

return Tree
