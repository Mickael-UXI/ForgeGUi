-- lune run scripts/preview_gui.luau <out dir> [screen ...] [--theme=epico] [--view=pc|celular]
-- then: python3 scripts/render_gui.py <out dir>     (screenshots + automatic audit)
-- Runs the real Kit and Screens against stand-in Instances and writes one HTML page per theme, screen and device.
-- Property names are checked against Roblox's reflection data, so typos fail here instead of in Studio.
local fs, luau, process, roblox = require("@lune/fs"), require("@lune/luau"), require("@lune/process"), require("@lune/roblox")
local R = roblox :: any
local SHARED = "assets/luau/shared/"
local outDir = process.args[1] or "build"
local only: { [string]: boolean } = {}
local options: { [string]: string } = {}
for i = 2, #process.args do
	local key, value = process.args[i]:match("^%-%-(%w+)=(.*)$")
	if key then
		options[key] = value
	else
		only[process.args[i]] = true
	end
end
local VIEWS = { pc = R.Vector2.new(1280, 720), celular = R.Vector2.new(844, 390) }
local view = VIEWS.pc

-- Newer than the reflection data bundled with Lune
local NEW = { UICorner = { TopLeftRadius = 1, TopRightRadius = 1, BottomLeftRadius = 1, BottomRightRadius = 1 }, UIShadow = { BlurRadius = 1, Offset = 1, Color = 1, Transparency = 1, Spread = 1, Inset = 1, Name = 1 } }
local SIGNAL = { Connect = function() end, Once = function() end }
local EVENTS = { MouseEnter = 1, MouseLeave = 1, SelectionGained = 1, SelectionLost = 1, MouseButton1Down = 1, MouseButton1Up = 1, Activated = 1, InputBegan = 1, InputEnded = 1, InputChanged = 1, Destroying = 1, Changed = 1, Completed = 1 }
local BASE: { [string]: any } = { Visible = true, BackgroundTransparency = 0, Rotation = 0, ZIndex = 1, LayoutOrder = 0, Scale = 1, Transparency = 0, TextTransparency = 0, AbsolutePosition = R.Vector2.zero, CanvasPosition = R.Vector2.zero, AbsoluteCanvasSize = R.Vector2.new(1000, 1000), CornerRadius = R.UDim.new(), AnchorPoint = R.Vector2.zero, Position = R.UDim2.new(), Size = R.UDim2.new(), Text = "", BackgroundColor3 = R.Color3.new(1, 1, 1) }
local known: { [string]: any } = {}

local Object = {}
local function check(class: string, key: string)
	if NEW[class] and NEW[class][key] then
		return
	end
	if class == "UIShadow" then
		error(`{class}.{key} is not a property`, 3)
	end
	known[class] = known[class] or R.Instance.new(class)
	local ok = pcall(function()
		return known[class][key]
	end)
	if not ok then
		error(`{class}.{key} is not a property`, 3)
	end
end
local METHODS = {}
function METHODS.GetChildren(self) return table.clone(rawget(self, "_kids")) end
function METHODS.FindFirstChildOfClass(self, class)
	for _, kid in rawget(self, "_kids") do
		if kid.ClassName == class then
			return kid
		end
	end
	return nil
end
function METHODS.IsA(self, class) return self.ClassName == class or (class == "GuiButton" and self.ClassName == "TextButton") end
function METHODS.FindFirstChildWhichIsA() return nil end
function METHODS.Destroy(self) self.Parent = nil end
function METHODS.GetPropertyChangedSignal() return SIGNAL end
function METHODS.SetControlPoints(self, points) rawget(self, "_p").points = points end
Object.__index = function(self, key)
	if METHODS[key] then return METHODS[key] end
	if EVENTS[key] then return SIGNAL end
	if key == "AbsoluteSize" then -- enough of the layout engine for code that asks how much room it has
		local p = rawget(self, "_p")
		if p.ClassName == "ScreenGui" or not p.Parent then return view end
		local above, size, k = p.Parent.AbsoluteSize, p.Size or R.UDim2.new(), 1
		local node = self
		while node and node.ClassName ~= "ScreenGui" do
			local scale = METHODS.FindFirstChildOfClass(node, "UIScale")
			if node.Name == "Root" and scale then k = scale.Scale end
			node = node.Parent
		end
		return R.Vector2.new(above.X * size.X.Scale + size.X.Offset * k, above.Y * size.Y.Scale + size.Y.Offset * k)
	end
	local value = rawget(self, "_p")[key]
	if value == nil then return BASE[key] end
	return value
end
Object.__newindex = function(self, key, value)
	local p = rawget(self, "_p")
	if key == "Parent" then
		if p.Parent then
			local list = rawget(p.Parent, "_kids")
			local at = table.find(list, self)
			if at then table.remove(list, at) end
		end
		if value then table.insert(rawget(value, "_kids"), self) end
	else
		check(p.ClassName, key)
	end
	p[key] = value
end
local function new(class: string)
	return setmetatable({ _p = { ClassName = class, Name = class }, _kids = {} }, Object)
end
local tweens = { Create = function(_, object, _, goal)
	return { Completed = SIGNAL, Play = function()
		for key, value in goal do object[key] = value end
	end }
end }
local env: { [string]: any } = {
	game = { GetService = function(_, name)
		if name == "TweenService" then return tweens end
		return { PreferredInput = "KeyboardAndMouse", InputChanged = SIGNAL, InputEnded = SIGNAL }
	end }, Instance = { new = new }, TweenInfo = { new = function() return {} end },
	task = { delay = function() end, spawn = function() end, wait = function() end }, Path2DControlPoint = { new = function(at) return at end },
	Font = { new = function(family, weight) return { family = family:match("([%w]+)%.json"), weight = weight.Value } end },
}
for _, key in { "Vector2", "Color3", "Enum", "UDim", "UDim2", "ColorSequence", "ColorSequenceKeypoint", "NumberSequence", "NumberSequenceKeypoint" } do
	env[key] = R[key]
end
-- Lune repeats the first colour in ColorSequence.new(a, b), so build the keypoints by hand.
env.ColorSequence = { new = function(a, b)
	return if b then R.ColorSequence.new({ R.ColorSequenceKeypoint.new(0, a), R.ColorSequenceKeypoint.new(1, b) }) else R.ColorSequence.new(a)
end }
local loaded: { [string]: any } = {}
local parent = setmetatable({}, { __index = function(_, key) return key end })
env.script = { Parent = parent }
env.require = function(name)
	loaded[name] = loaded[name] or luau.load(fs.readFile(SHARED .. name .. ".luau"), { debugName = name, environment = env })()
	return loaded[name]
end
local Kit, Screens, Demo = env.require("Kit"), env.require("Screens"), env.require("Demo")

-- ---------------------------------------------------------------- tree -> HTML
local FAMILY = { Oswald = { "Oswald", 1.482 }, Montserrat = { "Montserrat", 1.219 }, FredokaOne = { "Fredoka", 1.21 } }
local function rgba(c, alpha: number): string
	return string.format("rgba(%d,%d,%d,%.3f)", c.R * 255 + 0.5, c.G * 255 + 0.5, c.B * 255 + 0.5, alpha)
end
local function calc(u): string
	return string.format("calc(%.3f%% + %.2fpx)", u.Scale * 100, u.Offset)
end
local function len(u): string
	if u == nil then return "0" end
	if u.Scale >= 0.5 then return "9999px" end -- a pill: Roblox measures the shorter side
	return if u.Scale > 0 then `{u.Scale * 100}%` else `{u.Offset}px`
end
local function at(sequence, t: number): number
	local k = sequence.Keypoints
	for i = 1, #k - 1 do
		if t <= k[i + 1].Time then
			local span = k[i + 1].Time - k[i].Time
			return k[i].Value + (k[i + 1].Value - k[i].Value) * (if span > 0 then (t - k[i].Time) / span else 0)
		end
	end
	return k[#k].Value
end
local function escape(text: string): string
	return (text:gsub("&", "&amp;"):gsub("<", "&lt;"))
end
local function render(object, flow: boolean): string
	local class = object.ClassName
	if class == "Path2D" then
		local pts = {}
		for _, p in object.points do table.insert(pts, `{p.X.Scale * 24},{p.Y.Scale * 24}`) end
		return `<svg viewBox="0 0 24 24" class="path"><polyline points="{table.concat(pts, " ")}" fill="none" stroke="{rgba(object.Color3, 1)}" stroke-width="{object.Thickness}" vector-effect="non-scaling-stroke" stroke-linecap="round" stroke-linejoin="round"/></svg>`
	end
	if not (class == "Frame" or class == "TextLabel" or class == "TextButton" or class == "ScrollingFrame") or not object.Visible then
		return ""
	end
	local css, shadows = {}, {}
	local function add(rule: string) table.insert(css, rule) end
	local size, position, anchor = object.Size, object.Position, object.AnchorPoint
	local auto = object.AutomaticSize ~= nil and object.AutomaticSize.Name:find("X") ~= nil
	add(`position:{if flow then "relative;flex-shrink:0" else "absolute"};z-index:{object.ZIndex}`)
	add(`width:{if auto then "auto" else calc(size.X)};height:{calc(size.Y)}`)
	local transform = ""
	if not flow then
		add(`left:{calc(position.X)};top:{calc(position.Y)}`)
		transform = `translate({-anchor.X * 100}%,{-anchor.Y * 100}%)`
	end
	if object.Rotation ~= 0 then transform ..= ` rotate({object.Rotation}deg)` end
	if transform ~= "" then add("transform:" .. transform) end
	if object.ClipsDescendants or class == "ScrollingFrame" then add("overflow:hidden") end
	local alpha = 1 - object.BackgroundTransparency
	local corner, gradient, layout, grid, padding, contextual = nil, nil, nil, nil, nil, nil
	for _, kid in object:GetChildren() do
		local k = kid.ClassName
		if k == "UICorner" then corner = kid
		elseif k == "UIGradient" then gradient = kid
		elseif k == "UIListLayout" then layout = kid
		elseif k == "UIGridLayout" then grid = kid
		elseif k == "UIPadding" then padding = kid
		elseif k == "UIStroke" then
			if kid.ApplyStrokeMode.Name == "Contextual" then contextual = kid
			else table.insert(shadows, 1, `0 0 0 {kid.Thickness}px {rgba(kid.Color, 1 - kid.Transparency)}`) end
		elseif k == "UIShadow" then
			table.insert(shadows, `{kid.Offset.X.Offset}px {kid.Offset.Y.Offset}px {kid.BlurRadius.Offset}px {rgba(kid.Color, 1 - kid.Transparency)}`)
		end
	end
	if corner then
		local c = corner.CornerRadius
		add("border-radius:" .. (if corner.TopLeftRadius then `{len(corner.TopLeftRadius)} {len(corner.TopRightRadius)} {len(corner.BottomRightRadius)} {len(corner.BottomLeftRadius)}` else len(c)))
	end
	if #shadows > 0 then add("box-shadow:" .. table.concat(shadows, ",")) end
	if alpha > 0 then
		if gradient then
			local stops = {}
			for i = 0, 8 do
				local t = i / 8
				local color = object.BackgroundColor3
				if gradient.Color then
					local k = gradient.Color.Keypoints
					color = k[1].Value:Lerp(k[#k].Value, t)
				end
				local a = if type(gradient.Transparency) ~= "number" then 1 - at(gradient.Transparency, t) else 1
				table.insert(stops, `{rgba(color, a * alpha)} {t * 100}%`)
			end
			add(`background:linear-gradient({(gradient.Rotation or 0) + 90}deg,{table.concat(stops, ",")})`)
		else
			add("background:" .. rgba(object.BackgroundColor3, alpha))
		end
	end
	local inner, kids = "", object:GetChildren()
	table.sort(kids, function(a, b) return a.LayoutOrder < b.LayoutOrder end)
	local ordered = if layout or grid then kids else object:GetChildren()
	for _, kid in ordered do inner ..= render(kid, layout ~= nil or grid ~= nil or (auto and kid.AutomaticSize ~= nil)) end
	local box = "position:absolute;inset:0;"
	if auto then box = "position:relative;height:100%;" end
	if padding and auto then
		box = `position:relative;height:100%;margin:0 {len(padding.PaddingRight)} 0 {len(padding.PaddingLeft)};`
	elseif padding then
		box = `position:absolute;left:{len(padding.PaddingLeft)};right:{len(padding.PaddingRight)};top:{len(padding.PaddingTop)};bottom:{len(padding.PaddingBottom)};`
	end
	if layout then
		local vertical = layout.FillDirection == nil or layout.FillDirection.Name == "Vertical"
		local h = ({ Left = "flex-start", Center = "center", Right = "flex-end" })[layout.HorizontalAlignment.Name]
		box ..= `display:flex;flex-direction:{if vertical then "column" else "row"};gap:{len(layout.Padding)};justify-content:{if vertical then "flex-start" else h};align-items:{if vertical then h else "center"};`
	elseif grid then
		box ..= `display:grid;grid-template-columns:repeat(auto-fill,{grid.CellSize.X.Offset}px);grid-auto-rows:{grid.CellSize.Y.Offset}px;gap:{grid.CellPadding.Y.Offset}px;align-content:start;`
	end
	local text = ""
	if class == "TextLabel" and object.Text ~= "" then
		local font = object.FontFace
		local face = FAMILY[font.family] or { font.family, 1.2 }
		local h = ({ Left = "left", Center = "center", Right = "right" })[object.TextXAlignment.Name]
		local style = `font:{font.weight} {object.TextSize / face[2]}px/{object.TextSize}px '{face[1]}';color:{rgba(object.TextColor3, 1)};text-align:{h};`
		style ..= if object.TextWrapped then "white-space:normal;" elseif object.TextTruncate and object.TextTruncate.Name == "AtEnd" then "white-space:nowrap;overflow:hidden;text-overflow:ellipsis;padding:4px 0;" else "white-space:nowrap;"
		if contextual then style ..= `-webkit-text-stroke:{contextual.Thickness * 2}px {rgba(contextual.Color, 1)};paint-order:stroke fill;` end
		add(`display:flex;align-items:{if object.TextYAlignment.Name == "Top" then "flex-start" else "center"};`)
		text = `<span class="t" data-stroke="{if contextual then 1 else 0}" style="{style};width:100%">{escape(object.Text)}</span>`
	end
	return `<div data-name="{object.Name}"{if class == "TextButton" then " data-button='1'" elseif class == "ScrollingFrame" then " data-scroll='1'" else ""} style="{table.concat(css, ";")}">{text}{if inner ~= "" then `<div style="{box}">{inner}</div>` else ""}</div>`
end

local PAGE = fs.readFile("scripts/preview_gui.html")
local function many(): { any } -- a long list, to prove that only visible cards are built
	local list = {}
	for i = 1, 400 do
		local item = table.clone(Demo.items[(i - 1) % #Demo.items + 1])
		item.id ..= tostring(i)
		table.insert(list, item)
	end
	return list
end

fs.writeDir(outDir)
for viewName, size in VIEWS do
	if options.view and options.view ~= viewName then continue end
	view = size
	for themeName in env.require("Theme").themes do
		if options.theme and options.theme ~= themeName then continue end
		local kit = Kit.new(themeName)
		local function shop(root, items, coins)
			return Screens.shop(kit, root, { title = "Arsenal", tabs = { "Tudo", "Armas", "Defesa", "Relíquias" }, items = items, selected = Demo.items[1], coins = coins, onBuy = function() end })
		end
		local touch = viewName == "celular"
		local screens = {
			hud = function(root)
				Screens.combat(kit, root, Demo.hud(kit.theme), touch)
				kit:damage(root, 842, true, R.UDim2.fromScale(0.56, 0.4))
				kit:damage(root, 214, false, R.UDim2.fromScale(0.44, 0.47))
			end,
			loja = function(root)
				local _, grid = shop(root, many(), 128400)
				local cards = 0
				for _, kid in grid.frame:GetChildren() do
					if kid.ClassName == "TextButton" then cards += 1 end
				end
				assert(cards > 0 and cards <= 40, `400 items built {cards} cards`)
			end,
			recompensa = function(root) Screens.reward(kit, root, { item = Demo.items[1], onClaim = function() end }) end,
			missoes = function(root) Screens.quests(kit, root, { title = "Missões do dia", quests = Demo.quests, onClaim = function() end }) end,
			ajustes = function(root) Screens.settings(kit, root, { title = "Configurações", settings = Demo.settings, onChange = function() end }) end,
			estados = function(root) -- long names, no money, failed list, stacked toasts, confirmation
				local _, grid = shop(root, Demo.items, 1200)
				grid.state("error")
				kit:toast(root, "Lâmina da Aurora é sua!", "check", kit.theme.good)
				kit:toast(root, "A compra não foi concluída.", "close", kit.theme.bad)
				kit:confirm(root, { title = "Vender Lâmina da Aurora?", text = "Você recebe 24 mil moedas. Um item lendário vendido não volta.", action = "Vender", danger = true, onConfirm = function() end })
			end,
		}
		for name, build in screens do
			if next(only) == nil or only[name] then
				local gui = new("ScreenGui")
				local root = kit:screen(gui, name)
				build(root)
				root.Size, root.Position, root.AnchorPoint = R.UDim2.fromScale(1, 1), R.UDim2.new(), R.Vector2.zero
				local k = kit.scale
				local file = `{themeName}_{name}{if viewName == "pc" then "" else "_" .. viewName}`
				local html = PAGE:gsub("__W__", tostring(size.X)):gsub("__H__", tostring(size.Y)):gsub("__BODY__", function()
					return `<div style="position:absolute;left:0;top:0;width:{size.X / k}px;height:{size.Y / k}px;zoom:{k}">{render(root, false)}</div>`
				end)
				fs.writeFile(`{outDir}/{file}.html`, html)
				print(`{file}.html`)
			end
		end
	end
end
