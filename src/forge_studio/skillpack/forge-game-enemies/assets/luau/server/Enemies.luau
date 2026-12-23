--!strict
--[[
	Enemies: puts enemies into the world and moves them, all in one loop on the server.

		local enemies = Enemies.new({
			onDefeated = function(kind, place, helpers) ... end, -- helpers: how much damage each player did
		})
		enemies.spawn("Boar", workspace.Camps.Forest.CFrame) -- a place on the ground
		enemies.hurt(model, 25, player) -- from your weapon, after the server has checked the hit

	The templates are Models in ServerStorage.Enemies with a Humanoid and a HumanoidRootPart; the script
	prepare_enemy.luau of this skill makes one out of an imported model. Their health is Humanoid.Health, so a
	weapon that calls TakeDamage works too; `hurt` also remembers who helped. The model tells the clients what
	it does with the attribute "Act"; they play the clip.
]]
local CollectionService = game:GetService("CollectionService")
local PathfindingService = game:GetService("PathfindingService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local ServerStorage = game:GetService("ServerStorage")

local Brain = require(script.Parent.Brain)
local Config = require(ReplicatedStorage.Shared.EnemyConfig)

local TAG = "Enemy"
local GONE_AFTER = 1.5 -- seconds for the clip of its defeat
local CLOSE_ENOUGH = 1.5 -- to a corner of its path; with more it cuts the corner and gets stuck on the wall

type Enemy = {
	kindId: string,
	kind: Config.Kind,
	model: Model,
	humanoid: Humanoid,
	root: BasePart,
	place: CFrame, -- on the ground
	standing: number, -- how high the middle of its root part is above its feet
	mind: Brain.Mind,
	helpers: { [Player]: number },
	corners: { PathWaypoint },
	corner: number,
	pathAt: number,
	computing: boolean,
	thinksAt: number,
	hurtBy: RBXScriptConnection?,
}
type Body = { root: BasePart, humanoid: Humanoid, character: Model, feet: number }

export type Settings = {
	onDefeated: (kindId: string, position: Vector3, helpers: { [Player]: number }) -> (),
}
export type Enemies = {
	spawn: (kindId: string, place: CFrame) -> Model,
	hurt: (model: Model, amount: number, by: Player) -> boolean,
	clean: () -> (),
}

local Enemies = {}

local function standing(root: BasePart, humanoid: Humanoid): number
	return humanoid.HipHeight + root.Size.Y / 2
end

local function bodies(): { Body }
	local found: { Body } = {}
	for _, player in Players:GetPlayers() do
		local character = player.Character
		local root = character and character:FindFirstChild("HumanoidRootPart")
		local humanoid = character and character:FindFirstChildOfClass("Humanoid")
		if character and root and root:IsA("BasePart") and humanoid and humanoid.Health > 0 then
			table.insert(found, {
				root = root,
				humanoid = humanoid,
				character = character,
				feet = root.Position.Y - standing(root, humanoid),
			})
		end
	end
	return found
end

function Enemies.new(settings: Settings): Enemies
	local living: { [Model]: Enemy } = {}
	local spare: { [string]: { Model } } = {}
	local templates = ServerStorage:WaitForChild("Enemies")
	local folder = Instance.new("Folder")
	folder.Name = "Enemies"
	folder.Parent = workspace
	local running = true
	local pause = 1 / Config.thoughtsPerSecond

	-- Who is there, looked up once for all enemies. Only the world stops their eyes: not each other, and
	-- not a player.
	local present: { Body } = {}
	local presentAt = -math.huge
	local eyes = RaycastParams.new()
	eyes.FilterType = Enum.RaycastFilterType.Exclude
	eyes.RespectCanCollide = true

	local function look(now: number)
		if now - presentAt < pause then
			return
		end
		present, presentAt = bodies(), now
		local ignore: { Instance } = { folder }
		for _, body in present do
			table.insert(ignore, body.character)
		end
		eyes.FilterDescendantsInstances = ignore
	end

	local function sees(from: Vector3, to: Vector3): boolean
		return workspace:Raycast(from, to - from, eyes) == nil
	end

	local function act(enemy: Enemy, name: string)
		enemy.model:SetAttribute("Act", name)
	end

	local function stop(enemy: Enemy)
		enemy.corners = {}
		enemy.humanoid:MoveTo(enemy.root.Position)
	end

	-- Straight on if the way is free, else along a path that is asked for now and then.
	local function go(enemy: Enemy, goal: Vector3, free: boolean, now: number)
		act(enemy, "Walk")
		if free then
			enemy.corners = {}
			enemy.humanoid:MoveTo(goal)
			return
		end
		if not enemy.computing and now - enemy.pathAt > Config.newPathAfter then
			enemy.computing, enemy.pathAt = true, now
			task.spawn(function() -- asking for a path waits; the others go on thinking meanwhile
				local path = PathfindingService:CreatePath({
					AgentRadius = math.max(enemy.root.Size.X, enemy.root.Size.Z) / 2 + 0.5,
					AgentHeight = math.max(enemy.model:GetExtentsSize().Y, 2),
				})
				local ok = pcall(path.ComputeAsync, path, enemy.root.Position, goal)
				if ok and path.Status == Enum.PathStatus.Success then
					enemy.corners, enemy.corner = path:GetWaypoints(), 2 -- the first is where it stands
				end
				enemy.computing = false
			end)
		end
		local corner = enemy.corners[enemy.corner]
		if not corner then
			return
		end
		local offset = (corner.Position - enemy.root.Position) * Vector3.new(1, 0, 1)
		if offset.Magnitude < CLOSE_ENOUGH then
			enemy.corner += 1
			corner = enemy.corners[enemy.corner]
			if not corner then
				return
			end
		end
		if corner.Action == Enum.PathWaypointAction.Jump then
			enemy.humanoid.Jump = true
		end
		enemy.humanoid:MoveTo(corner.Position)
	end

	-- From feet to feet: the middle of a giant is far above a player who stands right in front of it.
	local function away(enemy: Enemy, body: Body): (number, number)
		local offset = body.root.Position - enemy.root.Position
		local height = body.feet - (enemy.root.Position.Y - enemy.standing)
		return Vector3.new(offset.X, 0, offset.Z).Magnitude, math.abs(height)
	end

	local function strike(enemy: Enemy)
		act(enemy, "Strike")
		for _, body in present do
			local flat, height = away(enemy, body)
			if
				flat <= enemy.kind.reach
				and height <= Config.heightMatters
				and sees(enemy.root.Position, body.root.Position)
			then
				body.humanoid:TakeDamage(enemy.kind.damage) -- respects a ForceField
			end
		end
	end

	local function think(enemy: Enemy, now: number)
		local position = enemy.root.Position
		local nearest: BasePart? = nil
		local distance = math.huge
		for _, body in present do
			local flat, height = away(enemy, body)
			local far = if height > Config.heightMatters then flat + height else flat
			if far < distance then
				nearest, distance = body.root, far
			end
		end
		local place = enemy.place.Position + Vector3.new(0, enemy.standing, 0)
		local home = (place - position) * Vector3.new(1, 0, 1)
		if distance > Config.awakeWithin and enemy.mind.state == "idle" then
			return
		end
		local near = nearest and distance <= enemy.kind.sight * 2
		local free = near == true and sees(position, (nearest :: BasePart).Position)
		local order = Brain.think(enemy.kind, enemy.mind, {
			now = now,
			target = if near then distance else nil,
			seen = free,
			home = home.Magnitude,
		})
		if order == "chase" and nearest then
			go(enemy, nearest.Position, free, now)
		elseif order == "goHome" then
			go(enemy, place, sees(position, place), now)
		elseif order == "windUp" and nearest then
			stop(enemy)
			local eye = nearest.Position
			enemy.root.CFrame = CFrame.lookAt(position, Vector3.new(eye.X, position.Y, eye.Z))
			act(enemy, "WindUp")
		elseif order == "strike" then
			strike(enemy)
		elseif order == "arrive" then
			stop(enemy)
			enemy.humanoid.Health, enemy.helpers = enemy.kind.health, {} -- nobody wins by running in and out
			act(enemy, "Idle")
		end
	end

	local enemies = {} :: Enemies

	local function comeBack(enemy: Enemy)
		task.delay(enemy.kind.comesBack, function()
			if running then
				enemies.spawn(enemy.kindId, enemy.place)
			end
		end)
	end

	local function defeat(enemy: Enemy)
		if living[enemy.model] ~= enemy then -- two hits at once must not pay twice
			return
		end
		living[enemy.model] = nil
		if enemy.hurtBy then
			enemy.hurtBy:Disconnect()
		end
		stop(enemy)
		act(enemy, "Defeated")
		comeBack(enemy)
		task.delay(GONE_AFTER, function()
			if not running then
				return
			end
			enemy.model:RemoveTag(TAG)
			enemy.model.Parent = nil
			local waiting = spare[enemy.kindId] or {}
			spare[enemy.kindId] = waiting
			table.insert(waiting, enemy.model)
		end)
		settings.onDefeated(enemy.kindId, enemy.root.Position, enemy.helpers)
	end

	function enemies.spawn(kindId, place)
		local kind = Config.kinds[kindId]
		assert(kind, `there is no enemy {kindId}`)
		local waiting = spare[kindId]
		local model = waiting and table.remove(waiting)
		if not model then -- a used one is much cheaper than a new character
			local template = templates:FindFirstChild(kind.model)
			assert(template and template:IsA("Model"), `there is no model {kind.model} in ServerStorage.Enemies`)
			model = template:Clone()
		end
		assert(model)
		local humanoid = model:FindFirstChildOfClass("Humanoid")
		local root = model:FindFirstChild("HumanoidRootPart")
		assert(humanoid and root and root:IsA("BasePart"), `{kind.model} needs a Humanoid and a HumanoidRootPart`)
		-- It never dies in the sense of a Humanoid, so that the model can be used again.
		humanoid:SetStateEnabled(Enum.HumanoidStateType.Dead, false)
		humanoid:SetStateEnabled(Enum.HumanoidStateType.Climbing, false)
		humanoid:SetStateEnabled(Enum.HumanoidStateType.Swimming, false)
		humanoid.WalkSpeed = kind.speed
		humanoid.MaxHealth = kind.health
		humanoid.Health = kind.health
		local up = standing(root, humanoid)
		model.PrimaryPart = root -- what PivotTo puts there
		model:PivotTo(place + Vector3.new(0, up, 0))
		model:SetAttribute("Act", "Idle")
		model.Parent = folder
		model:AddTag(TAG)
		local free, why = root:CanSetNetworkOwnership()
		if free then
			root:SetNetworkOwner(nil) -- otherwise the nearest player moves it, as they like
		else
			warn(`Enemies: {kind.model} cannot move: {why}`)
		end
		local now = os.clock()
		local enemy: Enemy = {
			kindId = kindId,
			kind = kind,
			model = model,
			humanoid = humanoid,
			root = root,
			place = place,
			standing = up,
			mind = Brain.new(now),
			helpers = {},
			corners = {},
			corner = 1,
			pathAt = 0,
			computing = false,
			thinksAt = now + math.random() * pause, -- so that they do not all think in the same frame
			hurtBy = nil,
		}
		living[model] = enemy
		enemy.hurtBy = humanoid.HealthChanged:Connect(function(health)
			if health <= 0 then
				defeat(enemy)
			end
		end)
		return model
	end

	-- Says whether it counted. Whether the player could hit from there is for the caller to check.
	function enemies.hurt(model, amount, by)
		local enemy = living[model]
		if not enemy or amount ~= amount or amount <= 0 then
			return false
		end
		local counted = math.min(amount, enemy.humanoid.Health)
		if counted <= 0 then
			return false
		end
		enemy.helpers[by] = (enemy.helpers[by] or 0) + counted
		enemy.humanoid.Health -= counted
		return true
	end

	local loop = RunService.Heartbeat:Connect(function()
		local now = os.clock()
		look(now)
		for _, enemy in table.clone(living) do
			if not enemy.model.Parent or not enemy.root.Parent then
				living[enemy.model] = nil -- fell out of the world, or somebody removed it
				comeBack(enemy)
			elseif now >= enemy.thinksAt then
				enemy.thinksAt = now + pause
				think(enemy, now)
			end
		end
	end)
	local leaving = Players.PlayerRemoving:Connect(function(player)
		for _, enemy in living do
			enemy.helpers[player] = nil
		end
	end)

	function enemies.clean()
		running = false
		loop:Disconnect()
		leaving:Disconnect()
		for _, model in CollectionService:GetTagged(TAG) do
			model:Destroy()
		end
		folder:Destroy()
		table.clear(living)
		table.clear(spare)
	end

	return enemies
end

return Enemies
