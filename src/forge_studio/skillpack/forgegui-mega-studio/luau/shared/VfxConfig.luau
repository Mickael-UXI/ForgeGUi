--!strict
-- Effects are data. To make a new one, copy an entry: announce, grow, peak, linger, leave.
local VfxSampler = require(script.Parent.VfxSampler)

type Effect = VfxSampler.Effect

local Config: { [string]: Effect } = {}

-- A golden ipe tree blooms behind the caster and its petals become the storm.
Config.IpeStorm = {
	duration = 6.4,
	marks = { { 0.95, "Bloom" }, { 5.3, "Scatter" } },
	light = { "#ffc93a", 22, 3 },
	layers = {
		{ shape = "Beam", motion = "place", from = 0, to = 0.75, count = 18, radius = { 3, 6.4 }, size = { 0.16, 6, 0.16 }, colors = { "#fff3b0", "#ffd84a" }, jitter = 0.9, appear = 0.2, vanish = 0.45, stagger = 0.2 },
		{ shape = "Circle", motion = "still", from = 0, to = 6.2, size = { 14.5, 0.1, 14.5 }, at = { 0, 0.08, 0 }, colors = { "#ffcf3f" }, spin = 0.05, appear = 0.45, vanish = 0.5 },
		{ shape = "Ring", motion = "still", from = 0.12, to = 6.2, size = { 16.5, 0.16, 16.5 }, at = { 0, 0.1, 0 }, colors = { "#b86bff" }, spin = -0.08, appear = 0.5, vanish = 0.5 },
		{ shape = "Trunk", motion = "still", from = 0.25, to = 6.1, size = { 6.4, 10, 6.4 }, at = { 0, 5, 3.4 }, colors = { "#6b3d24" }, matte = true, appear = 0.6, vanish = 0.35, grow = "outCubic" },
		{ shape = "CanopyDark", motion = "still", from = 0.55, to = 5.75, size = { 17.4, 9, 15.6 }, at = { 0, 12.3, 3.2 }, colors = { "#d98a10" }, matte = true, appear = 0.6, vanish = 0.4 },
		{ shape = "CanopyMid", motion = "still", from = 0.62, to = 5.7, size = { 17.8, 9.2, 16 }, at = { 0, 12.7, 3.0 }, colors = { "#ffbe1f" }, matte = true, appear = 0.6, vanish = 0.4 },
		{ shape = "CanopyLight", motion = "still", from = 0.7, to = 5.65, size = { 16.6, 8.6, 15 }, at = { 0, 13.5, 2.6 }, colors = { "#ffe680" }, matte = true, appear = 0.6, vanish = 0.4 },
		{ shape = "Petal", motion = "burst", from = 0.95, to = 2.5, count = 46, size = { 0.5, 0.1, 0.66 }, at = { 0, 9.5, 2 }, speed = { 14, 40 }, tilt = { -10, 60 }, gravity = 7, colors = { "#ffcf3f", "#fff0a0", "#ff9f1a" }, jitter = 0.7 },
		{ shape = "Petal", motion = "vortex", from = 0.8, to = 6.1, count = 150, size = { 0.5, 0.1, 0.68 }, radius = { 7.6, 4.2 }, height = { 0.3, 9.5 }, spin = 0.32, colors = { "#ffcf3f", "#ffe680", "#ff9f1a", "#fff6cf" }, jitter = 0.9, stagger = 0.8 },
		{ shape = "Petal", motion = "place", from = 1.1, to = 6.2, count = 54, size = { 0.7, 0.12, 0.9 }, radius = { 2.4, 7.4 }, height = { 0.1, 0.2 }, colors = { "#ffcf3f", "#ffe680", "#ffa51f" }, jitter = 1, stagger = 1.2, matte = true },
		{ shape = "Helix", motion = "helix", from = 0.7, to = 5.6, count = 2, size = { 5.6, 5.8, 5.6 }, radius = { 0.2, 1 }, height = { 2.6, 3.4 }, spin = 0.55, colors = { "#fff0a8", "#d9a0ff" }, appear = 0.5, vanish = 0.5 },
		{ shape = "Star", motion = "vortex", from = 0.6, to = 6.2, count = 26, size = { 0.75, 0.75, 0.12 }, radius = { 8.5, 6 }, height = { 0.6, 14 }, spin = 0.12, colors = { "#fffbe0" }, jitter = 0.8 },
		{ shape = "Ring", motion = "expand", from = 0.95, to = 1.75, size = { 1, 0.35, 1 }, radius = { 1.5, 13 }, height = { 0.4, 0.4 }, colors = { "#fff3b0" }, fade = { 0, 1 } },
		{ shape = "Petal", motion = "burst", from = 5.3, to = 6.4, count = 60, size = { 0.55, 0.1, 0.72 }, at = { 0, 12, 3 }, speed = { 10, 34 }, tilt = { -30, 70 }, gravity = 9, colors = { "#ffcf3f", "#fff0a0" }, jitter = 0.7 },
	},
}

-- A giant water lily opens around the caster; ribbons of river water rise and crystal petals form a crown.
Config.IaraLotus = {
	duration = 6,
	marks = { { 1.0, "Open" }, { 5.2, "Close" } },
	light = { "#5ad9ff", 22, 3 },
	layers = {
		{ shape = "Ring", motion = "expand", from = 0, to = 0.8, size = { 1, 0.2, 1 }, radius = { 0.5, 10 }, height = { 0.1, 0.1 }, colors = { "#7ff0ff" }, fade = { 0, 1 } },
		{ shape = "Ring", motion = "expand", from = 0.22, to = 1.05, size = { 1, 0.2, 1 }, radius = { 0.5, 10 }, height = { 0.1, 0.1 }, colors = { "#c9fbff" }, fade = { 0, 1 } },
		{ shape = "Circle", motion = "still", from = 0.1, to = 5.9, size = { 13.6, 0.1, 13.6 }, at = { 0, 0.08, 0 }, colors = { "#37c5ff" }, spin = -0.05, appear = 0.4, vanish = 0.5 },
		{ shape = "LotusPetal", motion = "place", from = 0.35, to = 5.8, count = 9, size = { 3.5, 6.0, 1.3 }, radius = { 4.6, 4.6 }, tilt = { 6, 54 }, colors = { "#ff5fa8" }, matte = true, stagger = 0.25, appear = 0.45, vanish = 0.4 },
		{ shape = "LotusPetal", motion = "place", from = 0.5, to = 5.7, count = 9, size = { 3.0, 5.4, 1.2 }, radius = { 3.7, 3.7 }, tilt = { 4, 40 }, colors = { "#ff96c8" }, matte = true, stagger = 0.25, appear = 0.45, vanish = 0.4, spin = 0, turn = { 0, 20, 0 } },
		{ shape = "LotusPetal", motion = "place", from = 0.65, to = 5.6, count = 8, size = { 2.3, 4.2, 1.0 }, radius = { 2.9, 2.9 }, tilt = { 2, 20 }, colors = { "#ffd3e8" }, matte = true, stagger = 0.2, appear = 0.45, vanish = 0.4 },
		{ shape = "Helix", motion = "helix", from = 0.8, to = 5.5, count = 2, size = { 10.4, 5.4, 10.4 }, radius = { 0.3, 1 }, height = { 5.2, 6.4 }, spin = 0.36, colors = { "#2f9bff", "#7fe6ff" }, appear = 0.6, vanish = 0.5 },
		{ shape = "Shard", motion = "fan", from = 1.0, to = 5.4, count = 7, size = { 0.95, 5.6, 0.7 }, at = { 0.5, 4.2, 1.1 }, arc = { -18, -112 }, radius = { 0.6, 0.6 }, colors = { "#59d6ff", "#2fa4ff", "#a9f0ff" }, flap = { 9, 0.55 }, stagger = 0.35, appear = 0.35 },
		{ shape = "Shard", motion = "fan", from = 1.0, to = 5.4, count = 7, size = { 0.95, 5.6, 0.7 }, at = { -0.5, 4.2, 1.1 }, arc = { 18, 112 }, radius = { 0.6, 0.6 }, colors = { "#59d6ff", "#2fa4ff", "#a9f0ff" }, flap = { -9, 0.55 }, stagger = 0.35, appear = 0.35 },
		{ shape = "Ring", motion = "still", from = 1.1, to = 5.5, size = { 6.6, 0.3, 6.6 }, at = { 0, 7.4, 2.2 }, turn = { 90, 0, 0 }, colors = { "#dffcff" }, spin = 0.2 },
		{ shape = "Drop", motion = "vortex", from = 0.6, to = 5.7, count = 70, size = { 0.26, 0.55, 0.26 }, radius = { 6.8, 5.2 }, height = { 0.2, 12 }, spin = 0.16, colors = { "#9df3ff", "#eaffff", "#4fc4ff" }, jitter = 0.9 },
		{ shape = "Spike", motion = "place", from = 0.9, to = 5.6, count = 12, size = { 1.3, 5.4, 1.3 }, radius = { 7.4, 9.4 }, tilt = { 0, 22 }, colors = { "#2f9bff", "#59cfff" }, jitter = 0.8, stagger = 0.45 },
		{ shape = "Star", motion = "vortex", from = 0.8, to = 5.8, count = 22, size = { 0.7, 0.7, 0.12 }, radius = { 9, 7 }, height = { 1, 13 }, spin = 0.07, colors = { "#ffffff" }, jitter = 0.8 },
	},
}

-- The fire serpent climbs around the caster in two coils and roars from above.
Config.BoitataCoil = {
	duration = 6.2,
	marks = { { 1.9, "Roar" }, { 5.4, "Leave" } },
	light = { "#ff8a2a", 26, 4 },
	layers = {
		{ shape = "Beam", motion = "place", from = 0, to = 1.1, count = 26, radius = { 2.2, 6.6 }, size = { 0.2, 8.5, 0.2 }, colors = { "#ffb03a", "#ffe7a0" }, jitter = 1, stagger = 0.4, appear = 0.25, vanish = 0.5 },
		{ shape = "Circle", motion = "still", from = 0, to = 6, size = { 14.6, 0.1, 14.6 }, at = { 0, 0.08, 0 }, colors = { "#ff9a2a" }, spin = 0.06, appear = 0.4, vanish = 0.5 },
		{ shape = "Cloud", motion = "place", from = 0.2, to = 5.9, count = 9, size = { 3.6, 1.7, 1.9 }, radius = { 6.2, 7.6 }, height = { 0.5, 0.8 }, colors = { "#fff1cf", "#ffd9a0" }, matte = true, jitter = 0.6, stagger = 0.4 },
		{ shape = "SerpentBody", motion = "chain", from = 0.35, to = 6, count = 46, size = { 2.2, 2.2, 2.3 }, radius = { 6.4, 4.4 }, height = { 0.9, 13.2 }, turns = 2.35, appear = 1.5, vanish = 0.9, colors = { "#ff8a1f" }, matte = true, head = "SerpentHead", tail = "SerpentTail" },
		{ shape = "SerpentBelly", motion = "chain", from = 0.35, to = 6, count = 46, size = { 2.2, 2.2, 2.3 }, radius = { 6.4, 4.4 }, height = { 0.9, 13.2 }, turns = 2.35, appear = 1.5, vanish = 0.9, colors = { "#ffe2a8" }, matte = true, head = "SerpentFace", tail = "SerpentTail" },
		{ shape = "SerpentFire", motion = "chain", from = 0.35, to = 6, count = 46, size = { 2.2, 2.2, 2.3 }, radius = { 6.4, 4.4 }, height = { 0.9, 13.2 }, turns = 2.35, appear = 1.5, vanish = 0.9, colors = { "#2fd8ff" }, head = "SerpentMane", tail = "SerpentTail" },
		{ shape = "SerpentTail", motion = "chain", from = 0.35, to = 6, count = 1, size = { 0.01, 0.01, 0.01 }, radius = { 6.4, 4.4 }, height = { 0.9, 13.2 }, turns = 2.35, appear = 1.5, vanish = 0.9, colors = { "#fffbe0" }, head = "SerpentEyes" },
		{ shape = "Ring", motion = "expand", from = 1.9, to = 2.7, size = { 1, 0.16, 1 }, radius = { 1, 12 }, height = { 13.4, 13.4 }, colors = { "#bff6ff" }, fade = { 0, 1 } },
		{ shape = "Ember", motion = "vortex", from = 0.4, to = 5.9, count = 80, size = { 0.24, 0.42, 0.24 }, radius = { 7, 5 }, height = { 0.2, 14 }, spin = 0.2, colors = { "#ffb03a", "#ffe7a0", "#7fe9ff" }, jitter = 0.9 },
		{ shape = "Star", motion = "vortex", from = 0.6, to = 6, count = 20, size = { 0.8, 0.8, 0.12 }, radius = { 9, 7 }, height = { 1, 15 }, spin = 0.05, colors = { "#fff7da" }, jitter = 0.8 },
	},
}

-- Fighting strokes used by ComicCombat. The origin is the point of contact, -z is the direction of the blow.
Config.SlashRed = {
	duration = 0.34,
	layers = {
		{ shape = "Crescent", motion = "slash", from = 0, to = 0.3, size = { 8, 0.35, 8 }, arc = { 78, -14 }, colors = { "#160a10" }, matte = true, fade = { 0, 0.5 } },
		{ shape = "Crescent", motion = "slash", from = 0, to = 0.28, size = { 7.5, 0.45, 7.5 }, arc = { 74, -16 }, colors = { "#ec2438" }, fade = { 0, 0.4 } },
		{ shape = "Crescent", motion = "slash", from = 0, to = 0.2, size = { 6.9, 0.55, 6.9 }, arc = { 70, -20 }, colors = { "#fff4dc" }, fade = { 0, 0.7 } },
	},
}
Config.HitLight = {
	duration = 0.45,
	layers = {
		{ shape = "Burst", face = true, motion = "still", from = 0, to = 0.2, size = { 3.8, 3.8, 0.5 }, colors = { "#160a10" }, matte = true, appear = 0.05, vanish = 0.1 },
		{ shape = "Burst", face = true, motion = "still", from = 0, to = 0.18, size = { 3.2, 3.2, 0.7 }, colors = { "#ec2438" }, appear = 0.05, vanish = 0.1 },
		{ shape = "Burst", face = true, motion = "still", from = 0, to = 0.14, size = { 1.9, 1.9, 0.9 }, colors = { "#ffd34a" }, appear = 0.04, vanish = 0.08 },
		{ shape = "Chip", motion = "burst", from = 0, to = 0.45, count = 9, size = { 0.32, 0.32, 0.32 }, speed = { 14, 32 }, tilt = { 5, 75 }, gravity = 60, colors = { "#dcae4e", "#b98631", "#f4e4c1" }, matte = true, jitter = 0.8 },
	},
}
Config.HitHeavy = {
	duration = 0.95,
	layers = {
		{ shape = "TornRing", face = true, motion = "still", from = 0, to = 0.42, size = { 11, 11, 0.4 }, colors = { "#160a10" }, matte = true, grow = "outExpo", appear = 0.3, vanish = 0.12, fade = { 0, 0.3 } },
		{ shape = "TornRing", face = true, motion = "still", from = 0, to = 0.4, size = { 10.2, 10.2, 0.6 }, colors = { "#ec2438" }, grow = "outExpo", appear = 0.3, vanish = 0.12, fade = { 0, 0.3 } },
		{ shape = "TornRing", face = true, motion = "still", from = 0, to = 0.34, size = { 8.8, 8.8, 0.8 }, colors = { "#fff4dc" }, grow = "outExpo", appear = 0.3, vanish = 0.12, fade = { 0, 0.5 } },
		{ shape = "Burst", face = true, motion = "still", from = 0, to = 0.32, size = { 6.4, 6.4, 0.7 }, colors = { "#ec2438" }, appear = 0.06, vanish = 0.12 },
		{ shape = "Burst", face = true, motion = "still", from = 0, to = 0.26, size = { 4.2, 4.2, 0.9 }, colors = { "#ffd34a" }, appear = 0.05, vanish = 0.1 },
		{ shape = "Splat", face = true, motion = "still", from = 0.16, to = 0.8, size = { 4.6, 4.6, 0.5 }, colors = { "#ec2438" }, matte = true, appear = 0.08, vanish = 0.3 },
		{ shape = "Chip", motion = "burst", from = 0, to = 0.95, count = 26, size = { 0.42, 0.42, 0.42 }, speed = { 18, 52 }, tilt = { 5, 80 }, gravity = 55, colors = { "#dcae4e", "#b98631", "#f4e4c1", "#e2412e" }, matte = true, jitter = 0.9 },
		{ shape = "Cloud", motion = "burst", from = 0.05, to = 0.7, count = 8, size = { 1.3, 0.9, 0.9 }, at = { 0, -2.2, 0 }, speed = { 12, 22 }, tilt = { 0, 12 }, colors = { "#fff4dc" }, matte = true, jitter = 0.6 },
	},
}
Config.RoarWave = {
	duration = 1.1,
	layers = {
		{ shape = "TornRing", face = true, motion = "still", from = 0, to = 0.55, size = { 18, 18, 0.5 }, colors = { "#d9f4ff" }, grow = "outExpo", appear = 0.5, vanish = 0.1, fade = { 0, 1 } },
		{ shape = "TornRing", face = true, motion = "still", from = 0.18, to = 0.8, size = { 24, 24, 0.5 }, colors = { "#8fd6ff" }, grow = "outExpo", appear = 0.55, vanish = 0.1, fade = { 0.1, 1 } },
		{ shape = "TornRing", face = true, motion = "still", from = 0.36, to = 1.1, size = { 30, 30, 0.5 }, colors = { "#d9f4ff" }, grow = "outExpo", appear = 0.65, vanish = 0.1, fade = { 0.2, 1 } },
	},
}
Config.Lightning = {
	duration = 0.32,
	light = { "#e8f4ff", 60, 12 },
	layers = {
		{ shape = "Bolt", motion = "still", from = 0, to = 0.12, size = { 9, 60, 1.4 }, at = { 0, 30, 0 }, colors = { "#ffffff" }, appear = 0.01, vanish = 0.04 },
		{ shape = "Bolt", motion = "still", from = 0.17, to = 0.32, size = { 11, 60, 1.8 }, at = { 0, 30, 0 }, turn = { 0, 200, 0 }, colors = { "#dcefff" }, appear = 0.01, vanish = 0.08 },
		{ shape = "Burst", motion = "place", from = 0, to = 0.3, count = 3, radius = { 0, 0 }, height = { 1, 1 }, size = { 9, 7, 9 }, colors = { "#ffffff" }, appear = 0.03, vanish = 0.15 },
	},
}

-- Tupa, the thunder: warning on the ground, a thread of light, the column, three pulses, then silence with drifting embers.
Config.RaioTupa = {
	duration = 4,
	marks = { { 0.05, "Warn" }, { 0.6, "Strike" }, { 1.05, "Pulse" }, { 1.5, "Final" } },
	light = { "#ffe07a", 40, 6 },
	layers = {
		{ shape = "Circle", motion = "still", from = 0, to = 0.7, size = { 11, 0.1, 11 }, at = { 0, 0.08, 0 }, colors = { "#ffd23f" }, spin = 0.35, appear = 0.1, vanish = 0.08 },
		{ shape = "Square", motion = "expand", from = 0.05, to = 0.55, size = { 1, 0.12, 1 }, radius = { 11, 5.4 }, height = { 0.1, 0.1 }, colors = { "#fff6d0" }, spin = 0.3 },
		{ shape = "Beam", motion = "still", from = 0.12, to = 0.62, size = { 0.16, 70, 0.16 }, at = { 0, 27, 0 }, colors = { "#ffffff" }, appear = 0.04, vanish = 0.02, flicker = { 30, 0.4 } },
		{ shape = "Star", motion = "place", from = 0.12, to = 0.6, count = 3, size = { 2.4, 2.4, 0.1 }, radius = { 0, 0.6 }, height = { 0.4, 1 }, colors = { "#ffffff", "#ffe07a" }, jitter = 1, jump = 18, face = true, appear = 0.02, vanish = 0.02 },
		{ shape = "Ember", motion = "burst", from = 0.14, to = 0.75, count = 24, size = { 0.16, 0.42, 0.16 }, at = { 0, 0.3, 0 }, speed = { 6, 22 }, tilt = { 20, 80 }, gravity = 20, colors = { "#ffe07a", "#5af0ff" }, appear = 0.05 },
		-- the strike
		{ shape = "Star", motion = "still", from = 0.6, to = 0.82, size = { 46, 3.6, 0.1 }, at = { 0, 2, 0 }, colors = { "#ffffff" }, face = true, appear = 0.03, vanish = 0.14, grow = "outQuad" },
		{ shape = "Beam", motion = "still", from = 0.6, to = 1.95, size = { 1.7, 70, 1.7 }, at = { 0, 27, 0 }, colors = { "#ffffff" }, appear = 0.03, vanish = 0.4, flicker = { 26, 0.35 }, grow = "outQuad" },
		{ shape = "Beam", motion = "still", from = 0.6, to = 1.85, size = { 3.6, 70, 3.6 }, at = { 0, 27, 0 }, colors = { "#ffd23f" }, appear = 0.03, vanish = 0.35, flicker = { 20, 0.3 }, fade = { 0.45, 0.7 }, grow = "outQuad" },
		{ shape = "Bolt", motion = "place", from = 0.62, to = 1.8, count = 5, size = { 3.4, 15, 0.5 }, radius = { 0.6, 2 }, height = { 6, 22 }, colors = { "#fff6d0", "#5af0ff" }, jitter = 1, jump = 15, appear = 0.01, vanish = 0.05 },
		{ shape = "Ring", motion = "expand", from = 0.6, to = 1.35, size = { 1, 0.7, 1 }, radius = { 2, 19 }, height = { 0.3, 0.3 }, colors = { "#ffe07a" }, fade = { 0, 1 } },
		{ shape = "Ring", motion = "expand", from = 1.05, to = 1.7, size = { 1, 0.5, 1 }, radius = { 1.5, 12 }, height = { 0.3, 0.3 }, colors = { "#ffd23f" }, fade = { 0, 1 } },
		{ shape = "Ring", motion = "expand", from = 1.5, to = 2.6, size = { 1, 0.6, 1 }, radius = { 1.5, 15 }, height = { 0.3, 0.3 }, colors = { "#fff6d0" }, fade = { 0, 1 } },
		{ shape = "Square", motion = "expand", from = 0.62, to = 1.35, size = { 1, 0.3, 1 }, radius = { 2, 11 }, height = { 0.2, 0.2 }, colors = { "#5af0ff" }, fade = { 0, 1 }, spin = 0.05 },
		{ shape = "Square", motion = "expand", from = 1.5, to = 2.3, size = { 1, 0.3, 1 }, radius = { 2, 8 }, height = { 0.2, 0.2 }, colors = { "#5af0ff" }, fade = { 0, 1 }, spin = -0.05 },
		{ shape = "Vein", motion = "place", from = 0.62, to = 0.86, count = 7, size = { 9, 8, 11 }, radius = { 0.4, 1 }, height = { 0.12, 0.2 }, colors = { "#fff6d0", "#fff6d0", "#5af0ff" }, jitter = 1, appear = 0.03, vanish = 0.06, jump = 9 },
		{ shape = "Vein", motion = "place", from = 1.05, to = 1.28, count = 6, size = { 8, 8, 9 }, radius = { 0.4, 1 }, height = { 0.12, 0.2 }, colors = { "#ffe07a", "#5af0ff" }, jitter = 1, appear = 0.03, vanish = 0.06, jump = 9 },
		{ shape = "Vein", motion = "place", from = 1.5, to = 1.86, count = 9, size = { 10, 8, 14 }, radius = { 0.4, 1 }, height = { 0.12, 0.2 }, colors = { "#ffffff", "#ffe07a", "#5af0ff" }, jitter = 1, appear = 0.03, vanish = 0.1, jump = 9 },
		{ shape = "Shard", motion = "burst", from = 0.6, to = 1.3, count = 26, size = { 0.3, 1.7, 0.3 }, at = { 0, 0.4, 0 }, speed = { 22, 60 }, tilt = { 6, 62 }, colors = { "#ffe07a", "#ffffff" }, appear = 0.04 },
		{ shape = "Chip", motion = "burst", from = 0.62, to = 1.9, count = 18, size = { 0.7, 0.6, 0.7 }, at = { 0, 0.3, 0 }, speed = { 14, 34 }, tilt = { 35, 78 }, gravity = 46, colors = { "#4a4560", "#2f2b42" }, matte = true, appear = 0.04 },
		-- what stays in the air
		{ shape = "Cloud", motion = "burst", from = 1.5, to = 3.8, count = 9, size = { 3.2, 2.4, 3.2 }, at = { 0, 0.8, 0 }, speed = { 3, 9 }, tilt = { 20, 70 }, gravity = -1.6, colors = { "#2c2a4a", "#3b3560" }, matte = true, fade = { 0.25, 1 }, appear = 0.3, vanish = 0.9 },
		{ shape = "HexRing", motion = "burst", from = 1.55, to = 4, count = 16, size = { 0.9, 0.9, 0.12 }, at = { 0, 1, 0 }, speed = { 4, 15 }, tilt = { 10, 70 }, gravity = -1.2, colors = { "#ffd23f", "#5af0ff" }, face = true, appear = 0.12, vanish = 1 },
		{ shape = "Ember", motion = "vortex", from = 1.6, to = 4, count = 22, size = { 0.12, 0.3, 0.12 }, radius = { 3, 5 }, height = { 0.2, 7 }, spin = 0.05, colors = { "#ffe07a", "#5af0ff" }, jitter = 1, vanish = 1 },
	},
}

-- Muiraquita: shards are pulled in, the frog of green stone draws itself behind the caster and holds the ground for as long as the power lasts.
Config.Muiraquita = {
	duration = 10,
	marks = { { 0.1, "Gather" }, { 1.9, "Awake" }, { 9.2, "Sleep" } },
	light = { "#37ff9c", 34, 5 },
	layers = {
		{ shape = "Shard", motion = "gather", from = 0, to = 1.9, count = 64, size = { 0.18, 1.5, 0.18 }, at = { 0, 7.6, 2.6 }, radius = { 12, 0.8 }, height = { -7, 7 }, spin = 0.32, colors = { "#37ff9c", "#b6ffd9", "#12c46a" }, jitter = 0.8, stagger = 0.9, appear = 0.2, vanish = 0.05 },
		{ shape = "Ring", motion = "expand", from = 0, to = 1.6, size = { 1, 0.2, 1 }, radius = { 11, 3.5 }, height = { 0.1, 0.1 }, colors = { "#37ff9c" }, fade = { 0.6, 0 } },
		{ shape = "Ring", motion = "still", from = 0.4, to = 2.1, size = { 13, 0.3, 13 }, at = { 0, 7.6, 2.8 }, turn = { 90, 0, 0 }, colors = { "#12c46a" }, appear = 1.2, vanish = 0.15, grow = "outCubic" },
		{ shape = "Frog", motion = "still", from = 0.5, to = 9.9, size = { 11.6, 11, 0.5 }, at = { 0, 7.6, 2.8 }, colors = { "#7dffc0" }, appear = 1.4, vanish = 0.7, grow = "inOutCubic", flicker = { 12, 0.012 } },
		{ shape = "Frog", motion = "still", from = 1.85, to = 9.8, size = { 12.6, 12, 0.3 }, at = { 0, 7.6, 3.1 }, colors = { "#0f9f58" }, appear = 0.3, vanish = 0.7, fade = { 0.35, 0.35 } },
		{ shape = "Star", motion = "still", from = 1.85, to = 2.25, size = { 40, 7, 0.1 }, at = { 0, 7.6, 2.2 }, colors = { "#ffffff" }, face = true, appear = 0.05, vanish = 0.28, grow = "outQuad" },
		{ shape = "Ring", motion = "expand", from = 1.9, to = 2.7, size = { 1, 0.6, 1 }, radius = { 2, 17 }, height = { 0.3, 0.3 }, colors = { "#d7ffe9" }, fade = { 0, 1 } },
		{ shape = "Shard", motion = "burst", from = 1.9, to = 2.8, count = 34, size = { 0.26, 1.6, 0.26 }, at = { 0, 7, 2 }, speed = { 18, 46 }, tilt = { -20, 70 }, colors = { "#b6ffd9", "#37ff9c" }, appear = 0.05 },
		-- the ground belongs to the caster while the seal is open
		{ shape = "Circle", motion = "still", from = 1.9, to = 9.8, size = { 22, 0.1, 22 }, at = { 0, 0.1, 0 }, colors = { "#37ff9c" }, spin = 0.03, appear = 0.5, vanish = 0.6 },
		{ shape = "Splat", motion = "still", from = 1.9, to = 9.8, size = { 25, 0.06, 25 }, at = { 0, 0.04, 0 }, colors = { "#0b5f3a" }, matte = true, spin = -0.02, appear = 0.6, vanish = 0.6, grow = "outCubic" },
		{ shape = "Vein", motion = "place", from = 2.1, to = 9.4, count = 5, size = { 7, 7, 9 }, radius = { 1, 2.5 }, height = { 0.14, 0.2 }, colors = { "#b6ffd9", "#37ff9c" }, jitter = 1, jump = 2.5, appear = 0.05, vanish = 0.2 },
		{ shape = "Shard", motion = "rain", from = 2, to = 9.6, count = 30, size = { 0.14, 1.3, 0.14 }, radius = { 11, 11 }, height = { 0, 9 }, colors = { "#7dffc0", "#37ff9c" }, jitter = 0.7, vanish = 0.8 },
		{ shape = "Bolt", motion = "place", from = 2.1, to = 9.3, count = 3, size = { 1.6, 4.4, 0.3 }, at = { 0, 5, 2.6 }, radius = { 3, 7 }, height = { 0, 6 }, colors = { "#eafff4" }, jitter = 1, jump = 7, appear = 0.01, vanish = 0.05 },
		{ shape = "Star", motion = "vortex", from = 2, to = 9.6, count = 16, size = { 0.9, 0.9, 0.1 }, radius = { 10, 7 }, height = { 0.5, 14 }, spin = 0.04, colors = { "#ffffff", "#b6ffd9" }, jitter = 0.8, face = true, vanish = 0.8 },
		{ shape = "Cloud", motion = "vortex", from = 1.9, to = 9.6, count = 12, size = { 4.2, 1.8, 4.2 }, radius = { 11, 14 }, height = { 0.2, 3 }, spin = 0.03, colors = { "#0c3d2a", "#0a2f22" }, matte = true, fade = { 0.45, 0.6 }, jitter = 0.6, appear = 0.8, vanish = 0.8 },
	},
}

-- Pieces of the summoned ox: the cape opens, the fire bursts, the ground answers, everything turns into sparks.
Config.CapaAbre = {
	duration = 1.6,
	marks = { { 0.05, "Open" } },
	light = { "#ff5a3c", 18, 3 },
	layers = {
		{ shape = "Ring", motion = "still", from = 0, to = 0.45, size = { 6.4, 0.3, 6.4 }, at = { 0, 3.4, 0 }, turn = { 90, 0, 0 }, colors = { "#ff3b6b" }, appear = 0.14, vanish = 0.2, spin = 0.4 },
		{ shape = "Arc", motion = "orbit", from = 0, to = 0.6, count = 3, size = { 1, 0.5, 1 }, at = { 0, 3.4, 0 }, radius = { 2.6, 4 }, tilt = { 70, 110 }, spin = 1.6, colors = { "#ff9ab0", "#ffd21f" }, appear = 0.08, vanish = 0.25 },
		{ shape = "Cloth", motion = "still", from = 0.06, to = 1.6, size = { 6.2, 7, 1.5 }, at = { 0, 3.6, 0 }, colors = { "#d81f43" }, matte = true, appear = 0.24, vanish = 0.02, grow = "outBack", flicker = { 5, 0.03 } },
		{ shape = "Beam", motion = "still", from = 0.06, to = 1.6, size = { 0.34, 6.8, 0.34 }, at = { 0, 7.1, 0 }, turn = { 0, 0, 90 }, colors = { "#ffb21f" }, appear = 0.2, vanish = 0.02 },
		{ shape = "Ember", motion = "vortex", from = 0.1, to = 1.6, count = 16, size = { 0.12, 0.3, 0.12 }, radius = { 3.4, 4.4 }, height = { 0, 8 }, spin = 0.2, colors = { "#ffd21f", "#ff8a2f" }, jitter = 0.9 },
	},
}
Config.FogoRasga = {
	duration = 1.7,
	marks = { { 0, "Blast" } },
	light = { "#ff9a2f", 38, 7 },
	layers = {
		{ shape = "Star", motion = "still", from = 0, to = 0.2, size = { 30, 5, 0.1 }, at = { 0, 4, 0 }, colors = { "#fff6d0" }, face = true, appear = 0.03, vanish = 0.12, grow = "outQuad" },
		{ shape = "Cloud", motion = "burst", from = 0, to = 0.55, count = 14, size = { 4.4, 4, 4.4 }, at = { 0, 3.8, 0 }, speed = { 8, 20 }, tilt = { -5, 75 }, gravity = -6, colors = { "#ffe07a", "#ffb21f", "#ff7a1f" }, fade = { 0, 0.5 }, appear = 0.06, vanish = 0.22 },
		{ shape = "Cloud", motion = "burst", from = 0.12, to = 1, count = 12, size = { 3.8, 3.4, 3.8 }, at = { 0, 5, 0.6 }, speed = { 6, 15 }, tilt = { 15, 80 }, gravity = -9, colors = { "#ff3b2b", "#c41f35" }, matte = true, fade = { 0.1, 0.9 }, appear = 0.14, vanish = 0.4 },
		{ shape = "Cloud", motion = "burst", from = 0.35, to = 1.7, count = 9, size = { 3.4, 3, 3.4 }, at = { 0, 6.4, 1.2 }, speed = { 4, 9 }, tilt = { 30, 85 }, gravity = -7, colors = { "#241c30", "#352a44" }, matte = true, fade = { 0.25, 1 }, appear = 0.25, vanish = 0.8 },
		{ shape = "Crescent", motion = "slash", from = 0, to = 0.4, size = { 15, 0.5, 15 }, at = { 0, 3.4, 0 }, turn = { 0, 0, 64 }, arc = { -40, 60 }, colors = { "#ffb21f" }, fade = { 0, 1 } },
		{ shape = "Crescent", motion = "slash", from = 0.05, to = 0.5, size = { 18, 0.4, 18 }, at = { 0, 3.4, 0 }, turn = { 0, 0, 112 }, arc = { 30, -70 }, colors = { "#ff5a3c" }, fade = { 0, 1 } },
		{ shape = "Petal", motion = "burst", from = 0, to = 1.3, count = 22, size = { 1.1, 0.1, 1.3 }, at = { 0, 4, 0 }, speed = { 14, 36 }, tilt = { -10, 70 }, gravity = 16, colors = { "#d81f43", "#ff3b6b", "#a8142f" }, matte = true, jitter = 0.8, appear = 0.05 },
		{ shape = "Ember", motion = "burst", from = 0, to = 1.4, count = 44, size = { 0.18, 0.5, 0.18 }, at = { 0, 3.6, 0 }, speed = { 10, 44 }, tilt = { -10, 80 }, gravity = 18, colors = { "#ffe07a", "#ffb21f", "#fff6d0" }, appear = 0.05 },
	},
}
Config.ChaoTreme = {
	duration = 1.5,
	marks = { { 0, "Land" } },
	light = { "#ff8a2f", 22, 4 },
	layers = {
		{ shape = "Ring", motion = "expand", from = 0, to = 0.7, size = { 1, 0.5, 1 }, radius = { 2, 13 }, height = { 0.25, 0.25 }, colors = { "#ffb21f" }, fade = { 0, 1 } },
		{ shape = "Ring", motion = "expand", from = 0.12, to = 0.95, size = { 1, 0.35, 1 }, radius = { 2, 9 }, height = { 0.25, 0.25 }, colors = { "#ff5a3c" }, fade = { 0, 1 } },
		{ shape = "Vein", motion = "place", from = 0, to = 0.8, count = 8, size = { 7, 8, 8 }, radius = { 1, 2 }, height = { 0.12, 0.2 }, colors = { "#ffd21f", "#ff8a2f" }, jitter = 1, appear = 0.08, vanish = 0.4 },
		{ shape = "Cloud", motion = "burst", from = 0, to = 1.4, count = 14, size = { 2.6, 1.7, 2.6 }, at = { 0, 0.5, 0 }, speed = { 12, 24 }, tilt = { 2, 24 }, colors = { "#b89a86", "#9c7f70" }, matte = true, fade = { 0.15, 1 }, appear = 0.12, vanish = 0.8 },
		{ shape = "Chip", motion = "burst", from = 0, to = 1.1, count = 16, size = { 0.6, 0.5, 0.6 }, at = { 0, 0.3, 0 }, speed = { 12, 28 }, tilt = { 30, 75 }, gravity = 44, colors = { "#5b4a55", "#40343f" }, matte = true, appear = 0.04 },
	},
}
Config.ViraFagulha = {
	duration = 1.6,
	marks = { { 0, "Leave" } },
	light = { "#ffd21f", 20, 3 },
	layers = {
		{ shape = "Arc", motion = "orbit", from = 0, to = 0.9, count = 9, size = { 1, 0.7, 1 }, at = { 0, 4, 0 }, radius = { 5.4, 1.2 }, tilt = { 10, 88 }, spin = 1.3, colors = { "#fff6d0", "#ffd21f", "#ff5a7a" }, jitter = 0.6, appear = 0.1, vanish = 0.2 },
		{ shape = "Star", motion = "burst", from = 0.35, to = 1.6, count = 34, size = { 0.7, 0.7, 0.1 }, at = { 0, 4, 0 }, speed = { 4, 20 }, tilt = { -30, 80 }, gravity = -2, colors = { "#ffffff", "#ffe07a" }, face = true, appear = 0.08, vanish = 0.6 },
		{ shape = "Star", motion = "still", from = 0.7, to = 0.98, size = { 13, 13, 0.1 }, at = { 0, 4, 0 }, colors = { "#ffffff" }, face = true, appear = 0.06, vanish = 0.18, grow = "outQuad" },
		{ shape = "Petal", motion = "burst", from = 0.3, to = 1.6, count = 14, size = { 0.7, 0.1, 0.9 }, at = { 0, 4, 0 }, speed = { 4, 15 }, tilt = { 0, 70 }, gravity = 5, colors = { "#ff3b6b", "#2fd6a8", "#3f8cff", "#ffd21f" }, matte = true, jitter = 0.8 },
	},
}

-- Awakening: tall stars fall around the character, then the aura sits on the shoulders. AuraNoturna can be repeated while the form lasts.
Config.EstrelaCai = {
	duration = 0.6,
	marks = { { 0.06, "Hit" } },
	layers = {
		{ shape = "Star", motion = "still", from = 0, to = 0.3, size = { 3, 15, 0.1 }, at = { 0, 6, 0 }, colors = { "#e6a8ff" }, face = true, appear = 0.05, vanish = 0.2, grow = "outExpo" },
		{ shape = "Star", motion = "still", from = 0.02, to = 0.24, size = { 1.5, 10, 0.16 }, at = { 0, 6, 0 }, colors = { "#ffffff" }, face = true, appear = 0.05, vanish = 0.14, grow = "outExpo" },
		{ shape = "Star", motion = "still", from = 0.04, to = 0.2, size = { 12, 0.7, 0.1 }, at = { 0, 5.4, 0 }, colors = { "#ff8cf0" }, face = true, appear = 0.03, vanish = 0.1 },
		{ shape = "Beam", motion = "place", from = 0.03, to = 0.6, count = 10, size = { 0.12, 11, 0.12 }, radius = { 0.3, 1.5 }, height = { 3, 7 }, colors = { "#a044ff", "#7a22d8" }, jitter = 1, appear = 0.05, vanish = 0.4, stagger = 0.12 },
	},
}
Config.DominioAbre = {
	duration = 1.2,
	marks = { { 0, "Open" } },
	light = { "#c08cff", 40, 8 },
	layers = {
		{ shape = "Burst", motion = "still", from = 0, to = 0.34, size = { 18, 18, 0.3 }, at = { 0, 3.4, 0 }, colors = { "#ffffff" }, face = true, appear = 0.05, vanish = 0.2, grow = "outExpo" },
		{ shape = "Star", motion = "still", from = 0, to = 0.3, size = { 44, 6, 0.1 }, at = { 0, 3.4, 0 }, colors = { "#e6a8ff" }, face = true, appear = 0.04, vanish = 0.18, grow = "outQuad" },
		{ shape = "Ring", motion = "expand", from = 0, to = 0.8, size = { 1, 0.9, 1 }, radius = { 1, 26 }, height = { 0.4, 0.4 }, colors = { "#c08cff" }, fade = { 0, 1 } },
		{ shape = "Shard", motion = "burst", from = 0, to = 0.9, count = 30, size = { 0.24, 2, 0.24 }, at = { 0, 3.2, 0 }, speed = { 24, 64 }, tilt = { -10, 75 }, colors = { "#ffffff", "#c08cff" }, appear = 0.04 },
	},
}
Config.AuraNoturna = {
	duration = 6,
	marks = {},
	light = { "#a044ff", 20, 4 },
	layers = {
		{ shape = "Ember", motion = "place", from = 0, to = 6, count = 18, size = { 1.7, 2.5, 1.7 }, at = { 0, 3.6, 0 }, radius = { 0.5, 1.9 }, height = { -0.4, 0.8 }, colors = { "#160a2c", "#22103f" }, matte = true, jitter = 1, jump = 9, appear = 0.05, vanish = 0.6 },
		{ shape = "Ember", motion = "place", from = 0, to = 6, count = 16, size = { 1.1, 1.9, 1.1 }, at = { 0, 3.6, 0 }, radius = { 0.5, 1.7 }, height = { -0.4, 0.7 }, colors = { "#a044ff", "#c78cff", "#7a22d8" }, jitter = 1, jump = 11, appear = 0.05, vanish = 0.5 },
		{ shape = "Arc", motion = "orbit", from = 0.2, to = 5.8, count = 4, size = { 1, 0.35, 1 }, at = { 0, 3.2, 0 }, radius = { 4.6, 6.4 }, tilt = { 4, 34 }, height = { -1.4, 1.8 }, spin = 0.55, colors = { "#e6c8ff", "#c08cff" }, jitter = 0.7, appear = 0.5, vanish = 0.6 },
		{ shape = "Ember", motion = "vortex", from = 0, to = 6, count = 30, size = { 0.2, 0.2, 0.2 }, radius = { 9, 9 }, height = { 0, 9 }, spin = 0.03, colors = { "#e6c8ff", "#a044ff" }, jitter = 1, vanish = 0.8 },
		{ shape = "Ring", motion = "expand", from = 0.1, to = 1.3, size = { 1, 0.2, 1 }, radius = { 1, 7 }, height = { 0.15, 0.15 }, colors = { "#a044ff" }, fade = { 0, 1 } },
	},
}

return Config
