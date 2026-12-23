--!strict
-- The seven days. The server reads `id` and `amount`; the client only draws.
export type Reward = { id: string, amount: number, label: string, icon: string, color: string, wide: boolean? }

return {
	secondsPerDay = 86400,
	resetHour = 0, -- UTC hour in which a new day starts
	claimCooldown = 1, -- seconds between requests accepted from one player
	days = {
		{ id = "Cash", amount = 2500, label = "2.500", icon = "Cash", color = "Blue" },
		{ id = "Ticket", amount = 15, label = "15 tickets", icon = "Ticket", color = "Red" },
		{ id = "Cash", amount = 6000, label = "6.000", icon = "Cash", color = "Green" },
		{ id = "LuckPotion", amount = 1, label = "Poção", icon = "Potion", color = "Purple" },
		{ id = "Ticket", amount = 30, label = "30 tickets", icon = "Ticket", color = "Pink" },
		{ id = "Gem", amount = 2, label = "2 gemas", icon = "Gem", color = "Gold" },
		{ id = "LegendaryEgg", amount = 1, label = "Ovo lendário", icon = "Egg", color = "Orange", wide = true },
	} :: { Reward },
}
