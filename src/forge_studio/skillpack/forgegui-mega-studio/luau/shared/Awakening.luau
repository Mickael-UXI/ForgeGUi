--!strict
-- Plays a transformation from AwakeningConfig on a character. Only presentation: what the form gives is decided by the server.
local TweenService = game:GetService("TweenService")
local AwakeningConfig = require(script.Parent.AwakeningConfig)
local ComicCombat = require(script.Parent.ComicCombat)
local Moods = require(script.Parent.Moods)
local Scene = require(script.Parent.Scene)
local VfxDirector = require(script.Parent.VfxDirector)

local STAND = 3 -- studs from the ground to the root of an R6 or default R15 character
local HEIGHT = 5 -- studs
local WORD_SECONDS = 0.7
local GLOW = "ForgeAwakening"

local Awakening = {}

-- Yields until the scene ends. after: name of the mood to go back to. animate: optional, plays the poses of the game ("Tension", "Burst", "Form").
function Awakening.play(name: string, character: Model, after: string, animate: ((pose: string) -> ())?)
	local show = AwakeningConfig[name]
	if not show then
		error(`unknown awakening {name}`)
	end
	local root = character:FindFirstChild("HumanoidRootPart") :: BasePart?
	if not root then
		return
	end
	local body = root :: BasePart
	local feet = body.CFrame * CFrame.new(0, -STAND, 0)
	local anchored = body.Anchored
	body.Anchored = true -- nobody walks out of the scene
	local rim = Instance.new("Highlight") -- the character drinks the color of the domain
	rim.Name, rim.FillColor, rim.FillTransparency, rim.OutlineColor, rim.OutlineTransparency = GLOW, Color3.fromHex(show.wordColor), 1, Color3.fromHex(show.wordColor), 1
	rim.Parent = character
	local said = 0
	local pose = animate or function() end
	pose("Tension")

	local actions: Scene.Actions = {
		word = function(value)
			said += 1
			ComicCombat.word(show.words[(said - 1) % #show.words + 1], (feet * CFrame.new(value[1] * HEIGHT, value[2] * HEIGHT, 0)).Position, WORD_SECONDS, Color3.fromHex(show.wordColor))
		end,
		tint = function(seconds)
			Moods.apply(show.mood, seconds)
		end,
		star = function(value)
			VfxDirector.play("EstrelaCai", feet * CFrame.new(value[1] * HEIGHT, 0, value[2] * HEIGHT))
			ComicCombat.punch(0.16, 2)
		end,
		shake = function(value)
			ComicCombat.punch(value, 6)
		end,
		burst = function(_, stage)
			VfxDirector.play("DominioAbre", feet)
			stage.flash(1, 0.45)
			ComicCombat.punch(1.1, 14)
			pose("Burst")
		end,
		domain = function()
			Moods.apply(show.domain, 0)
			TweenService:Create(rim, TweenInfo.new(0.5), { FillTransparency = 0.62, OutlineTransparency = 0.25 }):Play()
		end,
		aura = function()
			VfxDirector.play(show.aura, body)
		end,
		wipe = function(value, stage)
			stage.wipe(value[1], value[2], value[3])
			pose("Form")
		end,
		release = function(_, stage)
			Moods.apply(after, 0.7)
			stage.flash(0.5, 0.5, Color3.fromHex(show.wordColor))
			TweenService:Create(rim, TweenInfo.new(0.9), { FillTransparency = 1, OutlineTransparency = 0.5 }):Play()
		end,
	}
	Scene.play(show, HEIGHT, function()
		return feet
	end, actions, function()
		return body.Parent ~= nil
	end)
	rim:Destroy()
	if body.Parent then
		body.Anchored = anchored
	end
	Moods.apply(after, 0.3)
end

return Awakening
