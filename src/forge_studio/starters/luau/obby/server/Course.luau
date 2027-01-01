--!strict
--[[
	What the map says about the way: where the checkpoints and the goal are, what kills and which panes
	do not hold. The turning bars are not here: each screen moves them and judges them itself.
]]
local Players = game:GetService("Players")

local Course = {}

export type Course = {
	total: number, -- checkpoints; the goal comes after the last one
	checkpoints: { Vector3 },
	goal: Vector3,
	bottom: number, -- who falls below this begins again at the checkpoint
}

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

-- `hurt` is called for the player whose character touches something that kills.
function Course.new(map: Instance, hurt: (player: Player) -> ()): Course
	local places = map:WaitForChild("Places")
	local checkpoints: { Vector3 } = {}
	while true do
		local mark = places:FindFirstChild("Checkpoint" .. #checkpoints + 1)
		if not mark then
			break
		end
		table.insert(checkpoints, (mark :: BasePart).CFrame.Position)
	end
	local goal = (places:WaitForChild("Goal") :: BasePart).CFrame.Position
	local pit = map:WaitForChild("Bounds"):WaitForChild("Fall") :: BasePart

	local function touched(hit: BasePart)
		local model = hit:FindFirstAncestorOfClass("Model")
		local player = model and Players:GetPlayerFromCharacter(model)
		if player then
			hurt(player)
		end
	end
	for _, thing in map:GetDescendants() do
		if thing:HasTag("Fake") then
			for _, part in partsOf(thing) do
				part.CanCollide = false
			end
		elseif thing:HasTag("Kill") and not thing:HasTag("Spinner") then
			for _, part in partsOf(thing) do
				part.Touched:Connect(touched)
			end
		end
	end

	return {
		total = #checkpoints,
		checkpoints = checkpoints,
		goal = goal,
		bottom = pit.CFrame.Position.Y + pit.Size.Y / 2,
	}
end

return Course
