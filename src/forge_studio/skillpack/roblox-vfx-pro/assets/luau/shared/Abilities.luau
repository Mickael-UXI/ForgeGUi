--!strict
-- Five finished abilities. Each follows the same beats: announce, gather, silence, strike, echo.
local Config = require(script.Parent.VfxConfig) :: any
local Effects = require(script.Parent.Effects) :: any
local MagicCircle = require(script.Parent.MagicCircle) :: any
local Stage = require(script.Parent.Stage) :: any

export type Cast = { origin: CFrame, target: Vector3, shake: ((number, number) -> ())?, frame: ((Color3) -> ())? }
local Abilities: { [string]: (any, Cast, any) -> () } = {}
local UP = Vector3.new(0, 1, 0)

local function strike(stage: any, cast: Cast, time: number, power: number, color: Color3)
	stage.at(time, function()
		if cast.shake then
			cast.shake(power, 0.4)
		end
		if cast.frame and power >= 1 then
			cast.frame(color)
		end
	end)
end

local function flat(position: Vector3, lift: number): CFrame
	return CFrame.new(position + UP * lift)
end

-- Seal on the floor, three seals stacked in the sky, one column of fire through all of them.
function Abilities.meteoro(stage, cast, a)
	local p, hit = Config.palettes[a.palette], a.hit
	MagicCircle.play(stage, a.circle, a.palette, flat(cast.target, 0.1), a.radius * 2, 0, 0.7, hit - 0.45, 0.6)
	for i = 1, 3 do
		local height, size = 10.5 + i * 4.5, a.radius * (1.75 - i * 0.32)
		MagicCircle.play(stage, if i == 1 then "relogio" else "mira", a.palette, flat(cast.target, height), size, 0.22 + i * 0.1, 0.4, hit - 0.55 - i * 0.1, 0.45, true)
	end
	Effects.gather(stage, 0.45, cast.target, p, a.radius, 14, 0.25) -- then nothing, for a moment
	Effects.pillar(stage, hit - 0.05, cast.target + UP * 60, cast.target, p, a.radius * 0.75, 0.8)
	Effects.helix(stage, hit, cast.target, 22, p, a.radius * 0.5, 4, 0.75)
	Effects.impact(stage, hit, cast.target, p, a.radius)
	strike(stage, cast, hit, 1.6, p.core)
end

-- A fan of small seals opens behind the caster; each one fires a spear.
function Abilities.arsenal(stage, cast, a)
	local p, count = Config.palettes[a.palette], 7
	for i = 1, count do
		local k = (i - (count + 1) / 2) / ((count - 1) / 2) -- -1 .. 1
		local spot = (cast.origin * CFrame.new(k * 12, 8.4 - k * k * 3, 3.2 - math.abs(k) * 2.2)).Position -- a fan above the head: the caster stays in sight
		local aim = cast.target + Vector3.new(stage.random:NextNumber(-1, 1), 0, stage.random:NextNumber(-1, 1)) * a.radius * 0.6
		local forward = (aim - spot).Unit
		local side = forward:Cross(UP).Unit
		local open = 0.05 * math.abs(i - (count + 1) / 2) -- centre first, then outwards
		MagicCircle.play(stage, a.circle, a.palette, CFrame.fromMatrix(spot, side, forward), 4.4 - math.abs(k) * 0.9, open, 0.28, 1.0, 0.35, true)
		local fire, travel = 0.72 + (i % 4) * 0.09 + i * 0.012, 0.22
		local shaft, glow, shadow = Effects.streak(stage, p.core, 1, 0.4), Effects.streak(stage, p.main, 1, 0.1), Effects.streak(stage, p.dark, 0, -0.2)
		stage.during(open + 0.25, fire + travel - open - 0.25, function(_: number, elapsed: number)
			local time = open + 0.25 + elapsed
			local flight = math.clamp((time - fire) / travel, 0, 1)
			local emerge = math.min(1, elapsed / 0.3)
			local tail = if flight > 0 then spot:Lerp(aim, flight * 0.75) else spot
			local head = if flight > 0 then (spot + forward * 4.6):Lerp(aim, flight) else spot + forward * 4.6 * Stage.ease.back(emerge)
			local alpha = if flight >= 1 then 0 else 1
			shaft(tail, head, 0.24, alpha)
			glow(tail, head + forward * 0.3, 0.6, alpha)
			shadow(tail, head, 1.0, alpha * 0.7)
		end)
		Effects.impact(stage, fire + travel, aim, p, 3.6)
		strike(stage, cast, fire + travel, 0.35, p.core)
	end
end

-- Cuts appear, nothing happens for a beat, then every line opens at once.
function Abilities.corte_vazio(stage, cast, a)
	local p, hit = Config.palettes[a.palette], a.hit
	local centre = cast.target + UP * 3.2
	local face = CFrame.lookAt(centre, Vector3.new(cast.origin.X, centre.Y, cast.origin.Z)) * CFrame.Angles(0, math.pi, 0)
	for i, tilt in { -28, 36, 8 } do
		local swing = face * CFrame.new(0, 0, a.radius * 0.45) * CFrame.Angles(0, 0, math.rad(tilt))
		local way = if i % 2 == 0 then -1 else 1
		Effects.slash(stage, 0.04 + i * 0.085, swing, p, { radius = a.radius * (0.72 + i * 0.09), from = 105 * way, to = -100 * way, width = 2.6, time = 0.13, linger = 0.26 })
		strike(stage, cast, 0.06 + i * 0.085, 0.25, p.core)
	end
	for i = 1, 9 do -- the lines left hanging in the air
		local angle = stage.random:NextNumber(0, math.pi)
		local direction = (face * CFrame.Angles(0, stage.random:NextNumber(-0.5, 0.5), angle)).RightVector
		local middle = centre + Vector3.new(stage.random:NextNumber(-1, 1), stage.random:NextNumber(-0.8, 0.8), stage.random:NextNumber(-1, 1)) * 2.4
		local reach = a.radius * stage.random:NextNumber(0.6, 1.15)
		local black, light, born = Effects.streak(stage, p.dark, 0, 0.1), Effects.streak(stage, if i % 2 == 0 then p.core else p.main, 1, 0.3), 0.36 + i * 0.022
		black(middle, middle, 0, 0)
		light(middle, middle, 0, 0)
		stage.during(born, hit - born + 0.42, function(_: number, elapsed: number)
			local time = born + elapsed
			local grow = Stage.ease.snap(math.min(elapsed / 0.09, 1))
			local burst = math.clamp((time - hit) / 0.42, 0, 1)
			local width = if time < hit then 0.07 else 1.7 * Stage.ease.bump(burst)
			light(middle - direction * reach * grow, middle + direction * reach * grow, width, 1 - burst ^ 2)
			black(middle - direction * reach * grow, middle + direction * reach * grow, width * 1.7, (1 - burst) * (if time < hit then 0.5 else 0.9))
		end)
	end
	Effects.impact(stage, hit, cast.target, p, a.radius * 0.6)
	strike(stage, cast, hit, 1.2, p.dark)
end

-- Clock on the floor, eight bars of ice, a ring that comes down and closes.
function Abilities.prisao(stage, cast, a)
	local p, hit = Config.palettes[a.palette], a.hit
	MagicCircle.play(stage, a.circle, a.palette, flat(cast.target, 0.1), a.radius * 2.2, 0, 0.55, hit - 0.3, 0.6)
	local ring = MagicCircle.new(stage, "mira", a.palette, flat(cast.target, 13), a.radius * 1.7, true)
	stage.during(0.45, hit - 0.45 + 0.4, function(_: number, elapsed: number)
		local drop = math.clamp((elapsed - 0.55) / (hit - 1.0), 0, 1)
		ring.part.CFrame = flat(cast.target, 13 - 9.5 * Stage.ease.inn(drop))
		ring.pose(math.min(elapsed / 0.35, 1), elapsed, math.clamp((elapsed - (hit - 0.45)) / 0.4, 0, 1))
	end)
	for i = 1, 8 do
		local angle = math.pi * 2 * i / 8
		local out = Vector3.new(math.cos(angle), 0, math.sin(angle))
		local foot, born = cast.target + out * a.radius * 0.8, 0.4 + (i % 4) * 0.06
		local dark, bar, core = Effects.streak(stage, p.dark, 0, -0.2), Effects.streak(stage, p.deep, 0.8, 0), Effects.streak(stage, p.core, 1, 0.3)
		stage.during(born, hit - born + 0.35, function(_: number, elapsed: number)
			local time = born + elapsed
			local grow = Stage.ease.back(math.min(elapsed / 0.22, 1))
			local leave = math.clamp((time - hit) / 0.35, 0, 1)
			local lean = 1 - 0.5 * Stage.ease.inn(math.clamp((time - 1.0) / (hit - 1.0), 0, 1)) -- tips close in
			local tip = cast.target + out * a.radius * 0.8 * lean + UP * 10.5 * grow
			dark(foot, tip, 1.7 * (1 - leave), 0.7 * (1 - leave))
			bar(foot, tip, 1.15 * (1 - leave), 1 - leave)
			core(foot, tip, 0.4 * (1 - leave), 1 - leave)
		end)
		Effects.sparks(stage, born, foot, p, 3, 14, 0.4)
	end
	Effects.impact(stage, hit, cast.target + UP * 0.5, p, a.radius * 0.85)
	strike(stage, cast, hit, 1.1, p.core)
end

-- A seal on the ground calls bolts closer and closer, until the last one strikes the centre.
function Abilities.tempestade(stage, cast, a)
	local p, hit = Config.palettes[a.palette], a.hit
	MagicCircle.play(stage, a.circle, a.palette, flat(cast.target, 0.1), a.radius * 2, 0, 0.5, hit + 0.1, 0.6)
	local cloud = cast.target + UP * 34
	local count = 6
	for i = 1, count do
		local k = i / count
		local time = 0.35 + 0.62 * k ^ 0.7 -- faster and faster
		local angle = i * 2.4 -- golden angle: never two in the same place
		local away = Vector3.new(math.cos(angle), 0, math.sin(angle)) * a.radius * (1.02 - 0.55 * k)
		local foot = cast.target + away
		Effects.lightning(stage, time, cloud + away * 0.6, foot, p, 0.32, 0.2, 1)
		Effects.shockwave(stage, time, flat(foot, 0.12), p.main, 5, 0.3, 40)
		Effects.sparks(stage, time, foot, p, 4, 16, 0.4)
		strike(stage, cast, time, 0.2, p.core)
	end
	for i = 1, 3 do -- the final one is three bolts in the same channel
		Effects.lightning(stage, hit + (i - 1) * 0.03, cloud, cast.target, p, 1.0 - i * 0.18, 0.5, 4)
	end
	for i = 1, 5 do -- and crawls outwards over the floor
		local angle = math.pi * 2 * i / 5 + stage.random:NextNumber(-0.3, 0.3)
		local out = Vector3.new(math.cos(angle), 0, math.sin(angle)) * a.radius * stage.random:NextNumber(0.8, 1.2)
		Effects.lightning(stage, hit + 0.04, cast.target + UP * 0.4, cast.target + out + UP * 0.4, p, 0.3, 0.42, 1)
	end
	Effects.impact(stage, hit, cast.target, p, a.radius * 0.8)
	strike(stage, cast, hit, 1.5, p.core)
end

function Abilities.play(name: string, cast: Cast, seed: number?): any
	local config = Config.abilities[name]
	assert(config and Abilities[name], `unknown ability {name}`)
	return Stage.play(config.duration, function(stage)
		Abilities[name](stage, cast, config)
	end, seed)
end

return Abilities
