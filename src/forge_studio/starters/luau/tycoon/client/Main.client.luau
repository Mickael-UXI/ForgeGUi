--!strict
--[[
	The screen of one player: the money, the shop, the rebirth and what was made while they were away.
	It only shows and asks. The server decides.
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
local Drops = require(Client:WaitForChild("Drops"))
local Ui = require(Client:WaitForChild("Ui"))

local player = Players.LocalPlayer
local map = Workspace:WaitForChild("Map")
local screen = Ui.screen(player:WaitForChild("PlayerGui"), "Hud")

local function attribute(name: string): number
	local value = player:GetAttribute(name)
	return if type(value) == "number" then value else 0
end

local function money(value: number): string
	return string.format(Texts.money, Economy.short(math.floor(value)))
end

-- Money at the top left, the two buttons at the bottom.
local top = Ui.frame(screen, UDim2.new(0.6, 0, 0, 96))
top.Position = UDim2.new(0, 10, 0, Ui.TOP)
local narrow = Instance.new("UISizeConstraint")
narrow.MaxSize = Vector2.new(260, 96)
narrow.Parent = top
Ui.list(top, 2)
local cash = Ui.label(top, "", UDim2.new(1, 0, 0, 44))
cash.TextColor3 = Ui.YELLOW
cash.TextXAlignment = Enum.TextXAlignment.Left
local speed = Ui.label(top, "", UDim2.new(1, 0, 0, 24))
speed.TextXAlignment = Enum.TextXAlignment.Left
local till = Ui.label(top, "", UDim2.new(1, 0, 0, 24))
till.TextXAlignment = Enum.TextXAlignment.Left

local bar = Ui.frame(screen, UDim2.new(0.92, 0, 0, 56))
bar.AnchorPoint = Vector2.new(0.5, 1)
bar.Position = UDim2.new(0.5, 0, 1, -12)
local wide = Instance.new("UISizeConstraint")
wide.MaxSize = Vector2.new(360, 56)
wide.Parent = bar
local row = Ui.list(bar, 10, Enum.FillDirection.Horizontal)
row.HorizontalAlignment = Enum.HorizontalAlignment.Center

-- The shop: one row for each upgrade.
local shop = Ui.panel(screen, Texts.shop)
local offers: { [string]: { button: TextButton, level: TextLabel } } = {}
local words = Texts.upgrades :: { [string]: { name: string, about: string } }
for order, upgrade in Config.UPGRADES do
	local entry = Ui.frame(shop.body, UDim2.new(1, -8, 0, 132), Ui.INK)
	entry.LayoutOrder = order
	Ui.list(entry, 2)
	local name = Ui.label(entry, words[upgrade.id].name, UDim2.new(1, 0, 0, 30))
	name.TextColor3 = Ui.YELLOW
	Ui.label(entry, words[upgrade.id].about, UDim2.new(1, 0, 0, 22))
	local level = Ui.label(entry, "", UDim2.new(1, 0, 0, 20))
	local button = Ui.button(entry, "", Ui.GREEN, function()
		Remotes.BuyUpgrade:InvokeServer(upgrade.id)
	end)
	offers[upgrade.id] = { button = button, level = level }
end

local function askRebirth()
	if attribute("Total") == 0 then
		Ui.toast(screen, Texts.loading)
		return
	end
	if attribute("Bought") < attribute("Total") then
		Ui.toast(screen, Texts.notYet)
		return
	end
	Ui.ask(screen, Texts.rebirthTitle, Texts.rebirthAsk, Texts.yes, Texts.no, function()
		Remotes.Rebirth:InvokeServer()
	end)
end

local shopButton = Ui.button(bar, Texts.shop, Ui.BLUE, function()
	shop.open()
end)
shopButton.Size = UDim2.new(0.5, -5, 1, 0)
local rebirthButton = Ui.button(bar, Texts.rebirth, Ui.RED, askRebirth)
rebirthButton.Size = UDim2.new(0.5, -5, 1, 0)

local function show()
	local loading = attribute("Total") == 0 -- the server has not sent the data yet
	cash.Text = if loading then Texts.loading else money(attribute("Cash"))
	speed.Text = if loading then "" else string.format(Texts.perSecond, money(attribute("PerSecond")))
	till.Text = if loading then "" else string.format(Texts.till, money(attribute("Till")))
	for _, upgrade in Config.UPGRADES do
		local level = attribute(upgrade.id)
		local price = Rules.upgradePrice(upgrade.id, level)
		local offer = offers[upgrade.id]
		offer.level.Text = string.format(Texts.level, level, upgrade.levels)
		offer.button.Text = if price then money(price) else Texts.most
		offer.button.BackgroundColor3 = if price and attribute("Cash") >= price then Ui.GREEN else Ui.GRAY
	end
end

local watched = { "Total", "Cash", "PerSecond", "Till" }
for _, upgrade in Config.UPGRADES do
	table.insert(watched, upgrade.id)
end
for _, name in watched do
	player:GetAttributeChangedSignal(name):Connect(show)
end
show()

-- A machine that was just bought rises on the own plot.
local function newMachine(order: number)
	local plots = map:FindFirstChild("Plots")
	local plot = plots and plots:FindFirstChild("Plot" .. attribute("PlotId"))
	if not plot then
		return
	end
	for _, machine in plot:GetChildren() do
		if machine:GetAttribute("Order") == order and machine:GetAttribute("Kind") then
			local kind = machine:GetAttribute("Kind") :: string
			local name = (Texts.machines :: { [string]: string })[kind] or Texts.otherMachine
			Ui.toast(screen, string.format(Texts.newMachine, name))
			Drops.pop(machine)
		end
	end
end

local bought = attribute("Bought")
player:GetAttributeChangedSignal("Bought"):Connect(function()
	local now = attribute("Bought")
	if now > bought then
		newMachine(now)
	end
	bought = now
end)

local reborn = attribute("Rebirths")
player:GetAttributeChangedSignal("Rebirths"):Connect(function()
	local now = attribute("Rebirths")
	if now > reborn then
		Ui.toast(screen, Texts.reborn)
	end
	reborn = now
end)

-- What the factory made while the player was away, told once.
local told = false
local function welcome()
	local away = attribute("Away")
	if away > 0 and not told then
		told = true
		Ui.ask(screen, Texts.welcomeTitle, string.format(Texts.welcome, money(away)), Texts.ok)
	end
end
player:GetAttributeChangedSignal("Away"):Connect(welcome)
welcome()

-- The square has a shop and a place to be reborn.
local function prompt(place: string, object: string, triggered: () -> ())
	task.spawn(function()
		local part = map:WaitForChild("Places"):WaitForChild(place)
		local made = Instance.new("ProximityPrompt")
		made.ActionText = Texts.open
		made.ObjectText = object
		made.RequiresLineOfSight = false
		made.MaxActivationDistance = 12
		made.Triggered:Connect(triggered)
		made.Parent = part
	end)
end
prompt("Shop", Texts.shop, shop.open)
prompt("Rebirth", Texts.rebirth, askRebirth)

Drops.start(map)
