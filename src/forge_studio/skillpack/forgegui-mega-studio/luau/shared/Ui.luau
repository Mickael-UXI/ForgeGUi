--!strict
-- Interface kit. Sizes are written in design pixels (screen 760 tall) and stored as Scale, so every screen keeps its proportions.
local TweenService = game:GetService("TweenService")
local RunService = game:GetService("RunService")
local Workspace = game:GetService("Workspace")
local Assets = require(script.Parent.Assets)
local Themes = require(script.Parent.Themes)

local DESIGN_HEIGHT = 760
local SMALL = 500 -- a screen lower than this many pixels is a phone lying down
local FILL, MAX_FIT = 0.95, 1.7 -- how much of a phone a window takes, and the most it may grow for that
local MIN_FACTOR, MAX_FACTOR = 0.5, 2
local THUMB, MAX_REACH = 44, 12 -- smallest comfortable touch in pixels, and how far a button may listen outside its drawing
local WHITE = Color3.new(1, 1, 1)
local BLACK = Color3.new(0, 0, 0)
local EASE, OUT, IN = Enum.EasingStyle, Enum.EasingDirection.Out, Enum.EasingDirection.In

export type Theme = Themes.Theme
export type Box = { gui: any, w: number, h: number }
export type Face = { root: Box, scale: UIScale, icon: Box?, button: TextButton?, paint: (color: string) -> () }
export type Window = { root: Box, body: Box, header: Box, open: () -> (), close: (after: (() -> ())?) -> () }

local Ui = { WHITE = WHITE, DESIGN_HEIGHT = DESIGN_HEIGHT }

-- string.upper only knows A to Z; Portuguese needs the accents too.
local LOWER, UPPER = "áàâãäéêëíïóôõöúüçñ", "ÁÀÂÃÄÉÊËÍÏÓÔÕÖÚÜÇÑ"
local capital: { [string]: string } = {}
do
	local big = {}
	for _, code in utf8.codes(UPPER) do
		table.insert(big, utf8.char(code))
	end
	local i = 0
	for _, code in utf8.codes(LOWER) do
		i += 1
		capital[utf8.char(code)] = big[i]
	end
end
function Ui.upper(content: string): string
	return (string.upper(content):gsub(utf8.charpattern, capital))
end

-- ------------------------------------------------------------------ instances

function Ui.make(class: string, parent: Instance?, props: { [string]: any }): any
	local object = Instance.new(class) :: any
	if object:IsA("GuiObject") then
		object.BorderSizePixel = 0
	end
	for key, value in props do
		object[key] = value
	end
	object.Parent = parent
	return object
end
local make = Ui.make

-- Line widths do not follow Scale, so they are remembered and resized with the screen.
local lines: { [UIStroke]: number } = setmetatable({}, { __mode = "k" }) :: any
local factor = 1
local function measure()
	local camera = Workspace.CurrentCamera
	factor = if camera then math.clamp(camera.ViewportSize.Y / DESIGN_HEIGHT, MIN_FACTOR, MAX_FACTOR) else 1
	for line, width in lines do
		line.Thickness = width * factor
	end
end
measure()
if Workspace.CurrentCamera then
	Workspace.CurrentCamera:GetPropertyChangedSignal("ViewportSize"):Connect(measure)
end

-- On a phone everything drawn for 760 pixels is half as big. Screens ask this to show less at a time, bigger.
function Ui.compact(): boolean
	local camera = Workspace.CurrentCamera
	return camera ~= nil and math.min(camera.ViewportSize.X, camera.ViewportSize.Y) < SMALL
end

-- How much a panel h design pixels tall can grow so that a phone is filled by it.
function Ui.fit(h: number): number
	return if Ui.compact() then math.clamp(DESIGN_HEIGHT * FILL / h, 1, MAX_FIT) else 1
end

-- Extra design pixels around a button h tall, so that a thumb finds it on a phone. Limited, or neighbours would steal the touch.
function Ui.reach(h: number): number
	return if Ui.compact() then math.clamp((THUMB / factor - h) / 2, 0, MAX_REACH) else 0
end

function Ui.screen(parent: Instance, name: string, order: number): ScreenGui
	return make("ScreenGui", parent, { Name = name, ResetOnSpawn = false, DisplayOrder = order, ZIndexBehavior = Enum.ZIndexBehavior.Sibling, ScreenInsets = Enum.ScreenInsets.DeviceSafeInsets })
end

-- A group fixed to a side of the screen. ax, ay: 0 left/top, 0.5 middle, 1 right/bottom. grow: drawn this many times bigger.
function Ui.dock(gui: Instance, name: string, ax: number, ay: number, w: number, h: number, margin: number?, grow: number?): Box
	local m = (margin or 14)
	local frame = make("Frame", gui, {
		Name = name, BackgroundTransparency = 1, AnchorPoint = Vector2.new(ax, ay), Size = UDim2.fromScale(1, h * (grow or 1) / DESIGN_HEIGHT),
		Position = UDim2.new(ax, if ax == 0 then m elseif ax == 1 then -m else 0, ay, if ay == 0 then m elseif ay == 1 then -m else 0),
	})
	make("UIAspectRatioConstraint", frame, { AspectRatio = w / h, DominantAxis = Enum.DominantAxis.Height })
	return { gui = frame, w = w, h = h }
end

-- Child placed by its top left corner in design pixels of the parent.
function Ui.put(parent: Box, class: string, x: number, y: number, w: number, h: number, props: { [string]: any }?): Box
	local all: { [string]: any } = { BackgroundTransparency = if class == "Frame" then 0 else 1, Position = UDim2.fromScale(x / parent.w, y / parent.h), Size = UDim2.fromScale(w / parent.w, h / parent.h) }
	for key, value in props or {} do
		all[key] = value
	end
	local anchor = all.AnchorPoint
	if anchor then
		all.Position = UDim2.fromScale((x + w * anchor.X) / parent.w, (y + h * anchor.Y) / parent.h)
	end
	return { gui = make(class, parent.gui, all), w = w, h = h }
end
local put = Ui.put

function Ui.gradient(target: any, colors: { Color3 }, angle: number?): UIGradient
	local points = {}
	for i, color in colors do
		table.insert(points, ColorSequenceKeypoint.new((i - 1) / math.max(#colors - 1, 1), color))
	end
	if #points == 1 then
		table.insert(points, ColorSequenceKeypoint.new(1, colors[1]))
	end
	return make("UIGradient", target, { Color = ColorSequence.new(points), Rotation = angle or 90 })
end

function Ui.corner(target: any, box: Box, pixels: number)
	if pixels > 0 then
		make("UICorner", target, { CornerRadius = UDim.new(pixels / math.min(box.w, box.h), 0) })
	end
end

function Ui.line(target: any, width: number, color: Color3, inside: boolean?): UIStroke
	local line = make("UIStroke", target, { Thickness = width * factor, Color = color, LineJoinMode = Enum.LineJoinMode.Round,
		ApplyStrokeMode = if target:IsA("TextLabel") then Enum.ApplyStrokeMode.Contextual else Enum.ApplyStrokeMode.Border })
	if inside then
		line.BorderStrokePosition = Enum.BorderStrokePosition.Inner
	end
	lines[line] = width
	return line
end

function Ui.texture(parent: Box, key: string?, x: number, y: number, w: number, h: number, props: { [string]: any }?): Box?
	local info = if key then Assets.textures[key] else nil
	if not info or info.id == "" then
		return nil
	end
	local all: { [string]: any } = { Image = info.id, Active = false }
	if info.tile then
		all.ScaleType, all.TileSize = Enum.ScaleType.Tile, UDim2.fromScale(info.tile / w, info.tile / h)
	elseif info.slice then
		all.ScaleType, all.SliceCenter = Enum.ScaleType.Slice, Rect.new(info.slice, info.slice, info.slice + 1, info.slice + 1)
		all.SliceScale = math.min(1, math.min(w, h) / (info.slice * 2.6)) * factor -- corners shrink on small pieces
	end
	for name, value in props or {} do
		all[name] = value
	end
	return put(parent, "ImageLabel", x, y, w, h, all)
end

-- Writes the picture of an icon into `props`; false while nothing was uploaded.
local function picture(props: { [string]: any }, name: string): boolean
	local id, offset, size = Assets.icon(name)
	if not id then
		return false
	end
	props.Image, props.ScaleType = id, Enum.ScaleType.Fit
	if offset and size then
		props.ImageRectOffset, props.ImageRectSize = offset, size
	else
		props.ImageRectOffset, props.ImageRectSize = Vector2.zero, Vector2.zero
	end
	return true
end

function Ui.icon(parent: Box, name: string, x: number, y: number, size: number, props: { [string]: any }?): Box
	local all: { [string]: any } = { AnchorPoint = Vector2.new(0.5, 0.5), Name = "Icon" }
	for key, value in props or {} do
		all[key] = value
	end
	if picture(all, name) then
		return put(parent, "ImageLabel", x - size / 2, y - size / 2, size, size, all)
	end
	all.Text, all.TextScaled = Assets.emoji[name] or "❔", true
	return put(parent, "TextLabel", x - size * 0.42, y - size * 0.42, size * 0.84, size * 0.84, all)
end

-- Same label, another icon: for lists that reuse their cells.
function Ui.setIcon(label: any, name: string)
	local props: { [string]: any } = {}
	if label:IsA("ImageLabel") then
		picture(props, name)
	else
		props.Text = Assets.emoji[name] or "❔"
	end
	for key, value in props do
		label[key] = value
	end
end

export type TextStyle = { color: Color3?, line: number?, align: string?, font: Font?, name: string?, z: number?, colors: { Color3 }?, turn: number?, drop: number?, raw: boolean?, wrap: boolean?, ink: Color3? }
function Ui.text(parent: Box, theme: Theme, content: string, x: number, y: number, w: number, h: number, style: TextStyle?): TextLabel
	local s: TextStyle = style or {}
	local function label(dy: number, color: Color3, z: number): TextLabel
		local box = put(parent, "TextLabel", x, y + dy, w, h, {
			Text = if theme.upper and not s.raw then Ui.upper(content) else content, FontFace = s.font or theme.text, TextScaled = true, TextColor3 = color, ZIndex = z, Rotation = s.turn or 0,
			TextXAlignment = if s.align == "left" then Enum.TextXAlignment.Left elseif s.align == "right" then Enum.TextXAlignment.Right else Enum.TextXAlignment.Center, Name = s.name or "Text", TextWrapped = s.wrap == true,
		})
		local width = s.line or theme.textLine
		local dark = color.R + color.G + color.B < 1.1 and not s.ink -- dark letters need no dark outline
		if width > 0 and not (dark and z == (s.z or 5) and not s.drop) then
			Ui.line(box.gui, width, s.ink or theme.ink)
		end
		return box.gui
	end
	local z = s.z or 5
	if s.drop and s.drop > 0 then -- second copy underneath: the thick shadow of the titles
		label(s.drop, s.ink or theme.ink, z).Name = "Shadow"
	end
	local main = label(0, if s.colors then WHITE else s.color or theme.words.main, z)
	if s.colors then
		Ui.gradient(main, s.colors)
	end
	return main
end

-- Short label over a card: a strip of paper in the ink theme, plain words in the others.
function Ui.tag(parent: Box, theme: Theme, content: string, x: number, y: number, w: number, h: number, color: Color3): TextLabel
	local strip = if theme.window.shape == "torn" then Ui.texture(parent, "tape", x + w * 0.14, y - h * 0.36, w * 0.72, h * 1.6, { ZIndex = 9, ImageColor3 = Color3.fromHex("#efe3c8"), Rotation = -2 }) else nil
	return Ui.text(parent, theme, content, x, if strip then y - h * 0.06 else y, w, h, { z = 10, color = if strip then Color3.fromHex("#1c1614") else color, turn = if strip then -2 else 0 })
end

-- ------------------------------------------------------------------ motion

function Ui.tween(target: any, seconds: number, goal: { [string]: any }, style: Enum.EasingStyle?, direction: Enum.EasingDirection?, wait: number?): Tween
	local tween = TweenService:Create(target, TweenInfo.new(seconds, style or EASE.Quad, direction or OUT, 0, false, wait or 0), goal)
	tween:Play()
	return tween
end

function Ui.scaleOf(target: any): UIScale
	return target:FindFirstChildOfClass("UIScale") or make("UIScale", target, {})
end

function Ui.pop(target: any, wait: number?): UIScale
	local scale = Ui.scaleOf(target)
	scale.Scale = 0
	Ui.tween(scale, 0.3, { Scale = 1 }, EASE.Back, OUT, wait)
	return scale
end

function Ui.sound(name: string)
	local id = Assets.sounds[name]
	if id == "" then
		return
	end
	local sound = make("Sound", game:GetService("SoundService"), { SoundId = id, PlaybackSpeed = 1 + (math.random() - 0.5) * 0.08, PlayOnRemove = false })
	sound.Ended:Once(function()
		sound:Destroy()
	end)
	sound:Play()
end

-- Hover grows and leans the icon, press sinks. Values measured on the reference kits.
function Ui.interactive(face: Face, theme: Theme, onPress: () -> ()): TextButton
	local pad = Ui.reach(face.root.h)
	local button = put(face.root, "TextButton", -pad, -pad, face.root.w + pad * 2, face.root.h + pad * 2, { Text = "", ZIndex = 30, Name = "Hit", AutoButtonColor = false }).gui
	local inside = false
	local function show(scale: number, turn: number, seconds: number)
		Ui.tween(face.scale, seconds, { Scale = scale })
		if face.icon and theme.lean then
			Ui.tween(face.icon.gui, seconds, { Rotation = turn })
		end
	end
	button.MouseEnter:Connect(function()
		inside = true
		show(1.07, -12, 0.18)
		Ui.sound("Hover")
	end)
	button.MouseLeave:Connect(function()
		inside = false
		show(1, 0, 0.18)
	end)
	button.MouseButton1Down:Connect(function()
		show(0.93, 0, 0.08)
	end)
	button.MouseButton1Up:Connect(function()
		show(if inside then 1.07 else 1, if inside then -12 else 0, 0.18)
	end)
	button.Activated:Connect(function()
		Ui.sound("Press")
		onPress()
	end)
	face.button = button
	return button
end

-- Things that move forever share one loop and stop when their object is gone.
local movers: { [any]: (clock: number) -> () } = {}
local loop: RBXScriptConnection? = nil
function Ui.forever(target: any, step: (clock: number) -> ())
	movers[target] = step
	if loop then
		return
	end
	loop = RunService.Heartbeat:Connect(function()
		local clock = os.clock()
		for object, move in movers do
			if object:IsDescendantOf(game) then
				move(clock)
			else
				movers[object] = nil
			end
		end
		if next(movers) == nil and loop then
			loop:Disconnect()
			loop = nil
		end
	end)
end

-- ------------------------------------------------------------------ faces

export type FaceOptions = { lip: number?, z: number?, corner: number?, shine: boolean?, shape: string?, name: string? }
-- The base of buttons, cards and headers: dark lip, gradient face, texture, lit rim, slanted shine.
function Ui.face(parent: Box, theme: Theme, color: string, x: number, y: number, w: number, h: number, options: FaceOptions?): Face
	local o: FaceOptions = options or {}
	local lip, corner = o.lip or theme.lip, o.corner or theme.corner
	local shape = o.shape or (if theme.window.shape == "chamfer" and h >= 40 then "chamfer" else nil)
	local root = put(parent, "Frame", x, y, w, h, { AnchorPoint = Vector2.new(0.5, 0.5), ZIndex = o.z or 2, Name = o.name or color, BackgroundTransparency = if shape then 1 else 0 })
	local base: Box?, front: Box
	if shape then -- drawn with a 9-slice picture instead of a rectangle
		base = Ui.texture(root, shape, 0, 0, w, h, { ZIndex = 1 })
		local picture = Ui.texture(root, shape, 0, 0, w, h - lip, { ZIndex = 2 })
		front = picture or put(root, "Frame", 0, 0, w, h - lip, { ZIndex = 2 })
	else
		Ui.corner(root.gui, root, corner)
		if theme.line > 0 then
			Ui.line(root.gui, theme.line, theme.ink)
		end
		front = put(root, "Frame", 0, 0, w, h - lip, { ZIndex = 2 })
		Ui.corner(front.gui, front, corner)
	end
	local gradient = Ui.gradient(front.gui, { WHITE, WHITE })
	local rim: UIGradient? = nil
	if theme.faceTexture then
		Ui.texture(root, theme.faceTexture, 0, 0, w, h - lip, { ZIndex = 3, ImageTransparency = theme.faceFade })
	end
	if o.shine ~= false and theme.shine then
		local clip = put(root, "CanvasGroup", 0, 0, w, h - lip, { ZIndex = 4, GroupTransparency = 0 }) -- a CanvasGroup also cuts rotated children
		Ui.corner(clip.gui, clip, corner)
		for _, bar in { { 0.14, 0.075, 0.68 }, { 0.36, 0.17, 0.8 } } do
			put(clip, "Frame", w * bar[1], -h * 0.5, math.min(w, h * 2.4) * bar[2], h * 2, { BackgroundColor3 = WHITE, BackgroundTransparency = bar[3], Rotation = 18 })
		end
	end
	if theme.inner > 0 then
		local frame = put(root, "Frame", 0, 0, w, h - lip, { ZIndex = 5, BackgroundTransparency = 1 })
		Ui.corner(frame.gui, frame, corner)
		rim = Ui.gradient(Ui.line(frame.gui, theme.inner, WHITE, true), { WHITE, WHITE }, -90)
	end
	local function paint(name: string)
		local p = theme.paints[name]
		if base then
			base.gui.ImageColor3 = p.dark
		else
			root.gui.BackgroundColor3 = p.dark
		end
		gradient:Destroy()
		gradient = Ui.gradient(front.gui, p.flat or { p.light, p.base })
		if rim then
			local line = rim.Parent
			rim:Destroy()
			rim = Ui.gradient(line, p.rim, -90)
		end
	end
	paint(color)
	return { root = root, scale = Ui.scaleOf(root.gui), icon = nil, button = nil, paint = paint }
end

local function wordColor(theme: Theme, color: string): Color3
	return theme.paints[color].ink or WHITE
end

-- Square menu button: icon above, name below.
function Ui.tile(parent: Box, theme: Theme, color: string, x: number, y: number, size: number, icon: string, label: string, onPress: () -> (), width: number?): Face
	local w = width or size
	local face = Ui.face(parent, theme, color, x, y, w, size)
	local inner = size - theme.lip
	if w > size * 1.3 then -- wide version: big faded icon behind the word
		face.icon = Ui.icon(face.root, icon, w / 2, inner * 0.5, inner * 0.98, { ZIndex = 6 })
		Ui.text(face.root, theme, label, w * 0.05, inner * 0.27, w * 0.9, inner * 0.46, { z = 8, color = wordColor(theme, color) })
	else
		face.icon = Ui.icon(face.root, icon, w / 2, inner * 0.43, inner * 0.72, { ZIndex = 6 })
		Ui.text(face.root, theme, label, w * 0.04, inner * 0.7, w * 0.92, inner * 0.25, { z = 8, color = wordColor(theme, color) })
	end
	Ui.interactive(face, theme, onPress)
	return face
end

-- Wide button with an optional icon before the words.
function Ui.action(parent: Box, theme: Theme, color: string, x: number, y: number, w: number, h: number, label: string, icon: string?, onPress: () -> ()): (Face, TextLabel)
	local face = Ui.face(parent, theme, color, x, y, w, h, { z = 6 })
	local inner = h - theme.lip
	local text: TextLabel
	if icon then
		local guess = math.min(#label * inner * 0.36, w - inner * 1.2)
		local left = (w - guess - inner * 0.86) / 2
		face.icon = Ui.icon(face.root, icon, left + inner * 0.36, inner / 2, inner * 0.74, { ZIndex = 7 })
		text = Ui.text(face.root, theme, label, left + inner * 0.84, inner * 0.2, guess + inner * 0.2, inner * 0.6, { z = 8, color = wordColor(theme, color), align = "left", name = "Label" })
	else
		text = Ui.text(face.root, theme, label, w * 0.05, inner * 0.19, w * 0.9, inner * 0.62, { z = 8, color = wordColor(theme, color), name = "Label" })
	end
	local fill = face.paint
	face.paint = function(name) -- the letters follow: some colors ask for dark words
		fill(name)
		text.TextColor3 = wordColor(theme, name)
	end
	Ui.interactive(face, theme, onPress)
	return face, text
end

-- Small tag over a corner: "!", "1", "OP!", "-50%".
function Ui.badge(target: Box, theme: Theme, content: string, color: string, x: number, y: number, turn: number?): Box
	local w = math.max(26, 13 + #content * 11)
	local p = theme.paints[color]
	local box = put(target, "Frame", x - w / 2, y - 13, w, 26, { BackgroundColor3 = p.base, ZIndex = 20, Rotation = turn or 0, AnchorPoint = Vector2.new(0.5, 0.5), Name = "Badge" })
	Ui.corner(box.gui, box, if #content < 2 then 13 else 7)
	Ui.line(box.gui, 2.5, theme.ink)
	Ui.text(box, theme, content, 3, 4, w - 6, 18, { color = p.ink or WHITE, line = 1.5, raw = true })
	local scale = Ui.scaleOf(box.gui)
	local phase = math.random() * 6
	Ui.forever(box.gui, function(clock)
		scale.Scale = 1 + 0.07 * math.max(0, math.sin(clock * 5 + phase))
	end)
	return box
end

-- ------------------------------------------------------------------ window

function Ui.window(gui: ScreenGui, theme: Theme, title: string, icon: string, w: number, h: number, onClose: () -> ()): Window
	local shade = make("Frame", gui, { Name = "Shade", Size = UDim2.fromScale(1, 1), BackgroundColor3 = BLACK, BackgroundTransparency = 1, Active = true })
	local holder = Ui.dock(gui, "Window", 0.5, 0.5, w, h, nil, Ui.fit(h))
	local scale = make("UIScale", holder.gui, { Scale = 0.6 })
	holder.gui.Visible = false
	local win = theme.window
	local shape = win.shape
	local back: Box
	if shape and Assets.textures[shape].id ~= "" then
		if shape == "torn" then
			Ui.texture(holder, shape, -4, -4, w + 8, h + 8, { ImageColor3 = win.rim, ZIndex = 1 })
		end
		back = Ui.texture(holder, shape, 0, 0, w, h, { ZIndex = 1 }) :: Box
	else
		back = put(holder, "Frame", 0, 0, w, h, { ZIndex = 1 })
		Ui.corner(back.gui, back, theme.corner + 5)
		if theme.line > 0 then
			local rim = put(holder, "Frame", 0, 0, w, h, { BackgroundTransparency = 1, ZIndex = 3 })
			Ui.corner(rim.gui, rim, theme.corner + 5)
			Ui.line(rim.gui, theme.line, win.rim, true)
			Ui.line(back.gui, theme.line * 1.9, theme.ink)
		end
	end
	Ui.gradient(back.gui, { win.top, win.bottom })
	Ui.texture(holder, win.texture, 6, 6, w - 12, h - 12, { ZIndex = 2, ImageTransparency = win.fade })

	-- header
	local head = theme.header
	local H = head.height
	local over = if shape == "torn" or shape == "chamfer" then 10 else 0 -- these bars stick out of the sheet
	local bar: Box
	if shape and Assets.textures[shape].id ~= "" then
		bar = Ui.texture(holder, shape, -over, -over, w + over * 2, H, { ZIndex = 4 }) :: Box
	else
		bar = put(holder, "Frame", 0, 0, w, H, { ZIndex = 4 })
		Ui.corner(bar.gui, bar, theme.corner + 5)
		if theme.line > 0 then
			Ui.line(bar.gui, theme.line * 1.9, theme.ink)
		end
	end
	Ui.gradient(bar.gui, head.colors, if shape == "torn" then 0 else 90)
	Ui.texture(bar, head.texture, 0, 0, bar.w, H, { ZIndex = 2, ImageTransparency = head.fade })
	if theme.shine then
		local clip = put(bar, "CanvasGroup", 0, 0, bar.w, H, { ZIndex = 3 })
		Ui.corner(clip.gui, clip, theme.corner + 5)
		for _, s in { { 0.5, 34, 0.78 }, { 0.58, 14, 0.7 }, { 0.68, 46, 0.84 } } do
			put(clip, "Frame", bar.w * s[1], -H, s[2], H * 3, { BackgroundColor3 = WHITE, BackgroundTransparency = s[3], Rotation = 28 })
		end
	end
	if theme.inner > 0 then
		local rim = put(bar, "Frame", 0, 0, bar.w, H, { BackgroundTransparency = 1, ZIndex = 4 })
		Ui.corner(rim.gui, rim, theme.corner + 5)
		Ui.gradient(Ui.line(rim.gui, theme.inner, WHITE, true), head.rim, -90)
	end
	local plain = theme.textLine == 0 and theme.lip > 0 and theme.line == 0 and shape == nil -- the quiet theme shows no icon in the bar
	local left = if plain then 34 else 88
	if not plain then
		Ui.icon(bar, icon, 46, H * 0.46, H * 1.02, { ZIndex = 7, Rotation = -6 })
	end
	Ui.text(bar, theme, title, left, H * 0.2, w * 0.62, H * 0.58, { align = "left", color = head.ink, font = theme.title, line = if theme.textLine > 0 then theme.textLine + 1 else 0, drop = head.drop, z = 6 })
	local side = H - 18
	local close = Ui.face(bar, theme, "Red", bar.w - side - 12, 8, side, side, { z = 8, lip = math.min(theme.lip, 5) })
	Ui.text(close.root, theme, "X", side * 0.2, side * 0.14, side * 0.6, side * 0.62, { z = 8, color = WHITE })
	Ui.interactive(close, theme, onClose)

	local body = put(holder, "Frame", 14, H + 12, w - 28, h - H - 26, { BackgroundTransparency = 1, ZIndex = 5, Name = "Body" })
	return {
		root = holder, body = body, header = bar,
		open = function()
			holder.gui.Visible = true
			Ui.sound("Open")
			Ui.tween(shade, 0.25, { BackgroundTransparency = 0.45 })
			Ui.tween(scale, 0.3, { Scale = 1 }, EASE.Back, OUT)
		end,
		close = function(after)
			Ui.tween(shade, 0.18, { BackgroundTransparency = 1 })
			Ui.tween(scale, 0.18, { Scale = 0 }, EASE.Back, IN).Completed:Once(function()
				holder.gui:Destroy()
				shade:Destroy()
				if after then
					after()
				end
			end)
		end,
	}
end

-- Scrolling area. The content is a frame with its own design height, kept in proportion when the screen changes.
function Ui.scroll(parent: Box, theme: Theme, x: number, y: number, w: number, h: number, contentHeight: number): Box
	local area = put(parent, "ScrollingFrame", x, y, w, h, {
		CanvasSize = UDim2.new(), ScrollBarThickness = 8, ScrollBarImageColor3 = theme.row.rim, ScrollingDirection = Enum.ScrollingDirection.Y, ClipsDescendants = true, ElasticBehavior = Enum.ElasticBehavior.WhenScrollable, Name = "Scroll",
	})
	local content = make("Frame", area.gui, { BackgroundTransparency = 1, Size = UDim2.fromScale(1, contentHeight / h), Name = "Content" })
	local function fit()
		local pixels = area.gui.AbsoluteSize.X * contentHeight / w
		content.Size = UDim2.new(1, 0, 0, pixels)
		area.gui.CanvasSize = UDim2.fromOffset(0, pixels)
	end
	area.gui:GetPropertyChangedSignal("AbsoluteSize"):Connect(fit)
	task.defer(fit)
	return { gui = content, w = w, h = contentHeight }
end

-- Long list in columns that only builds what is seen: the cells are reused while it scrolls, so 2,000 entries weigh the same as 40.
-- build makes one cell and returns the function that fills it with an entry; indexOf tells which entry the cell holds when it is touched.
export type GridShape = { columns: number, w: number, h: number, gap: number }
function Ui.grid(parent: Box, theme: Theme, x: number, y: number, w: number, h: number, shape: GridShape, build: (box: Box, indexOf: () -> number) -> (index: number) -> ()): (count: number) -> ()
	local area = put(parent, "ScrollingFrame", x, y, w, h, {
		CanvasSize = UDim2.new(), ScrollBarThickness = 8, ScrollBarImageColor3 = theme.row.rim, ScrollingDirection = Enum.ScrollingDirection.Y, ClipsDescendants = true, ElasticBehavior = Enum.ElasticBehavior.WhenScrollable, Name = "Grid",
	})
	local content = make("Frame", area.gui, { BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1), Name = "Content" })
	local step = shape.h + shape.gap
	local rows = math.ceil(h / step) + 1
	local count, tall = 0, h
	type Cell = { box: Box, index: number, fill: (index: number) -> () }
	local cells: { Cell } = {}
	local function place(again: boolean)
		local first = math.max(0, math.floor(area.gui.CanvasPosition.Y * w / math.max(area.gui.AbsoluteSize.X, 1) / step))
		for i, cell in cells do
			local slot, column = (i - 1) // shape.columns, (i - 1) % shape.columns
			local row = first + (slot - first) % rows
			local index = row * shape.columns + column + 1
			if again or index ~= cell.index then
				cell.index = index
				local gui = cell.box.gui
				gui.Visible = index <= count
				if index <= count then
					gui.Position = UDim2.fromScale((column * (shape.w + shape.gap) + 4 + shape.w / 2) / w, (row * step + 4 + shape.h / 2) / tall)
					gui.Size = UDim2.fromScale(shape.w / w, shape.h / tall)
					cell.fill(index)
				end
			end
		end
	end
	for i = 1, rows * shape.columns do
		local box = put({ gui = content, w = w, h = h }, "Frame", 0, 0, shape.w, shape.h, { AnchorPoint = Vector2.new(0.5, 0.5), Visible = false, Name = "Cell" })
		local cell: Cell = { box = box, index = 0, fill = function() end }
		cell.fill = build(box, function()
			return cell.index
		end)
		cells[i] = cell
	end
	local function fit()
		local pixels = area.gui.AbsoluteSize.X * tall / w
		content.Size = UDim2.new(1, 0, 0, pixels)
		area.gui.CanvasSize = UDim2.fromOffset(0, pixels)
		place(true)
	end
	area.gui:GetPropertyChangedSignal("CanvasPosition"):Connect(function()
		place(false)
	end)
	area.gui:GetPropertyChangedSignal("AbsoluteSize"):Connect(fit)
	return function(new)
		count = new
		tall = math.max(math.ceil(count / shape.columns) * step + 8, h)
		content.Size = UDim2.fromScale(1, tall / h)
		place(true)
		task.defer(fit)
	end
end

-- Flat strip used for settings, list entries and info.
function Ui.row(parent: Box, theme: Theme, x: number, y: number, w: number, h: number, texture: boolean?): Box
	local row = put(parent, "Frame", x, y, w, h, { BackgroundColor3 = theme.row.fill, ZIndex = 2, Name = "Row" })
	Ui.corner(row.gui, row, math.max(theme.corner, 2))
	if texture ~= false then
		Ui.texture(row, theme.window.texture, 0, 0, w, h, { ZIndex = 1, ImageTransparency = math.max(theme.window.fade, 0.5) })
	end
	if theme.line > 0 then
		local rim = put(row, "Frame", 0, 0, w, h, { BackgroundTransparency = 1, ZIndex = 2 })
		Ui.corner(rim.gui, rim, math.max(theme.corner, 2))
		Ui.line(rim.gui, 2.5, theme.row.rim, true)
		Ui.line(row.gui, theme.line, theme.ink)
	else
		Ui.line(row.gui, 1.5, theme.row.rim, true)
	end
	return row
end

function Ui.divider(parent: Box, theme: Theme, content: string, y: number)
	local w = parent.w
	local length = math.min(#content * 13 + 50, w * 0.6)
	Ui.text(parent, theme, content, (w - length) / 2, y, length, 26, { color = theme.words.main, font = theme.title })
	for _, side in { 0, 1 } do
		local x = if side == 0 then w * 0.04 else (w + length) / 2 + 6
		local bar = put(parent, "Frame", x, y + 12, (w - length) / 2 - w * 0.04 - 6, 3, { BackgroundColor3 = theme.words.soft })
		make("UIGradient", bar.gui, { Transparency = NumberSequence.new(if side == 0 then 1 else 0.2, if side == 0 then 0.2 else 1) })
	end
end

function Ui.toggle(parent: Box, theme: Theme, x: number, y: number, on: boolean, onChange: (value: boolean) -> ()): Box
	local w, h = 104, 42
	local track = put(parent, "Frame", x, y, w, h, { BackgroundColor3 = theme.row.track, ZIndex = 5, Name = "Toggle" })
	Ui.corner(track.gui, track, math.max(theme.corner, 4))
	if theme.line > 0 then
		Ui.line(track.gui, theme.line, theme.ink)
	end
	local knob = Ui.face(track, theme, if on then "Green" else "Red", if on then w - 52 else 5, 5, 47, h - 10, { lip = math.min(theme.lip, 4), shine = false, z = 3 })
	local label = Ui.text(track, theme, if on then "ON" else "OFF", if on then 6 else 54, 11, 44, 20, { color = Ui.WHITE, line = math.min(theme.textLine, 2) })
	local value = on
	local pad = Ui.reach(h)
	local hit = put(track, "TextButton", -pad, -pad, w + pad * 2, h + pad * 2, { Text = "", ZIndex = 9 }).gui
	hit.Activated:Connect(function()
		value = not value
		Ui.sound("Press")
		Ui.tween(knob.root.gui, 0.18, { Position = UDim2.fromScale(((if value then w - 52 else 5) + 23.5) / w, 0.5) }, EASE.Back)
		knob.paint(if value then "Green" else "Red")
		label.Text = if value then "ON" else "OFF"
		label.Position = UDim2.fromScale((if value then 6 else 54) / w, 11 / h)
		onChange(value)
	end)
	return track
end

function Ui.slider(parent: Box, theme: Theme, color: string, x: number, y: number, w: number, start: number, onChange: (value: number) -> ()): Box
	local h = 30
	local track = put(parent, "Frame", x, y, w, h, { BackgroundColor3 = theme.row.track, ZIndex = 5, Name = "Slider", Active = true })
	Ui.corner(track.gui, track, math.max(theme.corner, 4))
	if theme.line > 0 then
		Ui.line(track.gui, theme.line, theme.ink)
	end
	local fill = put(track, "Frame", 0, 0, w * start, h, { ZIndex = 1 })
	Ui.corner(fill.gui, fill, math.max(theme.corner, 4))
	local p = theme.paints[color]
	Ui.gradient(fill.gui, { p.light, p.base })
	local knob = Ui.face(track, theme, color, w * start - 15, -5, 30, h + 10, { lip = math.min(theme.lip, 4), shine = false, z = 3 })
	local pad = 10 + Ui.reach(h + 20)
	local hit = put(track, "TextButton", -pad, -pad, w + pad * 2, h + pad * 2, { Text = "", ZIndex = 9 }).gui
	local dragging = false
	local function move(px: number)
		local value = math.clamp((px - track.gui.AbsolutePosition.X) / math.max(track.gui.AbsoluteSize.X, 1), 0, 1)
		fill.gui.Size = UDim2.fromScale(value, 1)
		knob.root.gui.Position = UDim2.fromScale(value, 0.5)
		onChange(value)
	end
	hit.InputBegan:Connect(function(input: InputObject)
		if input.UserInputType == Enum.UserInputType.MouseButton1 or input.UserInputType == Enum.UserInputType.Touch then
			dragging = true
			move(input.Position.X)
		end
	end)
	hit.InputChanged:Connect(function(input: InputObject)
		if dragging and (input.UserInputType == Enum.UserInputType.MouseMovement or input.UserInputType == Enum.UserInputType.Touch) then
			move(input.Position.X)
		end
	end)
	hit.InputEnded:Connect(function(input: InputObject)
		if input.UserInputType == Enum.UserInputType.MouseButton1 or input.UserInputType == Enum.UserInputType.Touch then
			dragging = false
		end
	end)
	return track
end

function Ui.bar(parent: Box, theme: Theme, color: string, x: number, y: number, w: number, h: number): (fraction: number, instant: boolean?) -> ()
	local track = put(parent, "Frame", x, y, w, h, { BackgroundColor3 = theme.row.track, ZIndex = 5 })
	Ui.corner(track.gui, track, math.max(theme.corner, 4))
	if theme.line > 0 then
		Ui.line(track.gui, theme.line, theme.ink)
	end
	local fill = put(track, "Frame", 0, 0, w, h, { ZIndex = 1 })
	Ui.corner(fill.gui, fill, math.max(theme.corner, 4))
	Ui.gradient(fill.gui, { theme.paints[color].light, theme.paints[color].base })
	fill.gui.Size = UDim2.fromScale(0, 1)
	return function(fraction, instant)
		Ui.tween(fill.gui, if instant then 0 else 0.45, { Size = UDim2.fromScale(math.clamp(fraction, 0, 1), 1) }, EASE.Back)
	end
end

-- Rays that turn slowly behind something valuable.
function Ui.shine(parent: Box, x: number, y: number, size: number, color: Color3, fade: number?, z: number?)
	local rays = Ui.texture(parent, "rays", x - size / 2, y - size / 2, size, size, { AnchorPoint = Vector2.new(0.5, 0.5), ImageColor3 = color, ImageTransparency = fade or 0.15, ZIndex = z or 2 })
	if rays then
		local phase = math.random() * 360
		Ui.forever(rays.gui, function(clock)
			rays.gui.Rotation = (phase + clock * 25) % 360
		end)
	end
end

-- White flash, ring and paper over one card.
function Ui.celebrate(over: any, colors: { Color3 })
	over.ZIndex = 10
	task.delay(1.4, function()
		over.ZIndex = 2
	end)
	local flash = make("Frame", over, { Size = UDim2.fromScale(1, 1), BackgroundColor3 = WHITE, ZIndex = 40 })
	Ui.tween(flash, 0.35, { BackgroundTransparency = 1 }, nil, nil, 0.06).Completed:Once(function()
		flash:Destroy()
	end)
	local ring = make("Frame", over, { AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.45), Size = UDim2.fromScale(0.4, 0.4), BackgroundTransparency = 1, ZIndex = 41 })
	make("UIAspectRatioConstraint", ring, { AspectRatio = 1 })
	make("UICorner", ring, { CornerRadius = UDim.new(1, 0) })
	local line = Ui.line(ring, 6, colors[1])
	Ui.tween(ring, 0.55, { Size = UDim2.fromScale(2.6, 2.6) }, EASE.Quart)
	Ui.tween(line, 0.55, { Transparency = 1 }).Completed:Once(function()
		ring:Destroy()
	end)
	local random = Random.new()
	for i = 1, 26 do
		local side = random:NextInteger(8, 15)
		local paper = make("Frame", over, { AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.4), Size = UDim2.fromOffset(side, side * 0.6), BackgroundColor3 = colors[1 + i % #colors], Rotation = random:NextNumber(0, 360), ZIndex = 42 })
		local x, y = random:NextNumber(-1.5, 2.5), random:NextNumber(-0.9, 0.3)
		Ui.tween(paper, 0.4, { Position = UDim2.fromScale(x, y), Rotation = paper.Rotation + 260 }, EASE.Quart)
		Ui.tween(paper, 0.9, { Position = UDim2.fromScale(x + 0.1, y + 1.9), Rotation = paper.Rotation + 620, BackgroundTransparency = 1 }, EASE.Quad, IN, 0.4).Completed:Once(function()
			paper:Destroy()
		end)
	end
end

-- Opening with a drum roll, for event stores and chests: the icon falls, the world goes dark, a line of light crosses, and only then the window appears.
function Ui.reveal(gui: ScreenGui, theme: Theme, icon: string, open: () -> ())
	local dark = make("Frame", gui, { Name = "Shade", Size = UDim2.fromScale(1, 1), BackgroundColor3 = Color3.fromHex("#0a0416"), BackgroundTransparency = 1, Active = true, ZIndex = 1 })
	local stage = Ui.dock(gui, "Reveal", 0.5, 0.5, 900, 300)
	stage.gui.BackgroundTransparency, stage.gui.ZIndex = 1, 2
	local flare = put(stage, "Frame", 0, 146, 900, 8, { BackgroundColor3 = WHITE, AnchorPoint = Vector2.new(0.5, 0.5), ZIndex = 1 })
	local fade = make("UIGradient", flare.gui, {})
	fade.Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 1), NumberSequenceKeypoint.new(0.5, 0), NumberSequenceKeypoint.new(1, 1) })
	local width = Ui.scaleOf(flare.gui)
	width.Scale = 0
	local halo = Ui.texture(stage, "glow", 450 - 170, 150 - 170, 340, 340, { ZIndex = 2, ImageColor3 = theme.paints.Gold.light, ImageTransparency = 1 })
	local falling = Ui.icon(stage, icon, 450, 150, 150, { ZIndex = 3 })
	local rest = falling.gui.Position
	falling.gui.Position = rest - UDim2.fromScale(0, 2.2)
	Ui.tween(falling.gui, 0.3, { Position = rest }, EASE.Quad, IN).Completed:Once(function()
		Ui.sound("Press")
		Ui.tween(dark, 0.08, { BackgroundTransparency = 0.12 })
		Ui.scaleOf(falling.gui).Scale = 0.82
		Ui.tween(Ui.scaleOf(falling.gui), 0.25, { Scale = 1 }, EASE.Back)
		Ui.tween(width, 0.3, { Scale = 1 }, EASE.Quart, OUT, 0.12)
		if halo then
			Ui.tween(halo.gui, 0.4, { ImageTransparency = 0.1 }, nil, nil, 0.15)
		end
		task.delay(0.55, function()
			Ui.tween(Ui.scaleOf(falling.gui), 0.14, { Scale = 2.4 }, EASE.Quad, IN)
			Ui.tween(dark, 0.3, { BackgroundTransparency = 1 }, nil, nil, 0.1).Completed:Once(function()
				dark:Destroy()
				stage.gui:Destroy()
			end)
			open()
		end)
	end)
end

-- What was just bought jumps out of its button: copies of the icon in an arc and the amount in big letters. Call it when the server confirms.
function Ui.gain(over: Box, theme: Theme, icon: string, content: string)
	local random = Random.new()
	local label = Ui.text(over, theme, content, -over.w * 0.2, over.h * 0.3, over.w * 1.4, math.max(over.h * 0.22, 30), { z = 60, line = theme.textLine + 1, color = theme.words.warn, font = theme.title })
	Ui.pop(label)
	Ui.tween(label, 0.9, { Position = label.Position - UDim2.fromScale(0, 0.45) }, EASE.Quart)
	Ui.tween(label, 0.3, { TextTransparency = 1 }, nil, nil, 0.75).Completed:Once(function()
		label:Destroy()
	end)
	for _ = 1, 7 do
		local piece = Ui.icon(over, icon, over.w * random:NextNumber(0.35, 0.65), over.h * 0.6, 46, { ZIndex = 58, Rotation = random:NextNumber(-40, 40) }).gui
		local side = random:NextNumber(-0.7, 0.7)
		Ui.tween(piece, 0.35, { Position = piece.Position + UDim2.fromScale(side * 0.6, -random:NextNumber(0.5, 0.9)) }, EASE.Quad)
		Ui.tween(piece, 0.5, { Position = piece.Position + UDim2.fromScale(side, 0.9), Rotation = piece.Rotation + side * 260 }, EASE.Quad, IN, 0.35).Completed:Once(function()
			piece:Destroy()
		end)
	end
end

-- 1234567 -> 1.2M
function Ui.short(value: number): string
	local units = { "", "K", "M", "B", "T", "Qa", "Qi" }
	local index = 1
	while value >= 1000 and index < #units do
		value /= 1000
		index += 1
	end
	return if index == 1 then tostring(math.floor(value)) else (string.format("%.1f", math.floor(value * 10) / 10):gsub("%.0$", "")) .. units[index]
end

return Ui
