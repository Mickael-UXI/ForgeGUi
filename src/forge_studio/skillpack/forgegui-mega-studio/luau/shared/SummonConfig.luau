--!strict
-- A summon is a creature that arrives, acts and leaves inside a list of effects. Distances in studs from the caster; -z is forward, y is up.
export type Step = { at: number, to: { number }, ease: string? } -- where the creature must be at that second
export type Act = { at: number, name: string, after: string? } -- animation, and the loop that follows it
export type Play = { at: number, effect: string, offset: { number }?, follow: boolean? } -- follow: stands on the creature
export type Hit = { at: number, half: number, from: number, to: number, damage: number, push: number } -- box in front of the caster: half width, nearest and farthest stud
export type Summon = {
	creature: string, -- name of the exported rig: BoiBumbaRig
	size: number,
	duration: number,
	path: { Step },
	acts: { Act },
	effects: { Play },
	appear: { number }, -- first and last second of the fade in
	vanish: { number }, -- first and last second of the fade out
	cooldown: number, -- seconds, kept by the server
	hits: { Hit }, -- the server opens these boxes at these seconds; the client only shows
}

local Config: { [string]: Summon } = {}

-- The ox of the festival: it waits behind the cape, tears through it and stops with the horns up.
Config.BoiBumba = {
	creature = "BoiBumba",
	size = 0.95,
	duration = 5.4,
	appear = { 0.25, 0.5 },
	vanish = { 4.35, 4.85 },
	path = {
		{ at = 0.2, to = { 2.5, 0, 11 } },
		{ at = 1.0, to = { 2.5, 0, 11 }, ease = "linear" },
		{ at = 1.6, to = { 0.4, 0, -9 }, ease = "inQuad" }, -- through the cape at full speed
		{ at = 2.05, to = { 0, 0, -20 }, ease = "outQuad" },
		{ at = 5.4, to = { 0, 0, -20 }, ease = "linear" },
	},
	acts = {
		{ at = 0.2, name = "Idle" },
		{ at = 0.95, name = "Charge" },
		{ at = 1.86, name = "Toss", after = "Idle" }, -- the hit of Toss (0.68 s) lands with ChaoTreme
		{ at = 3.4, name = "Snort", after = "Idle" },
	},
	effects = {
		{ at = 0, effect = "CapaAbre", offset = { 0, 0.4, -8 } },
		{ at = 1.56, effect = "FogoRasga", offset = { 0, 0, -8 } },
		{ at = 2.05, effect = "ChaoTreme", offset = { 0, 0, -22 } },
		{ at = 2.54, effect = "HitHeavy", offset = { 0, 5.5, -26 } },
		{ at = 4.3, effect = "ViraFagulha", follow = true },
	},
	cooldown = 14,
	hits = {
		{ at = 1.6, half = 4, from = 4, to = 18, damage = 20, push = 0 }, -- the run
		{ at = 2.54, half = 5, from = 18, to = 30, damage = 35, push = 70 }, -- the horns
	},
}

return Config
