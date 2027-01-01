--!strict
--[[
	The things of the way that move, on each screen by itself. They are the same for everybody because
	they follow the time of the server. A plate that vanishes goes only for who stood on it.

	The server never sees them move. A turning bar that hits the own character is reported to it, and
	all that this report can do is send the player back.
]]
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local TweenService = game:GetService("TweenService")
local Workspace = game:GetService("Workspace")

local Config = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Config"))

local WARN_TRANSPARENCY = 0.6 -- of a plate that is about to go
local GONE_TRANSPARENCY = 0.85

local Moving = {}

-- A platform that swings to both sides of its place.
type Slide = { parts: { BasePart }, places: { CFrame }, move: Vector3, seconds: number }
-- A bar that goes around its middle.
type Turn = { bar: BasePart, parts: { BasePart }, from: { CFrame }, axis: CFrame, speed: number }

local function partsOf(thing: Instance): { BasePart }
	local parts: { BasePart } = {}
	if thing:IsA("BasePart") then
		table.insert(parts, thing)
	end
	for _, child in thing:GetDescendants() do
		if child:IsA("BasePart") then
			table.insert(parts, child)
		end
	end
	return parts
end

local function number(thing: Instance, name: string, otherwise: number): number
	local value = thing:GetAttribute(name)
	return if type(value) == "number" then value else otherwise
end

local function slide(thing: Instance): Slide
	local parts = partsOf(thing)
	local places: { CFrame } = {}
	for index, part in parts do
		places[index] = part.CFrame
	end
	return {
		parts = parts,
		places = places,
		move = Vector3.new(number(thing, "MoveX", 0), number(thing, "MoveY", 0), number(thing, "MoveZ", 0)),
		seconds = number(thing, "Seconds", 4),
	}
end

local function turn(thing: Instance): Turn?
	local parts = partsOf(thing)
	local bar = parts[1]
	if not bar then
		return nil
	end
	local axis = CFrame.new(bar.CFrame.Position)
	local from: { CFrame } = {}
	for index, part in parts do
		from[index] = axis:Inverse() * part.CFrame
		part.CanCollide = false
		part.CanTouch = false -- the screen judges the hit, from the same numbers as it moves the bar
	end
	return { bar = bar, parts = parts, from = from, axis = axis, speed = number(thing, "Speed", 90) }
end

-- Goes a moment after somebody of this screen stands on it, and comes back.
local function vanishing(thing: Instance, player: Player)
	local parts = partsOf(thing)
	local seconds = number(thing, "Seconds", 1)
	local back = number(thing, "Back", 3)
	local busy = false
	local function stepped(hit: BasePart)
		local character = player.Character
		if busy or not character or not hit:IsDescendantOf(character) then
			return
		end
		busy = true
		local clear: { number } = {}
		local solid: { boolean } = {}
		for index, part in parts do
			clear[index], solid[index] = part.Transparency, part.CanCollide
			TweenService:Create(part, TweenInfo.new(seconds * 0.8), { Transparency = WARN_TRANSPARENCY }):Play()
		end
		task.delay(seconds, function()
			for _, part in parts do
				part.Transparency = GONE_TRANSPARENCY
				part.CanCollide = false
			end
			task.delay(back, function()
				for index, part in parts do
					part.Transparency, part.CanCollide = clear[index], solid[index]
				end
				busy = false
			end)
		end)
	end
	for _, part in parts do
		part.Touched:Connect(stepped)
	end
end

-- Whether the bar is where the player stands.
local function hits(bar: BasePart, position: Vector3): boolean
	local point = bar.CFrame:PointToObjectSpace(position)
	return math.abs(point.X) <= bar.Size.X / 2
		and math.abs(point.Y) <= Config.HIT_HEIGHT
		and math.abs(point.Z) <= Config.HIT_WIDTH
end

function Moving.start(map: Instance, player: Player, onHit: () -> ())
	local slides: { Slide } = {}
	local turns: { Turn } = {}
	for _, thing in map:GetDescendants() do
		if thing:HasTag("Mover") then
			table.insert(slides, slide(thing))
		elseif thing:HasTag("Spinner") then
			local made = turn(thing)
			if made then
				table.insert(turns, made)
			end
		elseif thing:HasTag("Vanish") then
			vanishing(thing, player)
		end
	end

	local reported = -math.huge
	RunService.Heartbeat:Connect(function()
		local now = Workspace:GetServerTimeNow()
		for _, one in slides do
			local around = now / one.seconds * 2 * math.pi
			local offset = one.move * math.sin(around)
			-- The velocity carries who stands on it.
			local velocity = one.move * (math.cos(around) * 2 * math.pi / one.seconds)
			for index, part in one.parts do
				part.CFrame = one.places[index] + offset
				part.AssemblyLinearVelocity = velocity
			end
		end
		local character = player.Character
		local root = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
		for _, one in turns do
			local angle = CFrame.Angles(0, math.rad((now * one.speed) % 360), 0)
			for index, part in one.parts do
				part.CFrame = one.axis * angle * one.from[index]
			end
			if root and os.clock() - reported >= Config.HIT_EVERY and hits(one.bar, root.CFrame.Position) then
				reported = os.clock()
				onHit()
			end
		end
	end)
end

return Moving
