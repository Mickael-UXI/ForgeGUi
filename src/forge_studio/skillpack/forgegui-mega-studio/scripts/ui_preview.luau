-- lune run scripts/ui_preview.luau <out.html> <screen[+screen]> <theme> [width] [height] [folder with .ttf fonts]
-- screens: hud store event select settings tree rewards claimed loading failed pets nopets egg hatch boss      themes: see luau/shared/Themes.luau
-- a "!" after the screens also presses every button once, to find errors that only show when the player touches something
-- Runs the real interface modules with stand-in instances and writes the resting frame as a web page that opens in any browser.
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local process = require("@lune/process")
local roblox = require("@lune/roblox") :: any

local out, screens, themeName = process.args[1], process.args[2] or "store", process.args[3] or "Studs"
local W, H = tonumber(process.args[4]) or 1280, tonumber(process.args[5]) or 720
local fonts = process.args[6]
local ART = `file://{process.cwd}assets/ui`

-- ---------------------------------------------------------------- stand-in engine
local GUI = { Frame = true, TextLabel = true, TextButton = true, ImageLabel = true, CanvasGroup = true, ScrollingFrame = true }
local signal
signal = { Connect = function() return { Disconnect = function() end } end, Once = function() return { Disconnect = function() end } end }
local pressed: { () -> () } = {}
local function touchable(object: any) -- remembers what each button does
	return { Connect = function(_, f)
		table.insert(pressed, function()
			f({ UserInputType = { Name = "Touch" }, Position = roblox.Vector3.new(), KeyCode = { Name = "Unknown" } })
		end)
		return { Disconnect = function() end }
	end, Once = signal.Once, owner = object }
end
local EVENTS = { MouseEnter = true, MouseLeave = true, MouseButton1Down = true, MouseButton1Up = true, Activated = true, InputBegan = true, InputChanged = true, InputEnded = true, Ended = true, Changed = true, Destroying = true, SelectionGained = true }
local Enum = setmetatable({}, { __index = function(_, group) return setmetatable({}, { __index = function(_, name) return { Name = name, Value = 1 } end }) end })
local DEFAULT: { [string]: any } = {
	Size = roblox.UDim2.new(), Position = roblox.UDim2.new(), AnchorPoint = roblox.Vector2.new(), BackgroundTransparency = 0, BackgroundColor3 = roblox.Color3.new(1, 1, 1), ImageColor3 = roblox.Color3.new(1, 1, 1),
	Visible = true, ZIndex = 1, Rotation = 0, Text = "", Scale = 1, Transparency = 0, TextTransparency = 0, ImageTransparency = 0, Image = "", CanvasPosition = roblox.Vector2.new(), AbsoluteSize = roblox.Vector2.new(W, H), AbsolutePosition = roblox.Vector2.new(), Value = 0,
}
local methods: { [string]: any } = {}
local meta = {
	__index = function(self, key)
		local value = rawget(self, "props")[key]
		if value ~= nil then
			return value
		end
		if key == "Activated" then
			return touchable(self)
		end
		return if EVENTS[key] then signal else methods[key] or DEFAULT[key]
	end,
	__newindex = function(self, key, value)
		if key == "Parent" then
			local old = rawget(self, "props").Parent
			if old then
				table.remove(old.children, table.find(old.children, self))
			end
			if value then
				table.insert(value.children, self)
			end
		end
		rawget(self, "props")[key] = value
	end,
}
local function new(class: string): any
	return setmetatable({ props = { ClassName = class, Name = class }, children = {} }, meta)
end
function methods.IsA(self, class)
	return self.ClassName == class or class == "GuiObject" and GUI[self.ClassName] == true
end
function methods.IsDescendantOf() return true end
function methods.GetPropertyChangedSignal() return signal end
function methods.GetChildren(self) return table.clone(rawget(self, "children")) end
function methods.ClearAllChildren(self) table.clear(rawget(self, "children")) end
function methods.FindFirstChild(self, name)
	for _, child in rawget(self, "children") do
		if child.Name == name then
			return child
		end
	end
	return nil
end
function methods.FindFirstChildOfClass(self, class)
	for _, child in rawget(self, "children") do
		if child.ClassName == class then
			return child
		end
	end
	return nil
end
function methods.Destroy(self) self.Parent = nil end

local tweens = { Create = function(_, object, info, goal)
	return { Completed = signal, Play = function()
		if goal.BackgroundTransparency and info.wait > 0 then -- things on their way out are frozen halfway
			object.BackgroundTransparency = if goal.Position then object.BackgroundTransparency else 0.6
			return
		end
		for key, value in goal do
			object[key] = value
		end
	end }
end }
local services: { [string]: any } = { Players = { LocalPlayer = { GetAttribute = function() return nil end } }, TweenService = tweens, Lighting = new("Lighting"), Workspace = { CurrentCamera = { ViewportSize = roblox.Vector2.new(W, H), GetPropertyChangedSignal = function() return signal end } },
	SoundService = new("SoundService"), RunService = { Heartbeat = signal, RenderStepped = signal, PreRender = signal }, UserInputService = { InputBegan = signal, InputChanged = signal, InputEnded = signal, TouchPinch = signal } }
local game = { GetService = function(_, name) return services[name] end }
local function sequence(first, last)
	if type(first) == "table" and first[1] then
		return { Keypoints = first }
	end
	return { Keypoints = { { Time = 0, Value = first }, { Time = 1, Value = if last == nil then first else last } } }
end
local point = { new = function(t, v) return { Time = t, Value = v } end }
local clock, waiting = 0, nil :: thread?
local function play(seconds: number) -- lets the thread that waits run on
	local goal = clock + seconds
	while waiting and clock < goal do
		clock += 1 / 30
		local thread = waiting
		waiting = nil
		local ok, message = coroutine.resume(thread)
		if not ok then
			error(message)
		end
	end
end
local env: { [string]: any } = {
	Instance = { new = new }, game = game, Enum = Enum,
	TweenInfo = { new = function(_, _, _, _, _, wait) return { wait = wait or 0 } end },
	Font = { new = function(family, weight, style) return { family = family:match("([^/]+)%.json$"), weight = if weight and weight.Name == "Bold" then 700 else 900, italic = style ~= nil and style.Name == "Italic" } end },
	Rect = { new = function(a) return { Margin = a } end },
	Random = { new = function(seed)
		if seed then
			math.randomseed(seed)
		end
		return {
			NextNumber = function(_, a, b) return (a or 0) + ((b or 1) - (a or 0)) * math.random() end,
			NextInteger = function(_, a, b) return math.random(a, b) end,
		}
	end },
	UserSettings = function() return { GetService = function() return { SavedQualityLevel = { Value = 0 } } end } end,
	ColorSequence = { new = sequence }, NumberSequence = { new = sequence }, ColorSequenceKeypoint = point, NumberSequenceKeypoint = point,
	os = { clock = function() return clock end },
	task = { spawn = function(f) local thread = coroutine.create(f) local ok, message = coroutine.resume(thread) if not ok then error(message) end return thread end, defer = function() end, wait = function() waiting = coroutine.running() coroutine.yield() end, delay = function() end, cancel = function() end },
}
for _, key in { "UDim", "UDim2", "Vector2", "Color3" } do
	env[key] = roblox[key]
end
math.randomseed(5)
local cache: { [string]: any } = {}
local function load(name: string): any
	if cache[name] == nil then
		local own = table.clone(env)
		own.script = { Parent = setmetatable({}, { __index = function(_, key) return key end }) }
		own.require = load
		cache[name] = luau.load(fs.readFile(`luau/shared/{name}.luau`), { debugName = name, environment = own })()
	end
	return cache[name]
end
local Assets = load("Assets") -- the preview uses the pictures of this folder in place of the uploaded ids
for key, info in Assets.textures do
	info.id = `{ART}/{key}.png`
end
for key, sheet in Assets.sheets do
	sheet.id = `{ART}/{key}.png`
end

-- ---------------------------------------------------------------- page
local function css(c: any, alpha: number?): string
	return string.format("rgba(%d,%d,%d,%.3f)", c.R * 255 + 0.5, c.G * 255 + 0.5, c.B * 255 + 0.5, alpha or 1)
end
local function blend(gradient: any, tint: any, alpha: number): string
	local stops = {}
	if gradient.Color then
		for _, k in gradient.Color.Keypoints do
			table.insert(stops, `{css(k.Value, alpha)} {k.Time * 100}%`)
		end
	else
		for _, k in gradient.Transparency.Keypoints do
			table.insert(stops, `{css(tint, alpha * (1 - k.Value))} {k.Time * 100}%`)
		end
	end
	return `linear-gradient({gradient.Rotation + 90}deg,{table.concat(stops, ",")})`
end
local html: { string } = {}
local function add(line: string)
	table.insert(html, line)
end
local MIX = "mask:linear-gradient(#000 0 0) content-box exclude,linear-gradient(#000 0 0)"
local FAMILY = { Montserrat = "Montserrat", FredokaOne = "Fredoka One", LuckiestGuy = "Luckiest Guy" }

local function draw(object: any, w: number, h: number)
	for _, child in object.children do
		if not GUI[child.ClassName] or not child.Visible then
			continue
		end
		local size, at, anchor = child.Size, child.Position, child.AnchorPoint
		local cw, ch = w * size.X.Scale + size.X.Offset, h * size.Y.Scale + size.Y.Offset
		local aspect = child:FindFirstChildOfClass("UIAspectRatioConstraint")
		if aspect then
			if aspect.AspectType and aspect.AspectType.Name == "ScaleWithParentSize" then
				cw = ch * aspect.AspectRatio
			else
				cw = math.min(cw, ch * aspect.AspectRatio)
				ch = cw / aspect.AspectRatio
			end
		end
		local own = child:FindFirstChildOfClass("UIScale")
		local k = if own then own.Scale else 1
		cw, ch = cw * k, ch * k
		local x, y = w * at.X.Scale + at.X.Offset - cw * anchor.X, h * at.Y.Scale + at.Y.Offset - ch * anchor.Y
		local style = { `left:{x}px;top:{y}px;width:{cw}px;height:{ch}px;z-index:{child.ZIndex}` }
		local function push(line: string)
			table.insert(style, line)
		end
		local gradient, corner = child:FindFirstChildOfClass("UIGradient"), child:FindFirstChildOfClass("UICorner")
		local isText, isImage = child.ClassName == "TextLabel", child.ClassName == "ImageLabel"
		local round = if corner then `border-radius:{corner.CornerRadius.Scale * math.min(cw, ch) + corner.CornerRadius.Offset}px;` else ""
		if child.BackgroundTransparency < 1 and not isText and not isImage and child.ClassName ~= "TextButton" or child.Name == "Shade" then
			push(`background:{if gradient then blend(gradient, child.BackgroundColor3, 1 - child.BackgroundTransparency) else css(child.BackgroundColor3, 1 - child.BackgroundTransparency)}`)
		end
		push(round)
		if child.Rotation ~= 0 then
			push(`transform:rotate({child.Rotation}deg)`)
		end
		if child.ClassName == "CanvasGroup" or child.ClipsDescendants then
			push("overflow:hidden")
		end
		local rings, outer = {}, {}
		for _, stroke in child.children do
			if stroke.ClassName == "UIStroke" and not isText then
				local fade = stroke:FindFirstChildOfClass("UIGradient")
				if stroke.BorderStrokePosition then
					table.insert(rings, `<i style="{round}padding:{stroke.Thickness}px;background:{if fade then blend(fade, stroke.Color, 1) else css(stroke.Color)};{MIX}"></i>`)
				else
					table.insert(outer, 1, `0 0 0 {stroke.Thickness}px {css(stroke.Color, 1 - stroke.Transparency)}`)
				end
			end
		end
		if #outer > 0 then
			push(`box-shadow:{table.concat(outer, ",")}`)
		end
		if isImage then
			push(`opacity:{1 - child.ImageTransparency}`)
		end
		add(`<div {if child.ClassName == "TextButton" then `data-hit="{child.Parent.Name}/{child.Name}" ` else ""}style="{table.concat(style, ";")}">`)
		if isImage and child.Image ~= "" then
			local kind = if child.ScaleType then child.ScaleType.Name else "Stretch"
			local url = `url('{child.Image}')`
			local white = child.ImageColor3.R > 0.99 and child.ImageColor3.G > 0.99 and child.ImageColor3.B > 0.99
			local paint = if gradient then blend(gradient, child.ImageColor3, 1) else css(child.ImageColor3)
			if kind == "Slice" then
				local m = child.SliceCenter.Margin
				local p = m * child.SliceScale
				add(`<i style="background:{paint};-webkit-mask-box-image:{url} {m} fill / {p}px stretch"></i><i style="border:{p}px solid transparent;border-image:{url} {m} fill stretch;mix-blend-mode:multiply"></i>`)
			else
				local part = child.ImageRectSize
				if part and part.X > 0 then -- one icon of a sheet; the box is always square here
					local at, zoom = child.ImageRectOffset, 1024 / part.X * 100
					local place = `{at.X / (1024 - part.X) * 100}% {at.Y / (1024 - part.Y) * 100}%`
					if not white then
						add(`<i style="background:{paint};mask:{url} {place} no-repeat;mask-size:{zoom}%"></i>`)
					end
					add(`<i style="background:{url} {place} no-repeat;background-size:{zoom}%;{if white then "" else "mix-blend-mode:multiply"}"></i>`)
				end
				local fit = if part and part.X > 0 then nil elseif kind == "Tile" then `{child.TileSize.X.Scale * cw}px {child.TileSize.Y.Scale * ch}px` elseif kind == "Fit" then "contain" else "100% 100%"
				local turn = if kind == "Tile" then "repeat" else "center no-repeat"
				if fit and (gradient or not white) then
					add(`<i style="{round}background:{paint};mask:{url} {turn};mask-size:{fit}"></i>`)
				end
				if fit then
					add(`<i style="{round}background:{url} {turn};background-size:{fit};{if gradient or not white then "mix-blend-mode:multiply" else ""}{if gradient and gradient.Transparency then `;mask:{blend(gradient, roblox.Color3.new(), 1)}` else ""}"></i>`)
				end
			end
		end
		for _, ring in rings do
			add(ring)
		end
		if isText and child.Text ~= "" then
			local font = child.FontFace or { family = "Noto Color Emoji", weight = 400 }
			local stroke = child:FindFirstChildOfClass("UIStroke")
			local side = if child.TextXAlignment and child.TextXAlignment.Name ~= "Center" then child.TextXAlignment.Name:lower() else "center"
			local words = child.Text:gsub("\n", "<br>"):gsub(utf8.char(0xE002), "⬢")
			local base = `font-family:'{FAMILY[font.family] or font.family}','Noto Color Emoji',sans-serif;font-weight:{font.weight};{if font.italic then "font-style:italic;" else ""}text-align:{side};justify-content:{if side == "left" then "flex-start" elseif side == "right" then "flex-end" else "center"};opacity:{1 - child.TextTransparency};{if child.TextWrapped then "white-space:normal;" else ""}`
			local tag = `data-w="{cw}" data-h="{ch}" data-k="{if font.family == "LuckiestGuy" then 0.86 else 0.82}" class="{if font.family == "LuckiestGuy" then "low" else ""}"`
			if stroke and stroke.Thickness > 0 then
				add(`<span {tag} style="{base}color:{css(stroke.Color)};-webkit-text-stroke:{stroke.Thickness * 2}px {css(stroke.Color)}"><b>{words}</b></span>`)
			end
			add(`<span {tag} style="{base}color:{if gradient then "transparent" else css(child.TextColor3)}"><b{if gradient then ` style="background:{blend(gradient, child.TextColor3, 1)};background-clip:text"` else ""}>{words}</b></span>`)
		end
		draw(child, cw, ch)
		add("</div>")
	end
end

local Logic, Strings = load("RewardLogic"), load("Strings")
local now, profile = 1_800_000_000, { claimed = 2, lastDay = 0 }
local root = new("PlayerGui")
local touch = screens:sub(-1) == "!"
screens = screens:gsub("!$", "")
local function screen(): any
	return load("Ui").screen(root, "Window", 10)
end
for name in screens:gmatch("[^+]+") do
	if name == "hud" then
		local hud = load("HudScreen").open(root, themeName, function() end)
		hud.setCash(1_284_000, true)
		hud.quiet(screens:find("boss") ~= nil)
	elseif name == "store" then
		load("StoreScreen").open(screen(), themeName, function() end)
	elseif name == "event" then
		load("Ui").reveal = function(_, _, _, open) open() end -- straight to the resting frame
		load("StoreScreen").openEvent(screen(), themeName, function() end)
	elseif name == "select" then
		load("SelectScreen").open(screen(), themeName, function() end, "TejuJagua")
	elseif name == "settings" then
		load("SettingsScreen").open(screen(), themeName, {}, function() end)
	elseif name == "tree" then
		load("SkillTreeScreen").open(root, themeName, { money = 48200, show = "Alarm", buy = function() return nil end,
			levels = { Claw = 20, Breath = 7, Fury = 3, Coins = 12, Offline = 6, Magnet = 2, Trophy = 1, Scales = 8, Lockbox = 3, Hatch = 9, Clover = 5, Slots = 5, Shiny = 1 } })
	elseif name == "pets" or name == "nopets" then
		local PetLogic, bag = load("PetLogic"), load("PetLogic").new()
		if name == "pets" then
			local kinds, rarities, mutations = load("PetConfig").kinds, { "Common", "Common", "Uncommon", "Rare", "Uncommon", "Epic", "Common", "Rare", "Legendary", "Uncommon", "Mythic" }, { "Normal", "Normal", "Golden", "Normal", "Neon", "Normal", "Rainbow" }
			for i = 1, 38 do
				bag = PetLogic.add(bag, `pet{i}`, { kind = kinds[1 + i % #kinds], rarity = rarities[1 + i % #rarities], mutation = mutations[1 + i * 3 % #mutations] })
			end
			bag = PetLogic.lock(PetLogic.best(bag), "pet32")
		end
		load("PetsScreen").open(screen(), themeName, { status = function() return true, bag end, change = function(action, uid)
			local after = PetLogic[action](bag, uid)
			bag = after or bag
			return after ~= nil, after
		end, hatch = function() end })
	elseif name == "egg" or name == "hatch" then
		load("HatchScreen").open(screen(), themeName, { kind = "MicoLeao", rarity = "Legendary", mutation = "Golden", new = true }, function() end)
		play(if name == "egg" then 2 else 9)
	elseif name == "boss" then
		load("BossBar").open(root, themeName, { name = "Boitatá", subtitle = "A serpente de mil olhos", icon = "Boitata", phases = 3, health = 12000 }).set(7400)
	else
		load("RewardPanel").open(screen(), themeName, {
			status = function()
				if name == "loading" then
					coroutine.yield()
				end
				return name ~= "failed", if name == "failed" then nil else Logic.status(if name == "claimed" then Logic.claim(profile, now) else profile, now)
			end,
			claim = function() return false, nil end,
		})
	end
end
if screens:find("tree") then -- the opening zoom runs on a frame loop that does not exist here
	for _, gui in root.children do
		local field = gui:FindFirstChild("Field")
		if field then
			field:FindFirstChildOfClass("UIScale").Scale = load("SkillTreeScreen").startZoom()
			gui:FindFirstChild("Tip"):FindFirstChildOfClass("UIScale").Scale = 1
		end
	end
end
if touch then
	for round = 1, 2 do -- the second time finds the other half of each switch
		for _, press in table.clone(pressed) do
			press()
			play(0.2)
		end
	end
	print(`{screens} in {themeName}: {#pressed} buttons pressed without errors`)
	process.exit(0)
end
for _, gui in root.children do
	draw(gui, W, H)
end
local FACE = "@font-face{font-family:'%s';font-weight:%s;font-style:%s;src:url('file://%s/%s.ttf')}"
local faces = if fonts
	then FACE:format("Luckiest Guy", "400 900", "normal", fonts, "luckiest-guy") .. FACE:format("Fredoka One", "400 900", "normal", fonts, "fredoka-one") .. FACE:format("Montserrat", "900", "normal", fonts, "montserrat-900")
		.. FACE:format("Montserrat", "700", "normal", fonts, "montserrat-700") .. FACE:format("Montserrat", "900", "italic", fonts, "montserrat-900i")
	else "@import url('https://fonts.googleapis.com/css2?family=Luckiest+Guy&family=Fredoka+One&family=Montserrat:ital,wght@0,700;0,900;1,900&display=swap');"
local BACK = { Assombrado = "linear-gradient(#0b0a24,#1a1240 60%,#0c0820)", Natal = "linear-gradient(#12204e,#2f4a86 55%,#9db9dc)", Arena = "linear-gradient(#2a0f6e,#7a1fb0 55%,#2a0a5c)" }
local PAGE = [[<!doctype html><meta charset="utf-8"><title>Prévia</title><style>@FACES
body{margin:0;width:@Wpx;height:@Hpx;position:relative;overflow:hidden;background:@K}
div,i{position:absolute;box-sizing:border-box}div{isolation:isolate}i{inset:0}
span{position:absolute;inset:0;display:flex;align-items:center;white-space:nowrap;line-height:1.06}b{font-weight:inherit}span.low b{padding-top:.14em}</style>@BODY
<script>document.fonts.ready.then(()=>{for(const s of document.querySelectorAll('span')){const b=s.firstChild,w=+s.dataset.w,h=+s.dataset.h;let z=h*s.dataset.k;
if(s.style.whiteSpace=='normal'){for(let i=0;i<40;i++){s.style.fontSize=z+'px';if(b.offsetHeight<=h*1.02&&b.offsetWidth<=w+1)break;z*=.93}}
else{s.style.fontSize=z+'px';const k=w/(b.offsetWidth||1);if(k<1)s.style.fontSize=z*k+'px'}}
const zoom=e=>{const r=e.getBoundingClientRect();return r.width/(e.offsetWidth||1)},texts={},hits={};
for(const s of document.querySelectorAll('span')){const z=parseFloat(s.style.fontSize)*zoom(s);if(z>0)texts[s.textContent]=Math.min(z,texts[s.textContent]||999)}
for(const d of document.querySelectorAll('[data-hit]')){const r=d.getBoundingClientRect(),z=Math.min(r.width,r.height);if(z>0)hits[d.dataset.hit]=Math.min(z,hits[d.dataset.hit]||999)}
const o=document.createElement('script');o.type='application/json';o.id='audit';o.textContent=JSON.stringify({texts,hits});document.body.append(o)})</script>]]
local values = { FACES = faces, W = tostring(W), H = tostring(H), K = BACK[themeName] or "linear-gradient(#1ba2ff,#9fdcff 58%,#7f93c4 58%,#6d80b4)", BODY = table.concat(html) }
fs.writeFile(out, (PAGE:gsub("@(%u+)", function(key)
	return values[key]
end)))
print(`{screens} in {themeName}: {#html} pieces -> {out}`)
