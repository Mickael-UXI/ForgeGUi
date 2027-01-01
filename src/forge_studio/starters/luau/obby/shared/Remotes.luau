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
	-- Client asks: () -> (ran: boolean, done: boolean)
	Restart = remote("RemoteFunction", "Restart") :: RemoteFunction,
	-- Client asks: () -> (ran: boolean, skipped: boolean, why: string?)
	Skip = remote("RemoteFunction", "Skip") :: RemoteFunction,
	-- Client asks: (trail: string) -> (ran: boolean, bought: boolean, why: string?)
	BuyTrail = remote("RemoteFunction", "BuyTrail") :: RemoteFunction,
	-- Client asks: (trail: string, "" to take it off) -> (ran: boolean, worn: boolean)
	EquipTrail = remote("RemoteFunction", "EquipTrail") :: RemoteFunction,
	-- Client tells: a turning bar hit me. All it can do is send its own player back.
	Hit = remote("RemoteEvent", "Hit") :: RemoteEvent,
}
