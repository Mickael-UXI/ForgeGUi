--!strict
-- The pieces of the screens: one look for all of them, big enough for a thumb on a phone.
local TweenService = game:GetService("TweenService")

local Ui = {}

Ui.INK = Color3.fromRGB(34, 20, 58)
Ui.PANEL = Color3.fromRGB(62, 40, 108)
Ui.PAPER = Color3.fromRGB(255, 250, 235)
Ui.GREEN = Color3.fromRGB(58, 184, 82)
Ui.RED = Color3.fromRGB(228, 78, 92)
Ui.BLUE = Color3.fromRGB(56, 136, 240)
Ui.YELLOW = Color3.fromRGB(255, 196, 40)
Ui.GRAY = Color3.fromRGB(128, 124, 150)

-- Roblox's own buttons are at the top left, above this.
Ui.TOP = 64

local FONT = Enum.Font.FredokaOne
local BUTTON_HEIGHT = 52 -- a thumb needs 44 at least
local CLOSE_SIZE = 48
local TOAST_SECONDS = 2.8
local TOAST_TOP = 170 -- below what stands at the top left

export type Panel = {
	root: Frame,
	body: ScrollingFrame,
	open: () -> (),
	close: () -> (),
	isOpen: () -> boolean,
}

local function round(object: Instance, radius: number)
	local corner = Instance.new("UICorner")
	corner.CornerRadius = UDim.new(0, radius)
	corner.Parent = object
end

local function outline(object: Instance, thickness: number, color: Color3)
	local stroke = Instance.new("UIStroke")
	stroke.Thickness = thickness
	stroke.Color = color
	stroke.ApplyStrokeMode = Enum.ApplyStrokeMode.Border
	stroke.Parent = object
end

local function pad(object: Instance, pixels: number)
	local padding = Instance.new("UIPadding")
	padding.PaddingTop = UDim.new(0, pixels)
	padding.PaddingBottom = UDim.new(0, pixels)
	padding.PaddingLeft = UDim.new(0, pixels)
	padding.PaddingRight = UDim.new(0, pixels)
	padding.Parent = object
end

function Ui.screen(parent: Instance, name: string, order: number?): ScreenGui
	local screen = Instance.new("ScreenGui")
	screen.Name = name
	screen.ResetOnSpawn = false
	screen.ScreenInsets = Enum.ScreenInsets.DeviceSafeInsets
	screen.ZIndexBehavior = Enum.ZIndexBehavior.Sibling
	screen.DisplayOrder = order or 0
	screen.Parent = parent
	return screen
end

function Ui.frame(parent: Instance, size: UDim2, color: Color3?): Frame
	local frame = Instance.new("Frame")
	frame.Size = size
	frame.BorderSizePixel = 0
	if color then
		frame.BackgroundColor3 = color
		round(frame, 16)
		outline(frame, 3, Ui.INK)
	else
		frame.BackgroundTransparency = 1
	end
	frame.Parent = parent
	return frame
end

function Ui.list(parent: Instance, gap: number, direction: Enum.FillDirection?): UIListLayout
	local list = Instance.new("UIListLayout")
	list.Padding = UDim.new(0, gap)
	list.FillDirection = direction or Enum.FillDirection.Vertical
	list.SortOrder = Enum.SortOrder.LayoutOrder
	list.Parent = parent
	return list
end

function Ui.label(parent: Instance, text: string, size: UDim2): TextLabel
	local label = Instance.new("TextLabel")
	label.BackgroundTransparency = 1
	label.Size = size
	label.Font = FONT
	label.Text = text
	label.TextColor3 = Ui.PAPER
	label.TextScaled = true
	label.TextStrokeColor3 = Ui.INK
	label.TextStrokeTransparency = 0
	label.TextWrapped = true
	label.Parent = parent
	return label
end

function Ui.button(parent: Instance, text: string, color: Color3, pressed: () -> ()): TextButton
	local button = Instance.new("TextButton")
	button.Size = UDim2.new(1, 0, 0, BUTTON_HEIGHT)
	button.BackgroundColor3 = color
	button.BorderSizePixel = 0
	button.Font = FONT
	button.Text = text
	button.TextColor3 = Ui.PAPER
	button.TextScaled = true
	button.TextStrokeColor3 = Ui.INK
	button.TextStrokeTransparency = 0.2
	round(button, 14)
	outline(button, 3, Ui.INK)
	pad(button, 8)
	local scale = Instance.new("UIScale")
	scale.Parent = button
	local back = TweenInfo.new(0.25, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
	button.Activated:Connect(function()
		scale.Scale = 0.9
		TweenService:Create(scale, back, { Scale = 1 }):Play()
		pressed()
	end)
	button.Parent = parent
	return button
end

-- A window over the game with a title, a cross and a list that scrolls when it is long.
function Ui.panel(screen: ScreenGui, title: string): Panel
	local shade = Instance.new("Frame")
	shade.Size = UDim2.fromScale(1, 1)
	shade.BackgroundColor3 = Color3.new(0, 0, 0)
	shade.BackgroundTransparency = 0.45
	shade.BorderSizePixel = 0
	shade.Active = true -- a tap beside the window does not reach the game
	shade.Visible = false
	shade.ZIndex = 5
	shade.Parent = screen

	local window = Ui.frame(shade, UDim2.fromScale(0.92, 0.84), Ui.PANEL)
	window.AnchorPoint = Vector2.new(0.5, 0.5)
	window.Position = UDim2.fromScale(0.5, 0.5)
	local limit = Instance.new("UISizeConstraint")
	limit.MaxSize = Vector2.new(440, 520)
	limit.Parent = window
	local scale = Instance.new("UIScale")
	scale.Parent = window

	local head = Ui.label(window, title, UDim2.new(1, -(CLOSE_SIZE * 2 + 24), 0, 40))
	head.Position = UDim2.new(0, CLOSE_SIZE + 12, 0, 12)
	head.TextColor3 = Ui.YELLOW

	local body = Instance.new("ScrollingFrame")
	body.Position = UDim2.new(0, 14, 0, 68)
	body.Size = UDim2.new(1, -28, 1, -80)
	body.BackgroundTransparency = 1
	body.BorderSizePixel = 0
	body.ScrollBarThickness = 6
	body.CanvasSize = UDim2.new()
	body.AutomaticCanvasSize = Enum.AutomaticSize.Y
	body.Parent = window
	Ui.list(body, 10)

	local panel = {} :: Panel
	panel.root = shade
	panel.body = body
	function panel.open()
		shade.Visible = true
		scale.Scale = 0.85
		TweenService:Create(scale, TweenInfo.new(0.22, Enum.EasingStyle.Back), { Scale = 1 }):Play()
	end
	function panel.close()
		shade.Visible = false
	end
	function panel.isOpen(): boolean
		return shade.Visible
	end

	local cross = Ui.button(window, "X", Ui.RED, panel.close)
	cross.Size = UDim2.fromOffset(CLOSE_SIZE, CLOSE_SIZE)
	cross.AnchorPoint = Vector2.new(1, 0)
	cross.Position = UDim2.new(1, -10, 0, 8)
	return panel
end

-- A small window that asks or tells and closes itself with the answer.
function Ui.ask(screen: ScreenGui, title: string, words: string, yes: string, no: string?, done: (() -> ())?)
	local panel = Ui.panel(screen, title)
	local function finish(accepted: boolean)
		panel.root:Destroy()
		if accepted and done then
			done()
		end
	end
	local text = Ui.label(panel.body, words, UDim2.new(1, 0, 0, 110))
	text.LayoutOrder = 1
	local accept = Ui.button(panel.body, yes, Ui.GREEN, function()
		finish(true)
	end)
	accept.LayoutOrder = 2
	if no then
		local refuse = Ui.button(panel.body, no, Ui.RED, function()
			finish(false)
		end)
		refuse.LayoutOrder = 3
	end
	panel.open()
end

-- Words that come and go at the top of the screen.
function Ui.toast(screen: ScreenGui, words: string)
	local holder = screen:FindFirstChild("Toasts") :: Frame?
	if not holder then
		local made = Ui.frame(screen, UDim2.new(0.9, 0, 0.3, 0))
		made.Name = "Toasts"
		made.AnchorPoint = Vector2.new(0.5, 0)
		made.Position = UDim2.new(0.5, 0, 0, TOAST_TOP)
		made.ZIndex = 4
		Ui.list(made, 6)
		local limit = Instance.new("UISizeConstraint")
		limit.MaxSize = Vector2.new(420, 260)
		limit.Parent = made
		holder = made
	end
	local label = Ui.label(holder :: Frame, words, UDim2.new(1, 0, 0, 40))
	label.BackgroundColor3 = Ui.INK
	label.BackgroundTransparency = 0.25
	round(label, 12)
	pad(label, 6)
	task.delay(TOAST_SECONDS, function()
		label:Destroy()
	end)
end

return Ui
