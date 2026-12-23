--!strict
-- What each screen shows. Prices here are only drawn: the real ones come from MarketplaceService and from the server.
export type MenuItem = { id: string, icon: string, color: string, badge: string?, badgeColor: string?, wide: boolean? }
export type Slot = { icon: string, rarity: string }
export type Pack = { id: string, icon: string, color: string, robux: number, slots: { Slot }, best: boolean? }
export type Pass = { id: string, icon: string, color: string, robux: number }
export type Hero = { id: string, icon: string, color: string }
export type EventItem = { id: string, icon: string, color: string, robux: number, stock: number, total: number, off: number? }

return {
	menu = {
		{ id = "Store", icon = "Basket", color = "Gold", badge = "TOP!", badgeColor = "Red" },
		{ id = "Rewards", icon = "Gift", color = "Green" },
		{ id = "Daily", icon = "Calendar", color = "Red", badge = "!", badgeColor = "Red" },
		{ id = "Codes", icon = "Codes", color = "Blue" },
		{ id = "Pets", icon = "Paw", color = "Orange" },
		{ id = "Index", icon = "Book", color = "Purple", badge = "3", badgeColor = "Red" },
		{ id = "Wheel", icon = "Wheel", color = "Rainbow", wide = true },
	} :: { MenuItem },
	offers = {
		{ id = "Spins", icon = "Wheel", color = "Blue", robux = 49 },
		{ id = "Secret", icon = "Potion", color = "Purple", robux = 99 },
		{ id = "CashPack", icon = "Cash", color = "Green", robux = 149 },
	} :: { Pass },
	travel = {
		{ id = "Store", icon = "Basket", color = "Red" },
		{ id = "Spawn", icon = "Pin", color = "Green" },
		{ id = "Base", icon = "Egg", color = "Gold" },
	} :: { MenuItem },
	packs = {
		{ id = "Starter", icon = "Gift", color = "Blue", robux = 49, slots = { { icon = "Clover", rarity = "Uncommon" }, { icon = "Gem", rarity = "Uncommon" }, { icon = "Magnet", rarity = "Rare" } } },
		{ id = "Mega", icon = "Chest", color = "Purple", robux = 149, best = true, slots = { { icon = "Fire", rarity = "Rare" }, { icon = "StarBlue", rarity = "Rare" }, { icon = "Egg", rarity = "Epic" }, { icon = "Trophy", rarity = "Legendary" } } },
	} :: { Pack },
	passes = {
		{ id = "Vip", icon = "Crown", color = "Gold", robux = 249 },
		{ id = "DoubleCash", icon = "Cash", color = "Green", robux = 199 },
		{ id = "Lucky", icon = "Clover", color = "Pink", robux = 149 },
		{ id = "Auto", icon = "Magnet", color = "Blue", robux = 99 },
	} :: { Pass },
	currency = {
		{ id = "CashSmall", icon = "Coin", color = "Green", robux = 25 },
		{ id = "CashMedium", icon = "Cash", color = "Green", robux = 99 },
		{ id = "CashLarge", icon = "Chest", color = "Green", robux = 249 },
	} :: { Pass },
	heroes = {
		{ id = "Mapinguari", icon = "Mapinguari", color = "Green" },
		{ id = "TejuJagua", icon = "TejuJagua", color = "Orange" },
		{ id = "BoiBumba", icon = "BoiBumba", color = "Red" },
		{ id = "Onca", icon = "Onca", color = "Gold" },
		{ id = "Raizame", icon = "Raizame", color = "Green" },
		{ id = "Boitata", icon = "Boitata", color = "Blue" },
	} :: { Hero },
	event = {
		{ id = "Mapinguari", icon = "Mapinguari", color = "Green", robux = 540, stock = 212, total = 1000 },
		{ id = "Onca", icon = "Onca", color = "Gold", robux = 799, stock = 87, total = 500, off = 20 },
		{ id = "Boitata", icon = "Boitata", color = "Purple", robux = 1499, stock = 9, total = 100, off = 50 },
	} :: { EventItem },
	settings = {
		{ id = "Music", kind = "slider", start = 0.6 },
		{ id = "Effects", kind = "slider", start = 0.8 },
		{ id = "Shake", kind = "toggle", start = 1 },
		{ id = "Flashes", kind = "toggle", start = 1 },
		{ id = "Trades", kind = "toggle", start = 0 },
	} :: { { id: string, kind: string, start: number } },
	rarity = { Common = "#d0d6e4", Uncommon = "#6ef06a", Rare = "#5ab8ff", Epic = "#c98aff", Legendary = "#ffb52e", Mythic = "#ff5a7a" } :: { [string]: string },
}
