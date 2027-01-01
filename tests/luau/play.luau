--[[
	Plays a game that Forge Studio generated, without Roblox, in Lune: the server scripts and the scripts
	of the first player run on the real instance tree of the place file. Events, players, characters,
	remotes, tweens, the data store and time are stand-ins. It is no proof that the game behaves the same
	in Roblox Studio.

		local session = Play.open(placeText)
		local player = session.join(1)
		session.run(2)
		session.moveTo(player, position)
		session.close()
		local later = Play.open(placeText, { from = session, gap = 3600 }) -- the next server, an hour on
]]
local luau = require("@lune/luau")
local roblox = require("@lune/roblox")
local serde = require("@lune/serde")
local World = require("./world")

local STEP = 0.1
local LOADS_AFTER = 0.5 -- a character comes a moment after its player
local RESPAWNS_AFTER = 5
local START = 1_800_000_000

local Play = {}
local current -- the session that was opened last; signals run their handlers in its world

-- Signals ----------------------------------------------------------------------------------------

local function newSignal()
	local connections = {}
	local signal = {}
	function signal.Connect(_, handler)
		local connection = { Connected = true, handler = handler }
		function connection.Disconnect()
			connection.Connected = false
			local index = table.find(connections, connection)
			if index then
				table.remove(connections, index)
			end
		end
		table.insert(connections, connection)
		return connection
	end
	function signal.Once(self, handler)
		local connection
		connection = signal.Connect(self, function(...)
			connection.Disconnect()
			handler(...)
		end)
		return connection
	end
	function signal.Wait(self)
		local thread = coroutine.running()
		signal.Once(self, function(...)
			coroutine.resume(thread, ...)
		end)
		return coroutine.yield()
	end
	function signal.fire(...)
		for _, connection in table.clone(connections) do
			if connection.Connected then
				current.world.task.spawn(connection.handler, ...)
			end
		end
	end
	return signal
end

-- Lune hands out a new value for an instance each time, so they are found by comparing, not as keys.
local owned: { [string]: { { instance: any, value: any } } } = {}

local function keptFor(instance, what, make)
	local key = instance.ClassName .. "/" .. what
	local list = owned[key]
	if not list then
		list = {}
		owned[key] = list
	end
	for _, entry in list do
		if entry.instance == instance then
			return entry
		end
	end
	local entry = { instance = instance, value = make() }
	table.insert(list, entry)
	return entry
end

local function signalOf(instance, event)
	return keptFor(instance, event, newSignal).value
end

local EVENTS = {
	Players = { "PlayerAdded", "PlayerRemoving" },
	Player = { "CharacterAdded", "CharacterRemoving" },
	BasePart = { "Touched", "TouchEnded" },
	ProximityPrompt = { "Triggered" },
	ClickDetector = { "MouseClick" },
	RemoteEvent = { "OnServerEvent", "OnClientEvent" },
	GuiButton = { "Activated" },
	Humanoid = { "Died", "HealthChanged" },
}
for class, events in EVENTS do
	for _, event in events do
		roblox.implementProperty(class, event, function(self)
			return signalOf(self, event)
		end, function() end)
	end
end

-- Watched by comparing after each step.
local watched = {}

local function namesOf(instance)
	local names = {}
	for _, child in instance:GetChildren() do
		table.insert(names, child.Name)
	end
	return table.concat(names, "\0")
end

local function watch(instance, what, read)
	local entry = keptFor(instance, "watch:" .. what, function()
		local made = { signal = newSignal(), read = read, last = read(instance), instance = instance }
		table.insert(watched, made)
		return made
	end)
	return entry.value.signal
end

local function children(event)
	return function(self)
		local entry = keptFor(self, "watch:" .. event, function()
			local made = { signal = newSignal(), instance = self, children = event, before = self:GetChildren() }
			made.read = namesOf
			made.last = namesOf(self)
			table.insert(watched, made)
			return made
		end)
		return entry.value.signal
	end
end
roblox.implementProperty("Instance", "ChildAdded", children("ChildAdded"), function() end)
roblox.implementProperty("Instance", "ChildRemoved", children("ChildRemoved"), function() end)

local function poll()
	for _, entry in watched do
		local value = entry.read(entry.instance)
		if value ~= entry.last then
			entry.last = value
			if entry.children then
				local after = entry.instance:GetChildren()
				local gone = entry.children == "ChildRemoved"
				local from, to = if gone then after else entry.before, if gone then entry.before else after
				for _, child in to do
					if not table.find(from, child) then
						entry.signal.fire(child)
					end
				end
				entry.before = after
			else
				entry.signal.fire()
			end
		end
	end
end

-- What Lune's instances cannot do ----------------------------------------------------------------

local function copy(value)
	if type(value) ~= "table" then
		return value
	end
	local made = {}
	for key, entry in value do
		made[key] = copy(entry)
	end
	return made
end

roblox.implementMethod("Instance", "GetAttributeChangedSignal", function(self, name)
	return watch(self, "@" .. name, function(instance)
		return instance:GetAttribute(name)
	end)
end)
roblox.implementMethod("Instance", "GetPropertyChangedSignal", function(self, name)
	return watch(self, "." .. name, function(instance)
		return instance[name]
	end)
end)
roblox.implementMethod("Instance", "WaitForChild", function(self, name, longest)
	local waited = 0
	while not self:FindFirstChild(name) do
		assert(waited < (longest or 10), `{self:GetFullName()} never got a child {name}`)
		waited += current.world.task.wait(0.1)
	end
	return self:FindFirstChild(name)
end)

local function primary(model)
	local ok, part = pcall(function()
		return model.PrimaryPart
	end)
	return (ok and part) or model:FindFirstChildWhichIsA("BasePart", true)
end
roblox.implementMethod("PVInstance", "GetPivot", function(self)
	if self:IsA("BasePart") then
		return self.CFrame
	end
	local part = primary(self)
	return if part then part.CFrame else roblox.CFrame.new()
end)
roblox.implementMethod("PVInstance", "PivotTo", function(self, to)
	if self:IsA("BasePart") then
		self.CFrame = to
		return
	end
	local from = self:GetPivot()
	for _, part in self:GetDescendants() do
		if part:IsA("BasePart") then
			part.CFrame = to * from:Inverse() * part.CFrame
		end
	end
end)

-- Roblox hands out one object for each player, so code may use players as keys of a table. Lune would
-- hand out a new one each time, so the players of a session are kept in a list.
local function playersIn()
	local found = {}
	for _, player in current.players do
		if player.Parent then
			table.insert(found, player)
		end
	end
	return found
end
roblox.implementMethod("Players", "GetPlayers", playersIn)
roblox.implementMethod("Players", "GetPlayerByUserId", function(_, id)
	for _, player in playersIn() do
		if player.UserId == id then
			return player
		end
	end
	return nil
end)
roblox.implementMethod("Players", "GetPlayerFromCharacter", function(_, model)
	for _, player in playersIn() do
		if player.Character == model then
			return player
		end
	end
	return nil
end)
roblox.implementMethod("Player", "Kick", function(self, text)
	table.insert(current.kicked, { userId = self.UserId, text = text })
	current.leave(self)
end)
roblox.implementMethod("Workspace", "GetServerTimeNow", function()
	return START + current.world.now
end)

-- Remotes. A table goes over the wire as a copy, so the two sides never share one.
roblox.implementMethod("RemoteEvent", "FireServer", function(self, ...)
	local given = copy({ ... })
	signalOf(self, "OnServerEvent").fire(current.localPlayer, table.unpack(given, 1, select("#", ...)))
end)
roblox.implementMethod("RemoteEvent", "FireClient", function(self, player, ...)
	if current.localPlayer and player == current.localPlayer then
		local given = copy({ ... })
		signalOf(self, "OnClientEvent").fire(table.unpack(given, 1, select("#", ...)))
	end
end)
roblox.implementMethod("RemoteEvent", "FireAllClients", function(self, ...)
	if current.localPlayer then
		local given = copy({ ... })
		signalOf(self, "OnClientEvent").fire(table.unpack(given, 1, select("#", ...)))
	end
end)
roblox.implementProperty("RemoteFunction", "OnServerInvoke", function(self)
	return keptFor(self, "invoke", function()
		return { work = nil }
	end).value.work
end, function(self, work)
	keptFor(self, "invoke", function()
		return { work = nil }
	end).value.work = work
end)
roblox.implementMethod("RemoteFunction", "InvokeServer", function(self, ...)
	local given = copy({ ... })
	local work = self.OnServerInvoke
	assert(work, `nothing answers {self.Name}`)
	local results = table.pack(work(current.localPlayer, table.unpack(given, 1, select("#", ...))))
	return table.unpack(copy(results), 1, results.n)
end)

-- Scripts ----------------------------------------------------------------------------------------

local function random(seed)
	local state = seed or 1
	local maker = {}
	local function next01()
		state = (state * 48271) % 2147483647
		return state / 2147483647
	end
	function maker.NextNumber(_, low, high)
		local value = next01()
		return if low then low + value * (high - low) else value
	end
	function maker.NextInteger(_, low, high)
		return math.floor(low + next01() * (high - low + 1))
	end
	return maker
end

local function environmentOf(session, context, script, require)
	local game = session.games[context]
	return {
		script = script,
		game = game,
		workspace = session.dm:GetService("Workspace"),
		require = require,
		task = session.world.task,
		os = {
			clock = function()
				return session.world.now
			end,
			time = function()
				return START + math.floor(session.world.now)
			end,
			date = os.date,
		},
		time = function()
			return session.world.now
		end,
		warn = function(...)
			local words = {}
			for _, word in { ... } do
				table.insert(words, tostring(word))
			end
			table.insert(session.warnings, table.concat(words, " "))
		end,
		print = print,
		Instance = {
			new = function(class, parent)
				local made = roblox.Instance.new(class)
				if parent then
					made.Parent = parent
				end
				return made
			end,
		},
		Vector3 = roblox.Vector3,
		Vector2 = roblox.Vector2,
		CFrame = roblox.CFrame,
		Color3 = roblox.Color3,
		BrickColor = roblox.BrickColor,
		UDim = roblox.UDim,
		UDim2 = roblox.UDim2,
		Enum = roblox.Enum,
		Font = roblox.Font,
		NumberRange = roblox.NumberRange,
		NumberSequence = roblox.NumberSequence,
		NumberSequenceKeypoint = roblox.NumberSequenceKeypoint,
		ColorSequence = roblox.ColorSequence,
		ColorSequenceKeypoint = roblox.ColorSequenceKeypoint,
		TweenInfo = {
			new = function(seconds, style, direction, repeats, reverses)
				return { seconds = seconds or 1, style = style, direction = direction, repeats = repeats, reverses = reverses }
			end,
		},
		Random = {
			new = function(seed)
				session.seeds += 1
				return random(seed or session.seeds * 7919)
			end,
		},
	}
end

local function requirerOf(session, context)
	local cache = session.caches[context]
	local function require(module)
		assert(typeof(module) == "Instance" and module.ClassName == "ModuleScript", "only a module can be required")
		local key = module:GetFullName()
		if not cache[key] then
			local environment = environmentOf(session, context, module, require)
			local chunk = luau.load(module.Source, { debugName = key, environment = environment })
			cache[key] = table.pack(chunk())
		end
		return table.unpack(cache[key], 1, cache[key].n)
	end
	return require
end

local function runScript(session, context, script)
	local require = requirerOf(session, context)
	local environment = environmentOf(session, context, script, require)
	local chunk = luau.load(script.Source, { debugName = script:GetFullName(), environment = environment })
	session.world.task.spawn(chunk)
end

local function scriptsUnder(root, class)
	local found = {}
	for _, thing in root:GetDescendants() do
		if thing.ClassName == class then
			table.insert(found, thing)
		end
	end
	return found
end

-- Services of one side ---------------------------------------------------------------------------

local function servicesOf(session, context)
	local heartbeat, rendered = newSignal(), newSignal()
	table.insert(session.heartbeats, heartbeat)
	table.insert(session.frames, rendered)
	local players = session.dm:GetService("Players")
	local services = {
		RunService = {
			IsServer = function()
				return context == "server"
			end,
			IsClient = function()
				return context == "client"
			end,
			IsStudio = function()
				return true
			end,
			Heartbeat = heartbeat,
			RenderStepped = rendered,
			PreRender = rendered,
		},
		TweenService = {
			Create = function(_, object, info, goals)
				local completed = newSignal()
				local tween = { Completed = completed }
				function tween.Play()
					session.world.task.delay(info.seconds, function()
						for name, goal in goals do
							local ok, problem = pcall(function()
								object[name] = goal
							end)
							-- Roblox lets a tween write to what was destroyed; Lune does not.
							if not ok and not string.find(tostring(problem), "destroyed", 1, true) then
								error(problem, 0)
							end
						end
						completed.fire()
					end)
				end
				function tween.Cancel() end
				return tween
			end,
		},
		CollectionService = {
			GetTagged = function(_, tag)
				local found = {}
				for _, thing in session.dm:GetDescendants() do
					if thing:HasTag(tag) then
						table.insert(found, thing)
					end
				end
				return found
			end,
		},
		HttpService = {
			GenerateGUID = function()
				session.guids += 1
				return `{session.name}-{session.guids}`
			end,
			JSONEncode = function(_, value)
				return serde.encode("json", value)
			end,
		},
		DataStoreService = {
			GetDataStore = function()
				return session.world.store
			end,
		},
		UserInputService = { TouchEnabled = false, KeyboardEnabled = true },
	}
	if context == "client" then
		services.Players = {
			LocalPlayer = session.localPlayer,
			PlayerAdded = players.PlayerAdded,
			PlayerRemoving = players.PlayerRemoving,
			GetPlayers = function()
				return playersIn()
			end,
		}
	end
	return services
end

local function gameOf(session, context)
	local services = servicesOf(session, context)
	return setmetatable({
		GetService = function(_, name)
			return services[name] or session.dm:GetService(name)
		end,
		IsLoaded = function()
			return true
		end,
		BindToClose = function(_, work)
			table.insert(session.closing, work)
		end,
	}, {
		__index = function(_, key)
			return session.dm[key]
		end,
	})
end

-- The session ------------------------------------------------------------------------------------

local opened = 0

function Play.open(placeText: string, settings: { from: any?, gap: number? }?)
	local given = settings or {}
	opened += 1
	local world = World.new()
	local dm = roblox.deserializePlace(placeText)
	local session = {
		name = `server{opened}`,
		world = world,
		dm = dm,
		map = dm:GetService("Workspace"):FindFirstChild("Map"),
		caches = { server = {}, client = {} },
		games = {},
		heartbeats = {},
		frames = {},
		closing = {},
		warnings = {},
		kicked = {},
		guids = 0,
		seeds = 0,
		localPlayer = nil,
		players = {},
		dying = {},
	}
	current = session
	if given.from then
		world.now = given.from.world.now + (given.gap or 1)
		world.store.values = given.from.world.store.values
	end
	function world.store.GetAsync(_, key)
		return world.store.read(key)
	end

	function session.run(seconds, step)
		local left = seconds
		while left > 1e-9 do
			local now = math.min(step or STEP, left)
			world.run(now)
			for _, signal in session.heartbeats do
				signal.fire(now)
			end
			for _, signal in session.frames do
				signal.fire(now)
			end
			session.deaths()
			poll()
			left -= now
		end
	end

	-- Waits until this is true, at most so long. Gives the seconds that passed, or nil.
	function session.until_(work, longest, step)
		local from = world.now
		while not work() do
			if world.now - from >= longest then
				return nil
			end
			session.run(step or STEP, step)
		end
		return world.now - from
	end

	function session.spawnAt()
		local places = session.map and session.map:FindFirstChild("Places")
		local spawn = places and places:FindFirstChild("Spawn")
		return (if spawn then spawn.CFrame else roblox.CFrame.new(0, 5, 0)) + roblox.Vector3.new(0, 3, 0)
	end

	function session.spawnCharacter(player)
		local model = roblox.Instance.new("Model")
		model.Name = player.Name
		local root = roblox.Instance.new("Part")
		root.Name = "HumanoidRootPart"
		root.Size = roblox.Vector3.new(2, 2, 1)
		root.CFrame = session.spawnAt()
		root.Parent = model
		local humanoid = roblox.Instance.new("Humanoid")
		humanoid.WalkSpeed = 16
		humanoid.MaxHealth = 100
		humanoid.Health = 100
		humanoid.Parent = model
		model.PrimaryPart = root
		model.Parent = dm:GetService("Workspace")
		player.Character = model
		signalOf(player, "CharacterAdded").fire(model)
		return model
	end

	function session.deaths()
		for _, player in playersIn() do
			local character = player.Character
			local humanoid = character and character:FindFirstChildOfClass("Humanoid")
			if humanoid and humanoid.Health <= 0 and not session.dying[player.UserId] then
				session.dying[player.UserId] = true
				signalOf(humanoid, "Died").fire()
				world.task.delay(RESPAWNS_AFTER, function()
					session.dying[player.UserId] = nil
					if player.Parent and player.Character == character then
						character:Destroy()
						session.spawnCharacter(player)
					end
				end)
			end
		end
	end

	function session.join(userId)
		local players = dm:GetService("Players")
		local player = roblox.Instance.new("Player")
		player.Name = `Player{userId}`
		player.UserId = userId
		player.DisplayName = player.Name
		table.insert(session.players, player)
		local gui = roblox.Instance.new("PlayerGui")
		gui.Name = "PlayerGui"
		gui.Parent = player
		player.Parent = players
		local first = session.localPlayer == nil
		if first then
			session.localPlayer = player
			session.games.client = gameOf(session, "client")
		end
		signalOf(players, "PlayerAdded").fire(player)
		world.task.delay(LOADS_AFTER, function()
			if player.Parent then
				session.spawnCharacter(player)
			end
		end)
		if first then
			world.task.delay(LOADS_AFTER, function()
				local starter = dm:GetService("StarterPlayer"):FindFirstChild("StarterPlayerScripts")
				for _, script in starter and scriptsUnder(starter, "LocalScript") or {} do
					runScript(session, "client", script)
				end
			end)
		end
		return player
	end

	function session.leave(player)
		if not player.Parent then
			return
		end
		signalOf(dm:GetService("Players"), "PlayerRemoving").fire(player)
		if player.Character then
			player.Character:Destroy() -- Lune cannot set a reference to nil; the player is gone anyway
		end
		player.Parent = nil
	end

	function session.close()
		for _, player in playersIn() do
			session.leave(player)
		end
		for _, work in session.closing do
			world.task.spawn(work)
		end
		session.run(31)
	end

	function session.moveTo(player, position)
		assert(player.Character, "the character is not there yet")
		player.Character:PivotTo(roblox.CFrame.new(position))
		session.run(STEP * 2)
	end

	function session.humanoid(player)
		return player.Character:FindFirstChildOfClass("Humanoid")
	end

	function session.touch(part, player)
		signalOf(part, "Touched").fire(player.Character:FindFirstChild("HumanoidRootPart"))
		session.run(STEP * 2)
	end

	function session.trigger(prompt, player)
		signalOf(prompt, "Triggered").fire(player)
		session.run(STEP * 2)
	end

	function session.press(button)
		signalOf(button, "Activated").fire()
		session.run(STEP * 2)
	end

	-- The screen of the first player.
	function session.gui()
		return session.localPlayer:FindFirstChild("PlayerGui")
	end

	local function shown(object)
		local at = object
		while at do
			if at:IsA("GuiObject") and not at.Visible then
				return false
			elseif at:IsA("ScreenGui") then
				return at.Enabled
			end
			at = at.Parent
		end
		return false
	end

	-- The first visible button whose text holds these words.
	function session.button(words, under)
		for _, thing in (under or session.gui()):GetDescendants() do
			if thing:IsA("TextButton") and shown(thing) and string.find(thing.Text, words, 1, true) then
				return thing
			end
		end
		return nil
	end

	-- Every visible text of the screen, in one string.
	function session.screen()
		local words = {}
		for _, thing in session.gui():GetDescendants() do
			if (thing:IsA("TextLabel") or thing:IsA("TextButton")) and shown(thing) then
				table.insert(words, thing.Text)
			end
		end
		return table.concat(words, " | ")
	end

	-- No script failed and none warned about something.
	function session.check()
		assert(#world.errors == 0, world.errors[1])
		assert(#session.warnings == 0, session.warnings[1])
	end

	session.games.server = gameOf(session, "server")
	-- A module of the game, as a script of the server gets it.
	session.require = requirerOf(session, "server")
	for _, script in scriptsUnder(dm:GetService("ServerScriptService"), "Script") do
		runScript(session, "server", script)
	end
	session.run(STEP)
	return session
end

-- Runs tests as run.luau does: each in its own thread, with a report at the end.
function Play.suite(tests: { [string]: () -> () })
	local task = require("@lune/task")
	local names = {}
	for name in tests do
		table.insert(names, name)
	end
	table.sort(names)
	local passed, failed = 0, 0
	for _, name in names do
		local ok, problem = nil, "the test never ended"
		task.spawn(function()
			ok, problem = xpcall(tests[name], function(p)
				return debug.traceback(tostring(p), 2)
			end)
		end)
		local giveUp = os.clock() + 120
		while ok == nil and os.clock() < giveUp do
			task.wait()
		end
		if ok then
			passed += 1
		else
			failed += 1
			print(`FAILED {name:gsub("_", " ")}\n{problem}\n`)
		end
	end
	print(`{passed} passed, {failed} failed`)
	if failed > 0 or passed == 0 then
		error("some tests failed")
	end
end

return Play
