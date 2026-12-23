-- The starting project of forge-roblox-scripts, put together with the kits that it needs.
local roblox = require("@lune/roblox")
local World = require("./world")
local PACK = "src/forge_studio/skillpack/"
local PROJECT = PACK .. "forge-roblox-scripts/assets/project/src/"

local names = setmetatable({}, {
	__index = function(_, name)
		return name
	end,
})

local function shared_of(server)
	server.services.ReplicatedStorage = { Shared = names }
	local modules = {}
	modules.Types = server.load(PROJECT .. "shared/Types.luau")
	modules.Texts = server.load(PROJECT .. "shared/Texts.luau")
	modules.Config = server.load(PROJECT .. "shared/Config.luau", modules)
	modules.Economy = server.load(PACK .. "forge-game-economy/assets/luau/shared/Economy.luau")
	return modules
end

local function game_of(world)
	local server = world.server()
	local modules = shared_of(server)
	server.services.DataStoreService = { GetDataStore = function() return world.store end }
	server.views = {}
	modules.Remotes = {
		Buy = { Name = "Buy" },
		View = { Name = "View", FireClient = function(_, player, view)
			server.views[player] = { coins = view.coins, perSecond = view.perSecond, owned = table.clone(view.owned) }
		end },
	}
	modules.Guard = server.load(PACK .. "forge-roblox-remotes/assets/luau/server/Guard.luau")
	modules.Saves = server.load(PACK .. "forge-roblox-saves/assets/luau/server/Saves.luau")
	modules.Production = server.load(PROJECT .. "server/Production.luau", modules)
	world.task.spawn(server.compile(PROJECT .. "server/Main.server.luau", modules))
	function server.buy(player, ...)
		return world.ask(modules.Remotes.Buy.OnServerInvoke, player, ...)
	end
	return server, modules
end

local tests = {}

function tests.a_player_buys_in_the_first_seconds_and_earns()
	local world = World.new()
	local server = game_of(world)
	world.run(0.1)
	local player = server.join(7)
	world.run(2)
	assert(server.views[player].coins == 15 and server.views[player].perSecond == 0)
	local ran, bought = server.buy(player, "Basket", 1)
	assert(ran == true and bought == true and server.views[player].coins == 0)
	world.run(20)
	local coins = server.views[player].coins
	assert(coins >= 18 and coins <= 21, `{coins}`)
	local _, second, why = server.buy(player, "Workshop", 1)
	assert(second == false and why == "too expensive")
	assert(#world.errors == 0, world.errors[1])
end

function tests.what_a_client_makes_up_changes_nothing()
	local world = World.new()
	local server = game_of(world)
	world.run(0.1)
	local player = server.join(7)
	world.run(2)
	for _, call in { { "Basket", -5 }, { "Basket", 0 / 0 }, { "Basket", 1.5 }, { "Basket" }, { "Castle", 1 },
		{ {}, 1 }, { "Basket", 1, "free" }, { "Basket", 1e9 }, {} } do
		assert(select("#", server.buy(player, table.unpack(call))) == 1, "it was refused")
		world.run(1)
	end
	assert(server.views[player].coins == 15 and next(server.views[player].owned) == nil)
	for _ = 1, 200 do
		server.buy(player, "Basket", 1)
	end
	assert(server.views[player].coins >= 0 and server.views[player].owned.Basket == 1)
	assert(#world.errors == 0, world.errors[1])
end

function tests.who_comes_back_gets_what_was_made_meanwhile()
	local world = World.new()
	local server, modules = game_of(world)
	world.run(0.1)
	local player = server.join(7)
	world.run(2)
	server.buy(player, "Basket", 1)
	server.leave(player)
	world.run(3600)
	local other = game_of(world)
	world.run(0.1)
	local again = other.join(7)
	world.run(2)
	local coins = other.views[again].coins
	assert(coins >= 3590 and coins <= 3610, `{coins}`)
	other.leave(again)
	world.run(10)
	local record = world.store.read("User_7")
	record.data.paidAt -= 30 * 24 * 3600 -- a month, without waiting for it
	record.data.coins = 0
	world.store.put("User_7", record)
	local late = other.join(7)
	world.run(2)
	assert(math.abs(other.views[late].coins - modules.Config.longestAway) < 5, `{other.views[late].coins}`)
	assert(#world.errors == 0, world.errors[1])
end

function tests.every_problem_and_refusal_has_words()
	local server = World.new().server()
	local modules = shared_of(server)
	for _, problem in { "locked", "broken", "newer", "offline", "lost" } do
		assert(modules.Texts.kicked[problem], problem)
	end
	local count = 0
	for name in modules.Config.upgrades do
		count += 1
		assert(modules.Texts.names[name] and table.find(modules.Config.order, name), name)
	end
	assert(count == #modules.Config.order)
	for _, why in { "too expensive", "sold out", "not loaded", "no answer" } do
		assert(modules.Texts.refused[why], why)
	end
end

function tests.a_cleaner_ends_everything_and_goes_on_after_a_mistake()
	local world = World.new()
	local server = world.server()
	local cleaner = server.load(PROJECT .. "shared/Cleaner.luau").new()
	local ended = {}
	local ticks = 0
	cleaner.add({ Disconnect = function() table.insert(ended, "connection") end })
	cleaner.add({ ClassName = "Part", Destroy = function() table.insert(ended, "part") end })
	cleaner.add(function() error("a mistake") end)
	cleaner.add(world.task.spawn(function()
		while true do
			world.task.wait(1)
			ticks += 1
		end
	end))
	cleaner.add(function() table.insert(ended, "work") end)
	world.run(3.5)
	cleaner.clean()
	cleaner.clean()
	world.run(5)
	assert(ticks == 3 and table.concat(ended, " ") == "work part connection", table.concat(ended, " "))
	assert(#world.warnings == 1)
end

-- The window of the client, with real instances. Lune has no events, so they are put in here.
local pressed = {}
roblox.implementProperty("GuiButton", "Activated", function(button)
	return { Connect = function(_, handler)
		table.insert(pressed, { button = button, press = handler })
	end }
end)

function tests.the_client_shows_what_the_server_says_and_asks()
	local world = World.new()
	local server = world.server()
	local modules = shared_of(server)
	pressed = {}
	local screen = roblox.Instance.new("Folder")
	local shared = { WaitForChild = function(_, name) return name end }
	server.services.ReplicatedStorage = { Shared = shared, WaitForChild = function() return shared end }
	server.services.Players = { LocalPlayer = { WaitForChild = function() return screen end } }
	local told
	local asked = {}
	local answer = { true, false, "too expensive" }
	modules.Remotes = {
		View = { OnClientEvent = { Connect = function(_, handler) told = handler end } },
		Buy = { InvokeServer = function(_, ...)
			table.insert(asked, table.concat({ ... }, " "))
			world.task.wait(1)
			return table.unpack(answer)
		end },
	}
	for _, name in { "Instance", "Enum", "UDim", "UDim2", "Vector2", "Color3", "Font" } do
		server.globals[name] = roblox[name]
	end
	server.load(PROJECT .. "client/Main.client.luau", modules)
	local list = screen:FindFirstChild("Main"):FindFirstChildOfClass("Frame")
	local label = list:FindFirstChildOfClass("TextLabel")
	assert(label.Text == "Loading..." and #pressed == 3 and pressed[1].button.Interactable == false)
	told({ coins = 1234, perSecond = 9, owned = { Garden = 1 } })
	assert(label.Text == "1.23K coins, +9 a second", label.Text)
	assert(pressed[2].button.Text == "Garden 1   248", pressed[2].button.Text)
	assert(pressed[2].button.TextTransparency == 0 and pressed[3].button.TextTransparency == 0.5)
	world.task.spawn(pressed[3].press)
	world.task.spawn(pressed[3].press) -- twice in a row asks one time
	world.run(1.5)
	assert(#asked == 1 and asked[1] == "Workshop 1" and label.Text == "Not enough coins yet", label.Text)
	world.run(3)
	told({ coins = 5, perSecond = 9, owned = {} })
	assert(label.Text == "5 coins, +9 a second")
	answer = { false } -- refused by the guard
	world.task.spawn(pressed[1].press)
	world.run(1.5)
	assert(label.Text == modules.Texts.refused["no answer"], label.Text)
	assert(#world.errors == 0, world.errors[1])
end

return tests
