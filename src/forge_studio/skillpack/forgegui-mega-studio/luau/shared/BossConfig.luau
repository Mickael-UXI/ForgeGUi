--!strict
-- A boss arrival is a list of shots and cues. Positions are in creature heights, relative to the boss (y from the ground, -z in front).
local SceneTypes = require(script.Parent.SceneTypes)

export type Intro = SceneTypes.Script & { mood: string, title: string, subtitle: string, icon: string, phases: number, health: number }

local Config: { [string]: Intro } = {
	Boitata = {
		duration = 11.2,
		mood = "BossNight",
		title = "BOITATÁ",
		subtitle = "A serpente de mil olhos",
		icon = "Boitata", -- life bar: picture, parts of the fight and total health
		phases = 3,
		health = 12000,
		shots = {
			-- 1. the place, empty: the player learns the scale before the boss exists
			{ at = 0, eye = { 0.25, 0.35, -2.9 }, look = { 0, 0.5, 0 }, toEye = { 0.2, 0.32, -2.6 }, fov = 62 },
			-- 2. behind the player's shoulder, the silhouette rises lit from behind
			{ at = 2.6, eye = { 0.28, 0.3, -2.35 }, look = { 0, 0.35, 0 }, toEye = { 0.22, 0.26, -2.2 }, toLook = { 0, 0.95, 0 }, fov = 55, ease = "inOutSine" },
			-- 3. hard cut to the head: eyes open
			{ at = 5.6, eye = { -0.35, 0.86, -0.95 }, look = { 0, 0.88, 0 }, toEye = { -0.22, 0.84, -0.8 }, fov = 42 },
			-- 4. straight down on the tiny player
			{ at = 7.1, eye = { 0, 2.6, -2.0 }, look = { 0, 0, -2.05 }, toEye = { 0, 2.2, -2.0 }, fov = 50 },
			-- 5. low angle, the roar comes at the lens
			{ at = 8.3, eye = { 0.1, 0.12, -1.7 }, look = { 0, 0.85, 0 }, toEye = { 0.08, 0.1, -1.5 }, fov = 74, ease = "outExpo" },
		},
		cues = {
			{ at = 0.5, kind = "lightning", value = { 0.5, -0.4 } },
			{ at = 1.15, kind = "lightning", value = { -0.7, 0.2 } },
			{ at = 1.9, kind = "lightning", value = { 0, 0 } },
			{ at = 1.95, kind = "shake", value = 0.8 },
			{ at = 2.4, kind = "rise", value = 2.9 },
			{ at = 5.6, kind = "eyes" },
			{ at = 8.45, kind = "play", value = "Roar" },
			{ at = 9.1, kind = "roar" },
			{ at = 9.1, kind = "shake", value = 1.3 },
			{ at = 9.2, kind = "title" },
		},
	},
}

return Config
