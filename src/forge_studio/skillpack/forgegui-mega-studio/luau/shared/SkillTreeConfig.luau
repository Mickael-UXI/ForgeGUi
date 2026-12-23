--!strict
-- Honeycomb of upgrades. q, r are hexagon coordinates (q to the right, r down-right). Neighbours touch, so no lines are needed.
export type Skill = { path: string, q: number, r: number, icon: string, parent: string?, max: number, base: number, growth: number, step: number }

local skills: { [string]: Skill } = {
	Claw = { path = "Fire", q = 0, r = -1, icon = "Fire", max = 20, base = 60, growth = 1.32, step = 5 },
	Breath = { path = "Fire", q = 0, r = -2, icon = "Fire", parent = "Claw", max = 15, base = 180, growth = 1.36, step = 4 },
	Fury = { path = "Fire", q = -1, r = -2, icon = "Star", parent = "Breath", max = 10, base = 700, growth = 1.45, step = 3 },
	Comet = { path = "Fire", q = 0, r = -3, icon = "Crown", parent = "Fury", max = 5, base = 4000, growth = 1.8, step = 10 },
	Coins = { path = "Wealth", q = 1, r = -1, icon = "Cash", max = 25, base = 50, growth = 1.28, step = 10 },
	Offline = { path = "Wealth", q = 2, r = -2, icon = "Chest", parent = "Coins", max = 15, base = 220, growth = 1.34, step = 6 },
	Magnet = { path = "Wealth", q = 2, r = -1, icon = "Magnet", parent = "Coins", max = 10, base = 300, growth = 1.4, step = 8 },
	Trophy = { path = "Wealth", q = 3, r = -2, icon = "Trophy", parent = "Offline", max = 10, base = 1200, growth = 1.5, step = 5 },
	Scales = { path = "Shell", q = 0, r = 1, icon = "Shield", max = 20, base = 60, growth = 1.32, step = 6 },
	Lockbox = { path = "Shell", q = 0, r = 2, icon = "Lock", parent = "Scales", max = 15, base = 200, growth = 1.36, step = 2 },
	Alarm = { path = "Shell", q = 1, r = 2, icon = "Clock", parent = "Lockbox", max = 10, base = 650, growth = 1.45, step = 3 },
	Guard = { path = "Shell", q = 0, r = 3, icon = "Paw", parent = "Alarm", max = 5, base = 3800, growth = 1.8, step = 1 },
	Hatch = { path = "Nest", q = -1, r = 1, icon = "Egg", max = 25, base = 50, growth = 1.28, step = 2 },
	Clover = { path = "Nest", q = -2, r = 2, icon = "Clover", parent = "Hatch", max = 15, base = 240, growth = 1.36, step = 3 },
	Slots = { path = "Nest", q = -2, r = 1, icon = "Backpack", parent = "Hatch", max = 5, base = 900, growth = 2.1, step = 1 },
	Shiny = { path = "Nest", q = -3, r = 2, icon = "GemRed", parent = "Clover", max = 10, base = 1500, growth = 1.5, step = 2 },
}

return {
	unlockAt = 5, -- level of the parent that opens the next cell
	hub = "Egg",
	paths = { Fire = "Red", Wealth = "Green", Shell = "Blue", Nest = "Purple" } :: { [string]: string },
	signs = { Fire = { q = -1.1, r = -2.95 }, Wealth = { q = 3.9, r = -3.0 }, Shell = { q = -1.35, r = 3.1 }, Nest = { q = -4.3, r = 3.05 } } :: { [string]: { q: number, r: number } },
	skills = skills,
}
