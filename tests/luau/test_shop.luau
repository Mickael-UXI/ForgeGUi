local World = require("./world")
local PACK = "src/forge_studio/skillpack/"
local SAVES = PACK .. "forge-roblox-saves/assets/luau/server/Saves.luau"
local SHOP = PACK .. "forge-roblox-shop/assets/luau/server/Shop.luau"

local function game_of(world)
	local server = world.server()
	server.market = { asked = 0, owned = {} }
	server.policy = { ArePaidRandomItemsRestricted = false, IsPaidItemTradingAllowed = true }
	local market = server.market
	server.services.MarketplaceService = {
		PromptGamePassPurchaseFinished = { Connect = function(_, handler) market.closed = handler end },
		UserOwnsGamePassAsync = function(_, _, pass)
			market.asked += 1
			if market.down then
				error("no answer")
			end
			return market.owned[pass] ~= nil
		end,
		GetPassOwnershipAsync = function(_, _, pass)
			if market.down then
				error("no answer")
			end
			return { Owned = market.owned[pass] == "paid" }
		end,
	}
	server.services.PolicyService = {
		GetPolicyInfoForPlayerAsync = function()
			return server.policy or error("no answer")
		end,
	}
	server.globals.Enum = { ProductPurchaseDecision = { PurchaseGranted = "given", NotProcessedYet = "not yet" } }
	server.saves = server.load(SAVES).new({
		store = world.store,
		template = function() return { coins = 0 } end,
		steps = {},
		onProblem = function() end,
	})
	server.effects = 0
	server.shop = server.load(SHOP).new({
		saves = server.saves,
		products = {
			[11] = function(data) data.coins += 500 end,
			[12] = function() error("a mistake in the product") end,
		},
		onGranted = function()
			server.effects += 1
			error("a mistake in the effect")
		end,
	})
	function server.receive(purchase, player, product)
		return server.services.MarketplaceService.ProcessReceipt({
			PurchaseId = purchase, PlayerId = player, ProductId = product,
		})
	end
	return server
end

local tests = {}

function tests.a_receipt_gives_one_time_and_only_when_it_is_saved()
	local world = World.new()
	local server = game_of(world)
	local player = server.join(7)
	assert(world.ask(server.receive, "p1", 7, 11) == "given") -- comes while the data is still loading
	assert(world.ask(server.receive, "p1", 7, 11) == "given")
	assert(server.saves.get(player).coins == 500 and world.store.read("User_7").data.coins == 500)
	assert(server.effects >= 1)
	world.store.failBefore = 5
	assert(world.ask(server.receive, "p2", 7, 11) == "not yet")
	assert(world.ask(server.receive, "p2", 7, 11) == "given")
	assert(server.saves.get(player).coins == 1000)
end

function tests.what_cannot_be_given_stays_open()
	local world = World.new()
	local server = game_of(world)
	assert(world.ask(server.receive, "p1", 7, 11) == "not yet", "the player is not here")
	server.join(7)
	assert(world.ask(server.receive, "p1", 7, 99) == "not yet", "an unknown product")
	assert(world.ask(server.receive, "p1", 7, 12) == "not yet", "a product with a mistake")
	assert(world.store.read("User_7").data.coins == 0)
end

function tests.a_receipt_on_two_servers_at_once_gives_one_time()
	local world = World.new()
	local one, two = game_of(world), game_of(world)
	local first = one.join(7)
	world.run(1)
	world.store.latency = 1
	local answers = {}
	world.task.spawn(function() answers[1] = one.receive("p1", 7, 11) end)
	two.join(7) -- the player hops while the first server is still saving
	world.task.spawn(function() answers[2] = two.receive("p1", 7, 11) end)
	world.run(0.5)
	one.leave(first)
	world.run(30)
	assert(answers[1] == "given" and answers[2] == "given")
	assert(world.store.read("User_7").data.coins == 500)
end

function tests.a_pass_counts_at_once_and_a_trial_is_no_purchase()
	local world = World.new()
	local server = game_of(world)
	local player = server.join(7)
	assert(server.shop.hasPass(player, 3) == false)
	for _ = 1, 20 do
		server.shop.hasPass(player, 3)
	end
	assert(server.market.asked == 1, "it does not ask Roblox each time")
	server.market.owned[3] = "trial"
	server.market.closed(player, 3, true)
	assert(server.shop.hasPass(player, 3) == true and server.shop.boughtPass(player, 3) == false)
	server.market.owned[3] = nil -- the trial is over, and nobody tells us
	world.run(61)
	assert(server.shop.hasPass(player, 3) == false)
	server.market.owned[3] = "paid"
	world.run(61)
	assert(server.shop.hasPass(player, 3) and server.shop.boughtPass(player, 3))
	server.market.down = true
	world.run(61)
	assert(server.shop.hasPass(player, 3) == true, "a perk does not vanish because Roblox is down")
	assert(server.shop.boughtPass(player, 3) == false)
end

function tests.without_an_answer_random_items_are_not_sold()
	local world = World.new()
	local server = game_of(world)
	local player = server.join(7)
	server.policy = nil
	assert(server.shop.mayBuyRandom(player) == false and server.shop.mayTradePaid(player) == false)
	server.policy = { ArePaidRandomItemsRestricted = true, IsPaidItemTradingAllowed = true }
	assert(server.shop.mayBuyRandom(player) == false and server.shop.mayTradePaid(player) == true)
	local other = server.join(8)
	server.policy = { ArePaidRandomItemsRestricted = false, IsPaidItemTradingAllowed = false }
	assert(server.shop.mayBuyRandom(other) == true and server.shop.mayTradePaid(other) == false)
end

return tests
