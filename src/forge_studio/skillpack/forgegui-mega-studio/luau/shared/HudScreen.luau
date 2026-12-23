--!strict
-- Main HUD: menu on the left, offers on the right, travel on top, money below.
local ScreenConfig = require(script.Parent.ScreenConfig)
local Strings = require(script.Parent.Strings)
local Themes = require(script.Parent.Themes)
local Ui = require(script.Parent.Ui)

export type Hud = { gui: ScreenGui, setCash: (value: number, instant: boolean?) -> (), quiet: (on: boolean) -> (), destroy: () -> () }

local TILE, GAP = 94, 14
local PHONE = { menu = 1.38, offers = 1.3, top = 1.36, money = 1.3 } -- how much each group grows on a phone
local PHONE_OFFERS = 2 -- the third one would sit under the jump button
local HudScreen = {}

function HudScreen.open(parent: Instance, themeName: string, onPress: (id: string) -> ()): Hud
	local theme = Themes[themeName]
	local gui = Ui.screen(parent, "ForgeHud", 5)
	local phone = Ui.compact()
	local function grow(group: string): number
		return if phone then PHONE[group] else 1
	end

	-- menu: two columns, one wide button at the end
	local rows = math.ceil((#ScreenConfig.menu - 1) / 2)
	local menu = Ui.dock(gui, "Menu", 0, 0.5, TILE * 2 + GAP, rows * (TILE + GAP) + 84, 16, grow("menu"))
	local slot = 0
	for _, item in ScreenConfig.menu do
		local x, y = slot % 2 * (TILE + GAP), slot // 2 * (TILE + GAP)
		local width = if item.wide then TILE * 2 + GAP else TILE
		local face = Ui.tile(menu, theme, item.color, x, y, if item.wide then 80 else TILE, item.icon, Strings.Names[item.id], function()
			onPress(item.id)
		end, width)
		if item.badge then
			Ui.badge(face.root, theme, item.badge, item.badgeColor or "Red", if #item.badge > 2 then 14 else width - 6, 6, if #item.badge > 2 then -12 else 0)
		end
		slot += if item.wide then 2 else 1
	end

	-- offers: no box, only light, icon and price
	local shown = if phone then math.min(PHONE_OFFERS, #ScreenConfig.offers) else #ScreenConfig.offers
	local side = Ui.dock(gui, "Offers", 1, 0.5, 150, shown * 158, 10, grow("offers"))
	for i, offer in ScreenConfig.offers do
		if i > shown then
			break
		end
		local cell = Ui.put(side, "Frame", 0, (i - 1) * 158, 150, 150, { BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0.5), Name = offer.id })
		Ui.shine(cell, 75, 64, 170, theme.paints[offer.color].light, 0.15)
		local icon = Ui.icon(cell, offer.icon, 75, 62, 96, { ZIndex = 3 })
		local base, phase = icon.gui.Position, i * 1.7
		Ui.forever(icon.gui, function(clock)
			icon.gui.Position = base + UDim2.fromScale(0, 0.03 * math.sin(clock * 2.2 + phase))
		end)
		Ui.text(cell, theme, Strings.Names[offer.id], -6, 112, 162, 27, { z = 6, line = math.max(theme.textLine, 2.5), color = Ui.WHITE, ink = Color3.new(0, 0, 0) })
		Ui.text(cell, theme, `{Strings.Robux} {offer.robux}`, 78, 2, 76, 22, { z = 7, line = math.max(theme.textLine, 2.5), color = Color3.fromHex("#7dff6a"), ink = Color3.new(0, 0, 0), turn = 6 })
		Ui.interactive({ root = cell, scale = Ui.scaleOf(cell.gui), icon = icon, button = nil, paint = function() end }, theme, function()
			onPress(offer.id)
		end)
	end

	local top = Ui.dock(gui, "Travel", 0.5, 0, 510, 66, 12, grow("top"))
	for i, place in ScreenConfig.travel do
		local middle = i == 2
		Ui.action(top, theme, place.color, (i - 1) * 172, if middle then 0 else 4, 162, if middle then 64 else 56, Strings.Names[place.id], place.icon, function()
			onPress(place.id)
		end)
	end
	local gear = Ui.dock(gui, "Gear", 1, 0, 58, 58, 12, grow("top"))
	local face = Ui.face(gear, theme, "Grey", 0, 0, 58, 58)
	face.icon = Ui.icon(face.root, "Gear", 29, 26, 44, { ZIndex = 6 })
	Ui.interactive(face, theme, function()
		onPress("Settings")
	end)

	-- money: counts up and shows the gain
	local money = Ui.dock(gui, "Money", 0, 1, 330, 66, if phone then 6 else 16, grow("money"))
	Ui.icon(money, "Cash", 36, 34, 68, { ZIndex = 3 })
	local amount = Ui.text(money, theme, "0", 78, 10, 240, 46, { align = "left", colors = { Color3.fromHex("#d2ff7a"), Color3.fromHex("#4fdc3a") }, line = math.max(theme.textLine, 3), ink = Color3.fromHex("#10240c"), raw = true })
	local gain = Ui.text(money, theme, "", 78, -20, 180, 28, { align = "left", color = Color3.fromHex("#9bff6e"), line = 2.5, ink = Color3.fromHex("#10240c"), raw = true })
	gain.TextTransparency = 1
	local rest = gain.Position
	local counter = Instance.new("NumberValue")
	counter.Changed:Connect(function(value)
		amount.Text = Ui.short(value)
	end)
	local function setCash(value: number, instant: boolean?)
		local change = value - counter.Value
		if instant or change == 0 then
			counter.Value = value
			amount.Text = Ui.short(value)
			return
		end
		Ui.tween(counter, 0.5, { Value = value })
		gain.Text = (if change > 0 then "+" else "-") .. Ui.short(math.abs(change))
		gain.TextTransparency, gain.Position = 0, rest + UDim2.fromScale(0, 0.15)
		Ui.tween(gain, 0.18, { Position = rest }, Enum.EasingStyle.Back)
		Ui.tween(gain, 0.35, { TextTransparency = 1, Position = rest - UDim2.fromScale(0, 0.2) }, nil, nil, 0.9)
	end
	-- the icons are heavy the first time; the menu cascades in once they are there
	for i, child in menu.gui:GetChildren() do
		if child:IsA("GuiObject") then
			Ui.pop(child, 0.05 * i)
		end
	end
	return {
		gui = gui,
		setCash = setCash,
		quiet = function(on) -- a boss is here: the top and the offers make room
			top.gui.Visible, side.gui.Visible = not on, not on
		end,
		destroy = function()
			counter:Destroy()
			gui:Destroy()
		end,
	}
end

return HudScreen
