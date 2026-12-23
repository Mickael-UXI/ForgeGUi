--!strict
-- The only place that knows the names of remotes. The server makes them, a client waits for them.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local FOLDER = "Remotes"

local function folder(): Instance
	if not RunService:IsServer() then
		return ReplicatedStorage:WaitForChild(FOLDER)
	end
	local made = Instance.new("Folder")
	made.Name = FOLDER
	made.Parent = ReplicatedStorage
	return made
end

local home = folder()

local function remote(className: "RemoteEvent" | "RemoteFunction", name: string): Instance
	if not RunService:IsServer() then
		return home:WaitForChild(name)
	end
	local made = Instance.new(className)
	made.Name = name
	made.Parent = home
	return made
end

return {
	-- Client asks: (upgrade: string, count: number) -> (ran: boolean, bought: boolean, why: string?)
	Buy = remote("RemoteFunction", "Buy") :: RemoteFunction,
	-- Server tells: (view: Types.View)
	View = remote("RemoteEvent", "View") :: RemoteEvent,
}
