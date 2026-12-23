--!strict
-- Any cutscene on the client: shots, cues, cinema bars, skip button. The camera always comes back, also when the scene is skipped or its subject disappears.
-- BossIntro and Awakening are lists of actions on top of this.
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local TweenService = game:GetService("TweenService")
local Workspace = game:GetService("Workspace")
local AnimMath = require(script.Parent.AnimMath)
local Quality = require(script.Parent.Quality)
local SceneTypes = require(script.Parent.SceneTypes)
local Strings = require(script.Parent.Strings)

local SOFT = 0.25 -- strongest flash for players who turned strong flashes off
local BAR = 0.11 -- part of the screen height covered by each cinema bar

type Shot = SceneTypes.Shot
type Cue = SceneTypes.Cue
export type Script = SceneTypes.Script
export type Stage = {
	gui: ScreenGui,
	flash: (strength: number, seconds: number?, color: Color3?) -> (),
	wipe: (colors: { string }, seconds: number, turn: number) -> (),
	title: (content: string, y: number, height: number, color: Color3) -> TextLabel,
}
export type Actions = { [string]: (value: any, stage: Stage) -> () }

local Scene = {}

local function vec(v: { number }, k: number): Vector3
	return Vector3.new(v[1], v[2], v[3]) * k
end

local function lookFrom(eye: Vector3, target: Vector3): CFrame
	return CFrame.lookAt(eye, target, if math.abs((target - eye).Unit.Y) > 0.98 then -Vector3.zAxis else Vector3.yAxis)
end

local function build(script_: Script, onSkip: () -> ()): Stage
	local gui = Instance.new("ScreenGui")
	gui.Name, gui.IgnoreGuiInset, gui.ResetOnSpawn, gui.DisplayOrder = "ForgeScene", true, false, 50
	local colors = script_.bars or { "#000000" }
	for _, side in { 0, 1 } do
		for i, hex in colors do -- one bar per color: the inner ones are a little taller and lie behind
			local bar = Instance.new("Frame")
			bar.BackgroundColor3, bar.BorderSizePixel, bar.ZIndex = Color3.fromHex(hex), 0, 4 - math.min(i, 3)
			bar.AnchorPoint, bar.Position, bar.Size = Vector2.new(0, side), UDim2.fromScale(0, side), UDim2.fromScale(1, 0)
			bar.Parent = gui
			TweenService:Create(bar, TweenInfo.new(0.35 + 0.08 * i, Enum.EasingStyle.Quart, Enum.EasingDirection.Out), { Size = UDim2.fromScale(1, BAR + 0.018 * (i - 1)) }):Play()
		end
	end
	local sheet = Instance.new("Frame")
	sheet.BackgroundTransparency, sheet.BorderSizePixel, sheet.Size, sheet.ZIndex = 1, 0, UDim2.fromScale(1, 1), 5
	sheet.Parent = gui
	local skip = Instance.new("TextButton")
	skip.AnchorPoint, skip.Position, skip.Size = Vector2.new(1, 1), UDim2.new(1, -24, 1, -24), UDim2.fromOffset(120, 48)
	skip.Text, skip.Font, skip.TextSize, skip.TextColor3, skip.BackgroundColor3, skip.BackgroundTransparency = Strings.Skip, Enum.Font.FredokaOne, 22, Color3.new(1, 1, 1), Color3.new(0, 0, 0), 0.45
	skip.ZIndex = 6
	skip.Activated:Once(function()
		onSkip()
	end)
	skip.Parent = gui
	return {
		gui = gui,
		flash = function(strength, seconds, color)
			sheet.BackgroundColor3, sheet.BackgroundTransparency = color or Color3.new(1, 1, 1), 1 - (if Quality.allows("Flashes") then strength else math.min(strength, SOFT))
			TweenService:Create(sheet, TweenInfo.new(seconds or 0.28, Enum.EasingStyle.Quad, Enum.EasingDirection.Out), { BackgroundTransparency = 1 }):Play()
		end,
		-- A slanted band of energy crosses the screen; the cut to the next shot hides behind it.
		wipe = function(bands, seconds, turn)
			local holder = Instance.new("Frame")
			holder.BackgroundTransparency, holder.AnchorPoint, holder.Size, holder.Rotation, holder.ZIndex = 1, Vector2.new(0.5, 0.5), UDim2.fromScale(1.8, 0.34), turn, 4
			holder.Position = UDim2.fromScale(0.5, 1.4)
			for i, hex in bands do
				local band = Instance.new("Frame")
				band.BackgroundColor3, band.BorderSizePixel, band.AnchorPoint, band.ZIndex = Color3.fromHex(hex), 0, Vector2.new(0.5, 0.5), 3 + i
				band.Position, band.Size = UDim2.fromScale(0.5, 0.5), UDim2.fromScale(1, 1 - (i - 1) / #bands)
				band.Parent = holder
			end
			holder.Parent = gui
			local move = TweenService:Create(holder, TweenInfo.new(seconds, Enum.EasingStyle.Quad, Enum.EasingDirection.InOut), { Position = UDim2.fromScale(0.5, -0.4) })
			move.Completed:Once(function()
				holder:Destroy()
			end)
			move:Play()
		end,
		title = function(content, y, height, color)
			local label = Instance.new("TextLabel")
			label.BackgroundTransparency, label.AnchorPoint, label.Position, label.Size, label.ZIndex = 1, Vector2.new(0.5, 0.5), UDim2.fromScale(0.5, y), UDim2.fromScale(0.8, height), 5
			label.Text, label.TextScaled, label.Font, label.TextColor3 = content, true, Enum.Font.Bangers, color
			local stroke = Instance.new("UIStroke")
			stroke.Thickness, stroke.Color = 5, Color3.fromRGB(12, 8, 16)
			stroke.Parent = label
			local scale = Instance.new("UIScale")
			scale.Scale = 2.4
			scale.Parent = label
			label.Parent = gui
			TweenService:Create(scale, TweenInfo.new(0.22, Enum.EasingStyle.Back, Enum.EasingDirection.Out), { Scale = 1 }):Play()
			return label
		end,
	}
end

-- Yields until the scene ends. ground: feet of the subject. alive: false stops the scene. step: called every frame with the time.
function Scene.play(script_: Script, height: number, ground: () -> CFrame, actions: Actions, alive: () -> boolean, step: ((time: number) -> ())?)
	local cam = Workspace.CurrentCamera
	if not cam then
		return
	end
	local oldType, oldFov = cam.CameraType, cam.FieldOfView
	cam.CameraType = Enum.CameraType.Scriptable
	local skipped = false
	local stage = build(script_, function()
		skipped = true
	end)
	stage.gui.Parent = Players.LocalPlayer:WaitForChild("PlayerGui")
	local cues = table.clone(script_.cues)
	table.sort(cues, function(a: Cue, b: Cue)
		return a.at < b.at
	end)
	local time, cue = 0, 1
	while not skipped and time < script_.duration and alive() do
		time += RunService.RenderStepped:Wait()
		while cues[cue] and cues[cue].at <= time do
			local action = actions[cues[cue].kind]
			if not action then
				error(`unknown cue {cues[cue].kind}`)
			end
			action(cues[cue].value, stage)
			cue += 1
		end
		if step then
			step(time)
		end
		local index = 1
		for i, shot in script_.shots do
			if shot.at <= time then
				index = i
			end
		end
		local shot, after = script_.shots[index], script_.shots[index + 1]
		local length = (if after then after.at else script_.duration) - shot.at
		local x = AnimMath.Ease[shot.ease or "outCubic"](math.clamp((time - shot.at) / length, 0, 1))
		local eye = vec(shot.eye, height):Lerp(vec(shot.toEye or shot.eye, height), x)
		local target = vec(shot.look, height):Lerp(vec(shot.toLook or shot.look, height), x)
		local base = ground()
		cam.FieldOfView = shot.fov
		cam.CFrame = lookFrom(base * eye, base * target)
	end
	stage.gui:Destroy()
	cam.FieldOfView = oldFov
	cam.CameraType = if oldType == Enum.CameraType.Scriptable then Enum.CameraType.Custom else oldType
end

return Scene
