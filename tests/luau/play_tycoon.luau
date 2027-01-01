-- lune run tests/luau/play_tycoon.luau <folder of a generated tycoon>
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

local function onPad(model)
	return model.Pad.CFrame.Position + roblox.Vector3.new(0, 3, 0)
end

local function record(data)
	return { version = 1, done = {}, data = data }
end

local function money(cash, bought, rebirths)
	return record({
		cash = cash,
		till = 0,
		bought = bought or 0,
		rebirths = rebirths or 0,
		earned = 0,
		seen = 0,
		upgrades = {},
	})
end

-- A player who joined and took the first free plot.
local function owner(session, userId)
	local player = session.join(userId)
	session.run(2)
	local plots = session.map.Plots
	for index = 1, #plots:GetChildren() do
		local plot = plots["Plot" .. index]
		local claim = plot:FindFirstChild("Claim")
		if claim then
			session.moveTo(player, onPad(claim))
			session.run(0.5)
			if player:GetAttribute("PlotId") == index then
				return player, plot
			end
		end
	end
	error("no plot was claimed")
end

local function billboard(model)
	local gui = model:FindFirstChildWhichIsA("BillboardGui", true)
	return gui and gui:FindFirstChildWhichIsA("TextLabel", true).Text or ""
end

local tests = {}

function tests.a_player_claims_a_plot_and_the_first_dropper_is_free()
	local session = Play.open(place)
	local player = session.join(1)
	session.run(2)
	local plot = session.map.Plots.Plot1
	assert(player:GetAttribute("PlotId") == 0)
	assert(not plot:FindFirstChild("Dropper1"), "machines are hidden until they are bought")
	assert(not plot:FindFirstChild("Pad1"), "a plot without an owner sells nothing")
	session.moveTo(player, onPad(plot.Claim))
	session.run(0.5)
	assert(player:GetAttribute("PlotId") == 1)
	assert(not plot:FindFirstChild("Claim"), "the plot is taken")
	assert(plot:FindFirstChild("Pad1") and not plot:FindFirstChild("Pad2"), "only the next pad")
	assert(string.find(billboard(plot.Pad1), "GRÁTIS", 1, true), billboard(plot.Pad1))
	session.moveTo(player, onPad(plot.Pad1))
	session.run(0.5)
	assert(player:GetAttribute("Bought") == 1 and plot:FindFirstChild("Dropper1"))
	assert(not plot:FindFirstChild("Pad1") and plot:FindFirstChild("Pad2"))
	assert(string.find(billboard(plot.Pad2), "$ 50", 1, true), billboard(plot.Pad2))
	session.run(30)
	local till = player:GetAttribute("Till")
	assert(till >= 57 and till <= 63, `till {till}`)
	assert(string.find(plot.Till:FindFirstChildWhichIsA("TextLabel", true).Text, "$", 1, true))
	session.moveTo(player, onPad(plot.Cash))
	session.run(0.5)
	assert(player:GetAttribute("Cash") >= 57 and player:GetAttribute("Till") < 3)
	assert(player.leaderstats.Dinheiro.Value == tostring(math.floor(player:GetAttribute("Cash"))))
	local sign = plot.Sign:FindFirstChildWhichIsA("TextLabel", true).Text
	assert(string.find(sign, player.Name, 1, true), sign)
	session.check()
end

function tests.the_server_checks_money_and_order()
	local session = Play.open(place)
	local player, plot = owner(session, 1)
	session.moveTo(player, onPad(plot.Pad1))
	local pad2 = plot.Pad2
	session.moveTo(player, onPad(pad2))
	session.run(1)
	assert(player:GetAttribute("Bought") == 1, "no money for the second machine")
	session.world.store.put("User_2", money(10_000))
	local rich, other = owner(session, 2)
	assert(other ~= plot)
	-- The pads of somebody else and pads that are not offered yet do nothing.
	session.moveTo(rich, onPad(pad2))
	session.run(1)
	assert(rich:GetAttribute("Bought") == 0 and player:GetAttribute("Bought") == 1)
	assert(not other:FindFirstChild("Pad2"), "the second pad waits for the first machine")
	session.moveTo(rich, onPad(other.Pad1))
	session.moveTo(rich, onPad(other.Pad2))
	assert(rich:GetAttribute("Bought") == 2 and rich:GetAttribute("Cash") == 9950, `{rich:GetAttribute("Cash")}`)
	session.check()
end

function tests.leaving_frees_the_plot_for_the_next()
	local session = Play.open(place)
	local first, plot = owner(session, 1)
	session.moveTo(first, onPad(plot.Pad1))
	session.leave(first)
	session.run(1)
	assert(plot:FindFirstChild("Claim") and not plot:FindFirstChild("Dropper1") and not plot:FindFirstChild("Pad2"))
	local second = session.join(2)
	session.run(2)
	session.moveTo(second, onPad(plot.Claim))
	session.run(0.5)
	assert(second:GetAttribute("PlotId") == 1)
	session.check()
end

function tests.a_whole_factory_and_then_a_rebirth()
	local session = Play.open(place)
	local player, plot = owner(session, 1)
	local started = session.world.now
	local total = player:GetAttribute("Total")
	assert(total == 8, `{total} machines`)
	for order = 1, total do
		assert(session.until_(function()
			return plot:FindFirstChild("Pad" .. order) ~= nil
		end, 5), `pad {order} never came`)
		local pad = plot:FindFirstChild("Pad" .. order)
		local where = onPad(pad)
		while player:GetAttribute("Bought") < order do
			assert(session.world.now - started < 3600, `stuck at machine {order}`)
			session.moveTo(player, onPad(plot.Cash))
			session.run(5, 1)
			session.moveTo(player, where)
		end
	end
	local minutes = (session.world.now - started) / 60
	print(`  a greedy player owns every machine after {string.format("%.1f", minutes)} minutes`)
	assert(minutes > 5 and minutes < 40, `{minutes} minutes`)
	session.check()

	-- The window asks before it starts over.
	local open = session.button("Renascer")
	assert(open, session.screen())
	session.press(open)
	local yes = session.button("Sim")
	assert(yes, session.screen())
	session.press(yes)
	session.run(1)
	assert(player:GetAttribute("Rebirths") == 1, session.screen())
	assert(player:GetAttribute("Bought") == 0 and player:GetAttribute("Cash") == 0 and player:GetAttribute("Till") < 3)
	assert(not plot:FindFirstChild("Dropper1") and plot:FindFirstChild("Pad1"))
	assert(player.leaderstats.Renascimentos.Value == 1)
	session.moveTo(player, onPad(plot.Pad1))
	assert(player:GetAttribute("PerSecond") == 3, `{player:GetAttribute("PerSecond")} a second after a rebirth`)
	assert(string.find(billboard(plot.Pad2), "$ 75", 1, true), "dearer after a rebirth: " .. billboard(plot.Pad2))
	session.check()
end

function tests.a_rebirth_needs_every_machine()
	local session = Play.open(place)
	local player = owner(session, 1)
	local remote = session.dm.ReplicatedStorage.Remotes.Rebirth
	local ran, done, why = remote:InvokeServer()
	assert(ran == true and done == false and why == "not yet", `{ran} {done} {why}`)
	assert(player:GetAttribute("Rebirths") == 0)
	session.check()
end

function tests.the_shop_sells_upgrades()
	local session = Play.open(place)
	session.world.store.put("User_1", money(100_000))
	local player, plot = owner(session, 1)
	session.moveTo(player, onPad(plot.Pad1))
	local before = player:GetAttribute("PerSecond")
	local open = session.button("Loja")
	assert(open, session.screen())
	session.press(open)
	local buy = session.button("$ 500")
	assert(buy, session.screen())
	session.press(buy)
	session.run(1)
	assert(player:GetAttribute("Boost") == 1 and player:GetAttribute("Cash") == 99_500)
	assert(math.abs(player:GetAttribute("PerSecond") - before * 1.1) < 1e-6)
	assert(session.button("$ 2K"), "the next level costs more: " .. session.screen())
	local remote = session.dm.ReplicatedStorage.Remotes.BuyUpgrade
	session.run(5)
	local ran, bought = remote:InvokeServer("Speed")
	assert(ran == true and bought == true)
	assert(session.humanoid(player).WalkSpeed == 18, `{session.humanoid(player).WalkSpeed}`)
	session.run(5)
	assert(select(2, remote:InvokeServer("AutoCollect")) == true)
	local cash = player:GetAttribute("Cash")
	session.run(12)
	assert(player:GetAttribute("Cash") > cash, "the till is collected by itself")
	assert(player:GetAttribute("Till") <= player:GetAttribute("PerSecond") * 6)
	session.run(5)
	local _, again, why = remote:InvokeServer("AutoCollect")
	assert(again == false and why == "most")
	assert(session.button("Máximo"), session.screen())
	session.check()
end

function tests.what_a_client_makes_up_changes_nothing()
	local session = Play.open(place)
	session.world.store.put("User_1", money(100))
	local player = owner(session, 1)
	local remote = session.dm.ReplicatedStorage.Remotes.BuyUpgrade
	for _, call in { { "Money" }, { -1 }, { 0 / 0 }, { {} }, {}, { "Boost", 5 }, { "Boost", "free" } } do
		session.run(1)
		assert(select("#", remote:InvokeServer(table.unpack(call))) == 1, "refused without a result")
	end
	session.run(5)
	for _ = 1, 50 do
		remote:InvokeServer("Boost")
	end
	assert(player:GetAttribute("Boost") == 0 and player:GetAttribute("Cash") == 100, "too expensive")
	session.check()
end

function tests.the_factory_is_saved_and_earns_while_away()
	local session = Play.open(place)
	session.world.store.put("User_1", money(10_000))
	local player, plot = owner(session, 1)
	for order = 1, 3 do
		session.moveTo(player, onPad(plot["Pad" .. order]))
	end
	assert(player:GetAttribute("Bought") == 3)
	local perSecond = player:GetAttribute("PerSecond")
	session.close()

	session.check()

	local later = Play.open(place, { from = session, gap = 3600 })
	local back, again = owner(later, 1)
	assert(back:GetAttribute("Bought") == 3 and back:GetAttribute("Cash") > 0)
	assert(again:FindFirstChild("Dropper1") and again:FindFirstChild("Vault1") and again:FindFirstChild("Pad4"))
	local expected = 3600 * perSecond / 2 -- half speed while away
	local till = back:GetAttribute("Till")
	assert(till >= expected * 0.99 and till <= expected + perSecond * 40, `till {till}, expected {expected}`)
	assert(string.find(later.screen(), "fora", 1, true), later.screen())
	later.close()
	later.check()

	-- A long absence is capped: two hours, and two more with the first vault.
	local much = Play.open(place, { from = later, gap = 30 * 24 * 3600 })
	local rested = owner(much, 1)
	local capped = 4 * 3600 * perSecond / 2 + till
	assert(rested:GetAttribute("Till") <= capped + perSecond * 40, `{rested:GetAttribute("Till")} over {capped}`)
	much.check()
end

-- Ten hours of a player who never rests, with the rules of the game and nothing else.
function tests.ten_hours_of_play_do_not_run_away()
	local session = Play.open(place)
	local shared = session.dm:GetService("ReplicatedStorage").Shared
	local Rules = session.require(shared.Rules)
	local Config = session.require(shared.Config)
	local plot = roblox.deserializePlace(place):GetService("Workspace").Map.Plots.Plot1
	local kinds = {}
	for _, child in plot:GetChildren() do
		local order = child:GetAttribute("Order")
		if order and child:HasTag("Machine") then
			kinds[order] = child:GetAttribute("Kind")
		end
	end
	assert(#kinds == 8)

	local data = Rules.newData()
	local function shop(limit)
		for _, upgrade in Config.UPGRADES do
			local price = Rules.upgradePrice(upgrade.id, Rules.level(data, upgrade.id))
			if price and price <= limit then
				Rules.upgrade(data, upgrade.id)
			end
		end
	end
	local first
	for second = 1, 36_000 do
		Rules.earn(data, Rules.income(kinds, data))
		Rules.collect(data)
		shop(Rules.price(data.bought + 1, data.rebirths) / 4) -- a cheap upgrade goes first
		while Rules.buy(data, #kinds) do
		end
		if Rules.canRebirth(data, #kinds) then
			shop(data.cash)
			Rules.rebirth(data, #kinds)
			first = first or second
		end
	end
	local speed = Rules.income(kinds, { cash = 0, till = 0, bought = 8, rebirths = data.rebirths, earned = 0, seen = 0, upgrades = data.upgrades })
	print(`  in ten hours: {data.rebirths} rebirths, {math.floor(speed)} a second with all machines, first at {first // 60} minutes`)
	assert(first > 600 and first < 2400, `first rebirth after {first} seconds`)
	assert(data.rebirths >= 10 and data.rebirths <= 100, `{data.rebirths} rebirths`)
	assert(speed < 50_000, `{speed} a second`)
	session.check()
end

function tests.a_board_names_the_best_of_the_server()
	local session = Play.open(place)
	session.world.store.put("User_1", money(10_000))
	local player, plot = owner(session, 1)
	session.moveTo(player, onPad(plot.Pad1))
	session.run(30)
	session.moveTo(player, onPad(plot.Cash))
	session.run(6)
	local board = session.map.Square.Board1:FindFirstChildWhichIsA("SurfaceGui", true)
	assert(board, "no list on the board")
	local words = {}
	for _, label in board:GetDescendants() do
		if label:IsA("TextLabel") then
			table.insert(words, label.Text)
		end
	end
	assert(string.find(table.concat(words, " "), player.Name, 1, true), table.concat(words, " "))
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
	session.press(session.button("Renascer"))
	assert(not session.button("Sim"), "nothing is asked before the data is there")
	session.run(4)
	assert(not string.find(session.screen(), "Carregando", 1, true), session.screen())
	assert(string.find(session.screen(), "$ 0", 1, true), session.screen())
	session.check()
end

Play.suite(tests)
