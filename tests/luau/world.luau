--[[
	A small stand-in for Roblox, so that the Luau of the skills can be tried with Lune.
	Time is simulated: `world.run(300)` takes no time. Several servers share one data store.
	It copies only what the kits use, and is no proof that they behave the same in Roblox.
]]
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local serde = require("@lune/serde")

local World = {}
local START = 1_800_000_000

local function signal()
	local handlers = {}
	local made = {}
	function made.Connect(_, handler)
		handlers[handler] = true
		return { Disconnect = function() handlers[handler] = nil end }
	end
	return made, handlers
end

function World.new()
	local world = { now = 0, warnings = {}, errors = {} }
	local waiting = {}

	local function resume(thread, ...)
		if coroutine.status(thread) ~= "suspended" then
			return
		end
		local ok, problem = coroutine.resume(thread, ...)
		if not ok then
			table.insert(world.errors, debug.traceback(thread, tostring(problem)))
		end
	end

	world.task = {
		wait = function(seconds)
			local before = world.now
			table.insert(waiting, { at = world.now + math.max(seconds or 0, 1 / 60), thread = coroutine.running() })
			coroutine.yield()
			return world.now - before
		end,
		spawn = function(work, ...)
			local thread = if type(work) == "thread" then work else coroutine.create(work)
			resume(thread, ...)
			return thread
		end,
		delay = function(seconds, work, ...)
			local given = table.pack(...)
			return world.task.spawn(function()
				world.task.wait(seconds)
				work(table.unpack(given, 1, given.n))
			end)
		end,
		cancel = function(thread)
			coroutine.close(thread)
		end,
	}
	world.task.defer = function(work, ...)
		return world.task.delay(0, work, ...)
	end

	-- Lets this much time pass. Threads wake in the order of their time.
	function world.run(seconds)
		local goal = world.now + seconds
		while true do
			local first
			for index, entry in waiting do
				if entry.at <= goal and (not first or entry.at < waiting[first].at) then
					first = index
				end
			end
			if not first then
				break
			end
			local entry = table.remove(waiting, first)
			world.now = math.max(world.now, entry.at)
			resume(entry.thread)
		end
		world.now = goal
	end

	-- The results of something that waits.
	function world.ask(work, ...)
		local results
		world.task.spawn(function(...)
			results = table.pack(work(...))
		end, ...)
		for _ = 1, 600 do
			if results then
				return table.unpack(results, 1, results.n)
			end
			world.run(0.1)
		end
		return error("no answer after a minute")
	end

	function world.fire(handlers, ...)
		for handler in table.clone(handlers) do
			world.task.spawn(handler, ...)
		end
	end

	-- A data store keeps text, as the real one does, so nothing is shared between servers by mistake.
	local store = { values = {}, userIds = {}, failBefore = 0, failAfter = 0, latency = 0.1, writes = 0 }
	world.store = store
	function store.read(key)
		return if store.values[key] then serde.decode("json", store.values[key]) else nil
	end
	function store.put(key, value)
		store.values[key] = serde.encode("json", value)
	end
	local function refuse(value)
		if type(value) == "table" then
			for key, entry in value do
				refuse(key)
				refuse(entry)
			end
		elseif type(value) == "number" and (value ~= value or math.abs(value) == math.huge) then
			error("104: Cannot store a number like this in data store")
		elseif type(value) == "string" and not utf8.len(value) then
			error("104: Cannot store invalid UTF-8 in data store")
		end
	end
	function store.UpdateAsync(_, key, transform)
		world.task.wait(store.latency)
		if store.failBefore > 0 then
			store.failBefore -= 1
			error("502: the data store does not answer")
		end
		local new, userIds = transform(store.read(key), nil)
		if new == nil then
			return nil
		end
		refuse(new)
		store.put(key, new)
		store.userIds[key] = userIds
		store.writes += 1
		if store.failAfter > 0 then
			store.failAfter -= 1
			error("504: no answer in time")
		end
		return store.read(key)
	end

	-- One Roblox server: its own players, services and modules.
	function world.server()
		local server = { players = {} }
		local added, addedHandlers = signal()
		local removing, removingHandlers = signal()
		local closing = {}
		local players = {
			PlayerAdded = added,
			PlayerRemoving = removing,
			GetPlayers = function()
				return table.clone(server.players)
			end,
			GetPlayerByUserId = function(_, id)
				for _, player in server.players do
					if player.UserId == id then
						return player
					end
				end
				return nil
			end,
		}
		local ids = 0
		server.services = {
			Players = players,
			HttpService = {
				GenerateGUID = function()
					ids += 1
					return `{tostring(server)}-{ids}`
				end,
				JSONEncode = function(_, value)
					return serde.encode("json", value)
				end,
			},
		}

		function server.join(id)
			local player = { UserId = id, Name = `Player{id}`, Parent = players, ClassName = "Player" }
			function player.Kick(_, text)
				player.kicked = text or true
				server.leave(player)
			end
			table.insert(server.players, player)
			world.fire(addedHandlers, player)
			return player
		end
		function server.leave(player)
			local index = table.find(server.players, player)
			if index then
				table.remove(server.players, index)
				player.Parent = nil
				world.fire(removingHandlers, player)
			end
		end
		function server.close()
			for _, player in table.clone(server.players) do
				server.leave(player)
			end
			for _, work in closing do
				world.task.spawn(work)
			end
		end

		server.globals = {
			game = {
				GetService = function(_, name)
					return server.services[name] or error("no stand-in for " .. name)
				end,
				BindToClose = function(_, work)
					table.insert(closing, work)
				end,
			},
			task = world.task,
			os = {
				clock = function()
					return world.now
				end,
				time = function()
					return START + math.floor(world.now)
				end,
			},
			warn = function(...)
				table.insert(world.warnings, table.concat({ ... }, " "))
			end,
			typeof = function(value)
				if type(value) == "table" then
					return if rawget(value, "ClassName")
						then "Instance"
						elseif rawget(value, "isVector") then "Vector3"
						else "table"
				end
				return type(value)
			end,
		}

		-- Runs a module of a skill inside of this server. `given` answers its requires by name.
		function server.compile(path, given)
			local source = fs.readFile(path)
			local environment = table.clone(server.globals)
			environment.require = function(asked)
				return (given or {})[asked] or error("nothing was given for this require")
			end
			environment.script = { Parent = setmetatable({}, { __index = function(_, name) return name end }) }
			return luau.load(source, { debugName = path, environment = environment })
		end
		function server.load(path, given)
			return server.compile(path, given)()
		end
		return server
	end

	return world
end

function World.vector(x, y, z)
	return { X = x, Y = y, Z = z, Magnitude = math.sqrt(x * x + y * y + z * z), isVector = true }
end

return World
