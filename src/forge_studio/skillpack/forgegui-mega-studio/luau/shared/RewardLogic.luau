--!strict
-- Pure rules of the daily reward, run on the server. Missing a day never resets the sequence.
local RewardConfig = require(script.Parent.RewardConfig)

export type Profile = { claimed: number, lastDay: number }
export type Status = { claimed: number, next: number, ready: boolean, wait: number }

local COUNT = #RewardConfig.days
local RewardLogic = {}

function RewardLogic.new(): Profile
	return { claimed = 0, lastDay = 0 }
end

local function today(now: number): (number, number)
	local shifted = now - RewardConfig.resetHour * 3600
	local day = math.floor(shifted / RewardConfig.secondsPerDay)
	return day, RewardConfig.secondsPerDay - shifted % RewardConfig.secondsPerDay
end

-- claimed: 0..7 days already taken in this round; a finished round starts again on the next day.
function RewardLogic.status(profile: Profile, now: number): Status
	local day, rest = today(now)
	local ready = day > profile.lastDay
	local claimed = if ready and profile.claimed >= COUNT then 0 else profile.claimed
	return { claimed = claimed, next = math.min(claimed + 1, COUNT), ready = ready, wait = if ready then 0 else rest }
end

-- Returns the new profile and the reward, or nil when there is nothing to take. Never changes the profile it receives.
function RewardLogic.claim(profile: Profile, now: number): (Profile?, RewardConfig.Reward?)
	local status = RewardLogic.status(profile, now)
	if not status.ready then
		return nil, nil
	end
	return { claimed = status.next, lastDay = (today(now)) }, RewardConfig.days[status.next]
end

return RewardLogic
