--!strict
-- Validates casts, applies damage at the moment the drawing lands, and tells every client what to draw.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Config = require(ReplicatedStorage:WaitForChild("Vfx"):WaitForChild("VfxConfig")) :: any
local remote = Instance.new("RemoteEvent")
remote.Name = "CastAbility"
remote.Parent = ReplicatedStorage

local ready: { [Player]: { [string]: number } } = {}

local function finite(v: Vector3): boolean
	return v.X == v.X and v.Y == v.Y and v.Z == v.Z and v.Magnitude < 1e5
end

-- Who may be hurt: NPCs always, players unless they share a team. Safe zones and party rules go here too.
local function mayHurt(caster: Player, character: Model): boolean
	local victim = Players:GetPlayerFromCharacter(character)
	if not victim then
		return true
	end
	return victim ~= caster and (Config.friendlyFire or caster.Team == nil or caster.Team ~= victim.Team)
end

local function hurt(caster: Player, centre: Vector3, radius: number, damage: number)
	local touched: { [Humanoid]: boolean } = {}
	for _, part in workspace:GetPartBoundsInRadius(centre, radius) do
		local model = part:FindFirstAncestorOfClass("Model")
		local humanoid = model and model:FindFirstChildOfClass("Humanoid")
		if model and humanoid and not touched[humanoid] then
			touched[humanoid] = true
			if model ~= caster.Character and mayHurt(caster, model) then
				humanoid:TakeDamage(damage) -- respects ForceField
			end
		end
	end
end

remote.OnServerEvent:Connect(function(player: Player, name: unknown, target: unknown)
	if type(name) ~= "string" or typeof(target) ~= "Vector3" or not finite(target) then
		return
	end
	local ability = Config.abilities[name]
	local character = player.Character
	local root = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	local mine = ready[player]
	if not ability or not root or not humanoid or humanoid.Health <= 0 or not mine then
		return
	end
	local now = os.clock()
	if now < (mine[name] or 0) then
		return
	end
	mine[name] = now + ability.cooldown
	local offset = target - root.Position
	if offset.Magnitude > ability.range then -- the client may ask for anything: pull it back into range
		target = root.Position + offset.Unit * ability.range
	end
	local ground = workspace:Raycast(target + Vector3.new(0, 12, 0), Vector3.new(0, -60, 0))
	local place = if ground then ground.Position else target
	remote:FireAllClients(name, root.CFrame, place, math.random(1, 1e6))
	task.delay(ability.hit, function()
		if player.Parent then
			hurt(player, place, ability.radius, ability.damage)
		end
	end)
end)

Players.PlayerAdded:Connect(function(player)
	ready[player] = {}
end)
Players.PlayerRemoving:Connect(function(player)
	ready[player] = nil
end)
for _, player in Players:GetPlayers() do
	ready[player] = {}
end
