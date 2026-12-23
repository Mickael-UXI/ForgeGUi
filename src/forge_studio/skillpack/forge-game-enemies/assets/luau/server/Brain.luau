--!strict
--[[
	Brain: what an enemy decides, without knowing how it is done. It gets a few distances and the time,
	and answers with an order. So it can be tried without a world, and every enemy uses the same rules.
]]
export type Traits = { sight: number, leash: number, reach: number, windUp: number, recover: number }
export type State = "idle" | "chase" | "windUp" | "recover" | "home"
export type Mind = { state: State, since: number }
export type Senses = {
	now: number,
	target: number?, -- how far the nearest player is that it could fight, or nil
	seen: boolean, -- nothing stands between them
	home: number, -- how far it is from its own place
}
export type Order = "stand" | "chase" | "windUp" | "strike" | "goHome" | "arrive"

local AT_HOME = 4
local STILL_REMEMBERS = 1.5 -- once angry it follows a bit further than it sees

local Brain = {}

function Brain.new(now: number): Mind
	return { state = "idle", since = now }
end

function Brain.think(traits: Traits, mind: Mind, senses: Senses): Order
	local function turn(state: State)
		mind.state, mind.since = state, senses.now
	end
	local waited = senses.now - mind.since
	local target = senses.target

	-- A strike that began is finished, wherever the player went meanwhile. That is what makes it fair.
	if mind.state == "windUp" then
		if waited < traits.windUp then
			return "stand"
		end
		turn("recover")
		return "strike"
	elseif mind.state == "recover" then
		if waited < traits.recover then
			return "stand"
		end
		turn("chase")
	end

	if mind.state == "home" then -- nothing distracts it, or a player could pull it across the map
		if senses.home > AT_HOME then
			return "goHome"
		end
		turn("idle")
		return "arrive"
	end

	if senses.home > traits.leash then
		turn("home")
		return "goHome"
	end

	if mind.state == "idle" then
		if not target or target > traits.sight or not senses.seen then
			return "stand"
		end
		turn("chase")
	end

	if not target or target > traits.sight * STILL_REMEMBERS then
		turn("home")
		return "goHome"
	elseif target <= traits.reach and senses.seen then
		turn("windUp")
		return "windUp"
	end
	return "chase"
end

return Brain
