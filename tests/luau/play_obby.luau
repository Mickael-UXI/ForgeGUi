-- lune run tests/luau/play_obby.luau <folder of a generated obby>
local fs = require("@lune/fs")
local process = require("@lune/process")
local roblox = require("@lune/roblox")
local Play = require("./play")

local folder = process.args[1]
local place
for _, name in fs.readDir(folder) do
	if name:match("%.rbxlx$") then
		place = fs.readFile(folder .. "/" .. name)
	end
end
assert(place, "no place file in " .. folder)

local STAGES = 10
local UP = roblox.Vector3.new(0, 3, 0)

local function record(data)
	return { version = 1, done = {}, data = data }
end

local function progress(stage, coins)
	return record({
		stage = stage,
		paid = stage,
		coins = coins or 0,
		wins = 0,
		best = 0,
		trails = {},
		trail = "",
	})
end

local function checkpoint(session, number)
	return session.map.Places["Checkpoint" .. number].CFrame.Position + UP
end

local function root(player)
	return player.Character.HumanoidRootPart
end

local function near(player, position)
	return (root(player).CFrame.Position - position).Magnitude < 8
end

local function join(session, userId)
	local player = session.join(userId)
	session.run(2)
	return player
end

-- Walks over the checkpoints up to this one, staying long enough for each to count.
local function climb(session, player, from, to)
	for number = from, to do
		session.moveTo(player, checkpoint(session, number))
		session.run(4.5)
	end
end

local function tagged(session, tag, without)
	local found = {}
	for _, thing in session.map:GetDescendants() do
		if thing:HasTag(tag) and not (without and thing:HasTag(without)) then
			table.insert(found, thing)
		end
	end
	return found
end

local function partOf(thing)
	return if thing:IsA("BasePart") then thing else thing:FindFirstChildWhichIsA("BasePart", true)
end

local tests = {}

function tests.a_stage_pays_once_in_a_run_even_with_restarts()
	local session = Play.open(place)
	local player = join(session, 1)
	local remotes = session.dm:GetService("ReplicatedStorage").Remotes
	session.moveTo(player, checkpoint(session, 1))
	climb(session, player, 2, 2)
	assert(player:GetAttribute("Coins") == 15)
	local ran, done = remotes.Restart:InvokeServer()
	assert(ran and done and player:GetAttribute("Stage") == 1 and near(player, checkpoint(session, 1)))
	session.run(1)
	climb(session, player, 2, 2)
	assert(player:GetAttribute("Stage") == 2 and player:GetAttribute("Coins") == 15, "paid once")
	climb(session, player, 3, 3)
	assert(player:GetAttribute("Coins") == 30, "a new stage still pays")
	session.check()
end

function tests.checkpoints_count_only_in_order_and_after_the_time_a_stage_takes()
	local session = Play.open(place)
	local player = join(session, 1)
	assert(player:GetAttribute("Stage") == 1 and player:GetAttribute("Stages") == STAGES)
	assert(player:GetAttribute("Coins") == 0)
	session.moveTo(player, checkpoint(session, 1))
	session.run(2.5)
	session.moveTo(player, checkpoint(session, 3))
	session.run(4.5)
	assert(player:GetAttribute("Stage") == 1, "no stage is left out")
	session.moveTo(player, checkpoint(session, 2))
	session.run(0.3)
	assert(player:GetAttribute("Stage") == 2 and player:GetAttribute("Coins") == 15)
	session.moveTo(player, checkpoint(session, 3))
	session.run(0.3)
	assert(player:GetAttribute("Stage") == 2, "too soon after the last one")
	session.run(4.5)
	assert(player:GetAttribute("Stage") == 3 and player:GetAttribute("Coins") == 30)
	assert(player.leaderstats.Fase.Value == 3)
	session.check()
end

function tests.lava_and_falling_bring_back_to_the_checkpoint()
	local session = Play.open(place)
	local player = join(session, 1)
	session.moveTo(player, checkpoint(session, 1))
	climb(session, player, 2, 2)
	local lava = partOf(tagged(session, "Kill", "Spinner")[1])
	session.moveTo(player, lava.CFrame.Position + UP)
	session.touch(lava, player)
	assert(near(player, checkpoint(session, 2)), "lava brings back")
	local fall = session.map.Bounds.Fall
	session.moveTo(player, fall.CFrame.Position)
	session.run(0.3)
	assert(near(player, checkpoint(session, 2)), "who falls comes back")
	assert(player:GetAttribute("Stage") == 2)
	session.check()
end

function tests.the_goal_counts_from_the_last_stage_only_and_keeps_the_best_time()
	local session = Play.open(place)
	local player = join(session, 1)
	local goal = session.map.Places.Goal.CFrame.Position + UP
	session.moveTo(player, goal)
	session.run(1)
	assert(player:GetAttribute("Wins") == 0, "not without the way")
	session.moveTo(player, checkpoint(session, 1))
	climb(session, player, 2, STAGES)
	session.moveTo(player, goal)
	session.run(4.5)
	assert(player:GetAttribute("Wins") == 1)
	assert(player:GetAttribute("Coins") == 15 * (STAGES - 1) + 100)
	local best = player:GetAttribute("Best")
	assert(best > 20 and best < 60, `best {best}`)
	assert(player:GetAttribute("Stage") == 1, "the next run starts at the beginning")
	session.run(3)
	assert(player:GetAttribute("Wins") == 1, "standing at the goal wins nothing more")
	session.check()
end

function tests.the_stage_is_kept_and_a_run_that_was_left_does_not_count_for_the_best()
	local session = Play.open(place)
	local player = join(session, 1)
	session.moveTo(player, checkpoint(session, 1))
	climb(session, player, 2, 3)
	session.leave(player)
	session.close()
	local later = Play.open(place, { from = session, gap = 600 })
	local again = join(later, 1)
	assert(again:GetAttribute("Stage") == 3 and again:GetAttribute("Coins") == 30)
	assert(near(again, checkpoint(later, 3)), "back at the own checkpoint")
	climb(later, again, 4, STAGES)
	later.moveTo(again, later.map.Places.Goal.CFrame.Position + UP)
	later.run(4.5)
	assert(again:GetAttribute("Wins") == 1 and again:GetAttribute("Best") == 0)
	later.check()
end

function tests.a_dead_character_comes_back_at_the_checkpoint()
	local session = Play.open(place)
	local player = join(session, 1)
	session.moveTo(player, checkpoint(session, 1))
	climb(session, player, 2, 2)
	session.humanoid(player).Health = 0
	session.run(8)
	assert(near(player, checkpoint(session, 2)))
	session.check()
end

function tests.skipping_costs_coins_and_the_run_does_not_count()
	local session = Play.open(place)
	session.world.store.put("User_1", progress(8, 300))
	local player = join(session, 1)
	local remotes = session.dm:GetService("ReplicatedStorage").Remotes
	local ran, bought, why = remotes.Skip:InvokeServer()
	assert(ran and bought and player:GetAttribute("Stage") == 9 and player:GetAttribute("Coins") == 150, `{why}`)
	assert(near(player, checkpoint(session, 9)))
	session.run(2)
	ran, bought = remotes.Skip:InvokeServer()
	assert(ran and bought and player:GetAttribute("Coins") == 0)
	session.run(2)
	ran, bought, why = remotes.Skip:InvokeServer()
	assert(ran and not bought and why == "last", `{why}`)
	session.run(4.5)
	session.moveTo(player, session.map.Places.Goal.CFrame.Position + UP)
	session.run(0.3)
	assert(player:GetAttribute("Wins") == 1 and player:GetAttribute("Best") == 0)
	session.run(2)
	ran, bought, why = remotes.Skip:InvokeServer()
	assert(ran and bought == false and why == "money" and player:GetAttribute("Stage") == 1, `{why}`)
	session.check()
end

function tests.trails_are_bought_worn_and_checked_by_the_server()
	local session = Play.open(place)
	session.world.store.put("User_1", progress(1, 1000))
	local player = join(session, 1)
	local remotes = session.dm:GetService("ReplicatedStorage").Remotes
	local ran, bought = remotes.BuyTrail:InvokeServer("Sunset")
	assert(ran and bought and player:GetAttribute("Coins") == 800)
	session.run(1)
	assert(root(player):FindFirstChildOfClass("Trail"), "the trail that was just bought is worn")
	local why
	ran, bought, why = remotes.BuyTrail:InvokeServer("Sunset")
	assert(ran and not bought and why == "owned")
	session.run(1)
	ran, bought, why = remotes.BuyTrail:InvokeServer("Rainbow")
	assert(ran and not bought and why == "money" and player:GetAttribute("Coins") == 800)
	session.run(1)
	assert(remotes.EquipTrail:InvokeServer("") and not root(player):FindFirstChildOfClass("Trail"))
	session.run(1)
	ran, bought = remotes.EquipTrail:InvokeServer("Ocean")
	assert(ran and not bought, "not owned")
	session.run(1)
	assert(remotes.BuyTrail:InvokeServer(7) == false, "a number is not a trail")
	assert(remotes.BuyTrail:InvokeServer("Free") == false)
	session.run(1)
	remotes.EquipTrail:InvokeServer("Sunset")
	session.humanoid(player).Health = 0
	session.run(8)
	assert(root(player):FindFirstChildOfClass("Trail"), "worn again after a new character")
	session.check()
end

function tests.fake_panes_let_through_and_the_others_hold()
	local session = Play.open(place)
	local fake, real = 0, 0
	for _, thing in session.map.Stages:GetDescendants() do
		if thing:IsA("Model") and string.match(thing.Name, "^Pane") then
			local part = partOf(thing)
			if thing:HasTag("Fake") then
				fake += 1
				assert(not part.CanCollide, thing.Name)
			else
				real += 1
				assert(part.CanCollide, thing.Name)
			end
		end
	end
	assert(fake > 0 and fake == real, `{fake} fake, {real} real`)
	session.check()
end

function tests.platforms_slide_and_vanishing_plates_come_back()
	local session = Play.open(place)
	local player = join(session, 1)
	local mover = partOf(tagged(session, "Mover")[1])
	local seen = {}
	for _ = 1, 8 do
		session.run(0.45)
		table.insert(seen, mover.CFrame.Position)
	end
	local low, high = math.huge, -math.huge
	for _, position in seen do
		low, high = math.min(low, position.Z), math.max(high, position.Z)
	end
	assert(high - low > 5 and high - low <= 10.01, `slid {high - low}`)
	local plate = partOf(tagged(session, "Vanish")[1])
	session.touch(plate, player)
	assert(plate.CanCollide, "a moment to jump off")
	session.run(1.2)
	assert(not plate.CanCollide and plate.Transparency > 0.5)
	session.run(3.5)
	assert(plate.CanCollide and plate.Transparency < 0.5)
	session.check()
end

function tests.a_single_part_with_a_tag_moves_as_a_model_does()
	local session = Play.open(place)
	local lift = roblox.Instance.new("Part")
	lift.Name = "Lift"
	lift.CFrame = roblox.CFrame.new(0, 40, 0)
	lift:SetAttribute("MoveY", 4)
	lift:SetAttribute("Seconds", 2)
	lift:AddTag("Mover")
	lift.Parent = session.map
	join(session, 1)
	session.run(0.5)
	assert(math.abs(lift.CFrame.Position.Y - 40) > 1, `the lift is at {lift.CFrame.Position.Y}`)
	session.check()
end

function tests.a_turning_bar_sends_back_who_it_hits()
	local session = Play.open(place)
	local player = join(session, 1)
	session.moveTo(player, checkpoint(session, 1))
	climb(session, player, 2, 2)
	local bar = partOf(tagged(session, "Spinner")[1])
	local center = bar.CFrame.Position
	root(player).CFrame = roblox.CFrame.new(center + roblox.Vector3.new(9, 2, 0))
	local hit = session.until_(function()
		return near(player, checkpoint(session, 2))
	end, 4.5)
	assert(hit, "the bar came around")
	-- A client that keeps firing only sends itself back, and only so often.
	for _ = 1, 30 do
		session.dm:GetService("ReplicatedStorage").Remotes.Hit:FireServer()
	end
	session.run(1)
	assert(player:GetAttribute("Stage") == 2)
	session.check()
end

function tests.the_screen_shows_the_way_and_its_buttons_work()
	local session = Play.open(place)
	session.world.store.put("User_1", progress(1, 200))
	local player = join(session, 1)
	local screen = session.screen()
	assert(string.find(screen, "Fase 1/10", 1, true), screen)
	assert(session.button("Reiniciar") and session.button("Pular") and session.button("Trilhas"))
	session.press(session.button("Pular"))
	session.press(session.button("Sim"))
	session.run(0.5)
	assert(player:GetAttribute("Stage") == 2 and player:GetAttribute("Coins") == 50, session.screen())
	assert(string.find(session.screen(), "Fase 2/10", 1, true), session.screen())
	session.run(2)
	session.press(session.button("Pular"))
	session.run(0.3)
	assert(string.find(session.screen(), "Moedas insuficientes", 1, true), session.screen())
	session.press(session.button("Reiniciar"))
	session.press(session.button("Sim"))
	session.run(0.5)
	assert(player:GetAttribute("Stage") == 1 and near(player, checkpoint(session, 1)))
	session.press(session.button("Trilhas"))
	assert(session.button("Pôr do sol"), session.screen())
	session.check()
end

function tests.the_boards_rank_the_fastest_and_the_winners()
	local session = Play.open(place)
	local player = join(session, 1)
	session.moveTo(player, checkpoint(session, 1))
	climb(session, player, 2, STAGES)
	session.moveTo(player, session.map.Places.Goal.CFrame.Position + UP)
	session.run(12)
	local function read(board)
		local words = {}
		for _, label in board:GetDescendants() do
			if label:IsA("TextLabel") then
				table.insert(words, label.Text)
			end
		end
		return table.concat(words, " ")
	end
	local fastest = read(session.map.Square.Board1)
	local winners = read(session.map.Square.Board2)
	assert(string.find(fastest, player.Name .. "  0:", 1, true), fastest)
	assert(string.find(winners, player.Name .. "  1", 1, true), winners)
	session.check()
end

-- Ten hours of a player who finishes a run every four minutes and buys what they can.
function tests.ten_hours_of_play_buy_the_trails_but_not_in_the_first_hour()
	local session = Play.open(place)
	local shared = session.dm:GetService("ReplicatedStorage").Shared
	local Rules = session.require(shared.Rules)
	local Config = session.require(shared.Config)
	local data = Rules.newData()
	local trails = 0
	for _, trail in Config.TRAILS do
		trails += trail.price
	end
	local all
	for run = 1, 150 do
		for stage = 2, STAGES do
			Rules.reach(data, stage, STAGES)
		end
		assert(Rules.finish(data, 240, STAGES))
		for _, trail in Config.TRAILS do
			Rules.buyTrail(data, trail.id)
		end
		Rules.restart(data) -- restarting never pays a stage twice
		assert(data.stage == 1)
		local owned = 0
		for _ in data.trails do
			owned += 1
		end
		if owned == #Config.TRAILS and not all then
			all = run * 4
		end
	end
	print(`  in ten hours: {data.wins} wins, {data.coins} coins left, every trail after {all} minutes`)
	assert(all and all > 60 and all < 600, `every trail after {all} minutes`)
	assert(data.coins < 4 * trails, `{data.coins} coins left`)
	session.check()
end

-- Roblox's own buttons are at the top left: what the game puts at the top begins below them.
function tests.the_screen_leaves_the_top_to_the_buttons_of_roblox()
	local session = Play.open(place)
	session.join(1)
	session.run(2)
	local checked = 0
	for _, child in session.gui().Hud:GetChildren() do
		if child:IsA("GuiObject") and child.Visible and child.AnchorPoint.Y == 0 then
			assert(child.Position.Y.Offset >= 64, `{child.Name} begins at {child.Position.Y.Offset}`)
			checked += 1
		end
	end
	assert(checked > 0)
	session.check()
end

function tests.the_screen_says_that_it_is_loading_until_the_data_is_there()
	local session = Play.open(place)
	session.world.store.latency = 4
	session.join(1)
	session.run(2)
	assert(string.find(session.screen(), "Carregando", 1, true), session.screen())
	session.press(session.button("Pular"))
	assert(not session.button("Sim"), "nothing is asked before the data is there")
	session.run(4)
	assert(not string.find(session.screen(), "Carregando", 1, true), session.screen())
	assert(string.find(session.screen(), "Fase 1/10", 1, true), session.screen())
	session.check()
end

Play.suite(tests)
