--!strict
-- Every look lives here: palettes, circle designs and ability numbers. New spell = new data.
export type Palette = { core: Color3, main: Color3, deep: Color3, dark: Color3 }
export type Layer = {
	kind: string,            -- ring | ticks | polygon | star | runes | nodes | petals | dash
	r: number,               -- radius, 0..1 of the circle
	color: string?,          -- core | main | deep (default main)
	width: number?,          -- line width on a 1000 px canvas
	count: number?,
	size: number?,
	step: number?,           -- star: connect every n-th point
	spin: number?,           -- degrees per second, sign = direction
	delay: number?,          -- 0..1 of the opening
}

local function rgb(hex: string): Color3
	return Color3.fromHex(hex)
end

local palettes: { [string]: Palette } = {
	-- core is almost white: light looks hot because its centre loses colour, not because it is saturated.
	arcano = { core = rgb("#F4EDFF"), main = rgb("#A66BFF"), deep = rgb("#5A1FD6"), dark = rgb("#12061F") },
	fogo = { core = rgb("#FFF6D6"), main = rgb("#FF8A24"), deep = rgb("#E02A0C"), dark = rgb("#1C0603") },
	gelo = { core = rgb("#F1FDFF"), main = rgb("#5FD8FF"), deep = rgb("#1E78E6"), dark = rgb("#04121F") },
	sagrado = { core = rgb("#FFFDF0"), main = rgb("#FFD76A"), deep = rgb("#E08A12"), dark = rgb("#1D1204") },
	trevas = { core = rgb("#FFE3EC"), main = rgb("#FF2E63"), deep = rgb("#8A0A32"), dark = rgb("#07020A") },
	natureza = { core = rgb("#F2FFE6"), main = rgb("#7BE84A"), deep = rgb("#1E9A48"), dark = rgb("#04140A") },
}

-- A good circle reads at three distances: silhouette (outer ring), structure (star), detail (runes, ticks).
-- Neighbouring layers turn in opposite directions and at different speeds.
local circles: { [string]: { Layer } } = {
	selo = {
		{ kind = "ring", r = 0.97, width = 9, color = "main", spin = 0, delay = 0 },
		{ kind = "ring", r = 0.93, width = 3, color = "core", spin = 0, delay = 0.04 },
		{ kind = "runes", r = 0.845, count = 24, size = 74, color = "core", spin = -14, delay = 0.18 },
		{ kind = "ring", r = 0.76, width = 4, color = "main", spin = 0, delay = 0.12 },
		{ kind = "ticks", r = 0.735, count = 72, size = 18, width = 3, color = "main", spin = 22, delay = 0.2 },
		{ kind = "star", r = 0.7, count = 8, step = 3, width = 6, color = "main", spin = 26, delay = 0.28 },
		{ kind = "nodes", r = 0.7, count = 8, size = 62, width = 5, color = "core", spin = 26, delay = 0.4 },
		{ kind = "ring", r = 0.42, width = 6, color = "core", spin = 0, delay = 0.36 },
		{ kind = "petals", r = 0.38, count = 6, size = 190, width = 4, color = "main", spin = -40, delay = 0.45 },
		{ kind = "polygon", r = 0.2, count = 4, width = 5, color = "core", spin = 70, delay = 0.55 },
	},
	lua = {
		{ kind = "ring", r = 0.96, width = 10, color = "main", spin = 0, delay = 0 },
		{ kind = "runes", r = 0.84, count = 18, size = 86, color = "core", spin = 10, delay = 0.2 },
		{ kind = "ring", r = 0.75, width = 4, color = "main", spin = 0, delay = 0.15 },
		{ kind = "star", r = 0.74, count = 7, step = 3, width = 6, color = "main", spin = -24, delay = 0.3 },
		{ kind = "petals", r = 0.52, count = 7, size = 250, width = 3, color = "deep", spin = 18, delay = 0.4 },
		{ kind = "ring", r = 0.2, width = 8, color = "core", spin = 0, delay = 0.45 },
	},
	aura = { -- worn under a character for minutes: wide, thin, calm
		{ kind = "ring", r = 0.95, width = 8, color = "main", spin = 0, delay = 0 },
		{ kind = "runes", r = 0.82, count = 14, size = 96, color = "main", spin = 9, delay = 0.2 },
		{ kind = "dash", r = 0.66, count = 4, size = 40, width = 8, color = "core", spin = -30, delay = 0.3 },
	},
	mira = { -- small casting circle: fewer layers, must read in a quarter of a second
		{ kind = "ring", r = 0.95, width = 16, color = "main", spin = 0, delay = 0 },
		{ kind = "dash", r = 0.8, count = 6, size = 34, width = 12, color = "core", spin = 120, delay = 0.1 },
		{ kind = "star", r = 0.7, count = 6, step = 2, width = 10, color = "core", spin = -90, delay = 0.2 },
		{ kind = "ring", r = 0.3, width = 12, color = "main", spin = 0, delay = 0.3 },
	},
	relogio = {
		{ kind = "ring", r = 0.97, width = 6, color = "main", spin = 0, delay = 0 },
		{ kind = "ticks", r = 0.94, count = 60, size = 30, width = 4, color = "main", spin = 0, delay = 0.1 },
		{ kind = "dash", r = 0.83, count = 12, size = 16, width = 14, color = "core", spin = 30, delay = 0.15 },
		{ kind = "runes", r = 0.7, count = 12, size = 104, color = "core", spin = -12, delay = 0.25 },
		{ kind = "ring", r = 0.58, width = 5, color = "main", spin = 0, delay = 0.25 },
		{ kind = "polygon", r = 0.57, count = 3, width = 7, color = "main", spin = 45, delay = 0.35 },
		{ kind = "polygon", r = 0.57, count = 3, width = 7, color = "core", spin = -45, delay = 0.42 },
		{ kind = "nodes", r = 0.28, count = 3, size = 120, width = 6, color = "main", spin = 90, delay = 0.5 },
	},
}

return {
	palettes = palettes,
	circles = circles,
	quality = 1,             -- 1 desktop, 0.5 phone: scales particle counts and extra layers
	shake = 1,               -- player setting, 0 turns it off
	friendlyFire = false,    -- players of the same team
	flashes = true,          -- player setting: photosensitivity. Never ship without this switch
	abilities = {
		meteoro = { palette = "fogo", circle = "selo", duration = 3.0, hit = 1.2, radius = 10, range = 70, cooldown = 8, damage = 60 },
		arsenal = { palette = "sagrado", circle = "mira", duration = 2.6, hit = 0.95, radius = 7, range = 90, cooldown = 7, damage = 45 },
		corte_vazio = { palette = "trevas", circle = "mira", duration = 1.9, hit = 0.85, radius = 11, range = 40, cooldown = 6, damage = 50 },
		prisao = { palette = "gelo", circle = "relogio", duration = 3.0, hit = 1.75, radius = 9, range = 60, cooldown = 10, damage = 40 },
		tempestade = { palette = "arcano", circle = "lua", duration = 2.7, hit = 1.25, radius = 10, range = 70, cooldown = 9, damage = 55 },
	} :: { [string]: { palette: string, circle: string, duration: number, hit: number, radius: number, range: number, cooldown: number, damage: number } },
}
