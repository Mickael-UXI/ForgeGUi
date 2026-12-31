--!strict
--[[
	The balls that fall from the droppers and ride to the till, and the new machines that pop up. Only
	to look at: the money comes from the server.
]]
local TweenService = game:GetService("TweenService")
local Workspace = game:GetService("Workspace")

local Drops = {}

local EVERY = 0.8 -- seconds between two balls of a dropper
local FALL = 0.35
local RIDE = 2.4
local SIZE = 1.6
local COLORS = { Color3.fromRGB(255, 200, 40), Color3.fromRGB(255, 120, 200), Color3.fromRGB(80, 220, 255) }
local POP_DEPTH = 4

local pool: { Part } = {}

local function ball(folder: Instance): Part
	local part = table.remove(pool)
	if not part then
		local made = Instance.new("Part")
		made.Name = "Drop"
		made.Shape = Enum.PartType.Ball
		made.Size = Vector3.new(SIZE, SIZE, SIZE)
		made.Material = Enum.Material.Neon
		made.Anchored = true
		made.CanCollide = false
		made.CanTouch = false
		made.CanQuery = false
		made.CastShadow = false
		part = made
	end
	local found = part :: Part
	found.Color = COLORS[math.random(#COLORS)]
	found.Parent = folder
	return found
end

local function ride(folder: Instance, nozzle: BasePart, belt: BasePart, till: BasePart)
	local axis = belt.CFrame.LookVector
	local centre = belt.CFrame.Position
	if (till.CFrame.Position - centre):Dot(axis) < 0 then
		axis = -axis
	end
	local half = belt.Size.Z / 2
	local from = nozzle.CFrame.Position
	local under = math.clamp((from - centre):Dot(axis), -half, half)
	local height = Vector3.new(0, belt.Size.Y / 2 + SIZE / 2, 0)
	local part = ball(folder)
	part.CFrame = CFrame.new(from)
	local fall = TweenInfo.new(FALL, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
	TweenService:Create(part, fall, { CFrame = CFrame.new(centre + axis * under + height) }):Play()
	task.delay(FALL, function()
		local along = TweenInfo.new(RIDE, Enum.EasingStyle.Linear)
		TweenService:Create(part, along, { CFrame = CFrame.new(centre + axis * half + height) }):Play()
		task.delay(RIDE, function()
			part.Parent = nil
			table.insert(pool, part)
		end)
	end)
end

local function dropFrom(folder: Instance, plot: Instance)
	local beltModel = plot:FindFirstChild("Belt")
	local belt = beltModel and beltModel:FindFirstChild("Carpet")
	local tillModel = plot:FindFirstChild("Till")
	local till = tillModel and tillModel:FindFirstChild("Till")
	if not belt or not till then
		return
	end
	for _, machine in plot:GetChildren() do
		if machine:GetAttribute("Kind") == "Dropper" then
			local nozzle = machine:FindFirstChild("Nozzle")
			if nozzle then
				ride(folder, nozzle :: BasePart, belt :: BasePart, till :: BasePart)
			end
		end
	end
end

-- Keeps the balls coming on every plot of the map.
function Drops.start(map: Instance)
	local folder = Instance.new("Folder")
	folder.Name = "Drops"
	folder.Parent = Workspace
	local plots = map:WaitForChild("Plots")
	task.spawn(function()
		while true do
			for _, plot in plots:GetChildren() do
				dropFrom(folder, plot)
			end
			task.wait(EVERY)
		end
	end)
end

-- Lets a new machine rise out of the floor.
function Drops.pop(model: Instance)
	local info = TweenInfo.new(0.5, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
	for _, part in model:GetDescendants() do
		if part:IsA("BasePart") then
			local base = part :: BasePart
			local home = base.CFrame
			base.CFrame = home - Vector3.new(0, POP_DEPTH, 0)
			TweenService:Create(base, info, { CFrame = home }):Play()
		end
	end
end

return Drops
