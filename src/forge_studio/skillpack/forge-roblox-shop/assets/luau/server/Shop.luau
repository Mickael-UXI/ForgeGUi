--!strict
--[[
	Shop: gives what was paid for with Robux, one time each, and never forgets it.

		local shop = Shop.new({
			saves = saves, -- from the skill forge-roblox-saves
			products = {
				[Products.CoinsSmall] = function(data) data.coins += 500 end,
			},
		})

	Only the receipt gives something. The window that the player sees closing (PromptProductPurchaseFinished)
	is no proof of a purchase, and people can also buy outside of the game.
]]
local MarketplaceService = game:GetService("MarketplaceService")
local Players = game:GetService("Players")
local PolicyService = game:GetService("PolicyService")

local Shop = {}

-- What the shop needs from the save module.
export type Store<T> = {
	wait: (player: Player) -> T?,
	once: (player: Player, id: string, change: (data: T) -> ()) -> boolean,
}

export type Settings<T> = {
	saves: Store<T>,
	-- What each product changes in the data of the player. It only changes the table, and does not wait.
	products: { [number]: (data: T) -> () },
	-- After it was given and saved: play the effect, tell the client.
	onGranted: ((player: Player, productId: number) -> ())?,
}

export type Shop = {
	hasPass: (player: Player, passId: number) -> boolean,
	boughtPass: (player: Player, passId: number) -> boolean,
	mayBuyRandom: (player: Player) -> boolean,
	mayTradePaid: (player: Player) -> boolean,
}

type Receipt = { PurchaseId: string, PlayerId: number, ProductId: number }

local ASK_AGAIN = 60 -- seconds; a pass can be bought outside of the game, and nobody tells us when a trial ends

function Shop.new<T>(settings: Settings<T>): Shop
	local given = Enum.ProductPurchaseDecision.PurchaseGranted
	local notYet = Enum.ProductPurchaseDecision.NotProcessedYet
	local passes: { [Player]: { [number]: { has: boolean, at: number } } } = {}
	local policies: { [Player]: { [string]: unknown } } = {}

	-- Roblox calls this for each open purchase: after buying, and again when the player joins, until we
	-- say that it was given. It can come twice, also on two servers at the same time.
	MarketplaceService.ProcessReceipt = function(receipt: Receipt)
		local product = settings.products[receipt.ProductId]
		if not product then
			warn(`Shop: nobody knows what product {receipt.ProductId} gives; purchase {receipt.PurchaseId} stays open`)
			return notYet
		end
		local player = Players:GetPlayerByUserId(receipt.PlayerId)
		if not player or settings.saves.wait(player) == nil then
			return notYet -- not loaded: Roblox asks again when they join the next time
		end
		if not settings.saves.once(player, `buy_{receipt.PurchaseId}`, product) then
			return notYet
		end
		local onGranted = settings.onGranted
		if onGranted then
			task.spawn(onGranted, player, receipt.ProductId) -- an error in an effect must not cost the answer
		end
		return given
	end

	local function remember(player: Player, passId: number, has: boolean)
		local known = passes[player]
		if known then
			known[passId] = { has = has, at = os.clock() }
		end
	end

	local function join(player: Player)
		passes[player] = {}
	end
	Players.PlayerAdded:Connect(join)
	for _, player in Players:GetPlayers() do
		join(player)
	end
	Players.PlayerRemoving:Connect(function(player)
		passes[player] = nil
		policies[player] = nil
	end)
	MarketplaceService.PromptGamePassPurchaseFinished:Connect(function(player, passId, success)
		if success then
			remember(player, passId, true) -- the perk starts now, not after they join again
		end
	end)

	local shop = {} :: Shop

	-- For perks that last as long as the pass does. Also true while a free trial runs.
	function shop.hasPass(player, passId)
		local known = passes[player]
		local answer = known and known[passId]
		if answer and os.clock() - answer.at < ASK_AGAIN then
			return answer.has
		end
		local ok, has = pcall(function(): boolean
			return MarketplaceService:UserOwnsGamePassAsync(player.UserId, passId)
		end)
		if not ok then
			return answer ~= nil and answer.has -- no answer: what we knew before still counts
		end
		remember(player, passId, has)
		return has
	end

	-- For what stays forever, such as coins or a pet: only true when it was paid, not in a trial.
	-- Give it with `saves.once(player, "pass_" .. passId, ...)`.
	function shop.boughtPass(player, passId)
		local ok, ownership = pcall(function(): { [string]: unknown }
			return MarketplaceService:GetPassOwnershipAsync(player, passId)
		end)
		return ok and ownership.Owned == true
	end

	local function policy(player: Player, field: string): unknown
		if not policies[player] then
			local ok, answer = pcall(function(): { [string]: unknown }
				return PolicyService:GetPolicyInfoForPlayerAsync(player)
			end)
			if not ok then
				return nil
			end
			if player.Parent then
				policies[player] = answer
			end
			return answer[field]
		end
		return policies[player][field]
	end

	-- May this player buy eggs, spins, luck and so on with Robux, or with coins that Robux can buy?
	-- Without an answer it is no: then offer the same thing for a fixed price, or a way to earn it.
	function shop.mayBuyRandom(player)
		return policy(player, "ArePaidRandomItemsRestricted") == false
	end

	function shop.mayTradePaid(player)
		return policy(player, "IsPaidItemTradingAllowed") == true
	end

	return shop
end

return Shop
