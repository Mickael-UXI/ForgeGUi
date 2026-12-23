--!strict
-- Shake and impact frames. Both respect the player's settings in VfxConfig (shake, flashes).
local Lighting = game:GetService("Lighting")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Config = require(ReplicatedStorage:WaitForChild("Vfx"):WaitForChild("VfxConfig")) :: any
local CameraFx = {}

type Shake = { power: number, left: number, time: number }
local shakes: { Shake } = {}
local seed = 0

-- After the camera script, so the offset never accumulates.
RunService:BindToRenderStep("VfxShake", Enum.RenderPriority.Camera.Value + 1, function(dt)
	local total = 0
	for index = #shakes, 1, -1 do
		local shake = shakes[index]
		shake.left -= dt
		if shake.left <= 0 then
			table.remove(shakes, index)
		else
			total = math.max(total, shake.power * (shake.left / shake.time) ^ 2) -- strongest wins, they do not add up
		end
	end
	local camera = workspace.CurrentCamera
	if total > 0.001 and camera then
		seed += dt * 22
		local function noise(k: number): number
			return math.noise(seed, k, 0) * total
		end
		camera.CFrame *= CFrame.new(noise(1) * 0.5, noise(2) * 0.5, 0) * CFrame.Angles(math.rad(noise(3) * 2), math.rad(noise(4) * 2), math.rad(noise(5) * 2.6))
	end
end)

function CameraFx.shake(power: number, seconds: number, from: Vector3?)
	local camera = workspace.CurrentCamera
	local distance = if from and camera then (camera.CFrame.Position - from).Magnitude else 0
	local strength = power * Config.shake * math.clamp(1 - (distance - 30) / 90, 0, 1)
	if strength > 0 then
		table.insert(shakes, { power = strength, left = seconds, time = seconds })
	end
end

local lastFrame = 0
-- One short high-contrast frame at the moment of the hit. At most one per half second.
function CameraFx.impactFrame(tint: Color3)
	if not Config.flashes or os.clock() - lastFrame < 0.5 then
		return
	end
	lastFrame = os.clock()
	local grade = Instance.new("ColorCorrectionEffect")
	grade.TintColor, grade.Contrast, grade.Saturation = Color3.new(1, 1, 1):Lerp(tint, 0.5), 0.9, -1
	grade.Parent = Lighting
	task.delay(0.05, function()
		grade.Contrast, grade.Saturation, grade.Brightness = 0.25, -0.35, 0.06
		task.wait(0.05)
		grade:Destroy()
	end)
end

return CameraFx
