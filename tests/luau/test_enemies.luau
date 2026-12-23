local roblox = require("@lune/roblox")
local World = require("./world")
local KIT = "src/forge_studio/skillpack/forge-game-enemies/assets/luau/"
local Vector3, CFrame = roblox.Vector3, roblox.CFrame

local BOAR = { sight = 45, leash = 80, reach = 6, windUp = 0.5, recover = 1 }

local tests = {}

function tests.a_mind_waits_warns_strikes_and_rests()
	local brain = World.new().server().load(KIT .. "server/Brain.luau")
	local mind = brain.new(0)
	local function think(now, target, seen, home)
		return brain.think(BOAR, mind, { now = now, target = target, seen = seen ~= false, home = home or 10 })
	end
	assert(think(0, nil) == "stand" and think(1, 100) == "stand" and think(2, 30, false) == "stand")
	assert(think(3, 40) == "chase" and think(4, 60) == "chase", "once angry it follows a bit further")
	assert(think(5, 5, false) == "chase", "it does not strike through a wall")
	assert(think(6, 5) == "windUp" and think(6.3, 50) == "stand", "it warns")
	assert(think(6.5, 50) == "strike", "and strikes even if the player got away")
	assert(think(7, 5) == "stand" and think(7.4, 5) == "stand", "then it rests")
	assert(think(7.6, 5) == "windUp")
end

function tests.a_mind_goes_home_and_nothing_stops_it()
	local brain = World.new().server().load(KIT .. "server/Brain.luau")
	local mind = brain.new(0)
	local function think(now, target, home)
		return brain.think(BOAR, mind, { now = now, target = target, seen = true, home = home })
	end
	think(0, 20, 0)
	assert(think(1, 3, 81) == "goHome" and think(2, 3, 40) == "goHome")
	assert(think(3, 3, 2) == "arrive" and mind.state == "idle")
	think(4, 20, 0)
	assert(think(5, 70, 0) == "goHome", "lost out of sight")
end

-- A flat world with one wall. Characters walk straight to where they were sent.
-- Lune gives a new value for the same instance each time, equal but not the same key.
local function book()
	local entries = {}
	return {
		entries = entries,
		get = function(object)
			for _, entry in entries do
				if entry.object == object then
					return entry.value
				end
			end
			return nil
		end,
		set = function(object, value)
			for _, entry in entries do
				if entry.object == object then
					entry.value = value
					return
				end
			end
			table.insert(entries, { object = object, value = value })
		end,
	}
end
local goals, changed, owned = book(), book(), book()
local walls = {}
for name, method in {
	MoveTo = function(humanoid, goal)
		goals.set(humanoid, goal)
	end,
	SetStateEnabled = function() end,
	TakeDamage = function(humanoid, amount)
		humanoid.Health = math.max(humanoid.Health - amount, 0)
		local handler = changed.get(humanoid)
		if handler then
			handler(humanoid.Health)
		end
	end,
} do
	roblox.implementMethod("Humanoid", name, method)
end
roblox.implementProperty("Humanoid", "HealthChanged", function(humanoid)
	return {
		Connect = function(_, handler)
			changed.set(humanoid, handler)
			return { Disconnect = function() changed.set(humanoid, nil) end }
		end,
	}
end)
-- Lune holds CFrame and Position of a part as two values that know nothing of each other.
local function put(part, place)
	part.CFrame, part.Position = place, place.Position
end
roblox.implementMethod("BasePart", "CanSetNetworkOwnership", function() return true end)
roblox.implementMethod("BasePart", "SetNetworkOwner", function(part, owner)
	owned.set(part, owner == nil)
end)
local function blocked(from, to)
	return walls.x ~= nil and (from.X - walls.x) * (to.X - walls.x) < 0 and math.min(from.Z, to.Z) < 38
end
roblox.implementMethod("Workspace", "Raycast", function(_, from, offset)
	return if blocked(from, from + offset) then {} else nil
end)
roblox.implementMethod("Model", "PivotTo", function(model, place)
	put(model:FindFirstChild("HumanoidRootPart"), place)
end)
roblox.implementMethod("Model", "GetExtentsSize", function() return Vector3.new(4, 5, 4) end)

local function character(name)
	local model = roblox.Instance.new("Model")
	model.Name = name
	local root = roblox.Instance.new("Part")
	root.Name, root.Size, root.Parent = "HumanoidRootPart", Vector3.new(2, 2, 1), model
	put(root, CFrame.new(0, 3, 0))
	local humanoid = roblox.Instance.new("Humanoid")
	humanoid.Name, humanoid.Health, humanoid.WalkSpeed, humanoid.Parent = "Humanoid", 100, 16, model
	return model, root, humanoid
end

local function wild()
	local world = World.new()
	local server = world.server()
	goals, changed, owned = book(), book(), book()
	walls = {}
	local game_ = roblox.Instance.new("DataModel")
	local space = game_:GetService("Workspace")
	local storage = game_:GetService("ServerStorage")
	local folder = roblox.Instance.new("Folder")
	folder.Name, folder.Parent = "Enemies", storage
	for _, name in { "Boar", "Guardian" } do
		character(name).Parent = folder
	end
	local beat
	server.services.ServerStorage = { WaitForChild = function() return folder end }
	server.services.CollectionService = {
		GetTagged = function() return {} end,
	}
	server.services.RunService = {
		Heartbeat = { Connect = function(_, handler)
			beat = handler
			return { Disconnect = function() beat = nil end }
		end },
	}
	server.services.PathfindingService = {
		CreatePath = function()
			local path = { Status = "none" }
			function path.ComputeAsync(_, from, to)
				world.task.wait(0.2)
				path.Status = "Success"
				path.corners = { from, Vector3.new(walls.x, 3, 40), to }
				if from.Z < 17 then -- a path begins where it stands and does not lead back
					table.insert(path.corners, 2, Vector3.new(walls.x - 5, 3, 20))
				end
			end
			function path.GetWaypoints()
				local points = {}
				for index, place in path.corners do
					points[index] = { Position = place, Action = "Walk" }
				end
				return points
			end
			return path
		end,
	}
	server.services.ReplicatedStorage = { Shared = { EnemyConfig = "EnemyConfig" } }
	local config = server.load(KIT .. "shared/EnemyConfig.luau")
	local globals = server.globals
	globals.Vector3, globals.CFrame, globals.Instance = Vector3, CFrame, roblox.Instance
	globals.typeof = nil
	globals.RaycastParams = { new = function() return {} end }
	globals.Enum = {
		RaycastFilterType = { Exclude = 0 }, PathStatus = { Success = "Success" },
		PathWaypointAction = { Jump = "Jump" },
		HumanoidStateType = { Dead = 1, Climbing = 2, Swimming = 3 },
	}
	globals.workspace = space
	local defeated = {}
	local module = server.load(KIT .. "server/Enemies.luau", {
		Brain = server.load(KIT .. "server/Brain.luau"),
		EnemyConfig = config,
	})
	local enemies = module.new({
		onDefeated = function(kind, place, helpers)
			table.insert(defeated, { kind = kind, place = place, helpers = helpers })
		end,
	})
	local function walk(seconds)
		for _ = 1, seconds * 30 do
			world.run(1 / 30)
			if beat then
				world.task.spawn(beat)
			end
			for _, entry in goals.entries do
				local humanoid, goal = entry.object, entry.value
				if humanoid.Parent then
					local root = humanoid.Parent:FindFirstChild("HumanoidRootPart")
					local offset = (goal - root.Position) * Vector3.new(1, 0, 1)
					local step = math.min(offset.Magnitude, humanoid.WalkSpeed / 30)
					local place = root.Position + offset.Unit * step
					if step > 0.001 and not blocked(root.Position, place) then
						put(root, CFrame.new(place))
					end
				end
			end
		end
	end
	local function enter(id, at)
		local player = server.join(id)
		local model, root, humanoid = character(`Player{id}`)
		put(root, CFrame.new(at))
		model.Parent = space
		player.Character = model
		return player, root, humanoid
	end
	return { world = world, server = server, templates = folder, enemies = enemies, walk = walk, enter = enter, defeated = defeated,
		config = config, stop = function() enemies.clean() return beat == nil end }
end

function tests.an_enemy_walks_up_warns_and_hits()
	local w = wild()
	local model = w.enemies.spawn("Boar", CFrame.new(0, 0, 0))
	local root = model:FindFirstChild("HumanoidRootPart")
	assert(owned.get(root), "the server moves it")
	w.walk(1)
	assert(model:GetAttribute("Act") == "Idle" and root.Position.Magnitude < 4)
	local _, body, health = w.enter(1, Vector3.new(30, 3, 0))
	w.walk(1)
	assert(model:GetAttribute("Act") == "Walk" and root.Position.X > 8)
	local waited = 0
	while model:GetAttribute("Act") ~= "WindUp" and waited < 3 do
		w.walk(1 / 30)
		waited += 1 / 30
	end
	assert(waited < 3 and health.Health == 100, "the player can see it coming")
	put(body, CFrame.new(45, 3, 0))
	w.walk(0.9) -- longer than its warning and one thought
	assert(model:GetAttribute("Act") == "Strike" and health.Health == 100, "who got away is not hit")
	w.walk(4)
	assert(health.Health <= 88, `health {health.Health}`)
	assert(#w.world.errors == 0, w.world.errors[1])
end

function tests.an_enemy_finds_its_way_around_a_wall()
	local w = wild()
	local model = w.enemies.spawn("Boar", CFrame.new(0, 0, 0))
	local root = model:FindFirstChild("HumanoidRootPart")
	w.enter(1, Vector3.new(30, 3, 0))
	w.walk(0.5)
	walls.x = 15
	w.walk(1)
	w.config.newPathAfter = 1000 -- from here it has to follow the one it has, corner by corner
	w.walk(7)
	assert(root.Position.X > 15, `it stands at {root.Position}`)
	assert(#w.world.errors == 0, w.world.errors[1])
end

function tests.a_giant_stands_on_the_ground_strikes_and_gets_home()
	local w = wild()
	local template = w.templates:FindFirstChild("Guardian")
	local root = template:FindFirstChild("HumanoidRootPart")
	root.Size = Vector3.new(6, 4, 6)
	template:FindFirstChildOfClass("Humanoid").HipHeight = 14 -- its middle is 16 studs up
	local model = w.enemies.spawn("Guardian", CFrame.new(0, 0, 0))
	root = model:FindFirstChild("HumanoidRootPart")
	assert(math.abs(root.Position.Y - 16) < 0.01, `it stands at {root.Position}`)
	local _, body, health = w.enter(1, Vector3.new(20, 3, 0))
	w.walk(6)
	assert(health.Health < 100, "it reaches who stands at its feet")
	put(body, CFrame.new(500, 3, 0))
	local player = w.enter(2, Vector3.new(500, 3, 0))
	w.enemies.hurt(model, 100, player)
	w.walk(8)
	assert(model:GetAttribute("Act") == "Idle", model:GetAttribute("Act"))
	assert(model:FindFirstChildOfClass("Humanoid").Health == 900, "and is well again at home")
	assert(#w.world.errors == 0, w.world.errors[1])
end

function tests.a_defeat_pays_one_time_and_the_model_is_used_again()
	local w = wild()
	local model = w.enemies.spawn("Boar", CFrame.new(5, 0, 0))
	local player = w.enter(1, Vector3.new(400, 3, 0))
	local friend = w.enter(2, Vector3.new(400, 3, 9))
	local humanoid = model:FindFirstChildOfClass("Humanoid")
	assert(w.enemies.hurt(model, 0 / 0, player) == false and w.enemies.hurt(model, -5, player) == false)
	assert(w.enemies.hurt(model, 20, friend))
	assert(w.enemies.hurt(model, 500, player), "more than is left")
	local told = changed.get(humanoid)
	humanoid:TakeDamage(0) -- the event of the change
	told(0) -- and once more, as two hits in one frame would
	assert(w.enemies.hurt(model, 10, player) == false, "it is gone already")
	assert(#w.defeated == 1 and w.defeated[1].helpers[friend] == 20 and w.defeated[1].helpers[player] == 40)
	assert(model:GetAttribute("Act") == "Defeated")
	w.walk(2)
	assert(model.Parent == nil)
	w.walk(w.config.kinds.Boar.comesBack)
	assert(model.Parent ~= nil and humanoid.Health == 60 and model:GetAttribute("Act") == "Idle")
	assert(#w.world.errors == 0, w.world.errors[1])
	assert(w.stop() and #w.world.errors == 0)
end

function tests.an_imported_model_becomes_an_enemy()
	local fs, luau = require("@lune/fs"), require("@lune/luau")
	local storage = roblox.Instance.new("Folder")
	local model = roblox.Instance.new("Model")
	model.Name = "Boar"
	local body = roblox.Instance.new("MeshPart")
	body.Size, body.Anchored, body.CanCollide, body.Parent = Vector3.new(4, 5, 8), true, true, model
	local leg, joint = roblox.Instance.new("Part"), roblox.Instance.new("Motor6D")
	leg.Parent = model
	joint.Part0, joint.Part1, joint.Parent = body, leg, body
	roblox.Instance.new("AnimationController").Parent = model
	roblox.implementMethod("Model", "GetBoundingBox", function()
		return CFrame.new(10, 2.5, 0), Vector3.new(4, 5, 8)
	end)
	local selected = {}
	local services = {
		ServerStorage = storage,
		Selection = { Get = function() return selected end },
		ChangeHistoryService = { SetWaypoint = function() end },
	}
	local lines = {}
	local function run()
		luau.load(fs.readFile(KIT:gsub("assets/luau/", "scripts/prepare_enemy.luau"), nil), { environment = {
			game = { GetService = function(_, name) return services[name] end },
			print = function(text) table.insert(lines, text) end,
			Instance = roblox.Instance, Vector3 = Vector3, CFrame = CFrame, Enum = roblox.Enum,
		} })()
	end
	run()
	assert(lines[1]:find("Select the imported model", 1, true))
	selected = { model }
	run()
	local home = storage:FindFirstChild("Enemies")
	local made = home and home:FindFirstChild("Boar")
	assert(made, "it is in ServerStorage.Enemies")
	local root, humanoid = made:FindFirstChild("HumanoidRootPart"), made:FindFirstChildOfClass("Humanoid")
	assert(humanoid:FindFirstChildOfClass("Animator") and made:FindFirstChild("Clips"))
	assert(not made:FindFirstChildOfClass("AnimationController"))
	assert(math.abs(humanoid.HipHeight + root.Size.Y / 2 - 2.5) < 0.001, "its middle is where the middle of the body is")
	assert(body.Anchored == false and body.CanCollide == false)
	assert(body:FindFirstChildOfClass("WeldConstraint").Part1 == body)
	assert(not leg:FindFirstChildOfClass("WeldConstraint"), "what a joint moves stays free")
	run()
	assert(lines[3]:find("nothing was changed", 1, true))
end

return tests
