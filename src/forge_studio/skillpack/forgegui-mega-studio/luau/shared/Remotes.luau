--!strict
-- The only place that names remotes. The server creates them, the client waits for them.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local FOLDER = "ForgeRemotes"
local NAMES: { [string]: string } = {
	RewardStatus = "RemoteFunction", RewardClaim = "RemoteFunction",
	SkillStatus = "RemoteFunction", SkillBuy = "RemoteFunction",
	PetStatus = "RemoteFunction", PetChange = "RemoteFunction", EggHatch = "RemoteFunction",
	SummonCast = "RemoteFunction", SummonShow = "RemoteEvent",
}

local folder: Instance
if RunService:IsServer() then
	folder = ReplicatedStorage:FindFirstChild(FOLDER) or Instance.new("Folder")
	folder.Name = FOLDER
	for name, class in NAMES do
		if not folder:FindFirstChild(name) then
			local remote = Instance.new(class) :: Instance
			remote.Name = name
			remote.Parent = folder
		end
	end
	folder.Parent = ReplicatedStorage
else
	folder = ReplicatedStorage:WaitForChild(FOLDER)
end

return {
	RewardStatus = folder:WaitForChild("RewardStatus") :: RemoteFunction,
	RewardClaim = folder:WaitForChild("RewardClaim") :: RemoteFunction,
	SkillStatus = folder:WaitForChild("SkillStatus") :: RemoteFunction,
	SkillBuy = folder:WaitForChild("SkillBuy") :: RemoteFunction,
	PetStatus = folder:WaitForChild("PetStatus") :: RemoteFunction,
	PetChange = folder:WaitForChild("PetChange") :: RemoteFunction,
	EggHatch = folder:WaitForChild("EggHatch") :: RemoteFunction,
	SummonCast = folder:WaitForChild("SummonCast") :: RemoteFunction,
	SummonShow = folder:WaitForChild("SummonShow") :: RemoteEvent,
}
