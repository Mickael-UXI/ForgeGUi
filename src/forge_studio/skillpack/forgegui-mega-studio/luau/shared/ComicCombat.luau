--!strict
-- Comic-book impact on the client: freeze, inverted flash frames, speed lines, sound word, camera punch.
-- Pure presentation. Damage, range and cooldown belong to the server.
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local TweenService = game:GetService("TweenService")
local Workspace = game:GetService("Workspace")
local ComicConfig = require(script.Parent.ComicConfig)
local Quality = require(script.Parent.Quality)
local VfxDirector = require(script.Parent.VfxDirector)

local BIND = "ForgeComicCamera"
local SHEET_DISTANCE = 1 -- studs in front of the camera
local LINE_COUNT = 34
local INK, PAPER = Color3.fromRGB(12, 8, 16), Color3.fromRGB(255, 250, 238)

export type Hit = {
	power: string,
	at: CFrame, -- point of contact; -z is the direction of the blow
	attacker: Model?,
	target: Model?,
	word: string?,
	wordColor: Color3?,
}

local ComicCombat = {}
local shake, zoom = 0, 0
local bound = false
local gui: ScreenGui? = nil

local function screen(): ScreenGui
	local current = gui
	if not current or not current.Parent then
		current = Instance.new("ScreenGui")
		current.Name, current.IgnoreGuiInset, current.ResetOnSpawn, current.DisplayOrder = "ForgeComic", true, false, 40
		current.Parent = Players.LocalPlayer:WaitForChild("PlayerGui")
		gui = current
	end
	return current :: ScreenGui
end

local function camera(dt: number)
	local cam = Workspace.CurrentCamera
	shake *= math.exp(-dt * 9)
	zoom *= math.exp(-dt * 8)
	if not cam or (shake < 0.01 and zoom < 0.05) then
		shake, zoom = 0, 0
		RunService:UnbindFromRenderStep(BIND)
		bound = false
		return
	end
	local t = os.clock() * 46
	cam.CFrame *= CFrame.new(math.noise(t, 1) * shake, math.noise(t, 2) * shake, 0) * CFrame.fromOrientation(0, 0, math.noise(t, 3) * shake * 0.05)
end

function ComicCombat.punch(studs: number, degrees: number)
	if not Quality.allows("Shake") then
		return
	end
	shake = math.max(shake, studs)
	local cam = Workspace.CurrentCamera
	if cam and zoom < 0.05 then
		local rest = cam.FieldOfView
		zoom = degrees
		cam.FieldOfView = rest - degrees
		TweenService:Create(cam, TweenInfo.new(0.35, Enum.EasingStyle.Back, Enum.EasingDirection.Out), { FieldOfView = rest }):Play()
	end
	if not bound then
		bound = true
		RunService:BindToRenderStep(BIND, Enum.RenderPriority.Camera.Value + 1, camera)
	end
end

-- Stops the animations of the fighters for a moment: this is what makes a hit feel heavy.
local function freeze(models: { Model }, seconds: number)
	local tracks: { [AnimationTrack]: number } = {}
	for _, model in models do
		local animator = model:FindFirstChildWhichIsA("Animator", true)
		if animator then
			for _, track in animator:GetPlayingAnimationTracks() do
				if track.Speed ~= 0 then
					tracks[track] = track.Speed
					track:AdjustSpeed(0)
				end
			end
		end
	end
	task.delay(seconds, function()
		for track, speed in tracks do
			if track.IsPlaying then
				track:AdjustSpeed(speed)
			end
		end
	end)
end

-- A plain sheet in front of the lens hides the world; the fighters shine through it as flat silhouettes,
-- because a Highlight with AlwaysOnTop is drawn over everything.
local function flash(models: { Model }, frames: { string }, seconds: number)
	if #frames == 0 or not Quality.allows("Flashes") then
		return
	end
	local sheet = Instance.new("Part")
	sheet.Name, sheet.Material, sheet.Size = "ForgeSheet", Enum.Material.Neon, Vector3.new(30, 30, 0.05)
	sheet.Anchored, sheet.CanCollide, sheet.CanQuery, sheet.CanTouch, sheet.CastShadow = true, false, false, false, false
	local marks: { Highlight } = {}
	for _, model in models do
		local mark = Instance.new("Highlight")
		mark.DepthMode, mark.FillTransparency, mark.OutlineTransparency = Enum.HighlightDepthMode.AlwaysOnTop, 0, 1
		mark.Adornee = model
		mark.Parent = sheet
		table.insert(marks, mark)
	end
	local follow = RunService.PreRender:Connect(function()
		local cam = Workspace.CurrentCamera
		if cam then
			sheet.CFrame = cam.CFrame * CFrame.new(0, 0, -SHEET_DISTANCE)
		end
	end)
	sheet.Parent = Workspace.CurrentCamera
	task.spawn(function()
		for _, kind in frames do
			local back, front = if kind == "dark" then INK else PAPER, if kind == "dark" then PAPER else INK
			sheet.Color = back
			for _, mark in marks do
				mark.FillColor = front
			end
			task.wait(seconds)
		end
		follow:Disconnect()
		sheet:Destroy()
	end)
end

function ComicCombat.speedLines(seconds: number, ink: Color3?)
	if seconds <= 0 then
		return
	end
	local holder = Instance.new("Frame")
	holder.Name, holder.Size, holder.BackgroundTransparency = "Lines", UDim2.fromScale(1, 1), 1
	holder.Parent = screen()
	local random = Random.new()
	for i = 1, LINE_COUNT do
		local angle = (i + random:NextNumber(-0.4, 0.4)) / LINE_COUNT * 2 * math.pi
		local reach = random:NextNumber(0.56, 0.74)
		local line = Instance.new("Frame")
		line.AnchorPoint = Vector2.new(0.5, 0.5)
		line.Position = UDim2.fromScale(0.5 + math.cos(angle) * reach, 0.5 + math.sin(angle) * reach)
		line.Size = UDim2.new(random:NextNumber(0.22, 0.42), 0, 0, random:NextInteger(3, 13))
		line.Rotation = math.deg(angle)
		line.BackgroundColor3 = ink or INK
		line.BorderSizePixel = 0
		local fade = Instance.new("UIGradient") -- solid at the edge of the screen, gone near the middle
		fade.Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 1), NumberSequenceKeypoint.new(0.45, 0.1), NumberSequenceKeypoint.new(1, 0) })
		fade.Parent = line
		line.Parent = holder
	end
	task.delay(seconds, function()
		holder:Destroy()
	end)
end

function ComicCombat.word(text: string, at: Vector3, seconds: number, fill: Color3?)
	local anchor = Instance.new("Attachment")
	anchor.WorldPosition = at
	anchor.Parent = Workspace.Terrain
	local board = Instance.new("BillboardGui")
	board.Size, board.AlwaysOnTop, board.LightInfluence = UDim2.fromScale(11, 4.4), true, 0
	board.StudsOffset = Vector3.new(0, 4.2, 0)
	board.Parent = anchor
	local label = Instance.new("TextLabel")
	label.BackgroundTransparency, label.Size, label.AnchorPoint, label.Position = 1, UDim2.fromScale(1, 1), Vector2.new(0.5, 0.5), UDim2.fromScale(0.5, 0.5)
	label.Text, label.TextScaled, label.Font, label.TextColor3 = text, true, Enum.Font.Bangers, fill or Color3.fromRGB(255, 176, 32)
	label.Rotation = math.random(-12, -6)
	local stroke = Instance.new("UIStroke")
	stroke.Color, stroke.Thickness = INK, 5
	stroke.Parent = label
	local scale = Instance.new("UIScale")
	scale.Scale = 1.9
	scale.Parent = label
	label.Parent = board
	TweenService:Create(scale, TweenInfo.new(0.14, Enum.EasingStyle.Back, Enum.EasingDirection.Out), { Scale = 1 }):Play()
	task.delay(seconds, function()
		local leave = TweenService:Create(scale, TweenInfo.new(0.12, Enum.EasingStyle.Quad, Enum.EasingDirection.In), { Scale = 0 })
		leave.Completed:Once(function()
			anchor:Destroy()
		end)
		leave:Play()
	end)
end

function ComicCombat.slash(root: BasePart, effect: string?)
	VfxDirector.play(effect or "SlashRed", root.CFrame)
end

function ComicCombat.hit(hit: Hit)
	local power = ComicConfig[hit.power]
	if not power then
		error(`unknown power {hit.power}`)
	end
	local models: { Model } = {}
	for _, model in { hit.attacker, hit.target } :: { Model? } do
		if model then
			table.insert(models, model)
		end
	end
	freeze(models, power.freeze)
	flash(models, power.flash, power.step)
	ComicCombat.punch(power.shake, power.zoom)
	-- the coloured strokes start on the last impact frame, not before: first contrast, then color
	task.delay(math.max(#power.flash - 1, 0) * power.step, function()
		VfxDirector.play(power.effect, hit.at)
		ComicCombat.speedLines(power.lines)
		if hit.word and power.word > 0 then
			ComicCombat.word(hit.word, hit.at.Position, power.word, hit.wordColor)
		end
	end)
end

return ComicCombat
