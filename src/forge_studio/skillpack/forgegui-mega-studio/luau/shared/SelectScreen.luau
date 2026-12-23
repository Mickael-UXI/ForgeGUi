--!strict
-- Character selection: leaning cards that sleep as silhouettes; the one under the finger wakes up in color with a broken ring turning behind it.
local ScreenConfig = require(script.Parent.ScreenConfig)
local Strings = require(script.Parent.Strings)
local Themes = require(script.Parent.Themes)
local Ui = require(script.Parent.Ui)

type Box = Ui.Box
type Card = { id: string, box: Box, scale: UIScale, icon: Box, ring: Box?, rim: Box?, face: Box? }

local W, H = 228, 324 -- card
local STEP = 206 -- leaning cards overlap a little
local PER_PAGE = 4
local SLEEP, AWAKE = Color3.fromHex("#0b0a16"), Color3.new(1, 1, 1)
local SPIN = 38 -- degrees per second

local SelectScreen = {}

-- onPick hears the id after the confirm button. current: the one in use, already awake when the screen opens. Returns a function that closes the screen.
function SelectScreen.open(gui: ScreenGui, themeName: string, onPick: (id: string) -> (), current: string?): () -> ()
	local theme = Themes[themeName]
	local heroes = ScreenConfig.heroes
	local pages = math.max(1, math.ceil(#heroes / PER_PAGE))
	local page, chosen = 1, current
	for i, hero in heroes do
		if hero.id == current then
			page = math.ceil(i / PER_PAGE)
		end
	end
	local open = true

	local shade = Ui.make("Frame", gui, { Name = "Shade", Size = UDim2.fromScale(1, 1), BackgroundColor3 = Color3.fromHex("#0d0a1e"), BackgroundTransparency = 1, Active = true })
	Ui.tween(shade, 0.25, { BackgroundTransparency = 0.35 })
	local root = Ui.dock(gui, "Select", 0.5, 0.5, 1060, 620, nil, Ui.fit(620))
	root.gui.BackgroundTransparency = 1
	for i, x in { -160, 800 } do -- dots in the corners, gone before the cards
		local dots = Ui.texture(root, "halftone", x, -60, 440, 440, { ImageColor3 = Color3.new(0, 0, 0), ImageTransparency = 0.45, ZIndex = 0 })
		if dots then
			Ui.make("UIGradient", dots.gui, { Transparency = NumberSequence.new(0, 1), Rotation = if i == 1 then 0 else 180 })
		end
	end

	local strip = Ui.put(root, "Frame", 0, 26, 560, 58, { BackgroundColor3 = theme.header.colors[#theme.header.colors], ZIndex = 1 })
	local fade = Ui.make("UIGradient", strip.gui, {})
	fade.Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.1), NumberSequenceKeypoint.new(0.6, 0.35), NumberSequenceKeypoint.new(1, 1) })
	Ui.text(root, theme, Strings.SelectTitle, 28, 30, 620, 50, { align = "left", font = theme.title, z = 4, line = math.max(theme.textLine, 2.5) + 1, color = Ui.WHITE, ink = Color3.fromHex("#120c22"), drop = 4 })
	local status = Ui.text(root, theme, Strings.ChooseHint, 230, 498, 600, 28, { z = 4, line = 2.5, color = Ui.WHITE, ink = Color3.fromHex("#120c22") })
	local shelf = Ui.put(root, "Frame", 0, 104, 1060, 380, { BackgroundTransparency = 1, ZIndex = 2, Name = "Shelf" })
	local cards: { Card } = {}

	local function wake(target: Card?)
		for _, card in cards do
			local on = card == target
			Ui.tween(card.scale, 0.2, { Scale = if on then 1.1 else 1 }, if on then Enum.EasingStyle.Back else nil)
			Ui.tween(card.icon.gui, 0.16, if card.icon.gui:IsA("ImageLabel") then { ImageColor3 = if on then AWAKE else SLEEP } else { TextTransparency = if on then 0 else 0.6 })
			card.box.gui.ZIndex = if on then 6 else 2
			if card.ring then
				Ui.tween(card.ring.gui, 0.2, { ImageTransparency = if on then 0.15 else 1 })
			end
			if card.rim then
				card.rim.gui.ImageColor3 = if on then Ui.WHITE else Color3.fromHex("#1d1830")
			end
			if card.face then
				Ui.tween(card.face.gui, 0.16, { ImageColor3 = if on then AWAKE else Color3.fromHex("#6b6690") })
			end
		end
		status.Text = if target then Ui.upper(string.format(Strings.Choosing, Strings.Names[target.id])) else Ui.upper(Strings.ChooseHint)
	end

	local confirm: Ui.Face, _ = Ui.action(root, theme, "Green", 400, 538, 260, 66, Strings.Confirm, nil, function()
		if chosen and open then
			onPick(chosen)
		end
	end)
	confirm.root.gui.Visible = chosen ~= nil

	local function choose(card: Card)
		wake(card)
		if chosen ~= card.id then
			chosen = card.id
			Ui.sound("Claim")
			confirm.root.gui.Visible = true
			Ui.pop(confirm.root.gui)
		end
	end

	local function draw()
		for _, card in cards do
			card.box.gui:Destroy()
		end
		table.clear(cards)
		local first = (page - 1) * PER_PAGE
		local count = math.min(PER_PAGE, #heroes - first)
		for i = 1, count do
			local hero = heroes[first + i]
			local paint = theme.paints[hero.color]
			local box = Ui.put(shelf, "Frame", 530 + (i - (count + 1) / 2) * STEP - W / 2, 28, W, H, { BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0.5), ZIndex = 2, Name = hero.id })
			local ring = Ui.texture(box, "arcs", W / 2 - 205, H / 2 - 215, 410, 410, { AnchorPoint = Vector2.new(0.5, 0.5), ImageTransparency = 1, ZIndex = 1, ImageColor3 = paint.light })
			if ring then
				Ui.forever(ring.gui, function(clock)
					ring.gui.Rotation = clock * SPIN % 360
				end)
			end
			Ui.texture(box, "slant", 9, 12, W, H, { ZIndex = 2, ImageColor3 = Color3.new(0, 0, 0), ImageTransparency = 0.55 })
			local rim = Ui.texture(box, "slant", -4, -4, W + 8, H + 8, { ZIndex = 3 })
			local face = Ui.texture(box, "slant", 0, 0, W, H, { ZIndex = 4 })
			if face then
				Ui.gradient(face.gui, { paint.light, paint.base, paint.dark })
			else -- before the pictures are uploaded the card is a plain rectangle
				local plain = Ui.put(box, "Frame", 8, 0, W - 16, H, { ZIndex = 4 })
				Ui.corner(plain.gui, plain, theme.corner + 4)
				Ui.gradient(plain.gui, { paint.light, paint.dark })
			end
			local icon = Ui.icon(box, hero.icon, W / 2 + 4, H * 0.42, W * 1.02, { ZIndex = 6 })
			Ui.text(box, theme, Strings.Names[hero.id], 16, H - 62, W - 58, 34, { z = 8, font = theme.title, line = math.max(theme.textLine, 2.5) + 0.5, color = Ui.WHITE, ink = Color3.fromHex("#120c22") })
			local card: Card = { id = hero.id, box = box, scale = Ui.scaleOf(box.gui), icon = icon, ring = ring, rim = rim, face = face }
			cards[i] = card
			local button = Ui.put(box, "TextButton", 14, 0, W - 28, H, { Text = "", ZIndex = 12, Name = "Hit", AutoButtonColor = false, BackgroundTransparency = 1 }).gui
			button.MouseEnter:Connect(function()
				Ui.sound("Hover")
				wake(card)
			end)
			button.SelectionGained:Connect(function()
				wake(card)
			end)
			button.Activated:Connect(function()
				choose(card)
			end)
			-- cards enter one after the other from the side the page came from
			local rest = box.gui.Position
			box.gui.Position = rest + UDim2.fromScale(0.12, 0)
			Ui.tween(box.gui, 0.3, { Position = rest }, Enum.EasingStyle.Back, nil, (i - 1) * 0.05)
		end
		local kept: Card? = nil
		for _, card in cards do
			if card.id == chosen then
				kept = card
			end
		end
		wake(kept)
	end

	if pages > 1 then
		for _, side in { -1, 1 } do
			Ui.action(root, theme, "Purple", if side < 0 then 14 else 984, 250, 62, 70, if side < 0 then "<" else ">", nil, function()
				page = (page - 1 + side) % pages + 1
				draw()
			end)
		end
	end
	local function close()
		if open then
			open = false
			Ui.tween(shade, 0.18, { BackgroundTransparency = 1 })
			Ui.tween(Ui.scaleOf(root.gui), 0.18, { Scale = 0 }, Enum.EasingStyle.Back, Enum.EasingDirection.In).Completed:Once(function()
				shade:Destroy()
				root.gui:Destroy()
			end)
		end
	end
	local x = Ui.face(root, theme, "Red", 990, 26, 56, 56, { z = 8, lip = math.min(theme.lip, 5) })
	Ui.text(x.root, theme, Strings.Close, 12, 8, 32, 34, { z = 8, color = Ui.WHITE })
	Ui.interactive(x, theme, close)
	draw()
	return close
end

return SelectScreen
