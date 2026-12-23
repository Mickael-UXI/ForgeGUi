--!strict
-- One place that decides how much each device draws, and what this player asked not to see.
local Players = game:GetService("Players")
local UserInputService = game:GetService("UserInputService")
local UserSettings = UserSettings()

local MOBILE, DESKTOP = 0.45, 1
local LOW_LEVEL, LOW_FACTOR = 4, 0.6 -- graphics slider at 4 or less

local Quality = {}

function Quality.effects(): number
	local base = if UserInputService.TouchEnabled and not UserInputService.KeyboardEnabled then MOBILE else DESKTOP
	local level = UserSettings:GetService("UserGameSettings").SavedQualityLevel.Value
	return if level > 0 and level <= LOW_LEVEL then base * LOW_FACTOR else base
end

-- Comfort settings of this player, kept as attributes: "Flashes" (full-screen flashes and impact frames) and "Shake" (camera).
function Quality.set(key: string, on: boolean)
	Players.LocalPlayer:SetAttribute("Forge" .. key, on)
end
function Quality.allows(key: string): boolean
	return Players.LocalPlayer:GetAttribute("Forge" .. key) ~= false
end

return Quality
