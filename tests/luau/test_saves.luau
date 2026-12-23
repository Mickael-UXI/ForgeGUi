local World = require("./world")
local SAVES = "src/forge_studio/skillpack/forge-roblox-saves/assets/luau/server/Saves.luau"

local function game_of(world, settings)
	local server = world.server()
	server.problems = {}
	server.saves = server.load(SAVES).new({
		store = world.store,
		template = settings and settings.template or function()
			return { coins = 0, pets = {}, options = { sound = true } }
		end,
		steps = settings and settings.steps or {},
		onProblem = function(player, problem)
			table.insert(server.problems, problem)
			player:Kick(problem)
		end,
	})
	return server
end

local tests = {}

function tests.a_new_player_starts_with_the_template_and_comes_back_with_what_they_had()
	local world = World.new()
	local one = game_of(world)
	local player = one.join(7)
	assert(one.saves.get(player) == nil, "it is still loading")
	world.run(1)
	one.saves.get(player).coins = 12
	one.leave(player)
	world.run(1)
	assert(world.store.read("User_7").lock == nil, "the lock is free")
	assert(world.store.userIds["User_7"][1] == 7)
	local two = game_of(world)
	player = two.join(7)
	world.run(1)
	assert(two.saves.get(player).coins == 12 and two.saves.get(player).options.sound)
end

function tests.two_servers_never_hold_the_same_record()
	local world = World.new()
	local one, two = game_of(world), game_of(world)
	local first = one.join(7)
	world.run(1)
	one.saves.get(first).coins = 50
	local second = two.join(7)
	world.run(3)
	assert(two.saves.get(second) == nil, "the second server has to wait")
	one.leave(first)
	world.run(6)
	assert(two.saves.get(second).coins == 50, "it gets the newest state")
end

function tests.a_lock_that_nobody_gives_back_is_told_and_later_ends()
	local world = World.new()
	local one, two = game_of(world), game_of(world)
	one.join(7)
	world.run(1)
	local record = world.store.read("User_7")
	record.data.coins, record.lock.id = 9, "a server that crashed"
	world.store.put("User_7", record)
	local player = two.join(7)
	world.run(70)
	assert(two.problems[1] == "locked" and player.kicked)
	world.run(300)
	player = two.join(7)
	world.run(1)
	assert(two.saves.get(player).coins == 9)
end

function tests.writes_arrive_in_their_order()
	local world = World.new()
	local one = game_of(world)
	local player = one.join(7)
	world.run(1)
	world.store.failBefore = 1 -- the first save has to try again, and meanwhile the player leaves
	world.task.spawn(one.saves.save, player)
	world.run(0.2)
	one.saves.get(player).coins = 6
	one.leave(player)
	world.run(10)
	local record = world.store.read("User_7")
	assert(record.lock == nil and record.data.coins == 6)
end

function tests.the_players_of_a_server_do_not_save_together()
	local world = World.new()
	local server = game_of(world)
	for id = 1, 40 do
		server.join(id)
	end
	world.run(13) -- a tenth of the time between two saves
	local writes = world.store.writes - 40 -- each was opened once
	assert(writes >= 0 and writes < 20, `{writes} of 40 at once`)
end

function tests.a_server_that_lost_its_lock_never_writes_again()
	local world = World.new()
	local one = game_of(world)
	local player = one.join(7)
	world.run(1)
	one.saves.get(player).coins = 1
	local record = world.store.read("User_7")
	record.lock.id, record.by, record.data.coins = "other", "other", 77
	world.store.put("User_7", record)
	assert(world.ask(one.saves.save, player) == false)
	assert(one.problems[1] == "lost" and player.kicked)
	world.run(500)
	assert(world.store.read("User_7").data.coins == 77)
end

function tests.a_store_that_does_not_answer_never_gives_an_empty_record()
	local world = World.new()
	world.store.put("User_7", { version = 1, data = { coins = 5000 }, done = {} })
	world.store.failBefore = 5
	local server = game_of(world)
	local player = server.join(7)
	world.run(60)
	assert(server.problems[1] == "offline" and player.kicked)
	assert(server.saves.get(player) == nil)
	assert(world.store.read("User_7").data.coins == 5000)
	world.store.failBefore = 3
	player = server.join(7)
	world.run(60)
	assert(server.saves.get(player).coins == 5000, "three failures are survived")
end

function tests.a_broken_or_newer_record_is_left_alone()
	for problem, stored in { broken = { hello = "world" }, newer = { version = 9, data = { coins = 3 }, done = {} } } do
		local world = World.new()
		world.store.put("User_7", stored)
		local before = world.store.values["User_7"]
		local server = game_of(world)
		server.join(7)
		world.run(60)
		assert(server.problems[1] == problem, problem)
		assert(world.store.values["User_7"] == before)
	end
end

function tests.old_records_are_led_to_the_new_form_step_by_step()
	local world = World.new()
	world.store.put("User_7", { version = 1, data = { money = 8 }, done = {} })
	local steps = {
		function(old)
			return { coins = old.money }
		end,
		function(old)
			old.coins *= 10
			return old
		end,
	}
	local server = game_of(world, { steps = steps })
	local player = server.join(7)
	world.run(1)
	local data = server.saves.get(player)
	assert(data.coins == 80 and data.money == nil and data.options.sound == true)
	assert(world.store.read("User_7").version == 3)
	-- A step that fails leaves the old record as it was.
	world = World.new()
	world.store.put("User_7", { version = 1, data = { money = 8 }, done = {} })
	server = game_of(world, { steps = { function(old) return { coins = old.nothing.here } end } })
	server.join(7)
	world.run(1)
	assert(server.problems[1] == "broken" and world.store.read("User_7").data.money == 8)
end

function tests.a_purchase_is_made_one_time()
	local world = World.new()
	local server = game_of(world)
	local player = server.join(7)
	world.run(1)
	local results = {}
	local function buy()
		table.insert(results, server.saves.once(player, "receipt-1", function(data)
			data.coins += 100
		end))
	end
	world.task.spawn(buy)
	world.task.spawn(buy) -- the same receipt again, while the first is being saved
	world.run(2)
	assert(results[1] and results[2] and server.saves.get(player).coins == 100)
	server.leave(player)
	world.run(1)
	local other = game_of(world)
	player = other.join(7)
	world.run(1)
	server = other
	world.task.spawn(buy)
	world.run(1)
	assert(results[3] and other.saves.get(player).coins == 100, "also not on another server")
end

function tests.a_purchase_that_was_not_saved_is_not_confirmed_and_not_doubled()
	local world = World.new()
	local server = game_of(world)
	local player = server.join(7)
	world.run(1)
	world.store.failBefore = 5
	local result
	local function buy()
		result = server.saves.once(player, "receipt-1", function(data)
			data.coins += 100
		end)
	end
	world.task.spawn(buy)
	world.run(30)
	assert(result == false and server.saves.get(player).coins == 100)
	world.task.spawn(buy)
	world.run(2)
	assert(result == true and world.store.read("User_7").data.coins == 100)
end

function tests.a_change_that_fails_or_waits_leaves_nothing_behind()
	local world = World.new()
	local server = game_of(world)
	local player = server.join(7)
	world.run(1)
	local data = server.saves.get(player)
	local result
	world.task.spawn(function()
		result = server.saves.once(player, "a", function(d)
			d.coins += 5
			d.pets.fox = true
			d.new = 1
			error("no such pet")
		end)
	end)
	assert(result == false and data.coins == 0 and data.new == nil and next(data.pets) == nil)
	world.task.spawn(function()
		result = server.saves.once(player, "b", function(d)
			d.coins += 5
			world.task.wait(1)
			d.coins += 5
		end)
	end)
	world.run(3)
	assert(result == false and data.coins == 0 and #server.problems == 0)
end

function tests.an_answer_that_got_lost_does_not_cost_the_record()
	local world = World.new()
	local one = game_of(world)
	world.store.failAfter = 1 -- the lock is written, but the call reports an error
	local player = one.join(7)
	world.run(3)
	one.saves.get(player).coins = 4
	world.store.failAfter = 1 -- the same when it is given back
	one.leave(player)
	world.run(3)
	assert(#one.problems == 0 and world.store.read("User_7").lock == nil)
	assert(world.store.read("User_7").data.coins == 4)
end

function tests.one_bad_value_is_found_and_named()
	local world = World.new()
	local server = game_of(world)
	local player = server.join(7)
	world.run(1)
	local module = server.load(SAVES)
	local cases = {
		{ { a = 0 / 0 }, "data.a is not a finite" },
		{ { a = { b = "\xff" } }, "data.a.b is not valid" },
		{ { a = print }, "data.a is a function" },
		{ { [5] = 1 }, "use text" },
		{ { 1, 2, name = "x" }, "mixes a list" },
	}
	for _, case in cases do
		local problem = module.problemIn(case[1])
		assert(problem and problem:find(case[2], 1, true), tostring(problem))
	end
	assert(module.problemIn({ a = { 1, 2, 3 }, b = { c = { d = "ação" } }, [`5`] = true }) == nil)
	server.saves.get(player).coins = 0 / 0
	local writes = world.store.writes
	assert(world.ask(server.saves.save, player) == false and world.store.writes == writes)
	assert(world.warnings[#world.warnings]:find("data.coins", 1, true))
end

function tests.a_closing_server_saves_everybody_in_time()
	local world = World.new()
	world.store.latency = 1.5
	local server = game_of(world)
	local players = {}
	for id = 1, 30 do
		players[id] = server.join(id)
	end
	world.run(2)
	for id, player in players do
		server.saves.get(player).coins = id
	end
	server.close()
	world.run(5)
	for id = 1, 30 do
		local record = world.store.read(`User_{id}`)
		assert(record.data.coins == id and record.lock == nil, `player {id}`)
	end
end

function tests.leaving_while_it_loads_gives_the_lock_back()
	local world = World.new()
	world.store.latency = 2
	local server = game_of(world)
	local player = server.join(7)
	world.run(1)
	server.leave(player)
	world.run(10)
	assert(world.store.read("User_7").lock == nil and #server.problems == 0)
end

function tests.it_saves_now_and_then_and_waits_for_the_data()
	local world = World.new()
	world.store.latency = 1
	local server = game_of(world)
	local player = server.join(7)
	local seen
	world.task.spawn(function()
		seen = server.saves.wait(player)
	end)
	world.run(2)
	assert(seen and seen == server.saves.get(player))
	local before = world.store.writes
	seen.coins = 3
	world.run(1200)
	local writes = world.store.writes - before
	assert(writes >= 9 and writes <= 11, `{writes} writes in 20 minutes`)
	assert(world.store.read("User_7").data.coins == 3)
end

return tests
