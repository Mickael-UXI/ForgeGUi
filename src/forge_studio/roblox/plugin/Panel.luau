--!strict
-- The small window of the plugin: the state, a button, and what arrived last.

local Link = require(script.Parent.Link)
local Texts = require(script.Parent.Texts)

local Panel = {}

export type Panel = {
	state: (state: Link.State) -> (),
	arrived: (title: string, problem: string?) -> (),
}

local PAD, GAP, ROW, MOST_ROWS = 14, 8, 20, 8
local TITLE_SIZE, TEXT_SIZE = 16, 14
local ACCENT = Color3.fromRGB(255, 122, 48)
local INK_ON_ACCENT = Color3.fromRGB(24, 14, 6)
local LIGHTS: { [Link.State]: Color3 } = {
	off = Color3.fromRGB(130, 130, 136),
	looking = Color3.fromRGB(255, 190, 70),
	on = Color3.fromRGB(80, 210, 120),
	blocked = Color3.fromRGB(240, 90, 80),
}

local function themed(property: Enum.StudioStyleGuideColor): Color3
	return (settings() :: any).Studio.Theme:GetColor(property)
end

function Panel.create(widget: DockWidgetPluginGui, press: () -> ()): Panel
	local page = Instance.new("Frame")
	page.Size = UDim2.fromScale(1, 1)
	page.BorderSizePixel = 0
	page.Parent = widget
	local pad = Instance.new("UIPadding")
	pad.PaddingTop = UDim.new(0, PAD)
	pad.PaddingBottom = UDim.new(0, PAD)
	pad.PaddingLeft = UDim.new(0, PAD)
	pad.PaddingRight = UDim.new(0, PAD)
	pad.Parent = page
	local list = Instance.new("UIListLayout")
	list.Padding = UDim.new(0, GAP)
	list.SortOrder = Enum.SortOrder.LayoutOrder
	list.Parent = page

	local order = 0
	local function text(size: number, font: Enum.Font): TextLabel
		order += 1
		local label = Instance.new("TextLabel")
		label.LayoutOrder = order
		label.BackgroundTransparency = 1
		label.Size = UDim2.fromScale(1, 0)
		label.AutomaticSize = Enum.AutomaticSize.Y
		label.Font = font
		label.TextSize = size
		label.TextWrapped = true
		label.TextXAlignment = Enum.TextXAlignment.Left
		label.Parent = page
		return label
	end

	local title = text(TITLE_SIZE, Enum.Font.SourceSansBold)
	local hint = text(TEXT_SIZE, Enum.Font.SourceSans)

	order += 1
	local button = Instance.new("TextButton")
	button.LayoutOrder = order
	button.Size = UDim2.new(1, 0, 0, 34)
	button.BorderSizePixel = 0
	button.BackgroundColor3 = ACCENT
	button.TextColor3 = INK_ON_ACCENT
	button.Font = Enum.Font.SourceSansBold
	button.TextSize = TITLE_SIZE
	button.Parent = page
	local corner = Instance.new("UICorner")
	corner.CornerRadius = UDim.new(0, 8)
	corner.Parent = button
	button.Activated:Connect(function()
		press()
	end)

	local rows: { TextLabel } = {}
	for _ = 1, MOST_ROWS do
		local row = text(TEXT_SIZE, Enum.Font.SourceSans)
		row.AutomaticSize = Enum.AutomaticSize.None
		row.Size = UDim2.new(1, 0, 0, ROW)
		row.TextWrapped = false
		row.TextTruncate = Enum.TextTruncate.AtEnd
		row.Text = ""
		table.insert(rows, row)
	end
	rows[1].Text = Texts.nothing

	local function paint()
		page.BackgroundColor3 = themed(Enum.StudioStyleGuideColor.MainBackground)
		title.TextColor3 = themed(Enum.StudioStyleGuideColor.MainText)
		hint.TextColor3 = themed(Enum.StudioStyleGuideColor.DimmedText)
		for _, row in rows do
			row.TextColor3 = themed(Enum.StudioStyleGuideColor.DimmedText)
		end
	end
	paint();
	(settings() :: any).Studio.ThemeChanged:Connect(paint)

	local function light(state: Link.State): string
		return `<font color="#{LIGHTS[state]:ToHex()}">●</font>`
	end
	title.RichText = true

	local seen: { string } = {}
	return {
		state = function(state: Link.State)
			title.Text = `{light(state)}  {(Texts :: any)[state]}`
			hint.Text = (Texts :: any)[`{state}Hint`]
			button.Text = if state == "off" then Texts.connect else Texts.disconnect
		end,
		arrived = function(what: string, problem: string?)
			table.insert(seen, 1, if problem then `{Texts.failed}: {what} ({problem})` else `{Texts.done}: {what}`)
			for index, row in rows do
				row.Text = seen[index] or ""
			end
			seen[MOST_ROWS + 1] = nil
		end,
	}
end

return Panel
