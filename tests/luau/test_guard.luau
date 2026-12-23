local World = require("./world")
local GUARD = "src/forge_studio/skillpack/forge-roblox-remotes/assets/luau/server/Guard.luau"

local function setup()
	local world = World.new()
	local server = world.server()
	local guard = server.load(GUARD)
	local refused = {}
	guard.onRefused = function(_, remote, why)
		table.insert(refused, `{remote} {why}`)
	end
	local handlers = {}
	local remote = {
		Name = "Buy",
		OnServerEvent = {
			Connect = function(_, handler)
				handlers[1] = handler
			end,
		},
	}
	local function fire(...)
		world.task.spawn(handlers[1], ...)
	end
	return world, server, guard, remote, fire, refused
end

local tests = {}

function tests.each_check_knows_what_it_wants()
	local _, _, guard = setup()
	local egg = { ClassName = "Part" }
	function egg.IsA(_, name)
		return name == "Part" or name == "BasePart"
	end
	function egg.IsDescendantOf(_, folder)
		return folder == "Eggs"
	end
	local fake = { Name = "Egg", IsA = function() return true end, IsDescendantOf = function() return true end }
	local elsewhere = { ClassName = "Part", IsA = egg.IsA, IsDescendantOf = egg.IsDescendantOf }
	function elsewhere.IsDescendantOf()
		return false
	end
	local cases = {
		text = { guard.text(5), { "a", "mão" }, { "", "abcdef", 5, "\xff", {} } },
		number = { guard.number(0, 10), { 0, 10, 2.5 }, { -1, 11, 0 / 0, math.huge, -math.huge, "5" } },
		whole = { guard.whole(1, 99), { 1, 99 }, { 0, 1.5, 100, 0 / 0, true } },
		flag = { guard.flag, { true, false }, { 0, "true" } },
		oneOf = { guard.oneOf({ "Forest", "River" }), { "River" }, { "river", 1, {} } },
		list = { guard.list(guard.whole(1, 9), 3), { {}, { 1, 2, 3 } },
			{ { 1, 2, 3, 4 }, { 1, "2" }, { a = 1 }, { [1] = 1, [3] = 3 }, "list" } },
		shape = { guard.shape({ id = guard.text(9), count = guard.optional(guard.whole(1, 5)) }),
			{ { id = "fox" }, { id = "fox", count = 2 } },
			{ {}, { id = "fox", price = 0 }, { id = "fox", count = 9 }, { "fox" }, 4 } },
		position = { guard.position(1000), { World.vector(1, 2, 3) },
			{ World.vector(0 / 0, 0, 0), World.vector(math.huge, 0, 0), World.vector(900, 900, 0), { X = 1, Y = 1, Z = 1 } } },
		instance = { guard.instance("BasePart", "Eggs"), { egg }, { fake, "Egg", elsewhere } },
	}
	for name, case in cases do
		for _, good in case[2] do
			assert(case[1](good) == true, `{name} refuses something good`)
		end
		for index, bad in case[3] do
			assert(case[1](bad) == false, `{name} lets bad value {index} pass`)
		end
		assert(case[1](nil) == false, `{name} lets nil pass`)
	end
end

function tests.a_handler_only_sees_calls_that_fit()
	local world, server, guard, remote, fire, refused = setup()
	local seen = {}
	guard.event(remote, {
		checks = { guard.oneOf({ "Forest" }), guard.optional(guard.whole(1, 5)) },
		limit = { burst = 100, perSecond = 1 },
	}, function(_, egg, count)
		table.insert(seen, `{egg} {count}`)
	end)
	local player = server.join(1)
	fire(player, "Forest", 2)
	fire(player, "Forest")
	fire(player, "Forest", 2, "more")
	fire(player, "Swamp")
	fire(player)
	assert(table.concat(seen, ",") == "Forest 2,Forest nil")
	assert(#refused == 3 and refused[1] == "Buy arguments")
	assert(#world.errors == 0)
end

function tests.the_limit_is_for_each_player_and_fills_up_again()
	local world, server, guard, remote, fire, refused = setup()
	local count = {}
	guard.event(remote, { checks = {}, limit = { burst = 3, perSecond = 2 } }, function(player)
		count[player] = (count[player] or 0) + 1
	end)
	local one, two = server.join(1), server.join(2)
	for _ = 1, 50 do
		fire(one)
	end
	fire(two)
	assert(count[one] == 3 and count[two] == 1 and #refused == 47)
	world.run(1)
	for _ = 1, 50 do
		fire(one)
	end
	assert(count[one] == 5)
	world.run(1000)
	for _ = 1, 50 do
		fire(one)
	end
	assert(count[one] == 8, "never more than the burst at once")
end

function tests.a_second_call_waits_outside()
	local world, server, guard, remote, fire, refused = setup()
	local count = 0
	guard.event(remote, { checks = {}, limit = { burst = 99, perSecond = 1 }, oneAtATime = true }, function()
		count += 1
		world.task.wait(1)
		if count == 2 then
			error("something broke")
		end
	end)
	local player = server.join(1)
	fire(player)
	fire(player)
	assert(count == 1 and refused[1] == "Buy busy")
	world.run(2)
	fire(player)
	world.run(2)
	assert(count == 2 and #world.errors == 1, "the error is told")
	fire(player)
	assert(count == 3, "and does not lock the player out")
end

function tests.a_question_gets_its_answer()
	local _, server, guard = setup()
	local remote = { Name = "Ask" }
	guard.answer(remote, { checks = { guard.whole(1, 9) }, limit = { burst = 9, perSecond = 1 } }, function(_, n)
		return n * 2, "twice"
	end)
	local player = server.join(1)
	local ok, double, word = remote.OnServerInvoke(player, 4)
	assert(ok == true and double == 8 and word == "twice")
	assert(select("#", remote.OnServerInvoke(player, "4")) == 1)
end

return tests
