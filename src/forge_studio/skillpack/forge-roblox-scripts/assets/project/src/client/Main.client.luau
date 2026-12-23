--!strict
-- Shows what the server says and asks for what the player wants. It decides nothing.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Config = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Config"))
local Economy = require(ReplicatedStorage.Shared:WaitForChild("Economy"))
local Remotes = require(ReplicatedStorage.Shared:WaitForChild("Remotes"))
local Texts = require(ReplicatedStorage.Shared:WaitForChild("Texts"))
local Types = require(ReplicatedStorage.Shared:WaitForChild("Types"))

local MESSAGE_SECONDS = 2
local BUTTON_HEIGHT = 48 -- a thumb needs 44

local gui = Instance.new("ScreenGui")
gui.Name = "Main"
gui.ResetOnSpawn = false
gui.ScreenInsets = Enum.ScreenInsets.DeviceSafeInsets

local list = Instance.new("Frame")
list.AnchorPoint = Vector2.new(0, 0.5)
list.Position = UDim2.fromScale(0.02, 0.5)
list.Size = UDim2.new(0.3, 0, 0, 0)
list.AutomaticSize = Enum.AutomaticSize.Y
list.BackgroundTransparency = 1
list.Parent = gui

local width = Instance.new("UISizeConstraint")
width.MinSize = Vector2.new(220, 0)
width.MaxSize = Vector2.new(340, math.huge)
width.Parent = list

local layout = Instance.new("UIListLayout")
layout.Padding = UDim.new(0, 8)
layout.SortOrder = Enum.SortOrder.LayoutOrder
layout.Parent = list

local function dress(object: TextLabel | TextButton, order: number)
	object.LayoutOrder = order
	object.Size = UDim2.new(1, 0, 0, BUTTON_HEIGHT)
	object.BackgroundColor3 = Color3.fromRGB(24, 26, 34)
	object.TextColor3 = Color3.new(1, 1, 1)
	object.FontFace = Font.fromName("BuilderSans", Enum.FontWeight.Bold)
	object.TextSize = 20
	object.Parent = list
	local corner = Instance.new("UICorner")
	corner.CornerRadius = UDim.new(0, 10)
	corner.Parent = object
end

local coins = Instance.new("TextLabel")
dress(coins, 0)
coins.Text = Texts.loading

local messageUntil = 0

local function say(text: string)
	coins.Text = text
	messageUntil = os.clock() + MESSAGE_SECONDS
end

local buttons: { [string]: TextButton } = {}
for order, name in Config.order do
	local button = Instance.new("TextButton")
	dress(button, order)
	button.Text = Texts.names[name]
	button.Interactable = false
	buttons[name] = button
	local asking = false
	button.Activated:Connect(function()
		if asking then
			return
		end
		asking = true
		local ok, ran, bought, why = pcall(function()
			return Remotes.Buy:InvokeServer(name, 1)
		end)
		asking = false
		if not ok or not ran then
			say(Texts.refused["no answer"])
		elseif not bought then
			say(Texts.refused[why] or tostring(why))
		end
	end)
end

Remotes.View.OnClientEvent:Connect(function(view: Types.View)
	if os.clock() >= messageUntil then
		coins.Text = string.format(Texts.coins, Economy.short(view.coins), Economy.short(view.perSecond))
	end
	for name, button in buttons do
		local upgrade = Config.upgrades[name]
		local owned = view.owned[name] or 0
		local price = Economy.price(upgrade.base, upgrade.growth, owned)
		button.Interactable = true
		button.Text = `{Texts.names[name]} {owned}   {Economy.short(price)}`
		button.TextTransparency = if view.coins >= price then 0 else 0.5
	end
end)

gui.Parent = Players.LocalPlayer:WaitForChild("PlayerGui")
