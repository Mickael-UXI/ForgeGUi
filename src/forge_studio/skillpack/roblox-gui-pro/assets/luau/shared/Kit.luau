--!strict
-- Component library. Kit.new("epico") returns the same components in that theme's clothes.
-- Sizes are written for a 1280 x 720 canvas; the root UIScale fits them to any screen. On phones the canvas is
-- smaller (about 430 high) so touch targets stay large, kit.compact is true and components use tighter sizes.
local ThemeModule = require(script.Parent.Theme) :: any
local Icons = require(script.Parent.Icons) :: any
local Motion = require(script.Parent.Motion) :: any
local Strings = require(script.Parent.Strings) :: any
local GuiService = game:GetService("GuiService")
local UserInputService = game:GetService("UserInputService")

type Theme = any
type Props = { [string]: any }

local WHITE, BLACK = Color3.new(1, 1, 1), Color3.new(0, 0, 0)
local CANVAS = Vector2.new(1280, 720)
local PHONE_HEIGHT, COMPACT_CANVAS = 500, 430
local CARD, CARD_COMPACT, CARD_GAP, CARD_CACHE = Vector2.new(164, 206), Vector2.new(134, 164), 12, 60

local Kit = { Motion = Motion, Rarity = ThemeModule.Rarity, Strings = Strings }
Kit.__index = Kit

function Kit.new(themeName: string)
	local theme = ThemeModule.themes[themeName]
	assert(theme, `unknown theme {themeName}`)
	return setmetatable({ theme = theme :: Theme, compact = false, scale = 1, canvas = CANVAS, toasts = {} :: { [Instance]: Frame } }, Kit)
end

export type Kit = typeof(Kit.new("epico"))

local function make(className: string, parent: Instance?, props: Props?): any
	local object = Instance.new(className :: any) :: any
	for key, value in props or {} do
		object[key] = value
	end
	object.Parent = parent
	return object
end
Kit.make = make

-- Black or white, whichever reads better on `color`. Use it for any text on a coloured surface.
function Kit.readable(color: Color3): Color3
	local function channel(v: number): number
		return if v <= 0.03928 then v / 12.92 else ((v + 0.055) / 1.055) ^ 2.4
	end
	local light = 0.2126 * channel(color.R) + 0.7152 * channel(color.G) + 0.0722 * channel(color.B)
	return if (light + 0.05) / 0.05 > 1.05 / (light + 0.05) then Color3.fromRGB(18, 12, 20) else WHITE
end

-- string.upper ignores accents, so "Poção" would become "POçãO".
local ACCENTS = { ["á"] = "Á", ["à"] = "À", ["â"] = "Â", ["ã"] = "Ã", ["é"] = "É", ["ê"] = "Ê", ["í"] = "Í", ["ó"] = "Ó", ["ô"] = "Ô", ["õ"] = "Õ", ["ú"] = "Ú", ["ç"] = "Ç" }
function Kit.upper(text: string): string
	return (string.upper(text):gsub(utf8.charpattern, ACCENTS))
end

-- 12500 -> 12,5 mil. Pass suffixes from your Strings module for other languages.
local SUFFIX: { { size: number, text: string } } = {
	{ size = 1e12, text = Strings.suffix.tri }, { size = 1e9, text = Strings.suffix.bi }, { size = 1e6, text = Strings.suffix.mi }, { size = 1e3, text = Strings.suffix.mil },
}
function Kit.short(value: number): string
	if value < 1e4 then -- small amounts stay exact: 2.600
		local whole = math.floor(value)
		return if whole < 1000 then tostring(whole) else string.format("%d%s%03d", whole // 1000, Strings.thousands, whole % 1000)
	end
	for _, step in SUFFIX do
		if value >= step.size then
			local n = value / step.size
			local text = if n >= 100 then `{math.floor(n)}` else string.format("%.1f", math.floor(n * 10) / 10)
			return (text:gsub("%.0$", ""):gsub("%.", Strings.decimal)) .. step.text
		end
	end
	return tostring(value)
end

-- ------------------------------------------------------------------ surfaces
function Kit.round(self: Kit, object: GuiObject, size: number, uniform: boolean?)
	local c = self.theme.corner(size)
	if uniform then
		local r = math.min(c.tr * 2, c.tl)
		c = { tl = r, tr = r, br = r, bl = r }
	end
	make("UICorner", object, {
		TopLeftRadius = UDim.new(0, c.tl), TopRightRadius = UDim.new(0, c.tr),
		BottomRightRadius = UDim.new(0, c.br), BottomLeftRadius = UDim.new(0, c.bl),
	})
end

function Kit.stroke(_self: Kit, object: GuiObject, color: Color3, thickness: number, transparency: number?)
	make("UIStroke", object, {
		Color = color, Thickness = thickness, Transparency = transparency or 0, ApplyStrokeMode = Enum.ApplyStrokeMode.Border,
		LineJoinMode = Enum.LineJoinMode.Round,
	})
end

function Kit.shadow(self: Kit, object: GuiObject, blur: number, drop: number)
	make("UIShadow", object, {
		BlurRadius = UDim.new(0, blur), Offset = UDim2.fromOffset(0, drop), Color = BLACK, Transparency = self.theme.shadow,
	})
end

function Kit.gradient(_self: Kit, object: GuiObject, top: Color3, bottom: Color3, rotation: number?)
	object.BackgroundColor3 = WHITE -- gradients multiply the background
	make("UIGradient", object, { Color = ColorSequence.new(top, bottom), Rotation = rotation or 90 })
end

function Kit.pad(_self: Kit, object: GuiObject, x: number, y: number)
	make("UIPadding", object, { PaddingLeft = UDim.new(0, x), PaddingRight = UDim.new(0, x), PaddingTop = UDim.new(0, y), PaddingBottom = UDim.new(0, y) })
end

function Kit.row(_self: Kit, parent: GuiObject, gap: number, align: string?, vertical: boolean?)
	return make("UIListLayout", parent, {
		FillDirection = if vertical then Enum.FillDirection.Vertical else Enum.FillDirection.Horizontal,
		Padding = UDim.new(0, gap), SortOrder = Enum.SortOrder.LayoutOrder,
		HorizontalAlignment = (Enum.HorizontalAlignment :: any)[if vertical then "Left" else align or "Left"],
		VerticalAlignment = if vertical then Enum.VerticalAlignment.Top else Enum.VerticalAlignment.Center,
	})
end

function Kit.box(_self: Kit, parent: Instance, props: Props): Frame
	local frame = make("Frame", nil, { BackgroundTransparency = 1, BorderSizePixel = 0 })
	for key, value in props do
		frame[key] = value
	end
	frame.Parent = parent
	return frame
end

-- ------------------------------------------------------------------ root
-- Fits the design to the screen and tells the kit how much room there is (kit.canvas, kit.compact).
function Kit.screen(self: Kit, parent: Instance, name: string, order: number?): Frame
	local gui = make("ScreenGui", nil, {
		Name = name, ResetOnSpawn = false, DisplayOrder = order or 0, ZIndexBehavior = Enum.ZIndexBehavior.Sibling,
		ScreenInsets = Enum.ScreenInsets.DeviceSafeInsets,
	})
	local root = self:box(gui, { Name = "Root", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromScale(1, 1) })
	local scale = make("UIScale", root)
	local function fit()
		local size = gui.AbsoluteSize
		if size.X > 0 and size.Y > 0 then
			self.compact = size.Y < PHONE_HEIGHT
			local k = if self.compact then math.clamp(size.Y / COMPACT_CANVAS, 0.72, 1.1) else math.clamp(math.min(size.X / CANVAS.X, size.Y / CANVAS.Y), 0.62, 1.6)
			scale.Scale = k
			self.scale, self.canvas = k, size / k
			root.Size = UDim2.fromOffset(size.X / k, size.Y / k) -- the frame still covers the whole screen
		end
	end
	gui:GetPropertyChangedSignal("AbsoluteSize"):Connect(fit)
	gui.Parent = parent
	fit()
	return root
end

-- ------------------------------------------------------------------ text and icons
function Kit.text(self: Kit, parent: Instance, text: string, style: string, props: Props?): TextLabel
	local t = self.theme
	local styles = {
		display = { t.display, 40, t.text }, title = { t.display, 26, t.text }, heading = { t.strong, 18, t.text },
		body = { t.body, 15, t.text }, note = { t.body, 14, t.muted }, number = { t.display, 22, t.text }, tag = { t.strong, 13, t.muted },
	}
	local s: any = (styles :: any)[style]
	local label = make("TextLabel", nil, {
		BackgroundTransparency = 1, FontFace = s[1], TextSize = s[2], TextColor3 = s[3], Size = UDim2.new(1, 0, 0, math.ceil(s[2] * 1.3)),
		TextXAlignment = Enum.TextXAlignment.Left, TextYAlignment = Enum.TextYAlignment.Center, TextTruncate = Enum.TextTruncate.AtEnd,
		Text = if t.uppercase and (style == "display" or style == "title" or style == "tag") then Kit.upper(text) else text,
	})
	for key, value in props or {} do
		label[key] = value
	end
	label.Parent = parent
	return label
end

-- Outlined text for numbers that float over the 3D world.
function Kit.worldText(self: Kit, parent: Instance, text: string, size: number, color: Color3, props: Props?): TextLabel
	local label = self:text(parent, text, "display", { TextSize = size, TextColor3 = color, TextXAlignment = Enum.TextXAlignment.Center, TextTruncate = Enum.TextTruncate.None })
	for key, value in props or {} do
		(label :: any)[key] = value
	end
	make("UIStroke", label, { Color = self.theme.ink, Thickness = math.max(2, size * 0.08), ApplyStrokeMode = Enum.ApplyStrokeMode.Contextual, LineJoinMode = Enum.LineJoinMode.Round })
	return label
end

function Kit.icon(self: Kit, parent: Instance, name: string, size: number, color: Color3?, props: Props?): Frame
	local strokes = Icons[name]
	assert(strokes, `unknown icon {name}`)
	local frame = self:box(parent, { Name = "Icon", Size = UDim2.fromOffset(size, size) })
	for key, value in props or {} do
		(frame :: any)[key] = value
	end
	for _, stroke in strokes do
		local points, x = {}, nil
		for number in stroke:gmatch("%S+") do
			local value = tonumber(number) :: number / 24
			if x then
				table.insert(points, Path2DControlPoint.new(UDim2.fromScale(x, value)))
				x = nil
			else
				x = value
			end
		end
		local path = make("Path2D", frame, { Color3 = color or self.theme.text, Thickness = math.max(1.5, size * 0.092) })
		path:SetControlPoints(points)
	end
	return frame
end

-- ------------------------------------------------------------------ controls
-- kind: "primary" (one per screen), "secondary", "danger", "ghost"
function Kit.button(self: Kit, parent: Instance, o: { text: string?, kind: string?, icon: string?, size: UDim2?, height: number?, onClick: (() -> ())?, props: Props? }): TextButton
	local t = self.theme
	local kind, height = o.kind or "secondary", o.height or 48
	local fill = if kind == "primary" then t.accent elseif kind == "danger" then t.bad else t.raised
	local deep = if kind == "primary" then t.accentDeep elseif kind == "danger" then t.bad:Lerp(BLACK, 0.35) else t.raised:Lerp(BLACK, if t.bevel > 0 then 0.22 else 0.12)
	local ink = if kind == "primary" then t.onAccent elseif kind == "danger" then Kit.readable(fill:Lerp(deep, 0.5)) else t.text
	local button = make("TextButton", nil, { Text = "", AutoButtonColor = false, BorderSizePixel = 0, Size = o.size or UDim2.fromOffset(180, height) })
	for key, value in o.props or {} do
		button[key] = value
	end
	button.Parent = parent
	self:round(button, height)
	if kind == "ghost" then
		button.BackgroundTransparency = 1
	elseif t.bevel > 0 then
		-- Toy button: dark body, lighter face that stops short of the bottom.
		button.BackgroundColor3 = deep
		self:stroke(button, t.ink, t.outline)
		local face = self:box(button, { Name = "Face", BackgroundTransparency = 0, Size = UDim2.new(1, 0, 1, -t.bevel) })
		self:round(face, height)
		self:gradient(face, fill:Lerp(WHITE, 0.25), fill)
	else
		self:gradient(button, fill, deep, 75)
		self:stroke(button, WHITE, 1, if kind == "primary" then 0.45 else 0.82)
		if kind == "primary" then
			make("UIShadow", button, { BlurRadius = UDim.new(0, 22), Offset = UDim2.fromOffset(0, 5), Color = t.accentDeep, Transparency = 0.45 })
		end
	end
	local content = self:box(button, { Name = "Content", Size = UDim2.new(1, 0, 1, -t.bevel), ZIndex = 2 })
	self:row(content, 8, "Center")
	if o.icon then
		self:icon(content, o.icon, math.floor(height * 0.46), ink, { LayoutOrder = 1 })
	end
	if o.text then
		self:text(content, o.text, "heading", {
			TextColor3 = ink, LayoutOrder = 2, Size = UDim2.fromScale(0, 1), AutomaticSize = Enum.AutomaticSize.X,
			FontFace = if kind == "primary" then t.display else t.strong, TextSize = math.floor(height * (if kind == "primary" then 0.42 elseif kind == "danger" then 0.4 else 0.35)),
			Text = if t.uppercase and kind == "primary" then Kit.upper(o.text) else o.text, TextTruncate = Enum.TextTruncate.None,
		})
	end
	Motion.pressable(button)
	if o.onClick then
		local busy = false
		button.Activated:Connect(function()
			if not busy then -- a double tap must not buy twice
				busy = true
				task.delay(0.25, function()
					busy = false
				end)
				assert(o.onClick)()
			end
		end)
	end
	return button
end

export type Panel = { frame: Frame, body: Frame, header: Frame, open: () -> (), close: () -> () }

function Kit.panel(self: Kit, parent: Instance, o: { title: string, icon: string?, size: UDim2, position: UDim2?, onClose: (() -> ())? }): Panel
	local t = self.theme
	local head, margin = if self.compact then 54 else 72, if self.compact then 16 else 28
	local frame = self:box(parent, {
		Name = "Panel", BackgroundTransparency = 0, BackgroundColor3 = t.base, AnchorPoint = Vector2.new(0.5, 0.5),
		Position = o.position or UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromOffset(math.min(o.size.X.Offset, self.canvas.X - 24), math.min(o.size.Y.Offset, self.canvas.Y - 16)), -- never larger than the screen
	})
	self:round(frame, 110)
	self:shadow(frame, 46, 16)
	self:stroke(frame, if t.outline > 0 then t.ink else t.line, if t.outline > 0 then t.outline + 1 else 1.5)
	local header = self:box(frame, { Name = "Header", Size = UDim2.new(1, 0, 0, head) })
	self:pad(header, margin, 0)
	local titles = self:box(header, { Size = UDim2.new(0.6, 0, 1, 0) })
	self:row(titles, 12)
	if o.icon then
		self:icon(titles, o.icon, 28, t.accent)
	end
	self:text(titles, o.title, "title", { AutomaticSize = Enum.AutomaticSize.X, Size = UDim2.fromScale(0, 1), TextTruncate = Enum.TextTruncate.None })
	local body = self:box(frame, { Name = "Body", Position = UDim2.fromOffset(margin, head + 4), Size = UDim2.new(1, -margin * 2, 1, -(head + 4 + margin)) })
	local panel: Panel
	panel = {
		frame = frame, body = body, header = header,
		open = function()
			Motion.enter(frame)
			if UserInputService.PreferredInput == Enum.PreferredInput.Gamepad then
				GuiService.SelectedObject = body:FindFirstChildWhichIsA("GuiButton", true) -- a controller needs a starting point
			end
		end,
		close = function()
			GuiService.SelectedObject = nil
			Motion.exit(frame, o.onClose)
		end,
	}
	local close = self:button(header, { icon = "close", kind = "secondary", height = 44, size = UDim2.fromOffset(44, 44), onClick = panel.close })
	close.AnchorPoint, close.Position = Vector2.new(1, 0.5), UDim2.new(1, 8, 0.5, 0)
	return panel
end

function Kit.wallet(self: Kit, parent: Instance, icon: string, value: number, color: Color3, onAdd: (() -> ())?): (Frame, (number) -> ())
	local t = self.theme
	local frame = self:box(parent, { Name = "Wallet", BackgroundTransparency = 0, BackgroundColor3 = t.surface, Size = UDim2.fromOffset(if onAdd then 158 else 128, 44) })
	self:round(frame, 44)
	self:stroke(frame, if t.outline > 0 then t.ink else t.line, if t.outline > 0 then t.outline else 1)
	self:icon(frame, icon, 24, color, { AnchorPoint = Vector2.new(0, 0.5), Position = UDim2.new(0, 12, 0.5, 0) })
	local label = self:text(frame, Kit.short(value), "number", { Position = UDim2.fromOffset(44, 0), Size = UDim2.new(1, if onAdd then -88 else -50, 1, 0) })
	if onAdd then
		self:button(frame, { icon = "plus", kind = "primary", height = 32, size = UDim2.fromOffset(32, 32), onClick = onAdd, props = { AnchorPoint = Vector2.new(1, 0.5), Position = UDim2.new(1, -6, 0.5, 0) } })
	end
	local current = value
	return frame, function(new: number)
		Motion.count(label, current, new, Kit.short)
		current = new
	end
end

function Kit.tabs(self: Kit, parent: Instance, names: { string }, selected: number, onSelect: (number) -> ()): Frame
	local t = self.theme
	local bar = self:box(parent, { Name = "Tabs", Size = UDim2.new(1, 0, 0, 44) })
	self:row(bar, 8)
	local marks: { any } = {}
	local function paint(index: number)
		for i, item in marks do
			item.label.TextColor3 = if i == index then t.text else t.muted
			item.button.BackgroundTransparency = if i == index then 0 else 1
			item.line.Visible = i == index
		end
	end
	for index, name in names do
		local button = make("TextButton", bar, {
			Text = "", AutoButtonColor = false, BorderSizePixel = 0, BackgroundColor3 = t.raised, LayoutOrder = index,
			AutomaticSize = Enum.AutomaticSize.X, Size = UDim2.fromOffset(0, 44), -- as wide as the word, so the gaps are equal
		})
		self:round(button, 40, true)
		self:pad(button, 18, 0)
		local label = self:text(button, name, "heading", { TextSize = 16, AutomaticSize = Enum.AutomaticSize.X, Size = UDim2.fromScale(0, 1), TextTruncate = Enum.TextTruncate.None })
		local line = self:box(button, { BackgroundTransparency = 0, BackgroundColor3 = t.accent, AnchorPoint = Vector2.new(0, 1), Position = UDim2.fromScale(0, 1), Size = UDim2.new(1, 0, 0, 3) })
		marks[index] = { button = button, label = label, line = line }
		button.Activated:Connect(function()
			paint(index)
			onSelect(index)
		end)
	end
	paint(selected)
	return bar
end

export type Item = { id: string, name: string, icon: string, rarity: string, price: number?, currency: string?, count: number?, equipped: boolean?, locked: string? }

function Kit.card(self: Kit, parent: Instance, item: Item, onClick: (() -> ())?): TextButton
	local t = self.theme
	local r = Kit.Rarity[item.rarity]
	local size = if self.compact then CARD_COMPACT else CARD
	local well = size.Y - 104 -- the art takes what name and price leave
	local card = make("TextButton", parent, { Name = item.id, Text = "", AutoButtonColor = false, BorderSizePixel = 0, BackgroundColor3 = t.surface, Size = UDim2.fromOffset(size.X, size.Y) })
	self:round(card, 90)
	self:stroke(card, if item.equipped then t.accent elseif t.outline > 0 then t.ink else t.line, if item.equipped then 3 elseif t.outline > 0 then t.outline else 1)
	-- Art well: rarity lives here as a tinted glow, not as a coloured frame around everything.
	local art = self:box(card, { Name = "Art", BackgroundTransparency = 0, Position = UDim2.fromOffset(8, 8), Size = UDim2.new(1, -16, 0, well) })
	self:round(art, 78)
	self:gradient(art, r.color:Lerp(t.base, if t.bevel > 0 then 0.35 else 0.45), r.deep:Lerp(t.ink, if t.bevel > 0 then 0 else 0.35), 105)
	self:icon(art, item.icon, math.floor(well * 0.55), WHITE, { AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.new(0.5, 0, 0.5, -4), ZIndex = 2 })
	local pips = self:box(art, { AnchorPoint = Vector2.new(0.5, 1), Position = UDim2.new(0.5, 0, 1, -9), Size = UDim2.new(1, 0, 0, 7), ZIndex = 2 })
	self:row(pips, 5, "Center")
	for _ = 1, r.pips do
		self:box(pips, { BackgroundTransparency = 0, BackgroundColor3 = WHITE, Size = UDim2.fromOffset(6, 6), Rotation = 45 })
	end
	self:text(card, item.name, "heading", {
		TextSize = if self.compact then 13 else 15, TextWrapped = true, TextTruncate = Enum.TextTruncate.None, Position = UDim2.fromOffset(12, well + 12), Size = UDim2.new(1, -20, 0, 36), -- two lines: real names are long
	})
	local foot = self:box(card, { Position = UDim2.new(0, 12, 1, -46), Size = UDim2.new(1, -24, 0, 36) })
	if item.locked then
		self:row(foot, 6)
		self:icon(foot, "lock", 18, t.muted)
		self:text(foot, item.locked, "note", { Size = UDim2.new(1, -24, 1, 0), TextWrapped = true })
		local veil = self:box(art, { BackgroundTransparency = 0.35, BackgroundColor3 = t.ink, Size = UDim2.fromScale(1, 1), ZIndex = 3 })
		self:round(veil, 78)
	elseif item.equipped then
		self:row(foot, 6)
		self:icon(foot, "check", 18, t.good)
		self:text(foot, Strings.equipped, "note", { TextColor3 = if t.bevel > 0 then t.accentDeep else t.good, Size = UDim2.new(1, -24, 1, 0) })
	elseif item.price then
		self:row(foot, 6)
		self:icon(foot, item.currency or "coin", 20, t.gold)
		self:text(foot, Kit.short(item.price), "number", { TextSize = 20, Size = UDim2.new(1, -26, 1, 0) })
	else
		self:text(foot, Strings.rarity[item.rarity], "note", { TextColor3 = if t.bevel > 0 then r.deep:Lerp(BLACK, 0.3) else r.color, Size = UDim2.fromScale(1, 1) })
	end
	if item.count and item.count > 1 then
		local tag = self:box(card, { BackgroundTransparency = 0, BackgroundColor3 = t.ink, AnchorPoint = Vector2.new(1, 0), Position = UDim2.new(1, -14, 0, 14), Size = UDim2.fromOffset(40, 24), ZIndex = 4 })
		self:round(tag, 24, true)
		self:text(tag, `x{item.count}`, "tag", { Size = UDim2.fromScale(1, 1), TextXAlignment = Enum.TextXAlignment.Center, TextColor3 = WHITE })
	end
	Motion.pressable(card)
	if onClick then
		card.Activated:Connect(onClick)
	end
	return card
end

-- state: "ready", "loading", "empty", "error". A list without these four is not finished.
export type Grid = { frame: ScrollingFrame, fill: ({ Item }, (Item) -> ()) -> (), state: (string, string?) -> () }

function Kit.grid(self: Kit, parent: Instance, size: UDim2, position: UDim2, emptyText: string, onRetry: (() -> ())?): Grid
	local t = self.theme
	local scroll = make("ScrollingFrame", parent, {
		Name = "Grid", BackgroundTransparency = 1, BorderSizePixel = 0, Size = size, Position = position, CanvasSize = UDim2.new(),
		ScrollBarThickness = 6, ScrollBarImageColor3 = t.muted, ScrollingDirection = Enum.ScrollingDirection.Y,
	})
	local message = self:box(parent, { Name = "Message", Size = size, Position = position, Visible = false })
	local holder = self:box(message, { AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.45), Size = UDim2.fromOffset(420, 150) })
	local label = self:text(holder, "", "body", { TextXAlignment = Enum.TextXAlignment.Center, TextWrapped = true, TextColor3 = t.muted, Size = UDim2.new(1, 0, 0, 60) })
	local retry = self:button(holder, { text = Strings.retry, onClick = onRetry, props = { AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0, 74), Visible = false } })
	-- Only the rows on screen exist, so 30 items and 3000 items cost the same. Cards are cached by content.
	local cards: { [string]: TextButton } = {}
	local cached = 0
	local list: { Item }, click: (Item) -> () = {}, function() end
	local cell = if self.compact then CARD_COMPACT else CARD
	local function keyOf(item: Item, order: number): string
		return `{order}|{item.id}|{item.count or 0}|{tostring(item.equipped)}|{item.locked or ""}|{item.price or 0}`
	end
	local function layout(): { GuiObject }
		local width, height = scroll.AbsoluteSize.X / self.scale - 10, scroll.AbsoluteSize.Y / self.scale
		local columns = math.max(1, math.floor((width + CARD_GAP) / (cell.X + CARD_GAP)))
		local rowHeight = cell.Y + CARD_GAP
		local rows = math.ceil(#list / columns)
		local total = rows * rowHeight + 4
		scroll.CanvasSize = UDim2.fromOffset(0, total)
		-- a fraction of the canvas, so it does not matter in which units the engine reports the position
		local top = if scroll.AbsoluteCanvasSize.Y > 0 then scroll.CanvasPosition.Y / scroll.AbsoluteCanvasSize.Y * total else 0
		local first, last = math.max(0, math.floor(top / rowHeight) - 1), math.floor((top + height) / rowHeight) + 1
		local shown: { [string]: boolean }, fresh: { GuiObject } = {}, {}
		for order = first * columns + 1, math.min(#list, (last + 1) * columns) do
			local item = list[order]
			local key = keyOf(item, order)
			local card = cards[key]
			if not card then
				card = self:card(scroll, item, function()
					click(item)
				end)
				local row, column = (order - 1) // columns, (order - 1) % columns
				card.LayoutOrder = order
				-- anchored in the middle so the press animation grows from the centre
				card.AnchorPoint = Vector2.new(0.5, 0.5)
				card.Position = UDim2.fromOffset(4 + column * (cell.X + CARD_GAP) + cell.X / 2, 4 + row * rowHeight + cell.Y / 2)
				cards[key] = card
				cached += 1
				table.insert(fresh, card)
			end
			card.Visible = true
			shown[key] = true
		end
		for key, card in cards do
			if not shown[key] then
				card.Visible = false
				if cached > CARD_CACHE then
					card:Destroy()
					cards[key] = nil
					cached -= 1
				end
			end
		end
		return fresh
	end
	local function clear()
		for _, card in cards do
			card:Destroy()
		end
		table.clear(cards)
		cached = 0
	end
	scroll:GetPropertyChangedSignal("CanvasPosition"):Connect(layout)
	scroll:GetPropertyChangedSignal("AbsoluteSize"):Connect(function()
		clear() -- the number of columns may have changed
		layout()
	end)
	local grid: Grid
	grid = {
		frame = scroll,
		state = function(name: string, text: string?)
			scroll.Visible = name == "ready"
			message.Visible = name ~= "ready"
			retry.Visible = name == "error"
			label.Text = text or (if name == "loading" then Strings.loading elseif name == "error" then Strings.loadFailed else emptyText)
		end,
		fill = function(items: { Item }, onClick: (Item) -> ())
			local first = #list == 0
			list, click = table.clone(items), onClick
			-- Cards whose data did not change keep their identity; the rest are rebuilt.
			local alive: { [string]: boolean } = {}
			for order, item in list do
				alive[keyOf(item, order)] = true
			end
			for key, card in cards do
				if not alive[key] then
					card:Destroy()
					cards[key] = nil
					cached -= 1
				end
			end
			grid.state(if #items == 0 then "empty" else "ready")
			local fresh = layout()
			if first then
				Motion.cascade(fresh)
			end
		end,
	}
	return grid
end

-- ------------------------------------------------------------------ combat
export type Bar = { frame: Frame, set: (value: number, max: number) -> () }

-- The pale ghost stays behind for a moment after a hit, so the player reads how much was lost.
function Kit.bar(self: Kit, parent: Instance, o: { size: UDim2, position: UDim2, anchor: Vector2?, color: Color3, deep: Color3?, value: number, max: number, showText: boolean? }): Bar
	local t = self.theme
	local h = o.size.Y.Offset
	local frame = self:box(parent, { Name = "Bar", BackgroundTransparency = if t.bevel > 0 then 0 else 0.15, BackgroundColor3 = t.ink, Size = o.size, Position = o.position, AnchorPoint = o.anchor or Vector2.zero })
	self:round(frame, h * 1.6)
	self:stroke(frame, if t.outline > 0 then t.ink else t.line, if t.outline > 0 then t.outline else 1)
	local well = self:box(frame, { Position = UDim2.fromOffset(3, 3), Size = UDim2.new(1, -6, 1, -6) })
	local start = UDim2.fromScale(math.clamp(o.value / o.max, 0, 1), 1)
	local ghost = self:box(well, { Name = "Ghost", BackgroundTransparency = 0.25, BackgroundColor3 = WHITE, Size = start })
	self:round(ghost, h * 1.4)
	local fill = self:box(well, { Name = "Fill", BackgroundTransparency = 0, Size = start, ZIndex = 2 })
	self:round(fill, h * 1.4)
	self:gradient(fill, o.color, o.deep or o.color:Lerp(BLACK, 0.28))
	local label = nil
	if o.showText then
		label = self:worldText(frame, `{Kit.short(o.value)} / {Kit.short(o.max)}`, math.floor(h * 0.62), WHITE, { Size = UDim2.fromScale(1, 1), ZIndex = 3 })
	end
	return {
		frame = frame,
		set = function(value: number, max: number)
			local goal = UDim2.fromScale(math.clamp(value / max, 0, 1), 1)
			Motion.to(fill, "fill", { Size = goal })
			Motion.to(ghost, "ghost", { Size = goal })
			if label then
				label.Text = `{Kit.short(value)} / {Kit.short(max)}`
			end
		end,
	}
end

export type Slot = { button: TextButton, cooldown: (seconds: number) -> () }

function Kit.skill(self: Kit, parent: Instance, o: { icon: string, key: string, size: number, color: Color3, onUse: (() -> ())?, remaining: number?, total: number? }): Slot
	local t = self.theme
	local s = o.size
	local button = make("TextButton", parent, { Name = "Skill", Text = "", AutoButtonColor = false, BorderSizePixel = 0, Size = UDim2.fromOffset(s, s) })
	self:round(button, s)
	if t.bevel > 0 then
		self:gradient(button, o.color, o.color:Lerp(BLACK, 0.3), 110)
	else
		self:gradient(button, t.raised:Lerp(o.color, 0.42), t.surface:Lerp(o.color, 0.1), 110)
	end
	self:stroke(button, if t.outline > 0 then t.ink else o.color, if t.outline > 0 then t.outline else 2, if t.outline > 0 then 0 else 0.25)
	self:icon(button, o.icon, math.floor(s * 0.5), WHITE, { AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5) })
	-- While it recharges the picture steps back: number and icon in the same place cannot both be read.
	local veil = self:box(button, { Name = "Veil", Visible = false, BackgroundTransparency = 0.22, BackgroundColor3 = t.ink, Size = UDim2.fromScale(1, 1), ZIndex = 2 })
	self:round(veil, s)
	local clip = self:box(button, { Name = "Clip", ClipsDescendants = true, Size = UDim2.fromScale(1, 1), ZIndex = 3 })
	local shade = self:box(clip, { Name = "Shade", BackgroundTransparency = 0.72, BackgroundColor3 = o.color, AnchorPoint = Vector2.new(0, 1), Position = UDim2.fromScale(0, 1), Size = UDim2.fromScale(1, 0) })
	self:round(shade, s)
	local timer = self:worldText(button, "", math.floor(s * 0.4), WHITE, { Size = UDim2.fromScale(1, 1), ZIndex = 4 })
	local key = self:box(button, { Name = "Key", Visible = o.key ~= "", BackgroundTransparency = 0, BackgroundColor3 = t.ink, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 1), Size = UDim2.fromOffset(math.max(26, #o.key * 9 + 14), 22), ZIndex = 5 })
	self:round(key, 26, true)
	self:stroke(key, o.color, 1, 0.3)
	self:text(key, o.key, "tag", { TextColor3 = WHITE, TextXAlignment = Enum.TextXAlignment.Center, Size = UDim2.fromScale(1, 1) })
	if o.remaining and o.total then
		shade.Size = UDim2.fromScale(1, o.remaining / o.total)
		timer.Text = string.format("%.1f", o.remaining)
		veil.Visible = true
	end
	local run = 0
	local slot: Slot = {
		button = button,
		cooldown = function(seconds: number)
			run += 1
			veil.Visible = true
			local id, finish = run, os.clock() + seconds
			task.spawn(function()
				while run == id do
					local left = finish - os.clock()
					if left <= 0 or not button.Parent then
						break
					end
					shade.Size = UDim2.fromScale(1, left / seconds)
					timer.Text = if left < 10 then string.format("%.1f", left) else tostring(math.ceil(left))
					task.wait()
				end
				if run == id then
					shade.Size, timer.Text, veil.Visible = UDim2.fromScale(1, 0), "", false
					Motion.enter(button) -- small pop: "ready again" noticed in peripheral vision
				end
			end)
		end,
	}
	Motion.pressable(button)
	if o.onUse then
		button.Activated:Connect(o.onUse)
	end
	return slot
end

-- Floating damage. Parent it to a BillboardGui on the target, or position it on the screen.
function Kit.damage(self: Kit, parent: Instance, amount: number, critical: boolean, position: UDim2)
	local t = self.theme
	local label = self:worldText(parent, if critical then `{Kit.short(amount)}!` else Kit.short(amount), if critical then 46 else 30, if critical then t.gold else WHITE, {
		AnchorPoint = Vector2.new(0.5, 0.5), Position = position, Size = UDim2.fromOffset(180, 60), Rotation = if critical then -6 else 0, ZIndex = 20,
	})
	Motion.enter(label)
	task.delay(0.35, function()
		Motion.to(label, "ghost", { Position = position + UDim2.fromOffset(0, -46), TextTransparency = 1 }).Completed:Once(function()
			label:Destroy()
		end)
		local stroke = label:FindFirstChildOfClass("UIStroke")
		if stroke then
			Motion.to(stroke, "ghost", { Transparency = 1 })
		end
	end)
	return label
end

-- ------------------------------------------------------------------ feedback
-- Toasts share one column at the top, newest last, never more than three.
function Kit.toast(self: Kit, root: Instance, text: string, icon: string, color: Color3, seconds: number?): Frame
	local t = self.theme
	local stack = self.toasts[root]
	if not stack then
		stack = self:box(root, { Name = "Toasts", AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0, if self.compact then 14 else 84), Size = UDim2.fromOffset(520, 190), ZIndex = 50 })
		make("UIListLayout", stack, { Padding = UDim.new(0, 8), SortOrder = Enum.SortOrder.LayoutOrder, HorizontalAlignment = Enum.HorizontalAlignment.Center })
		self.toasts[root] = stack
	end
	local alive: { any }, last = {}, 0
	for _, other in stack:GetChildren() do
		if other:IsA("Frame") then
			table.insert(alive, other)
			last = math.max(last, other.LayoutOrder)
		end
	end
	if #alive >= 3 then
		table.sort(alive, function(a: any, b: any): boolean
			return a.LayoutOrder < b.LayoutOrder
		end)
		alive[1]:Destroy()
	end
	local frame = self:box(stack, { Name = "Toast", LayoutOrder = last + 1, BackgroundTransparency = 0, BackgroundColor3 = t.surface, Size = UDim2.fromOffset(math.min(520, (utf8.len(text) or #text) * 8.4 + 84), 52) })
	self:round(frame, 52)
	self:shadow(frame, 24, 8)
	self:stroke(frame, if t.outline > 0 then t.ink else color, if t.outline > 0 then t.outline else 1.5)
	self:icon(frame, icon, 24, color, { AnchorPoint = Vector2.new(0, 0.5), Position = UDim2.new(0, 16, 0.5, 0) })
	self:text(frame, text, "body", { Position = UDim2.fromOffset(50, 0), Size = UDim2.new(1, -62, 1, 0) })
	Motion.enter(frame)
	task.delay(seconds or 2.4, function()
		if frame.Parent then
			Motion.exit(frame, function()
				frame:Destroy()
			end)
		end
	end)
	return frame
end

-- For actions without a way back. The button repeats the verb ("Vender"), never "Sim".
function Kit.confirm(self: Kit, root: Instance, o: { title: string, text: string, action: string, danger: boolean?, onConfirm: () -> () }): Panel
	local veil = make("TextButton", root, { Name = "Veil", Text = "", AutoButtonColor = false, BackgroundColor3 = self.theme.ink, BackgroundTransparency = 0.4, BorderSizePixel = 0, Size = UDim2.fromScale(1, 1), ZIndex = 40 })
	local function dismiss()
		veil:Destroy()
	end
	local panel = self:panel(veil, { title = o.title, size = UDim2.fromOffset(460, 250), onClose = dismiss })
	self:text(panel.body, o.text, "body", { TextColor3 = self.theme.muted, TextWrapped = true, TextYAlignment = Enum.TextYAlignment.Top, TextTruncate = Enum.TextTruncate.None, Size = UDim2.new(1, 0, 1, -64) })
	self:button(panel.body, { text = Strings.cancel, height = 50, size = UDim2.new(0.5, -6, 0, 50), onClick = panel.close, props = { AnchorPoint = Vector2.new(0, 1), Position = UDim2.fromScale(0, 1) } })
	self:button(panel.body, { text = o.action, kind = if o.danger then "danger" else "primary", height = 50, size = UDim2.new(0.5, -6, 0, 50), props = { AnchorPoint = Vector2.new(1, 1), Position = UDim2.fromScale(1, 1) }, onClick = function()
		dismiss()
		o.onConfirm()
	end })
	panel.open()
	return panel
end

-- value, min and max in the unit the player sees. The whole 44 px strip is draggable, not only the knob.
function Kit.slider(self: Kit, parent: Instance, o: { value: number, min: number, max: number, step: number?, size: UDim2, props: Props?, format: ((number) -> string)?, onChange: (number) -> () }): TextButton
	local t = self.theme
	local strip = make("TextButton", nil, { Name = "Slider", Text = "", AutoButtonColor = false, BackgroundTransparency = 1, Size = o.size })
	for key, value in o.props or {} do
		strip[key] = value
	end
	strip.Parent = parent
	local rail = self:box(strip, { BackgroundTransparency = 0, BackgroundColor3 = t.line, AnchorPoint = Vector2.new(0, 0.5), Position = UDim2.new(0, 12, 0.5, 0), Size = UDim2.new(1, -84, 0, 8) })
	make("UICorner", rail, { CornerRadius = UDim.new(0.5, 0) })
	local fill = self:box(rail, { BackgroundTransparency = 0, BackgroundColor3 = t.accent, Size = UDim2.fromScale(0, 1) })
	make("UICorner", fill, { CornerRadius = UDim.new(0.5, 0) })
	local knob = self:box(rail, { BackgroundTransparency = 0, BackgroundColor3 = WHITE, AnchorPoint = Vector2.new(0.5, 0.5), Size = UDim2.fromOffset(24, 24), ZIndex = 2 })
	make("UICorner", knob, { CornerRadius = UDim.new(0.5, 0) })
	self:stroke(knob, if t.outline > 0 then t.ink else t.accent, if t.outline > 0 then t.outline else 2)
	local label = self:text(strip, "", "heading", { TextSize = 16, TextXAlignment = Enum.TextXAlignment.Right, AnchorPoint = Vector2.new(1, 0), Position = UDim2.fromScale(1, 0), Size = UDim2.new(0, 56, 1, 0) })
	local current = o.value
	local function paint()
		local k = (current - o.min) / (o.max - o.min)
		fill.Size, knob.Position = UDim2.fromScale(k, 1), UDim2.fromScale(k, 0.5)
		label.Text = if o.format then o.format(current) else tostring(current)
	end
	paint()
	local function follow(x: number)
		local step = o.step or 1
		local k = math.clamp((x - rail.AbsolutePosition.X) / math.max(rail.AbsoluteSize.X, 1), 0, 1)
		local value = math.clamp(math.round((o.min + (o.max - o.min) * k) / step) * step, o.min, o.max)
		if value ~= current then
			current = value
			paint()
			o.onChange(value)
		end
	end
	local held: InputObject? = nil
	strip.InputBegan:Connect(function(input: InputObject)
		if input.UserInputType == Enum.UserInputType.MouseButton1 or input.UserInputType == Enum.UserInputType.Touch then
			held = input
			follow(input.Position.X)
		end
	end)
	local moved = UserInputService.InputChanged:Connect(function(input: InputObject)
		if held and (input == held or (input.UserInputType == Enum.UserInputType.MouseMovement and held.UserInputType == Enum.UserInputType.MouseButton1)) then
			follow(input.Position.X)
		end
	end)
	local released = UserInputService.InputEnded:Connect(function(input: InputObject)
		if input == held or input.UserInputType == Enum.UserInputType.MouseButton1 then
			held = nil
		end
	end)
	strip.Destroying:Connect(function()
		moved:Disconnect()
		released:Disconnect()
	end)
	return strip
end

function Kit.toggle(self: Kit, parent: Instance, value: boolean, onChange: (boolean) -> ()): TextButton
	local t = self.theme
	local on = value
	local button = make("TextButton", parent, { Text = "", AutoButtonColor = false, BorderSizePixel = 0, Size = UDim2.fromOffset(64, 44), BackgroundTransparency = 1 })
	local track = self:box(button, { BackgroundTransparency = 0, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromOffset(58, 32) })
	make("UICorner", track, { CornerRadius = UDim.new(0.5, 0) })
	local knob = self:box(track, { BackgroundTransparency = 0, BackgroundColor3 = WHITE, AnchorPoint = Vector2.new(0, 0.5), Size = UDim2.fromOffset(24, 24) })
	make("UICorner", knob, { CornerRadius = UDim.new(0.5, 0) })
	local function paint(animated: boolean)
		local color, place = if on then t.accent else t.line, UDim2.new(if on then 1 else 0, if on then -28 else 4, 0.5, 0)
		if animated then
			Motion.to(track, "hover", { BackgroundColor3 = color })
			Motion.to(knob, "hover", { Position = place })
		else
			track.BackgroundColor3, knob.Position = color, place
		end
	end
	paint(false)
	button.Activated:Connect(function()
		on = not on
		paint(true)
		onChange(on)
	end)
	return button
end

return Kit
