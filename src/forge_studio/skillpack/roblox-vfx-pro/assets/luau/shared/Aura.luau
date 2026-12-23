--!strict
-- A continuous aura around a character: calm seal under the feet, flames that climb and bend, slow embers.
-- local stop = Aura.attach(root, "fogo", 1)   ...   stop()
local Config = require(script.Parent.VfxConfig) :: any
local Effects = require(script.Parent.Effects) :: any
local MagicCircle = require(script.Parent.MagicCircle) :: any
local Stage = require(script.Parent.Stage) :: any

local Aura = {}

-- root: HumanoidRootPart. power: 0.5 discreet, 1 normal, 2 transformed. Fades in and out by itself.
function Aura.attach(root: BasePart, paletteName: string, power: number): () -> ()
	local p = Config.palettes[paletteName]
	assert(p, `unknown palette {paletteName}`)
	local leaving: number? = nil
	local stage = Stage.play(math.huge, function(stage: any)
		local circle = MagicCircle.new(stage, "aura", paletteName, root.CFrame, 6.5 + power * 1.5)
		local lamp = stage.add("PointLight", { Color = p.main, Range = 10 + power * 4, Brightness = 0, Shadows = false }, circle.part)
		local flames = {}
		local tongues = math.max(6, math.floor((9 + power * 6) * Config.quality))
		for i = 1, tongues do
			flames[i] = { draw = Effects.flame(stage, p), angle = math.pi * 2 * i / tongues, offset = stage.random:NextNumber(0, 1), speed = stage.random:NextNumber(0.9, 1.5), reach = stage.random:NextNumber(0.7, 1.25) }
		end
		stage.during(0, math.huge, function(_: number, elapsed: number)
			if not root.Parent then
				stage.cancel()
				return
			end
			local fade = math.min(1, elapsed / 0.5)
			if leaving then
				fade = math.max(0, 1 - (stage.time - leaving) / 0.45)
				if fade <= 0 then
					stage.cancel()
					return
				end
			end
			local feet = root.Position - Vector3.new(0, root.Size.Y / 2 + 1.9, 0)
			circle.part.CFrame = CFrame.new(feet)
			circle.pose(math.min(1, elapsed / 0.6), elapsed, if leaving then 1 - fade else 0)
			lamp.Brightness = fade * power * (1.4 + 0.3 * math.sin(elapsed * 6))
			local drift = root.AssemblyLinearVelocity * -0.035 -- flames lag behind while running
			for _, flame in flames do
				-- each tongue licks up from the ground, stretches, detaches and starts again
				local life = (elapsed * flame.speed + flame.offset) % 1
				local angle = flame.angle + 0.25 * math.sin(elapsed * 1.7 + flame.offset * 9)
				local around = Vector3.new(math.cos(angle), 0, math.sin(angle))
				local across = Vector3.new(-around.Z, 0, around.X)
				local tall = (3.6 + 1.9 * power) * flame.reach
				local low = feet + around * (1.75 - life * 0.35) + Vector3.new(0, tall * 0.55 * life ^ 1.6, 0) + drift * life
				local high = feet + around * (1.55 - life * 0.75) + Vector3.new(0, tall * (0.35 + 0.65 * math.min(1, life * 1.6)) + life * 0.8, 0) + drift * (life + 0.6)
				local sway = across * math.sin(elapsed * 7 + flame.offset * 20) * 1.5 + around * 0.8
				flame.draw(low, high, sway, 1.15 * power ^ 0.4 * (1 - life * 0.45), math.sin(life * math.pi) ^ 0.7 * fade)
			end
		end)
	end)
	return function()
		leaving = leaving or stage.time
	end
end

return Aura
