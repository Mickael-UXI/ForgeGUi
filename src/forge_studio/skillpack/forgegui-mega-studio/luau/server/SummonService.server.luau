--!strict
-- Summons on the server. The client asks with a name; place, cooldown, boxes and damage come from here.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Workspace = game:GetService("Workspace")
local Forge = ReplicatedStorage:WaitForChild("Forge")
local Remotes = require(Forge:WaitForChild("Remotes")) :: any
local SummonConfig = require(Forge:WaitForChild("SummonConfig")) :: any
local ProfileAdapter = require(script.Parent:WaitForChild("ProfileAdapter")) :: any

local STAND = 3 -- studs from the ground to the root of the character
local TALL = 12 -- height of the damage boxes
local ready: { [Player]: { [string]: number } } = {}

type Hit = { at: number, half: number, from: number, to: number, damage: number, push: number }

local function strike(player: Player, own: Model, feet: CFrame, hit: Hit)
	local params = OverlapParams.new()
	params.FilterType, params.FilterDescendantsInstances = Enum.RaycastFilterType.Exclude, { own }
	local center = feet * CFrame.new(0, TALL / 2, -(hit.from + hit.to) / 2)
	local struck: { [Humanoid]: true } = {}
	for _, part in Workspace:GetPartBoundsInBox(center, Vector3.new(hit.half * 2, TALL, hit.to - hit.from), params) do
		local model = part:FindFirstAncestorOfClass("Model")
		local humanoid = model and model:FindFirstChildOfClass("Humanoid")
		if model and humanoid and not struck[humanoid] and humanoid.Health > 0 and ProfileAdapter.canHurt(player, model) then
			struck[humanoid] = true
			humanoid:TakeDamage(hit.damage)
			local root = model.PrimaryPart
			if hit.push > 0 and root and not root.Anchored then
				root:ApplyImpulse((feet.LookVector + Vector3.yAxis).Unit * hit.push * root.AssemblyMass)
			end
		end
	end
end

-- Returns the seconds until the next use, or nil when refused.
Remotes.SummonCast.OnServerInvoke = function(player: Player, name: unknown)
	local summon = if type(name) == "string" then SummonConfig[name] else nil
	local character = player.Character
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	local root = character and character.PrimaryPart
	if not summon or not character or not humanoid or not root or humanoid.Health <= 0 then
		return nil
	end
	local now = os.clock()
	local waits = ready[player] or {}
	if now < (waits[name :: string] or 0) or not ProfileAdapter.owns(player, name) then
		return nil
	end
	waits[name :: string] = now + summon.cooldown
	ready[player] = waits
	local look = root.CFrame.LookVector
	local spot = root.Position - Vector3.yAxis * STAND
	local flat = Vector3.new(look.X, 0, look.Z)
	local feet = CFrame.lookAlong(spot, if flat.Magnitude > 0.01 then flat.Unit else -Vector3.zAxis)
	Remotes.SummonShow:FireAllClients(name, feet)
	for _, hit: Hit in summon.hits do
		task.delay(hit.at, function()
			if player.Parent and character.Parent then
				strike(player, character, feet, hit)
			end
		end)
	end
	return summon.cooldown
end

Players.PlayerRemoving:Connect(function(player)
	ready[player] = nil
end)
