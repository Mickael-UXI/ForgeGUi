--!strict
-- Settings: one row for each entry of ScreenConfig.settings.
local Decor = require(script.Parent.Decor)
local ScreenConfig = require(script.Parent.ScreenConfig)
local Strings = require(script.Parent.Strings)
local Themes = require(script.Parent.Themes)
local Ui = require(script.Parent.Ui)

local ROW, GAP = 82, 10
local SettingsScreen = {}

-- values: current settings by id (0..1). onChange is called on every change; save it with a delay, not on each step.
function SettingsScreen.open(gui: ScreenGui, themeName: string, values: { [string]: number }, onChange: (id: string, value: number) -> ()): () -> ()
	local theme = Themes[themeName]
	local entries = ScreenConfig.settings
	local window: Ui.Window
	local open = true
	local function close()
		if open then
			open = false
			window.close()
		end
	end
	window = Ui.window(gui, theme, Strings.SettingsTitle, "Gear", 640, theme.header.height + #entries * (ROW + GAP) + 28, close)
	for i, entry in entries do
		local row = Ui.row(window.body, theme, 4, (i - 1) * (ROW + GAP), window.body.w - 8, ROW)
		local value = values[entry.id] or entry.start
		local note = Strings.Notes[entry.id]
		Ui.text(row, theme, Strings.Names[entry.id], 18, if note then 13 else 24, 270, 34, { align = "left", color = theme.words.main })
		if note then
			Ui.text(row, theme, note, 18, 48, 240, 20, { align = "left", color = theme.words.soft, line = math.min(theme.textLine, 2) })
		end
		if entry.kind == "slider" then
			Ui.slider(row, theme, if theme.words.main == Ui.WHITE then "Gold" else "Red", row.w - 306, 26, 288, value, function(new)
				onChange(entry.id, new)
			end)
		else
			Ui.toggle(row, theme, row.w - 122, 20, value > 0.5, function(on)
				onChange(entry.id, if on then 1 else 0)
			end)
		end
	end
	Decor.window(gui, window, themeName)
	window.open()
	return close
end

return SettingsScreen
