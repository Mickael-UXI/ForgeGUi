--!strict
-- What the server needs to know about a clip, read from its markers. Pure: the test suite runs it offline.
export type Timing = { length: number, lock: number, hit: number?, hitEnd: number?, reload: number? }

local Timing = {}

function Timing.of(clip: { length: number, markers: { { time: number, name: string } } }): Timing
	local at: { [string]: number } = {}
	local swap = 0
	for _, marker in clip.markers do
		at[marker.name] = at[marker.name] or marker.time
		if marker.name == "Grab" or marker.name == "Store" then
			swap = marker.time -- never free the player while the weapon is still changing hands
		end
	end
	return {
		length = clip.length,
		lock = math.max(at.Cancel or clip.length * 0.85, swap + 0.02),
		hit = at.Hit or at.Fire,
		hitEnd = at.HitEnd or at.Hit or at.Fire,
		reload = at.MagIn,
	}
end

return Timing
