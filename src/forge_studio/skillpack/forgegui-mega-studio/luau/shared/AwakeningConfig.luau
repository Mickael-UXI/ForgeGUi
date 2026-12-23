--!strict
-- A transformation of the player: tension, burst, the domain, the aura that stays. Distances in heights of the character.
local SceneTypes = require(script.Parent.SceneTypes)

export type Awakening = SceneTypes.Script & { mood: string, domain: string, aura: string, words: { string }, wordColor: string }

local Config: { [string]: Awakening } = {}

Config.Noturna = {
	duration = 12.4,
	mood = "EffectNight", -- light while the tension grows
	domain = "Domain", -- light inside the domain: fog so thick that the world disappears
	aura = "AuraNoturna",
	words = { "HÁ", "HÁ", "HA", "HÁÁ" },
	wordColor = "#c86bff",
	bars = { "#0a0418", "#1c0b3a", "#3a1676" },
	shots = {
		{ at = 0, eye = { 0.1, 0.62, -1.9 }, look = { 0, 0.6, 0 }, toEye = { 0.05, 0.58, -1.6 }, fov = 52 },
		{ at = 2.2, eye = { -0.9, 0.35, -1.7 }, look = { 0, 0.55, 0 }, toEye = { -0.4, 0.3, -1.9 }, fov = 58, ease = "inOutSine" },
		{ at = 4.6, eye = { 0.95, 0.75, 1.2 }, look = { 0, 0.62, 0 }, toEye = { 0.5, 0.85, 1.45 }, fov = 56, ease = "inOutSine" },
		{ at = 6.4, eye = { 0, 0.42, -1.5 }, look = { 0, 0.66, 0 }, toEye = { 0, 0.38, -1.15 }, fov = 62, ease = "inQuad" },
		{ at = 7.4, eye = { 0, 1.35, -0.75 }, look = { 0, 0.78, 0 }, toEye = { 0, 1.2, -0.9 }, fov = 60 }, -- from above, head down
		{ at = 9.0, eye = { 0.32, 0.72, -0.95 }, look = { 0, 0.76, 0 }, toEye = { 0.18, 0.7, -0.8 }, fov = 48, ease = "inOutSine" },
		{ at = 11.2, eye = { 0, 0.6, -1.0 }, look = { 0, 0.68, 0 }, toEye = { 0, 0.62, -1.9 }, fov = 58, ease = "outExpo" },
	},
	cues = {
		{ at = 0.5, kind = "word", value = { 0.35, 0.95 } }, { at = 0.8, kind = "word", value = { -0.42, 1.05 } }, { at = 1.15, kind = "word", value = { 0.5, 0.72 } },
		{ at = 1.5, kind = "tint", value = 1.6 },
		{ at = 2.3, kind = "word", value = { -0.55, 0.85 } }, { at = 2.55, kind = "word", value = { -0.3, 1.15 } }, { at = 2.9, kind = "word", value = { 0.45, 1.05 } },
		{ at = 3.3, kind = "star", value = { 0.7, 0.4 } }, { at = 3.75, kind = "star", value = { -0.8, 0.1 } }, { at = 4.15, kind = "word", value = { 0.4, 0.9 } },
		{ at = 4.7, kind = "star", value = { 0.6, -0.5 } }, { at = 5.05, kind = "word", value = { -0.4, 1.1 } }, { at = 5.3, kind = "star", value = { -0.7, -0.3 } }, { at = 5.55, kind = "word", value = { 0.45, 1.2 } }, { at = 5.8, kind = "star", value = { 0.85, 0.2 } },
		-- faster and faster until the burst
		{ at = 6.4, kind = "star", value = { -0.6, 0.35 } }, { at = 6.6, kind = "word", value = { 0.35, 1.0 } }, { at = 6.75, kind = "star", value = { 0.55, 0.3 } }, { at = 6.9, kind = "word", value = { -0.35, 1.15 } }, { at = 7.0, kind = "star", value = { -0.45, -0.2 } }, { at = 7.12, kind = "star", value = { 0.4, -0.2 } },
		{ at = 7.3, kind = "burst" },
		{ at = 7.4, kind = "domain" },
		{ at = 7.5, kind = "aura" },
		{ at = 8.75, kind = "wipe", value = { { "#12061f", "#5a1fb0", "#c78cff", "#ffffff" }, 0.55, -14 } },
		{ at = 11.1, kind = "release" },
		{ at = 11.2, kind = "shake", value = 0.5 },
	},
} :: Awakening

return Config
