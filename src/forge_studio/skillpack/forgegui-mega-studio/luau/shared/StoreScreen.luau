--!strict
-- Store: packs as wide banners, passes in two columns, currency in three. Buying is only a request to the caller.
local Decor = require(script.Parent.Decor)
local ScreenConfig = require(script.Parent.ScreenConfig)
local Strings = require(script.Parent.Strings)
local Themes = require(script.Parent.Themes)
local Ui = require(script.Parent.Ui)

type Box = Ui.Box
type Theme = Ui.Theme
local StoreScreen = {}

local TALL, SHORT = 600, 470 -- height of the store; on a phone it shows less at a time, bigger

local function price(parent: Box, theme: Theme, robux: number, x: number, y: number, w: number, h: number, onBuy: () -> ())
	Ui.action(parent, theme, "Green", x, y, w, h, `{Strings.Robux} {robux}`, nil, onBuy)
end

-- Cards are pictures, not buttons: the green button is the only thing that asks for a touch.
local function card(parent: Box, theme: Theme, color: string, x: number, y: number, w: number, h: number): Box
	local face = Ui.face(parent, theme, color, x, y, w, h, { lip = math.min(theme.lip, 4) })
	return face.root
end

local function inkOn(theme: Theme, color: string): Color3
	return theme.paints[color].ink or Ui.WHITE
end

local function pack(parent: Box, theme: Theme, item: ScreenConfig.Pack, y: number, onBuy: (id: string) -> ())
	local w, h = parent.w - 16, 176
	local box = card(parent, theme, item.color, 6, y, w, h)
	local clip = Ui.put(box, "CanvasGroup", 0, 0, w, h - 4, { ZIndex = 5 })
	Ui.shine(clip, 118, 92, 380, Ui.WHITE, 0.45, 1)
	local icon = Ui.icon(box, item.icon, 118, 96, 156, { ZIndex = 6 })
	local base = icon.gui.Position
	Ui.forever(icon.gui, function(clock)
		icon.gui.Position = base + UDim2.fromScale(0, 0.012 * math.sin(clock * 2 + y))
	end)
	Ui.text(box, theme, Strings.Names[item.id], 14, 10, 270, 34, { align = "left", font = theme.title, line = math.max(theme.textLine, 0) + 0.5, drop = theme.header.drop * 0.7, z = 9, color = inkOn(theme, item.color) })
	if item.best then
		Ui.text(box, theme, Strings.BestValue, 32, 138, 172, 25, { color = Color3.fromHex("#ffee4a"), z = 9, turn = -4, line = 2.5, ink = Color3.fromHex("#3a1400") })
	end
	local size, gap = 78, 7
	local start = w - 12 - #item.slots * (size + gap) + gap
	for i, slot in item.slots do
		local cell = Ui.put(box, "Frame", start + (i - 1) * (size + gap), 12, size, 84, { BackgroundColor3 = Color3.fromHex("#0c1024"), BackgroundTransparency = 0.45, ZIndex = 7 })
		Ui.corner(cell.gui, cell, math.max(theme.corner, 4))
		Ui.line(cell.gui, 2.5, Color3.fromHex(ScreenConfig.rarity[slot.rarity]), true)
		Ui.icon(cell, slot.icon, size / 2, 34, 54)
		Ui.text(cell, theme, Strings.Rarity[slot.rarity], 1, 62, size - 2, 18, { color = Color3.fromHex(ScreenConfig.rarity[slot.rarity]), line = 1.5, ink = Color3.fromHex("#0c1024") })
	end
	Ui.text(box, theme, Strings.Notes[item.id], 214, 108, 188, 48, { align = "left", z = 9, wrap = true, color = inkOn(theme, item.color) })
	price(box, theme, item.robux, w - 164, 106, 152, 56, function()
		onBuy(item.id)
	end)
end

local function pass(parent: Box, theme: Theme, item: ScreenConfig.Pass, x: number, y: number, w: number, onBuy: (id: string) -> ())
	local box = card(parent, theme, item.color, x, y, w, 118)
	Ui.shine(Ui.put(box, "CanvasGroup", 0, 0, w, 114, { ZIndex = 5 }), 56, 58, 220, Ui.WHITE, 0.5, 1)
	Ui.icon(box, item.icon, 56, 58, 98, { ZIndex = 6 })
	Ui.text(box, theme, Strings.Names[item.id], 110, 8, w - 120, 28, { align = "left", font = theme.title, z = 9, color = inkOn(theme, item.color) })
	Ui.text(box, theme, Strings.Notes[item.id], 110, 36, w - 118, 30, { align = "left", z = 9, wrap = true, line = math.min(theme.textLine, 1.5), color = inkOn(theme, item.color) })
	price(box, theme, item.robux, 110, 70, w - 122, 38, function()
		onBuy(item.id)
	end)
end

local function money(parent: Box, theme: Theme, item: ScreenConfig.Pass, x: number, y: number, w: number, onBuy: (id: string) -> ())
	local box = card(parent, theme, item.color, x, y, w, 186)
	Ui.shine(Ui.put(box, "CanvasGroup", 0, 0, w, 182, { ZIndex = 5 }), w / 2, 74, 240, Ui.WHITE, 0.45, 1)
	Ui.icon(box, item.icon, w / 2, 70, 112, { ZIndex = 6 })
	Ui.text(box, theme, Strings.Names[item.id], 10, 112, w - 20, 26, { z = 9, font = theme.title, color = inkOn(theme, item.color) })
	price(box, theme, item.robux, 14, 140, w - 28, 38, function()
		onBuy(item.id)
	end)
end

function StoreScreen.open(gui: ScreenGui, themeName: string, onBuy: (id: string) -> ()): () -> ()
	local theme = Themes[themeName]
	local window: Ui.Window
	local open = true
	local function close()
		if open then
			open = false
			window.close()
		end
	end
	window = Ui.window(gui, theme, Strings.StoreTitle, "Gift", 660, if Ui.compact() then SHORT else TALL, close)
	local body = window.body
	local packs, passes, currency = ScreenConfig.packs, ScreenConfig.passes, ScreenConfig.currency
	local packsAt = 34
	local passesAt = packsAt + #packs * 184 + 6
	local currencyAt = passesAt + 34 + math.ceil(#passes / 2) * 126 + 6
	local area = Ui.scroll(body, theme, 0, 0, body.w, body.h, currencyAt + 34 + 196)
	Ui.divider(area, theme, Strings.Sections.packs, 2)
	for i, item in packs do
		pack(area, theme, item, packsAt + (i - 1) * 184, onBuy)
	end
	Ui.divider(area, theme, Strings.Sections.passes, passesAt)
	local half = (area.w - 26) / 2
	for i, item in passes do
		pass(area, theme, item, 6 + (i - 1) % 2 * (half + 8), passesAt + 34 + (i - 1) // 2 * 126, half, onBuy)
	end
	Ui.divider(area, theme, Strings.Sections.currency, currencyAt)
	local third = (area.w - 34) / 3
	for i, item in currency do
		money(area, theme, item, 6 + (i - 1) * (third + 8), currencyAt + 34, third, onBuy)
	end
	Decor.window(gui, window, themeName)
	window.open()
	return close
end

-- Three limited creatures side by side, for seasonal events.
-- The event store arrives with Ui.reveal: it opens rarely, so it can take a second. The daily store must stay instant.
function StoreScreen.openEvent(gui: ScreenGui, themeName: string, onBuy: (id: string) -> ()): () -> ()
	local theme = Themes[themeName]
	local window: Ui.Window
	local open = true
	local function close()
		if open then
			open = false
			window.close()
		end
	end
	window = Ui.window(gui, theme, Strings.EventTitle, "Star", 800, 500, close)
	local body = window.body
	Ui.text(body, theme, Strings.EventLead, 80, 0, body.w - 160, 34, { font = theme.title, color = theme.words.good, line = theme.textLine + 0.5, drop = theme.header.drop * 0.7 })
	Ui.text(body, theme, Strings.EventText, 60, 36, body.w - 120, 24, { color = theme.words.warn })
	local w, h = (body.w - 40) / 3, body.h - 74
	for i, item in ScreenConfig.event do
		local box = card(body, theme, item.color, 8 + (i - 1) * (w + 12), 68, w, h)
		Ui.shine(Ui.put(box, "CanvasGroup", 0, 0, w, h - 4, { ZIndex = 5 }), w / 2, h * 0.42, w * 1.7, Ui.WHITE, 0.35, 1)
		local icon = Ui.icon(box, item.icon, w / 2, h * 0.41, w * 0.98, { ZIndex = 6 })
		local base, phase = icon.gui.Position, i * 2.1
		Ui.forever(icon.gui, function(clock)
			icon.gui.Position = base + UDim2.fromScale(0, 0.012 * math.sin(clock * 1.8 + phase))
		end)
		Ui.text(box, theme, string.format(Strings.Stock, item.stock, item.total), w - 112, 8, 102, 24, { align = "right", z = 9, color = Color3.fromHex("#ff4656"), ink = Color3.fromHex("#1c0408"), line = 2.5, raw = true })
		Ui.text(box, theme, Strings.Names[item.id], 10, h - 102, w - 20, 32, { z = 9, font = theme.title, line = math.max(theme.textLine, 2.5) + 0.5, color = Ui.WHITE, ink = Color3.fromHex("#140a1c") })
		price(box, theme, item.robux, 14, h - 66, w - 28, 52, function()
			onBuy(item.id)
		end)
		if item.off then
			Ui.badge(box, theme, `-{item.off}%`, "Red", 30, 22, -14)
		end
	end
	Decor.window(gui, window, themeName)
	Ui.reveal(gui, theme, "Star", window.open)
	return close
end

return StoreScreen
