--!strict
-- Every number of the game. Scripts have none.
local Types = require(script.Parent.Types)

local upgrades: { [string]: Types.Upgrade } = {
	Basket = { base = 15, growth = 1.12, perSecond = 1, most = 100 },
	Garden = { base = 220, growth = 1.13, perSecond = 9, most = 100 },
	Workshop = { base = 3_600, growth = 1.14, perSecond = 85, most = 100 },
}

return {
	upgrades = upgrades,
	order = { "Basket", "Garden", "Workshop" }, -- as the player sees them
	startCoins = 15, -- enough for the first Basket: something happens in the first seconds
	secondsBetweenPayments = 1,
	longestAway = 8 * 3600,
	buy = { most = 100, burst = 6, perSecond = 4 },
}
