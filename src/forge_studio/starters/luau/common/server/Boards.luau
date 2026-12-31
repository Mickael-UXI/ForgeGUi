--!strict
--[[
	The boards of the square: the best of this server, written on the part "List" of each model that
	has the tag "Leaderboard". Board1 and Board2 in the order of their names.
]]
local ROWS = 6

export type Row = { name: string, value: number, text: string }
export type Board = {
	write: (rows: { Row }) -> (),
	title: (words: string) -> (),
}

local Boards = {}

local function label(parent: Instance, order: number): TextLabel
	local text = Instance.new("TextLabel")
	text.Name = "Row" .. order
	text.Size = UDim2.new(1, 0, 1 / ROWS, 0)
	text.LayoutOrder = order
	text.BackgroundTransparency = 1
	text.Font = Enum.Font.FredokaOne
	text.TextColor3 = Color3.fromRGB(255, 255, 255)
	text.TextStrokeColor3 = Color3.fromRGB(30, 20, 60)
	text.TextStrokeTransparency = 0
	text.TextScaled = true
	text.Text = ""
	text.Parent = parent
	return text
end

local function board(model: Instance): Board?
	local list = model:FindFirstChild("List")
	if not list then
		return nil
	end
	-- The map draws empty rows on the list; the real ones take their place.
	for _, child in model:GetChildren() do
		if child.Name == "Row" then
			child:Destroy()
		end
	end
	local surface = Instance.new("SurfaceGui")
	surface.Face = Enum.NormalId.Front
	surface.SizingMode = Enum.SurfaceGuiSizingMode.PixelsPerStud
	surface.PixelsPerStud = 40
	surface.Parent = list
	local layout = Instance.new("UIListLayout")
	layout.SortOrder = Enum.SortOrder.LayoutOrder
	layout.Parent = surface
	local rows: { TextLabel } = {}
	for order = 1, ROWS do
		rows[order] = label(surface, order)
	end
	return {
		write = function(found: { Row })
			table.sort(found, function(a: Row, b: Row)
				return if a.value == b.value then a.name < b.name else a.value > b.value
			end)
			for order, text in rows do
				local row = found[order]
				text.Text = if row then `{order}. {row.name}  {row.text}` else ""
			end
		end,
		title = function(words: string)
			local sign = model:FindFirstChild("Board")
			local text = sign and sign:FindFirstChildWhichIsA("TextLabel", true)
			if text then
				(text :: TextLabel).Text = words
			end
		end,
	}
end

function Boards.new(square: Instance): { Board }
	local models: { Instance } = {}
	for _, model in square:GetChildren() do
		if model:HasTag("Leaderboard") then
			table.insert(models, model)
		end
	end
	table.sort(models, function(a: Instance, b: Instance)
		return a.Name < b.Name
	end)
	local made: { Board } = {}
	for _, model in models do
		local one = board(model)
		if one then
			table.insert(made, one)
		end
	end
	return made
end

return Boards
