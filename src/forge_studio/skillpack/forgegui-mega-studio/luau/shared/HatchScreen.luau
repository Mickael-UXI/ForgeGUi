--!strict
-- The egg falls, shakes, cracks and opens. The rarer the pet, the longer it makes the player wait: the light under the shell tells before the shell does.
-- The result comes ready from the server. A touch skips to the end.
local PetConfig = require(script.Parent.PetConfig)
local PetLogic = require(script.Parent.PetLogic)
local Quality = require(script.Parent.Quality)
local Strings = require(script.Parent.Strings)
local Themes = require(script.Parent.Themes)
local Ui = require(script.Parent.Ui)

local W, H = 900, 640
local X, Y = 450, 268 -- where egg and pet stand
local EGG = 280
local FALL, REST = 0.32, 0.4 -- seconds until the floor, and of silence before the first shake
local SHELLS = 12
local GRAND = 5 -- from this position in the rarity list on, the entrance is bigger (Legendary)

export type Result = PetLogic.Hatched & { new: boolean }

local HatchScreen = {}

-- onDone hears "again" or "close". Returns a function that closes the screen.
function HatchScreen.open(gui: ScreenGui, themeName: string, result: Result, onDone: (choice: string) -> ()): () -> ()
	local theme = Themes[themeName]
	local rarity, mutation = PetLogic.rarityOf[result.rarity], PetLogic.mutationOf[result.mutation]
	local paint = theme.paints[rarity.paint]
	local light = if rarity.paint == "Grey" then Ui.WHITE else paint.light
	local grand = (table.find(PetConfig.rarities, rarity) or 1) >= GRAND
	local open, skip = true, false

	local shade = Ui.make("TextButton", gui, { Name = "Shade", Text = "", AutoButtonColor = false, Size = UDim2.fromScale(1, 1), BackgroundColor3 = Color3.fromHex("#0b0820"), BackgroundTransparency = 1, ZIndex = 1 })
	Ui.tween(shade, 0.25, { BackgroundTransparency = 0.18 })
	local stage = Ui.dock(gui, "Hatch", 0.5, 0.5, W, H, nil, Ui.fit(H))
	stage.gui.ZIndex = 2
	local halo = Ui.texture(stage, "glow", X - 330, Y - 330, 660, 660, { ZIndex = 1, ImageColor3 = light, ImageTransparency = 1 })
	local egg: Ui.Box = Ui.texture(stage, "egg", X - EGG / 2, Y - EGG / 2, EGG, EGG, { ZIndex = 4, AnchorPoint = Vector2.new(0.5, 0.86), Name = "Egg" }) or Ui.icon(stage, "Egg", X, Y, EGG, { ZIndex = 4 })
	local fades: { UIGradient } = {}
	for i, color in { Color3.fromHex("#2a1420"), light:Lerp(Ui.WHITE, 0.35) } do -- dark edge first, the light on top of it
		local grow = if i == 1 then EGG * 0.012 else 0
		local crack = Ui.texture(egg, "crack", -grow, grow, EGG, EGG + grow, { ZIndex = 4 + i, ImageColor3 = color, Name = "Crack" })
		if crack then
			table.insert(fades, Ui.make("UIGradient", crack.gui, {}))
		end
	end
	local function split(amount: number) -- the crack runs from left to right
		for _, fade in fades do
			local at = math.clamp(amount, 0.001, 0.998)
			fade.Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, if amount > 0 then 0 else 1), NumberSequenceKeypoint.new(at, if amount > 0 then 0 else 1), NumberSequenceKeypoint.new(at + 0.001, if amount >= 1 then 0 else 1), NumberSequenceKeypoint.new(1, if amount >= 1 then 0 else 1) })
		end
	end
	split(0)
	local function shineThrough(fadeTo: number, seconds: number)
		if halo then
			Ui.tween(halo.gui, seconds, { ImageTransparency = fadeTo })
		end
	end

	local function close()
		if open then
			open = false
			Ui.tween(shade, 0.18, { BackgroundTransparency = 1 })
			Ui.tween(Ui.scaleOf(stage.gui), 0.18, { Scale = 0 }, Enum.EasingStyle.Back, Enum.EasingDirection.In).Completed:Once(function()
				shade:Destroy()
				stage.gui:Destroy()
			end)
		end
	end
	local function pause(seconds: number): boolean
		local goal = os.clock() + seconds
		while open and not skip and os.clock() < goal do
			task.wait()
		end
		return open
	end
	shade.Activated:Connect(function()
		skip = true
	end)

	local function show()
		egg.gui.Visible = false
		shineThrough(if grand then 0 else 0.25, 0.3)
		if Quality.allows("Flashes") then
			local flash = Ui.make("Frame", gui, { Size = UDim2.fromScale(1, 1), BackgroundColor3 = light:Lerp(Ui.WHITE, 0.6), BackgroundTransparency = 0.1, ZIndex = 3, Name = "Flash" })
			Ui.tween(flash, 0.4, { BackgroundTransparency = 1 }).Completed:Once(function()
				flash:Destroy()
			end)
		end
		local random = Random.new()
		for i = 1, SHELLS do -- the shell flies apart
			local side = random:NextNumber(18, 44)
			local piece = Ui.put(stage, "Frame", X - side / 2, Y - side / 2, side, side * 0.8, { AnchorPoint = Vector2.new(0.5, 0.5), BackgroundColor3 = if i % 3 == 0 then Color3.fromHex("#7fd84a") else Color3.fromHex("#fff6e0"), Rotation = random:NextNumber(0, 360), ZIndex = 8 })
			Ui.corner(piece.gui, piece, 5)
			local angle, reach = i / SHELLS * math.pi * 2 + random:NextNumber(-0.2, 0.2), random:NextNumber(0.26, 0.46)
			local goal = piece.gui.Position + UDim2.fromScale(math.cos(angle) * reach, math.sin(angle) * reach)
			Ui.tween(piece.gui, 0.45, { Position = goal, Rotation = piece.gui.Rotation + 300 }, Enum.EasingStyle.Quart)
			Ui.tween(piece.gui, 0.3, { BackgroundTransparency = 1 }, nil, nil, 0.3).Completed:Once(function()
				piece.gui:Destroy()
			end)
		end
		Ui.sound("Claim")
		Ui.shine(stage, X, Y, if grand then 760 else 600, light, if grand then 0.1 else 0.4, 2)
		if grand then
			Ui.shine(stage, X, Y, 540, Ui.WHITE, 0.55, 2)
		end
		local pet = Ui.icon(stage, result.kind, X, Y, 340, { ZIndex = 6 })
		Ui.pop(pet.gui)
		local base = pet.gui.Position
		Ui.forever(pet.gui, function(clock)
			pet.gui.Position = base + UDim2.fromScale(0, 0.01 * math.sin(clock * 2.2))
		end)
		local dark = Color3.fromHex("#120c22")
		local label = Ui.text(stage, theme, Strings.Names[result.kind], X - 330, 430, 660, 60, { z = 9, font = theme.title, color = Ui.WHITE, line = math.max(theme.textLine, 3) + 1, ink = dark, drop = 4 })
		local words = Strings.Rarity[result.rarity] .. (if mutation.times > 1 then `  •  {Strings.Mutation[result.mutation]} x{mutation.times}` else "")
		local kind = Ui.text(stage, theme, words, X - 330, 492, 660, 36, { z = 9, color = light, line = 3, ink = dark })
		local chance = Ui.text(stage, theme, string.format(Strings.OneIn, Ui.short(PetLogic.oneIn(result))), X - 200, 530, 400, 25, { z = 9, color = Color3.fromHex("#cfd4f2"), line = 2, ink = dark })
		for i, object in { label, kind, chance } do
			Ui.pop(object, 0.12 * i)
		end
		if result.new then
			local badge = Ui.badge(stage, theme, Strings.New, "Red", X + 170, 130, 12)
			badge.gui.Size = UDim2.fromScale(badge.w * 1.7 / W, badge.h * 1.7 / H)
		end
		local again = Ui.action(stage, theme, "Green", X - 236, 570, 226, 64, Strings.Again, "Egg", function()
			close()
			onDone("again")
		end)
		local done = Ui.action(stage, theme, "Blue", X + 10, 570, 226, 64, Strings.Done, nil, function()
			close()
			onDone("close")
		end)
		Ui.pop(again.root.gui, 0.45)
		Ui.pop(done.root.gui, 0.52)
	end

	local rest = egg.gui.Position
	egg.gui.Position = rest - UDim2.fromScale(0, 1)
	Ui.tween(egg.gui, FALL, { Position = rest }, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
	task.spawn(function()
		if pause(FALL) then
			Ui.sound("Press")
			local squash = Ui.scaleOf(egg.gui)
			squash.Scale = 0.86
			Ui.tween(squash, 0.3, { Scale = 1 }, Enum.EasingStyle.Back)
		end
		pause(REST)
		for i = 1, rarity.shakes do
			if not open or skip then
				break
			end
			local force = 8 + 5 * i
			for k, turn in { force, -force, force * 0.6, 0 } do
				Ui.tween(egg.gui, rarity.beat * 0.2, { Rotation = turn }, nil, nil, rarity.beat * 0.2 * (k - 1))
			end
			split(i / rarity.shakes)
			shineThrough(1 - 0.75 * i / rarity.shakes, rarity.beat)
			Ui.sound("Hover")
			pause(rarity.beat * 1.5)
		end
		if open then
			show()
		end
	end)
	return close
end

return HatchScreen
