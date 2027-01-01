--!strict
--[[
	The screen of one player: the stage, the coins, the best time, restart, skip and the shop of
	trails. It only shows and asks. The server decides.
]]
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Workspace = game:GetService("Workspace")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Config = require(Shared:WaitForChild("Config"))
local Economy = require(Shared:WaitForChild("Economy"))
local Remotes = require(Shared:WaitForChild("Remotes"))
local Rules = require(Shared:WaitForChild("Rules"))
local Texts = require(Shared:WaitForChild("Texts"))
local Client = script.Parent
local Moving = require(Client:WaitForChild("Moving"))
local Ui = require(Client:WaitForChild("Ui"))

if not game:IsLoaded() then
	game.Loaded:Wait() -- the whole map is here before anything of it is moved
end
local player = Players.LocalPlayer
local map = Workspace:WaitForChild("Map")
local screen = Ui.screen(player:WaitForChild("PlayerGui"), "Hud")

local function attribute(name: string): number
	local value = player:GetAttribute(name)
	return if type(value) == "number" then value else 0
end

local function text(name: string): string
	local value = player:GetAttribute(name)
	return if type(value) == "string" then value else ""
end

local function owns(id: string): boolean
	return table.find(string.split(text("Trails"), ","), id) ~= nil
end

local names = Texts.trailNames :: { [string]: string }

-- Until the server has the data, nothing is asked of it.
local function loading(): boolean
	return attribute("Stages") == 0
end

-- The stage and the coins at the top left, the three buttons at the bottom.
local top = Ui.frame(screen, UDim2.new(0.6, 0, 0, 96))
top.Position = UDim2.new(0, 10, 0, Ui.TOP)
local narrow = Instance.new("UISizeConstraint")
narrow.MaxSize = Vector2.new(260, 96)
narrow.Parent = top
Ui.list(top, 2)
local stage = Ui.label(top, "", UDim2.new(1, 0, 0, 44))
stage.TextColor3 = Ui.YELLOW
stage.TextXAlignment = Enum.TextXAlignment.Left
local coins = Ui.label(top, "", UDim2.new(1, 0, 0, 24))
coins.TextXAlignment = Enum.TextXAlignment.Left
local best = Ui.label(top, "", UDim2.new(1, 0, 0, 24))
best.TextXAlignment = Enum.TextXAlignment.Left

local bar = Ui.frame(screen, UDim2.new(0.94, 0, 0, 56))
bar.AnchorPoint = Vector2.new(0.5, 1)
bar.Position = UDim2.new(0.5, 0, 1, -12)
local wide = Instance.new("UISizeConstraint")
wide.MaxSize = Vector2.new(480, 56)
wide.Parent = bar
local row = Ui.list(bar, 8, Enum.FillDirection.Horizontal)
row.HorizontalAlignment = Enum.HorizontalAlignment.Center

local function third(button: TextButton, order: number)
	button.Size = UDim2.new(1 / 3, -6, 1, 0)
	button.LayoutOrder = order
end

local function restart()
	if loading() then
		Ui.toast(screen, Texts.loading)
	elseif attribute("Stage") > 1 then
		Ui.ask(screen, Texts.restartTitle, Texts.restartAsk, Texts.yes, Texts.no, function()
			Remotes.Restart:InvokeServer()
		end)
	else
		Remotes.Restart:InvokeServer()
	end
end

local function skip()
	if loading() then
		Ui.toast(screen, Texts.loading)
	elseif attribute("Stage") >= attribute("Stages") then
		Ui.toast(screen, Texts.lastStage)
	elseif attribute("Coins") < Config.SKIP_PRICE then
		Ui.toast(screen, Texts.noMoney)
	else
		local words = string.format(Texts.skipAsk, Config.SKIP_PRICE)
		Ui.ask(screen, Texts.skipTitle, words, Texts.yes, Texts.no, function()
			Remotes.Skip:InvokeServer()
		end)
	end
end

-- The shop: one row for each trail, with its colours.
local shop = Ui.panel(screen, Texts.trails)
local offers: { [string]: TextButton } = {}
for order, trail in Config.TRAILS do
	local entry = Ui.frame(shop.body, UDim2.new(1, -8, 0, 52))
	entry.LayoutOrder = order
	local colors = Ui.frame(entry, UDim2.new(0, 44, 1, 0), Color3.new(1, 1, 1))
	local gradient = Instance.new("UIGradient")
	gradient.Color = ColorSequence.new(trail.from, trail.to)
	gradient.Rotation = 90
	gradient.Parent = colors
	local button = Ui.button(entry, "", Ui.BLUE, function()
		if loading() then
			Ui.toast(screen, Texts.loading)
		elseif owns(trail.id) then
			Remotes.EquipTrail:InvokeServer(if text("Trail") == trail.id then "" else trail.id)
		elseif attribute("Coins") < trail.price then
			Ui.toast(screen, Texts.noMoney)
		else
			Remotes.BuyTrail:InvokeServer(trail.id)
		end
	end)
	button.Position = UDim2.new(0, 52, 0, 0)
	button.Size = UDim2.new(1, -52, 1, 0)
	offers[trail.id] = button
end

third(Ui.button(bar, Texts.restart, Ui.RED, restart), 1)
local skipButton = Ui.button(bar, "", Ui.BLUE, skip)
third(skipButton, 2)
third(Ui.button(bar, Texts.trails, Ui.GREEN, shop.open), 3)

local function show()
	local at, stages = attribute("Stage"), attribute("Stages")
	stage.Text = if loading() then Texts.loading else string.format(Texts.stage, at, stages)
	coins.Text = if loading() then "" else string.format(Texts.coins, Economy.short(attribute("Coins")))
	local record = attribute("Best")
	best.Text = if record > 0 then string.format(Texts.best, Rules.clock(record)) else ""
	local last = stages > 0 and at >= stages
	skipButton.Text = if last then Texts.lastStage else string.format(Texts.skip, Config.SKIP_PRICE)
	local can = not last and attribute("Coins") >= Config.SKIP_PRICE
	skipButton.BackgroundColor3 = if can then Ui.BLUE else Ui.GRAY
	for _, trail in Config.TRAILS do
		local button = offers[trail.id]
		local name = names[trail.id]
		if text("Trail") == trail.id then
			button.Text = string.format(Texts.wearing, name)
			button.BackgroundColor3 = Ui.GREEN
		elseif owns(trail.id) then
			button.Text = string.format(Texts.wear, name)
			button.BackgroundColor3 = Ui.BLUE
		else
			button.Text = string.format(Texts.buy, name, trail.price)
			button.BackgroundColor3 = if attribute("Coins") >= trail.price then Ui.RED else Ui.GRAY
		end
	end
end

-- Told once it happens, not when the saved values arrive.
local seen = { stage = 0, wins = 0, best = 0, ready = false }
local function news()
	local at, wins, record = attribute("Stage"), attribute("Wins"), attribute("Best")
	if seen.ready then
		if at > seen.stage then
			Ui.toast(screen, string.format(Texts.newStage, at))
		end
		if wins > seen.wins then
			Ui.toast(screen, string.format(Texts.won, Config.WIN_COINS))
		end
		if record > 0 and (seen.best == 0 or record < seen.best) then
			Ui.toast(screen, string.format(Texts.record, Rules.clock(record)))
		end
	end
	seen.stage, seen.wins, seen.best = at, wins, record
	seen.ready = player:GetAttribute("Ready") == true
end

for _, name in { "Stage", "Stages", "Coins", "Wins", "Best", "Trail", "Trails", "Ready" } do
	player:GetAttributeChangedSignal(name):Connect(function()
		show()
		news()
	end)
end
show()
news()

-- The shop of the square opens the trails.
task.spawn(function()
	local part = map:WaitForChild("Places"):WaitForChild("Shop")
	local prompt = Instance.new("ProximityPrompt")
	prompt.ActionText = Texts.open
	prompt.ObjectText = Texts.trails
	prompt.RequiresLineOfSight = false
	prompt.MaxActivationDistance = 12
	prompt.Triggered:Connect(shop.open)
	prompt.Parent = part
end)

Moving.start(map, player, function()
	Remotes.Hit:FireServer()
end)
