--!strict
-- Weight of a hit, measured frame by frame on the reference fight.
export type Power = {
	freeze: number, -- seconds both fighters stand still
	flash: { string }, -- impact frames, one step each: "dark" (white shapes on black), "light" (black shapes on white)
	step: number, -- seconds per impact frame
	shake: number, -- studs
	zoom: number, -- degrees taken from the field of view
	lines: number, -- seconds of speed lines
	word: number, -- seconds the sound word stays
	effect: string,
}

local Config: { [string]: Power } = {
	Light = { freeze = 0.05, flash = {}, step = 0, shake = 0.18, zoom = 2, lines = 0, word = 0, effect = "HitLight" },
	Heavy = { freeze = 0.17, flash = { "dark", "light" }, step = 0.08, shake = 0.7, zoom = 11, lines = 0.3, word = 0.8, effect = "HitHeavy" },
	Final = { freeze = 0.34, flash = { "light", "dark", "light", "dark" }, step = 0.08, shake = 1.1, zoom = 16, lines = 0.5, word = 1.1, effect = "HitHeavy" },
}

return Config
