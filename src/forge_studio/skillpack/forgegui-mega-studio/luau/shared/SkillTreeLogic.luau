--!strict
-- Pure rules of the tree. The server decides with them; the client uses the same functions only to draw.
local Config = require(script.Parent.SkillTreeConfig)

export type Levels = { [string]: number }
local SkillTreeLogic = {}

function SkillTreeLogic.level(levels: Levels, id: string): number
	local skill = Config.skills[id]
	return if skill then math.clamp(math.floor(levels[id] or 0), 0, skill.max) else 0
end

function SkillTreeLogic.price(id: string, level: number): number
	local skill = Config.skills[id]
	return math.floor(skill.base * skill.growth ^ level)
end

function SkillTreeLogic.unlocked(levels: Levels, id: string): boolean
	local skill = Config.skills[id]
	if not skill then
		return false
	end
	local parent = skill.parent
	return parent == nil or SkillTreeLogic.level(levels, parent) >= math.min(Config.unlockAt, Config.skills[parent].max)
end

-- Returns new levels and the price, or nil and the reason. The tables received are never changed.
function SkillTreeLogic.buy(levels: Levels, id: unknown, money: number): (Levels?, number | string)
	if type(id) ~= "string" or not Config.skills[id] then
		return nil, "unknown"
	end
	local level = SkillTreeLogic.level(levels, id)
	if level >= Config.skills[id].max then
		return nil, "max"
	elseif not SkillTreeLogic.unlocked(levels, id) then
		return nil, "locked"
	end
	local price = SkillTreeLogic.price(id, level)
	if money < price then
		return nil, "money"
	end
	local after = table.clone(levels)
	after[id] = level + 1
	return after, price
end

return SkillTreeLogic
