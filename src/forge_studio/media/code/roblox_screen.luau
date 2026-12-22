--!strict
-- {{TITLE}}: a screen made with Forge Studio. A ModuleScript for the client.
--
--   local screen = require(path.to.this).create(player:WaitForChild("PlayerGui"))
--   screen.onPressed("close", screen.hide)
--   screen.setBar("life", 0.5, "50 / 100")
--
-- It works as it is, drawn with corners, strokes and gradients. To use the pictures of a UI kit,
-- upload them and put their ids into IMAGES and ICONS. This module only shows things: prices,
-- rewards and every other decision belong to the server.

local TweenService = game:GetService("TweenService")

type Size = number | "fill"
type Part = {
	id: string,
	kind: string,
	inside: string?,
	w: Size,
	h: Size,
	place: { number }?,
	flow: string?,
	gap: number?,
	pad: { number }?,
	align: string?,
	justify: string?,
	columns: number?,
	cell: number?,
	text: string?,
	font: string?,
	size: number?,
	ink: string?,
	outlined: boolean?,
	color: string?,
	icon: string?,
	iconSize: number?,
	value: number?,
	selected: boolean?,
	disabled: boolean?,
	scroll: boolean?,
	clear: number?,
	items: { string }?,
	role: string?,
}

export type Screen = {
	gui: ScreenGui,
	parts: { [string]: GuiObject },
	onPressed: (id: string, callback: () -> ()) -> (),
	setText: (id: string, text: string) -> (),
	setBar: (id: string, value: number, text: string?) -> (),
	setValue: (id: string, value: number) -> (),
	onChanged: (id: string, callback: (value: number) -> ()) -> (),
	show: () -> (),
	hide: () -> (),
	destroy: () -> (),
}

-- The size that the screen was designed for, and how far it may shrink or grow on others.
local DESIGN = Vector2.new({{WIDTH}}, {{HEIGHT}})
local LEAST_SCALE, MOST_SCALE = 0.8, 2
local EDGE = {{EDGE}}

local STYLE = {
	corner = {{CORNER}},
	line = {{LINE}},
	lip = {{LIP}},
	gloss = {{GLOSS}},
	outline = Color3.fromHex("{{OUTLINE}}"),
	panel = Color3.fromHex("{{PANEL}}"),
	card = Color3.fromHex("{{CARD}}"),
	slot = Color3.fromHex("{{SLOT}}"),
	track = Color3.fromHex("{{TRACK}}"),
	field = Color3.fromHex("{{FIELD}}"),
	hint = Color3.fromHex("{{HINT}}"),
	accent = Color3.fromHex("{{ACCENT}}"),
	good = Color3.fromHex("{{GOOD}}"),
	title = {{TITLE_FONT}},
	text = {{TEXT_FONT}},
}

-- "rbxassetid://…" of pictures from the kit. Empty: drawn here.
local IMAGES: { [string]: string } = {
	window = "",
	header = "",
	card = "",
	slot = "",
	slot_selected = "",
	button_primary_normal = "",
	button_secondary_normal = "",
	button_good_normal = "",
	button_danger_normal = "",
}
-- Borders of those pictures that do not stretch: left, top, right, bottom, width, height.
local SLICES: { [string]: { number } } = {
{{SLICES}}
}
local PICTURE_SCALE = {{PICTURE_SCALE}}

-- "rbxassetid://…" of the kit's icons. Until then a sign from the font stands there.
local ICONS: { [string]: string } = {
{{ICONS}}
}
local SIGNS: { [string]: string } = {
{{SIGNS}}
}

local PARTS: { Part } = {
{{PARTS}}
}

local function shaded(color: Color3, by: number): Color3
	return color:Lerp(if by > 0 then Color3.new(1, 1, 1) else Color3.new(0, 0, 0), math.abs(by))
end

local function rounded(parent: Instance, radius: number)
	local corner = Instance.new("UICorner")
	corner.CornerRadius = UDim.new(0, radius)
	corner.Parent = parent
end

local function lined(parent: Instance, color: Color3, thick: number, around: Enum.ApplyStrokeMode): UIStroke
	local stroke = Instance.new("UIStroke")
	stroke.Color = color
	stroke.Thickness = thick
	stroke.ApplyStrokeMode = around
	stroke.Parent = parent
	return stroke
end

-- One plate with an outline. Returns its face, the part that moves when it is pressed.
local function plate(parent: GuiObject, color: Color3, options: { picture: string?, raised: boolean?, radius: number?, rim: Color3?, line: number? }): GuiObject
	local picture = options.picture
	if picture ~= nil and (IMAGES[picture] or "") ~= "" then
		local image = Instance.new("ImageLabel")
		image.Name = "Plate"
		image.BackgroundTransparency = 1
		image.Size = UDim2.fromScale(1, 1)
		image.Image = IMAGES[picture]
		local cut = SLICES[picture]
		if cut then
			image.ScaleType = Enum.ScaleType.Slice
			image.SliceCenter = Rect.new(cut[1], cut[2], cut[5] - cut[3], cut[6] - cut[4])
			image.SliceScale = 1 / PICTURE_SCALE
		end
		image.Parent = parent
		return image
	end
	local line = options.line or STYLE.line
	local radius = math.max(0, (options.radius or STYLE.corner) - line)
	local lip = if options.raised then STYLE.lip else 0
	if lip > 0 then
		local under = Instance.new("Frame")
		under.Name = "Lip"
		under.BorderSizePixel = 0
		under.BackgroundColor3 = shaded(color, -0.34)
		under.Position = UDim2.fromOffset(line, line)
		under.Size = UDim2.new(1, -2 * line, 1, -2 * line)
		rounded(under, radius)
		lined(under, options.rim or STYLE.outline, line, Enum.ApplyStrokeMode.Border)
		under.Parent = parent
	end
	local face = Instance.new("Frame")
	face.Name = "Plate"
	face.BorderSizePixel = 0
	face.BackgroundColor3 = Color3.new(1, 1, 1)
	face.Position = UDim2.fromOffset(line, line)
	face.Size = UDim2.new(1, -2 * line, 1, -2 * line - lip)
	rounded(face, radius)
	if lip == 0 and line > 0 then
		lined(face, options.rim or STYLE.outline, line, Enum.ApplyStrokeMode.Border)
	end
	local run = Instance.new("UIGradient")
	run.Rotation = 90
	if options.raised and STYLE.gloss > 0 then
		local top = shaded(color, STYLE.gloss)
		run.Color = ColorSequence.new({
			ColorSequenceKeypoint.new(0, top),
			ColorSequenceKeypoint.new(0.46, shaded(color, STYLE.gloss * 0.8)),
			ColorSequenceKeypoint.new(0.47, color),
			ColorSequenceKeypoint.new(1, shaded(color, -0.08)),
		})
	else
		run.Color = ColorSequence.new(shaded(color, 0.03), shaded(color, -0.05))
	end
	run.Parent = face
	face.Parent = parent
	return face
end

-- Letters that shrink instead of being cut.
local function written(parent: GuiObject, text: string, part: Part, size: number): TextLabel
	local label = Instance.new("TextLabel")
	label.Name = "Text"
	label.BackgroundTransparency = 1
	label.Size = UDim2.fromScale(1, 1)
	label.FontFace = if part.font == "title" then STYLE.title else STYLE.text
	label.Text = text
	label.TextColor3 = Color3.fromHex(part.ink or "FFFFFF")
	label.TextScaled = true
	label.TextWrapped = true
	label.ZIndex = 3
	local limit = Instance.new("UITextSizeConstraint")
	limit.MaxTextSize = math.max(8, math.round(size))
	limit.MinTextSize = 8
	limit.Parent = label
	if part.outlined then
		lined(label, STYLE.outline, math.max(1, size * 0.085), Enum.ApplyStrokeMode.Contextual)
	end
	label.Parent = parent
	return label
end

local function signed(parent: GuiObject, name: string, size: number, ink: Color3, outlined: boolean): GuiObject
	if (ICONS[name] or "") ~= "" then
		local image = Instance.new("ImageLabel")
		image.Name = "Icon"
		image.BackgroundTransparency = 1
		image.Size = UDim2.fromOffset(size, size)
		image.Image = ICONS[name]
		image.ImageColor3 = ink
		image.ZIndex = 3
		image.Parent = parent
		return image
	end
	local label = Instance.new("TextLabel")
	label.Name = "Icon"
	label.BackgroundTransparency = 1
	label.Size = UDim2.fromOffset(size, size)
	label.FontFace = STYLE.text
	label.Text = SIGNS[name] or "?"
	label.TextColor3 = ink
	label.TextSize = size * 0.9
	label.ZIndex = 3
	if outlined then
		lined(label, STYLE.outline, math.max(1, size * 0.06), Enum.ApplyStrokeMode.Contextual)
	end
	label.Parent = parent
	return label
end

local HORIZONTAL: { [string]: Enum.HorizontalAlignment } = {
	start = Enum.HorizontalAlignment.Left,
	center = Enum.HorizontalAlignment.Center,
	["end"] = Enum.HorizontalAlignment.Right,
}
local VERTICAL: { [string]: Enum.VerticalAlignment } = {
	start = Enum.VerticalAlignment.Top,
	center = Enum.VerticalAlignment.Center,
	["end"] = Enum.VerticalAlignment.Bottom,
}

local function flowing(holder: GuiObject, part: Part)
	local pad = part.pad
	if pad then
		local padding = Instance.new("UIPadding")
		padding.PaddingLeft = UDim.new(0, pad[1])
		padding.PaddingTop = UDim.new(0, pad[2])
		padding.PaddingRight = UDim.new(0, pad[3])
		padding.PaddingBottom = UDim.new(0, pad[4])
		padding.Parent = holder
	end
	local gap = part.gap or 0
	if part.flow == "grid" then
		local columns = part.columns or 1
		local grid = Instance.new("UIGridLayout")
		grid.SortOrder = Enum.SortOrder.LayoutOrder
		grid.FillDirectionMaxCells = columns
		grid.CellPadding = UDim2.fromOffset(gap, gap)
		grid.CellSize = UDim2.new(1 / columns, -math.ceil(gap * (columns - 1) / columns), 0, part.cell or 60)
		grid.Parent = holder
	elseif part.flow == "row" or part.flow == "column" then
		local list = Instance.new("UIListLayout")
		local across = part.flow == "row"
		list.SortOrder = Enum.SortOrder.LayoutOrder
		list.FillDirection = if across then Enum.FillDirection.Horizontal else Enum.FillDirection.Vertical
		list.Padding = UDim.new(0, gap)
		local align, justify = part.align or "start", part.justify or "start"
		list.HorizontalAlignment = HORIZONTAL[if across then justify else align] or Enum.HorizontalAlignment.Left
		list.VerticalAlignment = VERTICAL[if across then align else justify] or Enum.VerticalAlignment.Top
		if justify == "between" then
			if across then
				list.HorizontalFlex = Enum.UIFlexAlignment.SpaceBetween
			else
				list.VerticalFlex = Enum.UIFlexAlignment.SpaceBetween
			end
		end
		list.Parent = holder
	end
end

local M = {}

function M.create(parent: Instance): Screen
	local connections: { RBXScriptConnection } = {}
	local parts: { [string]: GuiObject } = {}
	local holders: { [string]: GuiObject } = {}
	local flows: { [string]: string } = {}
	local pressed: { [string]: { () -> () } } = {}
	local changed: { [string]: { (number) -> () } } = {}
	local setters: { [string]: (number) -> () } = {}
	local labels: { [string]: TextLabel } = {}

	local gui = Instance.new("ScreenGui")
	gui.Name = "{{NAME}}"
	gui.ResetOnSpawn = false
	gui.ZIndexBehavior = Enum.ZIndexBehavior.Sibling
	-- Keeps clear of notches and of Roblox's own buttons at the top.
	gui.ScreenInsets = Enum.ScreenInsets.CoreUISafeInsets

	local root = Instance.new("Frame")
	root.Name = "Root"
	root.BackgroundTransparency = 1
	root.AnchorPoint = Vector2.new(0.5, 0.5)
	root.Position = UDim2.fromScale(0.5, 0.5)
	root.Parent = gui
	local scale = Instance.new("UIScale")
	scale.Parent = root
	flowing(root, { id = "", kind = "", w = 0, h = 0, pad = { EDGE, EDGE, EDGE, EDGE } })
	holders["screen"] = root
	flows["screen"] = "stack"

	local function fit()
		local room = gui.AbsoluteSize
		if room.X < 1 or room.Y < 1 then
			return
		end
		local by = math.clamp(math.min(room.X / DESIGN.X, room.Y / DESIGN.Y), LEAST_SCALE, MOST_SCALE)
		scale.Scale = by
		root.Size = UDim2.fromOffset(room.X / by, room.Y / by)
	end
	table.insert(connections, gui:GetPropertyChangedSignal("AbsoluteSize"):Connect(fit))

	local function press(id: string)
		for _, callback in pressed[id] or {} do
			task.spawn(callback)
		end
	end

	local function change(id: string, value: number)
		local set = setters[id]
		if set then
			set(value)
		end
		for _, callback in changed[id] or {} do
			task.spawn(callback, value)
		end
	end

	-- The place of a part in its holder: a corner of a stack, or the next one in a row.
	local function placed(object: GuiObject, part: Part, index: number)
		local inside = part.inside or "screen"
		local flow = flows[inside]
		local wide = if part.w == "fill" then UDim.new(1, 0) else UDim.new(0, part.w :: number)
		local high = if part.h == "fill" then UDim.new(1, 0) else UDim.new(0, part.h :: number)
		if (flow == "row" and part.w == "fill") or (flow == "column" and part.h == "fill") then
			local item = Instance.new("UIFlexItem")
			item.FlexMode = Enum.UIFlexMode.Fill
			item.Parent = object
			if flow == "row" then
				wide = UDim.new(0, 0)
			else
				high = UDim.new(0, 0)
			end
		end
		object.Name = part.id
		object.Size = UDim2.new(wide, high)
		object.LayoutOrder = index
		object.BorderSizePixel = 0
		object.BackgroundTransparency = 1
		local place = part.place
		if place then
			object.AnchorPoint = Vector2.new(place[1], place[2])
			object.Position = UDim2.new(place[1], place[3], place[2], place[4])
		end
		object.Parent = holders[inside]
		parts[part.id] = object
	end

	local function colored(name: string?, fallback: Color3): Color3
		return if name then Color3.fromHex(name) else fallback
	end

	local function pressable(button: TextButton, part: Part, face: GuiObject?)
		button.Text = ""
		button.AutoButtonColor = false
		button.Active = not part.disabled
		button.Interactable = not part.disabled
		if part.disabled then
			return
		end
		if face then
			local rest = face.Position
			local down = rest + UDim2.fromOffset(0, math.max(1, STYLE.lip * 0.7))
			table.insert(connections, button.MouseButton1Down:Connect(function()
				face.Position = down
			end))
			table.insert(connections, button.MouseButton1Up:Connect(function()
				face.Position = rest
			end))
			table.insert(connections, button.MouseLeave:Connect(function()
				face.Position = rest
			end))
		end
		table.insert(connections, button.Activated:Connect(function()
			press(part.id)
		end))
	end

	-- An icon and words next to each other, in the middle.
	local function said(face: GuiObject, part: Part, size: number)
		local line = Instance.new("Frame")
		line.Name = "Words"
		line.BackgroundTransparency = 1
		line.Size = UDim2.fromScale(1, 1)
		line.ZIndex = 3
		local list = Instance.new("UIListLayout")
		list.FillDirection = Enum.FillDirection.Horizontal
		list.HorizontalAlignment = Enum.HorizontalAlignment.Center
		list.VerticalAlignment = Enum.VerticalAlignment.Center
		list.SortOrder = Enum.SortOrder.LayoutOrder
		list.Padding = UDim.new(0, size * 0.4)
		list.Parent = line
		if part.icon then
			signed(line, part.icon, part.iconSize or size * 1.25, Color3.fromHex(part.ink or "FFFFFF"), part.outlined == true)
		end
		if part.text and part.text ~= "" then
			local label = written(line, part.text, part, size)
			label.LayoutOrder = 2
			label.TextScaled = false
			label.TextWrapped = false
			label.TextSize = size
			label.AutomaticSize = Enum.AutomaticSize.X
			label.Size = UDim2.fromScale(0, 1)
			labels[part.id] = label
		end
		line.Parent = face
	end

	local function build(part: Part, index: number)
		local kind, size = part.kind, part.size or 16
		if kind == "button" or kind == "slot" or kind == "toggle" or kind == "check" then
			local button = Instance.new("TextButton")
			placed(button, part, index)
			if kind == "button" then
				local role = part.color or "3557FF"
				local face = plate(button, Color3.fromHex(role), { picture = if part.role then `button_{part.role}_normal` else nil, raised = true })
				if part.disabled then
					face.BackgroundTransparency = 0.3
				end
				said(face, part, size)
				pressable(button, part, face)
			elseif kind == "slot" then
				local face = plate(button, STYLE.slot, {
					picture = if part.selected then "slot_selected" else "slot",
					radius = STYLE.corner * 0.7,
					rim = if part.selected then STYLE.accent else nil,
				})
				if part.icon then
					local icon = signed(face, part.icon, part.iconSize or 36, Color3.fromHex(part.ink or "FFFFFF"), part.outlined == true)
					icon.AnchorPoint = Vector2.new(0.5, 0.5)
					icon.Position = UDim2.fromScale(0.5, 0.5)
				end
				local label = written(face, part.text or "", { id = "", kind = "", w = 0, h = 0, outlined = true }, 13)
				label.AnchorPoint = Vector2.new(1, 1)
				label.Position = UDim2.new(1, -3, 1, -2)
				label.Size = UDim2.new(1, -6, 0, 16)
				label.TextXAlignment = Enum.TextXAlignment.Right
				labels[part.id] = label
				pressable(button, part, nil)
			else
				local track = Instance.new("Frame")
				track.Name = "Track"
				track.BorderSizePixel = 0
				track.AnchorPoint = Vector2.new(0.5, 0.5)
				track.Position = UDim2.fromScale(0.5, 0.5)
				track.Size = if kind == "toggle" then UDim2.fromOffset(70, 34) else UDim2.fromOffset(38, 38)
				rounded(track, if kind == "toggle" then 17 else STYLE.corner * 0.55)
				lined(track, STYLE.outline, math.max(1, STYLE.line), Enum.ApplyStrokeMode.Border)
				track.Parent = button
				local mark: GuiObject
				if kind == "toggle" then
					mark = Instance.new("Frame")
					mark.BorderSizePixel = 0
					mark.BackgroundColor3 = Color3.new(1, 1, 1)
					mark.Size = UDim2.fromOffset(30, 30)
					rounded(mark, 15)
					mark.Parent = track
				else
					mark = signed(track, "check", 24, Color3.new(1, 1, 1), part.outlined == true)
					mark.AnchorPoint = Vector2.new(0.5, 0.5)
					mark.Position = UDim2.fromScale(0.5, 0.5)
				end
				local current = 0
				local function set(value: number)
					current = if value >= 0.5 then 1 else 0
					track.BackgroundColor3 = if current == 1 then STYLE.good else STYLE.track
					if kind == "toggle" then
						mark.Position = UDim2.fromOffset(if current == 1 then 38 else 2, 2)
					else
						mark.Visible = current == 1
					end
				end
				set(part.value or 0)
				setters[part.id] = set
				pressable(button, part, nil)
				pressed[part.id] = { function()
					change(part.id, 1 - current)
				end }
			end
			return
		end
		if kind == "field" then
			local frame = Instance.new("Frame")
			placed(frame, part, index)
			plate(frame, STYLE.field, { radius = STYLE.corner * 0.6 })
			local box = Instance.new("TextBox")
			box.Name = "Input"
			box.BackgroundTransparency = 1
			box.ClearTextOnFocus = false
			box.FontFace = STYLE.text
			box.PlaceholderText = part.text or ""
			box.PlaceholderColor3 = STYLE.hint
			box.Text = ""
			box.TextColor3 = Color3.fromHex(part.ink or "000000")
			box.TextSize = size
			box.TextXAlignment = Enum.TextXAlignment.Left
			box.Position = UDim2.fromOffset(14, 0)
			box.Size = UDim2.new(1, -28, 1, 0)
			box.ZIndex = 3
			box.Parent = frame
			return
		end
		if kind == "tabs" then
			local row = Instance.new("Frame")
			placed(row, part, index)
			flowing(row, { id = "", kind = "", w = 0, h = 0, flow = "row", gap = 6 })
			local tabs: { TextButton } = {}
			local function set(value: number)
				for i, tab in tabs do
					local on = i == value + 1
					for _, child in tab:GetChildren() do
						if child:IsA("GuiObject") then
							child:Destroy()
						end
					end
					local face = plate(tab, if on then colored(part.color, STYLE.accent) else STYLE.slot, { raised = on })
					written(face, (part.items or {})[i], part, size)
				end
			end
			for i in part.items or {} do
				local tab = Instance.new("TextButton")
				tab.Name = tostring(i)
				tab.Text = ""
				tab.AutoButtonColor = false
				tab.BackgroundTransparency = 1
				tab.LayoutOrder = i
				tab.Size = UDim2.fromScale(0, 1)
				local item = Instance.new("UIFlexItem")
				item.FlexMode = Enum.UIFlexMode.Fill
				item.Parent = tab
				tab.Parent = row
				table.insert(tabs, tab)
				table.insert(connections, tab.Activated:Connect(function()
					change(part.id, i - 1)
				end))
			end
			set(part.value or 0)
			setters[part.id] = set
			return
		end

		local frame: GuiObject
		if part.scroll then
			local scroller = Instance.new("ScrollingFrame")
			scroller.CanvasSize = UDim2.new()
			scroller.AutomaticCanvasSize = Enum.AutomaticSize.Y
			scroller.ScrollingDirection = Enum.ScrollingDirection.Y
			scroller.ScrollBarThickness = 6
			scroller.ScrollBarImageColor3 = STYLE.outline
			frame = scroller
		else
			frame = Instance.new("Frame")
		end
		placed(frame, part, index)
		if kind == "window" then
			local back = Instance.new("Frame")
			back.Name = "Window"
			back.BackgroundTransparency = 1
			back.Position = UDim2.fromOffset(0, 28)
			back.Size = UDim2.new(1, 0, 1, -28)
			back.Parent = frame
			plate(back, STYLE.panel, { picture = "window" })
			if part.text and part.text ~= "" then
				local head = Instance.new("Frame")
				head.Name = "Header"
				head.BackgroundTransparency = 1
				head.AnchorPoint = Vector2.new(0.5, 0)
				head.Position = UDim2.fromScale(0.5, 0)
				head.Size = UDim2.new(0, part.cell or 200, 0, {{HEAD}})
				head.ZIndex = 2
				head.Parent = frame
				said(plate(head, colored(part.color, STYLE.accent), { picture = "header", raised = true }), part, size)
			end
			local content = Instance.new("Frame")
			content.Name = "Content"
			content.BackgroundTransparency = 1
			content.Size = UDim2.fromScale(1, 1)
			content.ZIndex = 2
			content.Parent = frame
			flowing(content, part)
			holders[part.id] = content
			-- What lies on a corner of the window and not in its flow.
			holders[part.id .. "/corner"] = frame
			flows[part.id .. "/corner"] = "stack"
		elseif kind == "card" then
			local back = Instance.new("Frame")
			back.Name = "Card"
			back.BackgroundTransparency = 1
			back.Size = UDim2.fromScale(1, 1)
			plate(back, colored(part.color, STYLE.card), {
				picture = if part.color or part.selected then nil else "card",
				radius = STYLE.corner * 0.75,
				rim = if part.selected then STYLE.accent else nil,
				line = STYLE.line * (if part.selected then 1.4 else 0.6),
			})
			back.Parent = frame
			local content = Instance.new("Frame")
			content.Name = "Content"
			content.BackgroundTransparency = 1
			content.Size = UDim2.fromScale(1, 1)
			content.ZIndex = 2
			content.Parent = frame
			flowing(content, part)
			holders[part.id] = content
		elseif kind == "text" then
			local label = written(frame, part.text or "", part, size)
			label.TextXAlignment = if part.align == "center" then Enum.TextXAlignment.Center elseif part.align == "end" then Enum.TextXAlignment.Right else Enum.TextXAlignment.Left
			labels[part.id] = label
		elseif kind == "icon" then
			signed(frame, part.icon or "star", part.iconSize or 28, Color3.fromHex(part.ink or "FFFFFF"), part.outlined == true)
		elseif kind == "bar" then
			local round = 14
			local face = plate(frame, STYLE.track, { radius = round })
			local fill = Instance.new("Frame")
			fill.Name = "Fill"
			fill.BorderSizePixel = 0
			fill.BackgroundColor3 = colored(part.color, STYLE.good)
			fill.ZIndex = 2
			rounded(fill, round)
			fill.Parent = face
			local label = written(face, part.text or "", part, size)
			labels[part.id] = label
			local first = true
			local function set(value: number)
				local target = UDim2.fromScale(math.clamp(value, 0, 1), 1)
				fill.Visible = value > 0
				if first then
					first = false
					fill.Size = target
				else
					TweenService:Create(fill, TweenInfo.new(0.25, Enum.EasingStyle.Quad, Enum.EasingDirection.Out), { Size = target }):Play()
				end
			end
			set(part.value or 0)
			setters[part.id] = set
		elseif kind == "badge" then
			local face = plate(frame, colored(part.color, STYLE.accent), { radius = 12, line = math.max(1, STYLE.line * 0.6) })
			labels[part.id] = written(face, part.text or "", part, size)
			frame.ZIndex = 5
		elseif kind == "line" then
			frame.BackgroundTransparency = 0
			frame.BackgroundColor3 = STYLE.outline
		elseif kind == "picture" then
			-- Put an ImageLabel or a ViewportFrame in here.
			local face = plate(frame, STYLE.slot, { radius = STYLE.corner * 0.6 })
			if part.icon then
				local icon = signed(face, part.icon, part.iconSize or 32, Color3.fromHex(part.ink or "FFFFFF"), part.outlined == true)
				icon.AnchorPoint = Vector2.new(0.5, 0.5)
				icon.Position = UDim2.fromScale(0.5, 0.5)
			end
		else
			flowing(frame, part)
			holders[part.id] = frame
		end
		flows[part.id] = part.flow or "column"
	end

	for index, part in PARTS do
		build(part, index)
	end
	gui.Parent = parent
	fit()

	local screen: Screen = {
		gui = gui,
		parts = parts,
		onPressed = function(id: string, callback: () -> ())
			assert(parts[id], `there is no part '{id}'`)
			pressed[id] = pressed[id] or {}
			table.insert(pressed[id], callback)
		end,
		onChanged = function(id: string, callback: (value: number) -> ())
			assert(setters[id], `'{id}' has no value`)
			changed[id] = changed[id] or {}
			table.insert(changed[id], callback)
		end,
		setText = function(id: string, text: string)
			local label = labels[id]
			assert(label, `'{id}' has no text`)
			label.Text = text
		end,
		setBar = function(id: string, value: number, text: string?)
			setters[id](value)
			if text then
				labels[id].Text = text
			end
		end,
		setValue = function(id: string, value: number)
			setters[id](value)
		end,
		show = function(): ()
			gui.Enabled = true
		end,
		hide = function()
			gui.Enabled = false
		end,
		destroy = function()
			for _, connection in connections do
				connection:Disconnect()
			end
			table.clear(connections)
			gui:Destroy()
		end,
	}
	return screen
end

return M
