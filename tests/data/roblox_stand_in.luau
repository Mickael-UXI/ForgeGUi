-- A few of Roblox's types, only good enough to run a generated screen outside of Roblox and to
-- look at what it made. Setting a property that is not listed here is an error on purpose.
local function vector(x, y) return setmetatable({ X = x, Y = y }, { __eq = function(a, b) return a.X == b.X and a.Y == b.Y end }) end
local UDim = { new = function(s, o) return { Scale = s or 0, Offset = o or 0 } end }
local UDim2 = {}
local udim2 = { __add = function(a, b) return UDim2.new(a.X.Scale + b.X.Scale, a.X.Offset + b.X.Offset, a.Y.Scale + b.Y.Scale, a.Y.Offset + b.Y.Offset) end }
function UDim2.new(a, b, c, d)
	if type(a) == "table" then return setmetatable({ X = a, Y = b }, udim2) end
	return setmetatable({ X = UDim.new(a, b), Y = UDim.new(c, d) }, udim2)
end
function UDim2.fromScale(x, y) return UDim2.new(x, 0, y, 0) end
function UDim2.fromOffset(x, y) return UDim2.new(0, x, 0, y) end
local Vector2 = { new = vector }
local Rect = { new = function(a, b, c, d) return { a, b, c, d } end }
local Color3 = {}
local color3 = {}
color3.__index = color3
function color3:Lerp(to, by) return Color3.new(self.R + (to.R - self.R) * by, self.G + (to.G - self.G) * by, self.B + (to.B - self.B) * by) end
function Color3.new(r, g, b) return setmetatable({ R = r or 0, G = g or 0, B = b or 0 }, color3) end
function Color3.fromHex(text)
	text = string.gsub(text, "#", "")
	assert(#text == 6 and tonumber(text, 16), "not a colour: " .. text)
	return Color3.new(tonumber(string.sub(text, 1, 2), 16) / 255, tonumber(string.sub(text, 3, 4), 16) / 255, tonumber(string.sub(text, 5, 6), 16) / 255)
end
local ColorSequenceKeypoint = { new = function(t, c) return { Time = t, Value = c } end }
local ColorSequence = { new = function(...) return { ... } end }
local Enum = setmetatable({}, { __index = function(_, group) return setmetatable({}, { __index = function(_, name) return group .. "." .. name end }) end })
local Font = { fromEnum = function(name) return name end }
local TweenInfo = { new = function(...) return { ... } end }

local function signal()
	local list = {}
	return {
		Connect = function(_, callback)
			table.insert(list, callback)
			return { Disconnect = function() table.remove(list, table.find(list, callback)) end }
		end,
		Fire = function(_, ...) for _, callback in table.clone(list) do callback(...) end end,
		Count = function() return #list end,
	}
end

local GUI = { "Name", "Parent", "Size", "Position", "AnchorPoint", "LayoutOrder", "BorderSizePixel", "BackgroundTransparency", "BackgroundColor3", "ZIndex", "Visible", "AutomaticSize", "Active", "Interactable" }
local TEXT = { "Text", "FontFace", "TextColor3", "TextScaled", "TextWrapped", "TextSize", "TextXAlignment" }
local KNOWN = {
	ScreenGui = { "Name", "Parent", "ResetOnSpawn", "ZIndexBehavior", "ScreenInsets", "Enabled" },
	Frame = GUI, ScrollingFrame = GUI, TextButton = GUI, TextLabel = GUI, TextBox = GUI, ImageLabel = GUI,
	UICorner = { "CornerRadius" }, UIStroke = { "Color", "Thickness", "ApplyStrokeMode" }, UIGradient = { "Rotation", "Color" },
	UIScale = { "Scale" }, UIPadding = { "PaddingLeft", "PaddingTop", "PaddingRight", "PaddingBottom" },
	UIListLayout = { "SortOrder", "FillDirection", "Padding", "HorizontalAlignment", "VerticalAlignment", "HorizontalFlex", "VerticalFlex" },
	UIGridLayout = { "SortOrder", "FillDirectionMaxCells", "CellPadding", "CellSize" }, UIFlexItem = { "FlexMode" },
	UITextSizeConstraint = { "MaxTextSize", "MinTextSize" },
}
local MORE = {
	ScrollingFrame = { "CanvasSize", "AutomaticCanvasSize", "ScrollingDirection", "ScrollBarThickness", "ScrollBarImageColor3" },
	TextButton = { "AutoButtonColor", table.unpack(TEXT) }, TextLabel = TEXT,
	TextBox = { "ClearTextOnFocus", "PlaceholderText", "PlaceholderColor3", table.unpack(TEXT) },
	ImageLabel = { "Image", "ScaleType", "SliceCenter", "SliceScale", "ImageColor3" },
}
local Instance = {}
function Instance.new(class)
	assert(KNOWN[class], "no class " .. class)
	local values, children, signals = { Visible = true, AbsoluteSize = vector(844, 390) }, {}, {}
	local object = {}
	local methods = {
		GetChildren = function() return table.clone(children) end,
		IsA = function(_, name) return name == class or (name == "GuiObject" and KNOWN[class] == GUI) end,
		Destroy = function(self) self.Parent = nil end,
		GetPropertyChangedSignal = function() signals.size = signals.size or signal() return signals.size end,
		_list = children,
	}
	return setmetatable(object, {
		__index = function(_, key)
			if key == "ClassName" then return class end
			if methods[key] then return methods[key] end
			if key == "Activated" or key == "MouseButton1Down" or key == "MouseButton1Up" or key == "MouseLeave" then
				signals[key] = signals[key] or signal()
				return signals[key]
			end
			return values[key]
		end,
		__newindex = function(self, key, value)
			assert(key == "Name" or key == "Parent" or table.find(KNOWN[class], key) or table.find(MORE[class] or {}, key), class .. " has no " .. key)
			if key == "Parent" then
				if values.Parent then table.remove(values.Parent._list, table.find(values.Parent._list, self)) end
				if value then table.insert(value._list, self) end
			end
			values[key] = value
		end,
	})
end
local game = { GetService = function(_, name)
	assert(name == "TweenService")
	return { Create = function(_, object, _, goal) return { Play = function() for key, value in goal do object[key] = value end end } end }
end }
local task = { spawn = function(callback, ...) callback(...) end }

local M = (function()
--[[SCREEN]]
end)()

local shown = Instance.new("ScreenGui")
local screen = M.create(shown)
local count, texts = 0, {}
local function look(object)
	count += 1
	if object.Text and object.Text ~= "" then table.insert(texts, object.Text) end
	for _, child in object:GetChildren() do look(child) end
end
look(screen.gui)
print("made", count)
for _, text in texts do print("text", text) end
for id, part in screen.parts do
	print("part", id, part.ClassName, part.Size.X.Scale, part.Size.X.Offset, part.Size.Y.Scale, part.Size.Y.Offset)
end
--[[TRY]]
screen.destroy()
assert(#shown:GetChildren() == 0, "something is left")
print("done")
