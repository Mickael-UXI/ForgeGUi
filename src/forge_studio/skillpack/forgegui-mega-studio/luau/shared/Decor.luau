--!strict
-- Ornament of each theme, drawn around a window. It never sits over text or buttons.
local RunService = game:GetService("RunService")
local Themes = require(script.Parent.Themes)
local Ui = require(script.Parent.Ui)

local LAMPS = { "#ff4646", "#ffd23c", "#4fe05a", "#46b4ff" }
local FLAKES = 26
local Decor = {}

local function bulb(parent: Ui.Box, x: number, y: number, size: number, color: Color3, phase: number)
	Ui.texture(parent, "glow", x - size * 1.6, y - size * 1.6, size * 3.2, size * 3.2, { ImageColor3 = color, ZIndex = 14, Name = "Halo" })
	local lamp = Ui.put(parent, "Frame", x - size / 2, y - size * 0.62, size, size * 1.24, { BackgroundColor3 = color, ZIndex = 15, Name = "Lamp" })
	Ui.corner(lamp.gui, lamp, size / 2)
	Ui.line(lamp.gui, 2, Color3.fromHex("#1c1220"))
	Ui.put(lamp, "Frame", size * 0.2, size * 0.16, size * 0.26, size * 0.36, { BackgroundColor3 = Ui.WHITE, BackgroundTransparency = 0.35 })
	Ui.forever(lamp.gui, function(clock)
		lamp.gui.BackgroundColor3 = if (clock * 1.6 + phase) % 2 < 1 then color else color:Lerp(Color3.new(0, 0, 0), 0.45)
	end)
end

local function snowfall(gui: ScreenGui, stopWith: Instance)
	local layer = Ui.make("Frame", gui, { Name = "Snow", BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1), ZIndex = 0 })
	local random = Random.new(7)
	local flakes = {}
	for i = 1, FLAKES do
		local size = random:NextInteger(4, 13)
		local flake = Ui.make("Frame", layer, { Size = UDim2.fromOffset(size, size), BackgroundColor3 = Ui.WHITE, BackgroundTransparency = random:NextNumber(0.1, 0.6), Position = UDim2.fromScale(random:NextNumber(), random:NextNumber()) })
		Ui.make("UICorner", flake, { CornerRadius = UDim.new(1, 0) })
		flakes[i] = { gui = flake, x = random:NextNumber(), y = random:NextNumber(), speed = 0.03 + size * 0.006, sway = random:NextNumber(0, 6) }
	end
	local link: RBXScriptConnection
	link = RunService.Heartbeat:Connect(function()
		if not stopWith:IsDescendantOf(game) then
			link:Disconnect()
			layer:Destroy()
			return
		end
		local clock = os.clock()
		for _, f in flakes do
			f.gui.Position = UDim2.fromScale((f.x + 0.02 * math.sin(clock + f.sway)) % 1, (f.y + clock * f.speed) % 1.05 - 0.03)
		end
	end)
end

local styles: { [string]: (gui: ScreenGui, window: Ui.Window) -> () } = {
	none = function() end,
	winter = function(gui, window)
		local root = window.root
		local w, h = root.w, root.h
		for _, x in { -30, w - 4 } do
			local pole = Ui.put(root, "Frame", x, 14, 34, h - 20, { BackgroundColor3 = Color3.fromHex("#e8323c"), ZIndex = 0, Name = "Pole" })
			Ui.corner(pole.gui, pole, 12)
			Ui.line(pole.gui, 4, Color3.fromHex("#3a0f12"))
			local skin = Ui.texture(pole, "candy", 0, 0, 34, h - 20, { ZIndex = 1 })
			if skin then
				Ui.corner(skin.gui, skin, 12)
			end
			local light = Ui.put(pole, "Frame", 5, 6, 7, h - 34, { BackgroundColor3 = Ui.WHITE, BackgroundTransparency = 0.45, ZIndex = 2 })
			Ui.corner(light.gui, light, 3)
		end
		Ui.texture(root, "snow", -46, -60, w + 92, 96, { ZIndex = 11, Name = "SnowCap" })
		Ui.texture(root, "garland", -36, h - 26, w * 0.54 + 36, 88, { ZIndex = 12, Name = "Garland" })
		Ui.texture(root, "garland", w * 0.46, h - 26, w * 0.54 + 36, 88, { ZIndex = 12, Name = "Garland" })
		for i = 0, 8 do
			bulb(root, w * (0.04 + 0.115 * i), h + 26 + 11 * math.abs(math.sin(i * 1.57)), 17, Color3.fromHex(LAMPS[1 + i % #LAMPS]), i % 2)
		end
		Ui.icon(root, "GiftGreen", -22, h + 6, 104, { ZIndex = 16, Rotation = -8 })
		Ui.icon(root, "GiftBlue", w + 20, h + 10, 84, { ZIndex = 16, Rotation = 10 })
		snowfall(gui, root.gui)
	end,
	haunted = function(gui, window)
		local root = window.root
		-- a spider that swings on its thread and bats that cross the screen now and then: alive, but never over the prices
		local thread = Ui.put(root, "Frame", -46, 0, 3, 150, { BackgroundColor3 = Color3.fromHex("#c9b2ec"), AnchorPoint = Vector2.new(0.5, 0), ZIndex = 1, Name = "Thread" })
		Ui.texture({ gui = thread.gui, w = 3, h = 150 }, "spider", -34, 128, 70, 70, { ZIndex = 2, Name = "Spider" })
		Ui.forever(thread.gui, function(clock)
			thread.gui.Rotation = math.sin(clock * 1.5) * 9
		end)
		for i = 1, 5 do
			local wing = Ui.texture(root, "bat", -90, 0, 78 - i * 7, 39 - i * 3.5, { ZIndex = 0, Name = "Bat", ImageColor3 = Color3.fromHex(if i % 2 == 0 then "#6a2fc0" else "#8f4be0") })
			if wing then
				local place = i * 0.21 + 0.35
				Ui.forever(wing.gui, function(clock)
					local x = (clock * 0.07 + place) % 1
					-- they come from the left, dive behind the window and leave on the right, higher than the spider
					wing.gui.Position = UDim2.fromScale(-0.55 + 2.1 * x, 0.02 + 0.035 * i + 0.05 * math.sin(clock * 1.3 + i * 2))
					wing.gui.Size = UDim2.fromScale(wing.w / root.w, wing.h / root.h * (0.55 + 0.45 * math.abs(math.sin(clock * 9 + i))))
				end)
			end
		end
		for _, light in { { x = -0.08, y = 0.7, color = "#2f7dff" }, { x = 0.5, y = 1.02, color = "#ff8a1e" }, { x = 1.06, y = 0.72, color = "#a832ff" } } do
			local glow = Ui.texture(root, "glow", root.w * light.x - 260, root.h * light.y - 240, 520, 480, { ImageColor3 = Color3.fromHex(light.color), ImageTransparency = 0.35, ZIndex = 0, Name = "Glow" })
			if glow then
				local phase = light.x * 5
				Ui.forever(glow.gui, function(clock)
					glow.gui.ImageTransparency = 0.38 + 0.14 * math.sin(clock * 2 + phase)
				end)
			end
		end
	end,
	ink = function(_, window)
		local pin = Ui.put(window.root, "Frame", window.root.w * 0.5 - 9, window.root.h - 18, 18, 18, { BackgroundColor3 = Color3.fromHex("#f0402a"), ZIndex = 14 })
		Ui.corner(pin.gui, pin, 9)
		Ui.gradient(pin.gui, { Color3.fromHex("#ff8a70"), Color3.fromHex("#c01c10") })
	end,
	binder = function(_, window)
		local root = window.root
		for i, turn in { -2.2, 1.6 } do -- loose sheets behind the page
			local sheet = Ui.put(root, "Frame", -4, 4, root.w + 8, root.h - 2, { BackgroundColor3 = Color3.fromHex(if i == 1 then "#b98652" else "#d9b27e"), Rotation = turn, ZIndex = 0, AnchorPoint = Vector2.new(0.5, 0.5) })
			Ui.corner(sheet.gui, sheet, 14)
		end
		for i = 0, 2 do
			local ring = Ui.put(root, "Frame", -20, root.h * (0.2 + 0.3 * i), 42, 13, { BackgroundColor3 = Color3.fromHex("#d8343e"), ZIndex = 14 })
			Ui.corner(ring.gui, ring, 6)
			Ui.gradient(ring.gui, { Color3.fromHex("#ff7a80"), Color3.fromHex("#b41c28") })
		end
	end,
}

function Decor.window(gui: ScreenGui, window: Ui.Window, themeName: string)
	local style = styles[Themes[themeName].decor]
	if not style then
		error(`unknown decor {Themes[themeName].decor}`)
	end
	style(gui, window)
end

return Decor
