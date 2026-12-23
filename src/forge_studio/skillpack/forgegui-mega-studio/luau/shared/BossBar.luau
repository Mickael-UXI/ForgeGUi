--!strict
-- Life of a boss on top of the screen. The colored part drops at once, the pale one follows late, so a big hit is seen for half a second.
local Themes = require(script.Parent.Themes)
local Ui = require(script.Parent.Ui)

export type Look = { name: string, subtitle: string, icon: string, phases: number, health: number }
export type Bar = { set: (health: number) -> (), destroy: () -> () }

local W, H = 720, 92
local LEFT, TOP, LONG, THICK = 88, 40, 618, 34 -- the track inside the group
local LATE = 0.35 -- seconds before the pale part starts to follow
local PHONE = 1.3
local ORDER = { "Red", "Orange", "Purple" } -- color of each phase

local BossBar = {}

-- set(health) is called with what the server replicates; phases only cut the bar in equal parts and change its color.
function BossBar.open(parent: Instance, themeName: string, look: Look): Bar
	local theme = Themes[themeName]
	local gui = Ui.screen(parent, "ForgeBoss", 6)
	local root = Ui.dock(gui, "Boss", 0.5, 0, W, H, 10, if Ui.compact() then PHONE else 1)
	local dark = Color3.fromHex("#120a18")
	local corner = math.max(theme.corner, 5)

	local track = Ui.put(root, "Frame", LEFT, TOP, LONG, THICK, { BackgroundColor3 = Color3.fromHex("#1c1424"), ZIndex = 2, Name = "Track" })
	Ui.corner(track.gui, track, corner)
	Ui.line(track.gui, math.max(theme.line, 3), dark)
	local late = Ui.put(track, "Frame", 0, 0, LONG, THICK, { BackgroundColor3 = Color3.fromHex("#ffe9b0"), ZIndex = 1, Name = "Late" })
	Ui.corner(late.gui, late, corner)
	local fill = Ui.put(track, "Frame", 0, 0, LONG, THICK, { BackgroundColor3 = Ui.WHITE, ZIndex = 2, Name = "Fill" })
	Ui.corner(fill.gui, fill, corner)
	local tint = Ui.gradient(fill.gui, { theme.paints.Red.light, theme.paints.Red.base })
	local gloss = Ui.put(fill, "Frame", 0, 4, LONG, 8, { BackgroundTransparency = 0.7, ZIndex = 2 })
	Ui.corner(gloss.gui, gloss, 4)
	for i = 1, look.phases - 1 do
		Ui.put(track, "Frame", LONG * i / look.phases - 2, 0, 4, THICK, { BackgroundColor3 = dark, ZIndex = 4, Name = "Notch" })
	end
	local number = Ui.text(track, theme, "", 0, 5, LONG, 23, { z = 6, color = Ui.WHITE, line = 2.5, ink = dark, raw = true })

	local medal = Ui.put(root, "Frame", 4, 4, 84, 84, { BackgroundColor3 = Ui.WHITE, ZIndex = 5, AnchorPoint = Vector2.new(0.5, 0.5), Name = "Medal" })
	Ui.corner(medal.gui, medal, 42)
	Ui.gradient(medal.gui, { theme.paints.Red.base, dark })
	Ui.line(medal.gui, 5, theme.paints.Gold.base)
	Ui.icon(medal, look.icon, 42, 40, 82, { ZIndex = 2 })
	Ui.text(root, theme, look.name, LEFT + 10, 2, 300, 36, { align = "left", font = theme.title, z = 6, color = Ui.WHITE, line = 3.5, ink = dark })
	Ui.text(root, theme, look.subtitle, LEFT + LONG - 300, 12, 296, 23, { align = "right", z = 6, color = Color3.fromHex("#ffd98a"), line = 2.5, ink = dark })

	local health, phase = look.health, 0
	local function paint(at: number)
		if at == phase then
			return
		end
		local first = phase == 0
		phase = at
		local color = theme.paints[ORDER[math.min(at, #ORDER)]]
		tint.Color = ColorSequence.new(color.light, color.base)
		if not first then -- a new phase: the bar flashes and the medal jumps
			local flash = Ui.make("Frame", track.gui, { Size = UDim2.fromScale(1, 1), BackgroundColor3 = Ui.WHITE, ZIndex = 5 })
			Ui.tween(flash, 0.45, { BackgroundTransparency = 1 }).Completed:Once(function()
				flash:Destroy()
			end)
			Ui.scaleOf(medal.gui).Scale = 1.35
			Ui.tween(Ui.scaleOf(medal.gui), 0.4, { Scale = 1 }, Enum.EasingStyle.Back)
		end
	end
	local function draw(before: number)
		local part = health / look.health
		number.Text = `{Ui.short(health)} / {Ui.short(look.health)}`
		paint(math.clamp(math.ceil((1 - part) * look.phases), 1, look.phases))
		Ui.tween(fill.gui, 0.12, { Size = UDim2.fromScale(part, 1) })
		Ui.tween(late.gui, 0.4, { Size = UDim2.fromScale(part, 1) }, nil, nil, if part < before then LATE else 0)
		if part < before then
			Ui.tween(medal.gui, 0.05, { Rotation = -9 })
			Ui.tween(medal.gui, 0.2, { Rotation = 0 }, Enum.EasingStyle.Back, nil, 0.05)
		end
	end
	draw(1)
	local scale = Ui.scaleOf(root.gui)
	scale.Scale = 0.6
	Ui.tween(scale, 0.35, { Scale = 1 }, Enum.EasingStyle.Back)
	return {
		set = function(value)
			local before = health / look.health
			health = math.clamp(value, 0, look.health)
			draw(before)
		end,
		destroy = function()
			Ui.tween(scale, 0.25, { Scale = 0 }, Enum.EasingStyle.Back, Enum.EasingDirection.In).Completed:Once(function()
				gui:Destroy()
			end)
		end,
	}
end

return BossBar
