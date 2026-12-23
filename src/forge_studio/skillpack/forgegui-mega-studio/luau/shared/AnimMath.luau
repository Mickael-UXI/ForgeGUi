--!strict
-- Same curves as blender/forgekit/rig.py, so the preview and the game show the same motion.
export type Channel = { keys: { { any } }?, wave: { number }? }
export type Anim = { duration: number, loop: boolean, tracks: { [string]: { [string]: Channel } }, marks: { { any } } }
export type PartData = { name: string, center: { number }, size: { number }, neon: { number }?, tris: number }
export type PieceData = { name: string, parent: string?, pivot: { number }, parts: { PartData } }
export type RigData = {
	name: string,
	pitch: number,
	low: { number },
	high: { number },
	pieces: { PieceData },
	anims: { [string]: Anim },
}

local BACK, BACK1 = 1.70158, 2.70158
local ELASTIC = 2 * math.pi / 3

local Ease: { [string]: (number) -> number } = {
	linear = function(x) return x end,
	hold = function(x) return if x < 1 then 0 else 1 end,
	inQuad = function(x) return x * x end,
	outQuad = function(x) return 1 - (1 - x) ^ 2 end,
	inCubic = function(x) return x ^ 3 end,
	outCubic = function(x) return 1 - (1 - x) ^ 3 end,
	inOutSine = function(x) return 0.5 - 0.5 * math.cos(math.pi * x) end,
	inOutCubic = function(x) return if x < 0.5 then 4 * x ^ 3 else 1 - (2 - 2 * x) ^ 3 / 2 end,
	inOutQuad = function(x) return if x < 0.5 then 2 * x * x else 1 - (2 - 2 * x) ^ 2 / 2 end,
	inBack = function(x) return BACK1 * x ^ 3 - BACK * x * x end,
	inExpo = function(x) return if x <= 0 then 0 else 2 ^ (10 * x - 10) end,
	outExpo = function(x) return if x >= 1 then 1 else 1 - 2 ^ (-10 * x) end,
	outBack = function(x) return 1 + BACK1 * (x - 1) ^ 3 + BACK * (x - 1) ^ 2 end,
	outElastic = function(x)
		return if x <= 0 or x >= 1 then x else 2 ^ (-10 * x) * math.sin((x * 10 - 0.75) * ELASTIC) + 1
	end,
}

local AnimMath = { Ease = Ease }

function AnimMath.value(channel: Channel?, t: number, duration: number, rest: number): number
	if not channel then
		return rest
	end
	local out = 0
	local keys = channel.keys
	if keys then
		local count = #keys
		if t <= keys[1][1] then
			out = keys[1][2]
		elseif t >= keys[count][1] then
			out = keys[count][2]
		else
			for i = 1, count - 1 do
				local a, b = keys[i], keys[i + 1]
				if t <= b[1] then
					out = a[2] + (b[2] - a[2]) * Ease[b[3]]((t - a[1]) / math.max(b[1] - a[1], 1e-6))
					break
				end
			end
		end
	end
	local wave = channel.wave
	if wave then
		out += (wave[4] or 0) + wave[1] * math.sin(2 * math.pi * ((wave[2] or 1) * t / duration + (wave[3] or 0)))
	end
	return out
end

-- Offset of a piece from its rest pose, in the space of its joint, and its scale.
function AnimMath.delta(anim: Anim, piece: string, t: number): (CFrame, number)
	local track = anim.tracks[piece]
	if not track then
		return CFrame.identity, 1
	end
	local d = anim.duration
	local function get(name: string, rest: number): number
		return AnimMath.value(track[name], t, d, rest)
	end
	return CFrame.new(get("x", 0), get("y", 0), get("z", 0))
		* CFrame.fromOrientation(math.rad(get("rx", 0)), math.rad(get("ry", 0)), math.rad(get("rz", 0))),
		math.max(get("s", 1), 1e-3)
end

return AnimMath
