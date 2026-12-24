--!strict
-- Turns what arrives as JSON into values of Roblox. A value is either marked with its type,
-- as in { t = "Vector3", v = { 1, 2, 3 } }, or plain, and then the property says what it wants.

local Values = {}

type Parts = { any }

local FULL_TURN = 12 -- numbers of a CFrame with its rotation

local function rows(parts: Parts): { Parts }
	return parts :: any
end

local MAKERS: { [string]: (parts: Parts) -> unknown } = {
	Vector3 = function(v)
		return Vector3.new(v[1], v[2], v[3])
	end,
	Vector2 = function(v)
		return Vector2.new(v[1], v[2])
	end,
	Color3 = function(v)
		return Color3.fromRGB(v[1], v[2], v[3])
	end,
	CFrame = function(v)
		if #v == FULL_TURN then
			return CFrame.new(v[1], v[2], v[3], v[4], v[5], v[6], v[7], v[8], v[9], v[10], v[11], v[12])
		end
		local place = CFrame.new(v[1], v[2], v[3])
		if #v == 6 then -- a position and three angles in degrees
			return place * CFrame.fromOrientation(math.rad(v[4]), math.rad(v[5]), math.rad(v[6]))
		end
		return place
	end,
	UDim = function(v)
		return UDim.new(v[1], v[2])
	end,
	UDim2 = function(v)
		return UDim2.new(v[1], v[2], v[3], v[4])
	end,
	Enum = function(v)
		return (Enum :: any)[v[1]][v[2]]
	end,
	NumberRange = function(v)
		return NumberRange.new(v[1], v[2] or v[1])
	end,
	NumberSequence = function(v)
		local points = {}
		for _, one in rows(v) do
			table.insert(points, NumberSequenceKeypoint.new(one[1], one[2], one[3] or 0))
		end
		return NumberSequence.new(points)
	end,
	ColorSequence = function(v)
		local points = {}
		for _, one in rows(v) do
			table.insert(points, ColorSequenceKeypoint.new(one[1], Color3.fromRGB(one[2], one[3], one[4])))
		end
		return ColorSequence.new(points)
	end,
	Double = function(v)
		return v[1]
	end,
	Rect = function(v)
		return Rect.new(v[1], v[2], v[3], v[4])
	end,
}

function Values.isRef(value: any): boolean
	return type(value) == "table" and value.t == "Ref"
end

-- A value for a property whose present value is `now`.
function Values.read(value: any, now: any): unknown
	if type(value) == "table" and type(value.t) == "string" then
		local make = MAKERS[value.t]
		if not make then
			error(`there is no value of the type {value.t}`)
		end
		return make(value.v)
	end
	local wanted = typeof(now)
	if type(value) == "table" and MAKERS[wanted] then
		return MAKERS[wanted](value)
	elseif type(value) == "string" and wanted == "Color3" then
		return Color3.fromHex(value)
	elseif type(value) == "string" and wanted == "BrickColor" then
		return (BrickColor.new :: (name: string) -> BrickColor)(value)
	elseif type(value) == "string" and wanted == "EnumItem" then
		local name = string.match(value, "([^%.]+)$") or value -- "Enum.Material.Neon" as well as "Neon"
		return (now.EnumType :: any)[name]
	elseif type(value) == "number" and wanted == "UDim" then
		return UDim.new(0, value)
	elseif type(value) == "number" and wanted == "NumberRange" then
		return NumberRange.new(value)
	elseif type(value) == "number" and wanted == "NumberSequence" then
		return NumberSequence.new(value)
	elseif type(value) == "string" and wanted == "ColorSequence" then
		return ColorSequence.new(Color3.fromHex(value))
	end
	return value
end

return Values
