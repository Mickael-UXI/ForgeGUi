--!strict
-- Plays an arrival from BossConfig on the client, on top of Scene.
local TweenService = game:GetService("TweenService")
local AnimPlayer = require(script.Parent.AnimPlayer)
local BossConfig = require(script.Parent.BossConfig)
local ComicCombat = require(script.Parent.ComicCombat)
local CreatureRig = require(script.Parent.CreatureRig)
local Moods = require(script.Parent.Moods)
local Scene = require(script.Parent.Scene)
local VfxDirector = require(script.Parent.VfxDirector)

local BURIED = 1.15 -- creature heights below the ground before it rises

local BossIntro = {}

-- Yields until the arrival ends. ground: where the boss stands, looking at the arena.
function BossIntro.play(name: string, rig: CreatureRig.Rig, player: AnimPlayer.Player, ground: CFrame)
	local intro = BossConfig[name]
	if not intro then
		error(`unknown intro {name}`)
	end
	local height = (rig.data.high[2] - rig.data.low[2]) * rig.size
	Moods.apply(intro.mood, 0.6)
	local glow = Instance.new("PointLight") -- behind the boss, so it arrives as a silhouette
	glow.Color, glow.Range, glow.Brightness = Color3.fromRGB(196, 206, 255), 60, 0
	glow.Parent = rig.root
	local depth = Instance.new("NumberValue") -- 1 buried, 0 standing
	depth.Value = 1

	local actions: Scene.Actions = {
		lightning = function(value, stage)
			VfxDirector.play("Lightning", ground * CFrame.new(value[1] * height, 0, value[2] * height))
			stage.flash(0.75)
		end,
		shake = function(value)
			ComicCombat.punch(value, 0)
		end,
		rise = function(value)
			TweenService:Create(depth, TweenInfo.new(value, Enum.EasingStyle.Quart, Enum.EasingDirection.Out), { Value = 0 }):Play()
			TweenService:Create(glow, TweenInfo.new(value), { Brightness = 9 }):Play()
		end,
		eyes = function(_, stage)
			stage.flash(0.35)
		end,
		play = function(value)
			player:play(value, "Idle")
		end,
		roar = function()
			local head = rig.joints.Head
			VfxDirector.play("RoarWave", if head then CFrame.new(head.main.Position) * ground.Rotation else ground * CFrame.new(0, height * 0.8, 0))
			ComicCombat.speedLines(0.5, Color3.new(1, 1, 1))
		end,
		title = function(_, stage)
			stage.title(intro.title, 0.72, 0.17, Color3.fromRGB(255, 190, 60))
			stage.title(intro.subtitle, 0.84, 0.06, Color3.new(1, 1, 1))
		end,
	}
	CreatureRig.place(rig, ground * CFrame.new(0, -height * BURIED, 0))
	player:play("Idle", nil, 0)
	Scene.play(intro, height, function()
		return ground
	end, actions, function()
		return rig.model.Parent ~= nil
	end, function()
		CreatureRig.place(rig, ground * CFrame.new(0, -height * BURIED * depth.Value, 0))
	end)
	if rig.model.Parent then
		CreatureRig.place(rig, ground)
	end
	depth:Destroy()
	glow:Destroy()
end

return BossIntro
