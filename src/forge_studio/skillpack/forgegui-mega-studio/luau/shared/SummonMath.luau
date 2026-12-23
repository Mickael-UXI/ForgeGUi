--!strict
-- Pure: where the creature is, what it plays and how visible it is at second t. The game and scripts/summon.py share it.
local AnimMath = require(script.Parent.AnimMath)
local SummonConfig = require(script.Parent.SummonConfig)

export type State = { place: Vector3, act: string, actTime: number, seen: number }

local SummonMath = {}

function SummonMath.at(summon: SummonConfig.Summon, durations: { [string]: number }, t: number): State
	local path = summon.path
	local place = path[1].to
	local spot = Vector3.new(place[1], place[2], place[3])
	for i = 2, #path do
		local a, b = path[i - 1], path[i]
		if t > a.at then
			local x = AnimMath.Ease[b.ease or "inOutSine"](math.clamp((t - a.at) / (b.at - a.at), 0, 1))
			spot = Vector3.new(a.to[1], a.to[2], a.to[3]):Lerp(Vector3.new(b.to[1], b.to[2], b.to[3]), x)
		end
	end
	local act, since = summon.acts[1].name, summon.acts[1].at
	for _, entry in summon.acts do
		if entry.at <= t then
			act, since = entry.name, entry.at
			local length = durations[entry.name] or math.huge
			if entry.after and t - entry.at >= length then
				act, since = entry.after, entry.at + length
			end
		end
	end
	local shown = math.clamp((t - summon.appear[1]) / (summon.appear[2] - summon.appear[1]), 0, 1)
	local left = math.clamp((summon.vanish[2] - t) / (summon.vanish[2] - summon.vanish[1]), 0, 1)
	return { place = spot, act = act, actTime = math.max(t - since, 0), seen = math.min(shown, left) }
end

return SummonMath
