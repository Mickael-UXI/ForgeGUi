--!strict
-- Honeycomb tree: drag to move, wheel or pinch to zoom, hover or first touch for details, touch again to buy.
local Lighting = game:GetService("Lighting")
local RunService = game:GetService("RunService")
local UserInputService = game:GetService("UserInputService")
local Config = require(script.Parent.SkillTreeConfig)
local Logic = require(script.Parent.SkillTreeLogic)
local Strings = require(script.Parent.Strings)
local Themes = require(script.Parent.Themes)
local Ui = require(script.Parent.Ui)

type Box = Ui.Box
export type Source = { levels: Logic.Levels, money: number, buy: (id: string) -> (Logic.Levels?, number?), show: string? }
-- buy asks the server and may yield; show opens with the card of one skill, useful in a tutorial
type Cell = { root: Box, fill: any, ring: any, glow: any, count: TextLabel, price: TextLabel, lock: Box, scale: UIScale, color: string }

local HEX = 112 -- height of a cell in design pixels
local STEP = HEX * 0.93
local FIELD = 1600 -- the canvas is a square of this size
local MIN_ZOOM, MAX_ZOOM = 0.5, 2.4
local FOLLOW = 14 -- how fast the view catches up
local DRAG_START = 8 -- pixels before a touch becomes a drag
local BLUR = 20
local CENTER, PHONE_CENTER = 0.42, 0.3 -- the tree sits a little to the left, leaving room for the card
local PHONE_MONEY = 72 -- pixels between the money and the right side, room for the X
local PHONE_ZOOM, PHONE_CARD = 1.55, 1.5 -- on a phone: fewer cells, bigger, with only icon and level; the card tells the rest

local SkillTreeScreen = {}

function SkillTreeScreen.startZoom(): number
	return if Ui.compact() then PHONE_ZOOM else 1
end

local function spot(q: number, r: number): (number, number) -- pointy-top hexagons
	return FIELD / 2 + STEP * 0.8660 * (q + r / 2), FIELD / 2 + STEP * 0.75 * r
end

local function hexagon(parent: Box, theme: Ui.Theme, x: number, y: number, size: number, color: string): (Box, any, any, any)
	local paint = theme.paints[color]
	local cell = Ui.put(parent, "Frame", x - size / 2, y - size / 2, size, size, { BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0.5), ZIndex = 2 })
	local glow = Ui.texture(cell, "hex_glow", -size * 0.17, -size * 0.17, size * 1.34, size * 1.34, { ImageColor3 = paint.light, ImageTransparency = 0.2, ZIndex = 1 })
	local fill = Ui.texture(cell, "hex_fill", 0, 0, size, size, { ZIndex = 2 }) or Ui.put(cell, "Frame", size * 0.1, size * 0.1, size * 0.8, size * 0.8, { ZIndex = 2 })
	Ui.gradient(fill.gui, { paint.light, paint.base })
	local ring = Ui.texture(cell, "hex_ring", 0, 0, size, size, { ZIndex = 6 })
	return cell, fill.gui, if ring then ring.gui else nil, if glow then glow.gui else nil
end

function SkillTreeScreen.open(parent: Instance, themeName: string, source: Source): () -> ()
	local theme = Themes[themeName]
	local gui = Ui.screen(parent, "ForgeTree", 20)
	local phone = Ui.compact()
	local center = if phone then PHONE_CENTER else CENTER
	gui.IgnoreGuiInset = true
	local levels, money = source.levels, source.money
	local closed, busy = false, false
	local chosen: string? = nil

	local shade = Ui.make("TextButton", gui, { Text = "", AutoButtonColor = false, Size = UDim2.fromScale(1, 1), BackgroundColor3 = Color3.fromHex("#0c1220"), BackgroundTransparency = 1, ZIndex = 1, Name = "Shade" })
	local blur = Ui.make("BlurEffect", Lighting, { Name = "ForgeTreeBlur", Size = 0 })
	Ui.tween(blur, 0.3, { Size = BLUR })
	Ui.tween(shade, 0.3, { BackgroundTransparency = 0.3 })

	local field: Box = Ui.dock(gui, "Field", 0.5, 0.5, FIELD, FIELD)
	field.gui.ZIndex = 2
	field.gui.Position = UDim2.fromScale(center, 0.5)
	local fieldAspect = field.gui:FindFirstChildOfClass("UIAspectRatioConstraint")
	fieldAspect.AspectType = Enum.AspectType.ScaleWithParentSize -- wider than the screen on purpose
	local zoomScale = Ui.make("UIScale", field.gui, { Scale = 0.6 })

	-- signs with the names of the paths
	for path, at in Config.signs do
		local x, y = spot(at.q, at.r)
		Ui.text(field, theme, Strings.Paths[path], x - 120, y - 22, 240, 40, { colors = { Ui.WHITE, theme.paints[Config.paths[path]].light }, font = theme.title, line = 4, ink = Color3.fromHex("#0a0a14") })
	end
	local cx, cy = spot(0, 0)
	local hub = hexagon(field, theme, cx, cy, HEX * 1.08, "Gold")
	Ui.icon(hub, Config.hub, HEX * 0.54, HEX * 0.5, HEX * 0.7, { ZIndex = 7 })

	-- information card
	local tip = Ui.dock(gui, "Tip", 1, 1, 500, 204, 26, if phone then PHONE_CARD else 1)
	tip.gui.Position = if phone then UDim2.new(1, -8, 1, -8) else UDim2.new(1, -26, 1, -96)
	tip.gui.Visible = false
	tip.gui.ZIndex = 8
	local sheet = Ui.row(tip, theme, 0, 0, 500, 204)
	local tipHex, tipFill, _, tipGlow = hexagon(sheet, theme, 104, 102, 172, "Red")
	local tipIcon = Ui.put(tipHex, "Frame", 0, 0, 172, 172, { BackgroundTransparency = 1, ZIndex = 7 })
	local plain: Ui.TextStyle = { align = "left", raw = true }
	local tipName = Ui.text(sheet, theme, "", 206, 14, 280, 34, { align = "left", font = theme.title, raw = true })
	local tipPath = Ui.text(sheet, theme, "", 206, 48, 280, 20, plain)
	local tipLevel = Ui.text(sheet, theme, "", 214, 76, 264, 20, { raw = true, z = 8 })
	local setBar = Ui.bar(sheet, theme, "Gold", 206, 72, 280, 27)
	local tipNow = Ui.text(sheet, theme, "", 206, 108, 280, 22, plain)
	local tipNext = Ui.text(sheet, theme, "", 206, 135, 280, 22, plain)
	local tipCost = Ui.text(sheet, theme, "", 206, 163, 280, 24, plain)
	local buy: (id: string) -> ()
	local buyFace, buyLabel = Ui.action(sheet, theme, "Green", 206, 158, 280, 40, "0", nil, function()
		if chosen then
			buy(chosen)
		end
	end)

	local bottom = Ui.dock(gui, "Money", if phone then 1 else 0, if phone then 0 else 1, 330, 60, if phone then 12 else 22, if phone then PHONE_CARD else 1)
	if phone then -- the corner of the thumb belongs to the tree
		bottom.gui.Position = UDim2.new(1, -PHONE_MONEY, 0, 12)
	end
	bottom.gui.ZIndex = 8
	Ui.icon(bottom, "Cash", 32, 30, 62)
	local moneyText = Ui.text(bottom, theme, Ui.short(money), 72, 9, 240, 42, { align = "left", raw = true, line = 3 })
	local hint = Ui.dock(gui, "Hint", 0.5, 1, 700, 24, 16)
	hint.gui.ZIndex = 8
	hint.gui.Visible = not phone -- the fingers find out by themselves, and the space is for the tree
	Ui.text(hint, theme, Strings.TreeHint, 0, 0, 700, 22, { line = 2, raw = true })

	local cells: { [string]: Cell } = {}
	local function describe(id: string, level: number): string
		return string.format(Strings.Skills[id][2], Config.skills[id].step * level)
	end
	local function showTip(id: string)
		chosen = id
		local skill, cell = Config.skills[id], cells[id]
		local level, open = Logic.level(levels, id), Logic.unlocked(levels, id)
		local paint = theme.paints[cell.color]
		tip.gui.Visible = true
		Ui.pop(tip.gui).Scale = 0.85
		tipFill:FindFirstChildOfClass("UIGradient").Color = ColorSequence.new(paint.light, paint.base)
		if tipGlow then
			tipGlow.ImageColor3 = paint.light
		end
		tipIcon.gui:ClearAllChildren()
		Ui.icon(tipIcon, skill.icon, 86, 84, 112)
		tipName.Text, tipPath.Text, tipPath.TextColor3 = Strings.Skills[id][1], Strings.Paths[skill.path], paint.light
		tipLevel.Text = string.format(Strings.Level, level, skill.max)
		setBar(level / skill.max)
		tipNow.Text = Strings.Now .. (if level == 0 then Strings.NotLearned else describe(id, level))
		tipNext.Text = if level >= skill.max then Strings.Max else Strings.Next .. describe(id, level + 1)
		tipNext.TextColor3 = theme.words.good
		buyFace.root.gui.Visible = open and level < skill.max
		if not open then
			tipCost.Text, tipCost.TextColor3 = string.format(Strings.Needs, Strings.Skills[skill.parent :: string][1], Config.unlockAt), theme.words.warn
		elseif level >= skill.max then
			tipCost.Text = ""
		else
			local price = Logic.price(id, level)
			tipCost.Text, buyLabel.Text = "", Strings.Cost .. Ui.short(price)
			buyFace.paint(if money >= price then "Green" else "Grey")
		end
	end
	local function refresh()
		moneyText.Text = Ui.short(money)
		for id, cell in cells do
			local skill = Config.skills[id]
			local level, open = Logic.level(levels, id), Logic.unlocked(levels, id)
			local full = level >= skill.max
			local paint = theme.paints[if full then "Gold" else cell.color]
			local gradient = cell.fill:FindFirstChildOfClass("UIGradient")
			gradient.Color = if open then ColorSequence.new(paint.light, paint.base) else ColorSequence.new(Color3.fromHex("#34343e"), Color3.fromHex("#1a1a22"))
			cell.lock.gui.Visible = not open
			if cell.glow then
				cell.glow.ImageColor3, cell.glow.ImageTransparency = paint.light, if open then 0.25 else 1
			end
			if cell.ring then
				cell.ring.ImageTransparency = if open then 0 else 0.45
			end
			cell.count.Text = if full then Strings.Max else `{level}/{skill.max}`
			cell.price.Text = if full then "" else Ui.short(Logic.price(id, level))
			cell.price.TextColor3 = if open and money >= Logic.price(id, level) then Color3.fromHex("#b6ff8a") else Color3.fromHex("#ffc2c2")
		end
	end
	function buy(id: string)
		if busy or closed then
			return
		end
		busy = true
		local after, left = source.buy(id)
		busy = false
		if closed then
			return
		end
		local cell = cells[id]
		if after and left then
			levels, money = after, left
			cell.scale.Scale = 1.25
			Ui.tween(cell.scale, 0.35, { Scale = 1 }, Enum.EasingStyle.Back)
			Ui.sound("Claim")
		else -- refused: a short shake
			for i, turn in { 8, -7, 5, 0 } do
				Ui.tween(cell.root.gui, 0.05, { Rotation = turn }, nil, nil, 0.05 * (i - 1))
			end
		end
		refresh()
		showTip(id)
	end

	-- view: pan and zoom ease towards their goals
	local pan, panGoal, zoomGoal = Vector2.zero, Vector2.zero, SkillTreeScreen.startZoom()
	local dragFrom: Vector2?, panFrom = nil, Vector2.zero
	local dragged = false
	local function clampPan(value: Vector2): Vector2
		local reach = field.gui.AbsoluteSize.Y * 0.32
		return Vector2.new(math.clamp(value.X, -reach, reach), math.clamp(value.Y, -reach, reach))
	end
	for id, skill in Config.skills do
		local x, y = spot(skill.q, skill.r)
		local color = Config.paths[skill.path]
		local root, fill, ring, glow = hexagon(field, theme, x, y, HEX, color)
		Ui.icon(root, skill.icon, HEX / 2, HEX * 0.44, HEX * (if phone then 0.52 else 0.46), { ZIndex = 7 })
		local count = Ui.text(root, theme, "", HEX * 0.25, HEX * (if phone then 0.7 else 0.105), HEX * 0.5, HEX * (if phone then 0.18 else 0.115), { line = 2, z = 9, raw = true })
		local price = Ui.text(root, theme, "", HEX * 0.25, HEX * 0.775, HEX * 0.5, HEX * 0.115, { line = 2, z = 9, raw = true })
		price.Visible = not phone
		if not phone then
			Ui.text(root, theme, Strings.Skills[id][1], HEX * 0.1, HEX * 0.655, HEX * 0.8, HEX * 0.115, { line = 2, z = 9 })
		end
		local lock = Ui.icon(root, "Lock", HEX / 2, HEX * 0.44, HEX * 0.3, { ZIndex = 10 })
		local cell: Cell = { root = root, fill = fill, ring = ring, glow = glow, count = count, price = price, lock = lock, scale = Ui.scaleOf(root.gui), color = color }
		cells[id] = cell
		local hit = Ui.put(root, "TextButton", HEX * 0.08, HEX * 0.08, HEX * 0.84, HEX * 0.84, { Text = "", ZIndex = 12 }).gui
		hit.MouseEnter:Connect(function()
			if not dragFrom then
				Ui.tween(cell.scale, 0.15, { Scale = 1.1 })
				root.gui.ZIndex = 5
				showTip(id)
			end
		end)
		hit.MouseLeave:Connect(function()
			Ui.tween(cell.scale, 0.15, { Scale = 1 })
			root.gui.ZIndex = 2
		end)
		hit.Activated:Connect(function(input: InputObject)
			if dragged then
				return
			end
			if input.UserInputType == Enum.UserInputType.Touch and chosen ~= id then
				showTip(id) -- on a phone the first touch explains, the second buys
			else
				buy(id)
			end
		end)
	end
	refresh()
	if source.show and cells[source.show] then
		showTip(source.show)
	end

	local links: { RBXScriptConnection } = {}
	table.insert(links, UserInputService.InputBegan:Connect(function(input)
		if input.UserInputType == Enum.UserInputType.MouseButton1 or input.UserInputType == Enum.UserInputType.Touch then
			dragFrom, panFrom, dragged = Vector2.new(input.Position.X, input.Position.Y), panGoal, false
		end
	end))
	table.insert(links, UserInputService.InputChanged:Connect(function(input)
		if input.UserInputType == Enum.UserInputType.MouseWheel then
			zoomGoal = math.clamp(zoomGoal * (if input.Position.Z > 0 then 1.15 else 1 / 1.15), MIN_ZOOM, MAX_ZOOM)
		elseif dragFrom and (input.UserInputType == Enum.UserInputType.MouseMovement or input.UserInputType == Enum.UserInputType.Touch) then
			local delta = Vector2.new(input.Position.X, input.Position.Y) - dragFrom
			if delta.Magnitude > DRAG_START then
				dragged = true
			end
			if dragged then
				panGoal = clampPan(panFrom + delta)
			end
		end
	end))
	table.insert(links, UserInputService.InputEnded:Connect(function(input)
		if input.UserInputType == Enum.UserInputType.MouseButton1 or input.UserInputType == Enum.UserInputType.Touch then
			dragFrom = nil
		end
	end))
	local zoomFrom = 1
	table.insert(links, UserInputService.TouchPinch:Connect(function(_, scale, _, state)
		if state == Enum.UserInputState.Begin then
			zoomFrom = zoomGoal
		end
		zoomGoal, dragFrom, dragged = math.clamp(zoomFrom * scale, MIN_ZOOM, MAX_ZOOM), nil, true
	end))
	table.insert(links, RunService.RenderStepped:Connect(function(dt)
		local k = 1 - math.exp(-dt * FOLLOW)
		pan = pan:Lerp(panGoal, k)
		zoomScale.Scale += (zoomGoal - zoomScale.Scale) * k
		field.gui.Position = UDim2.new(center, pan.X, 0.5, pan.Y)
	end))

	local function close()
		if closed then
			return
		end
		closed = true
		for _, link in links do
			link:Disconnect()
		end
		Ui.tween(blur, 0.25, { Size = 0 })
		Ui.tween(shade, 0.25, { BackgroundTransparency = 1 })
		Ui.tween(zoomScale, 0.2, { Scale = 0 }, Enum.EasingStyle.Back, Enum.EasingDirection.In).Completed:Once(function()
			blur:Destroy()
			gui:Destroy()
		end)
	end
	local corner = Ui.dock(gui, "Close", 1, 0, 58, 58, 16, if phone then 1.3 else 1)
	corner.gui.ZIndex = 8
	local x = Ui.face(corner, theme, "Red", 0, 0, 58, 58)
	Ui.text(x.root, theme, Strings.Close, 14, 9, 30, 32, { z = 8, color = Ui.WHITE })
	Ui.interactive(x, theme, close)
	return close
end

return SkillTreeScreen
