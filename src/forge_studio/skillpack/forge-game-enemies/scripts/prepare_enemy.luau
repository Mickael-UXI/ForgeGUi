--!strict
--[[
	Makes an enemy out of an imported model: gives it a root part, a Humanoid with an Animator, joints and an
	empty folder for its clips, and puts it into ServerStorage.Enemies.

	In Roblox Studio: import the file (Import 3D, Rig Type Custom if it has a skeleton), let it look to the
	front (-Z), give it the name from EnemyConfig, select it, paste all of this into the Command Bar (Ctrl+9)
	and press Run. The bar has to take more than one line: File, Beta Features, Multi-line Command Bar.
	Ctrl+Z takes it back.
]]
local ServerStorage = game:GetService("ServerStorage")

local WIDTH_SHARE = 0.6 -- of the body, so that arms and tails do not get stuck in doors
local HEIGHT_SHARE = 0.4
local NARROWEST, WIDEST, TALLEST = 1, 8, 6

local function prepare(model: Model): string
	local parts: { BasePart } = {}
	local joints: { Motor6D } = {}
	for _, object in model:GetDescendants() do
		if object:IsA("BasePart") then
			table.insert(parts, object)
		elseif object:IsA("Motor6D") then
			table.insert(joints, object)
		end
	end
	-- A limb that a joint moves must not be welded: it would stand still.
	local function moves(part: BasePart): boolean
		for _, joint in joints do
			if joint.Part1 == part then
				return true
			end
		end
		return false
	end
	if #parts == 0 then
		return `{model.Name}: it has no parts`
	elseif model:FindFirstChildOfClass("Humanoid") then
		return `{model.Name}: it has a Humanoid already, nothing was changed`
	end

	local middle, size = model:GetBoundingBox()
	local root = Instance.new("Part")
	root.Name = "HumanoidRootPart"
	root.Transparency = 1
	root.CastShadow = false
	root.CanQuery = false
	local width = math.clamp(math.min(size.X, size.Z) * WIDTH_SHARE, NARROWEST, WIDEST)
	root.Size = Vector3.new(width, math.clamp(size.Y * HEIGHT_SHARE, NARROWEST, TALLEST), width)
	root.CFrame = CFrame.new(middle.Position)

	-- Everything hangs on the root. Only the root touches the world, or the body would push itself.
	for _, part in parts do
		part.Anchored = false
		part.CanCollide = false
		part.CanTouch = false
		part.Massless = true
		if not moves(part) then
			local weld = Instance.new("WeldConstraint")
			weld.Part0 = root
			weld.Part1 = part
			weld.Parent = part
		end
	end
	root.Parent = model
	model.PrimaryPart = root

	local controller = model:FindFirstChildOfClass("AnimationController")
	if controller then -- the Humanoid takes its place
		controller:Destroy()
	end
	local humanoid = Instance.new("Humanoid")
	humanoid.RigType = Enum.HumanoidRigType.R15 -- its HipHeight counts from the ground
	humanoid.HipHeight = math.max(size.Y / 2 - root.Size.Y / 2, 0)
	humanoid.RequiresNeck = false
	humanoid.BreakJointsOnDeath = false
	humanoid.DisplayDistanceType = Enum.HumanoidDisplayDistanceType.None
	humanoid.Parent = model
	Instance.new("Animator").Parent = humanoid
	if not model:FindFirstChild("Clips") then
		local clips = Instance.new("Folder")
		clips.Name = "Clips"
		clips.Parent = model
	end

	local home = ServerStorage:FindFirstChild("Enemies")
	if not home then
		local made = Instance.new("Folder")
		made.Name = "Enemies"
		made.Parent = ServerStorage
		home = made
	end
	model.Parent = home
	return `{model.Name}: ready in ServerStorage.Enemies, {math.floor(size.Y * 10) / 10} studs high. `
		.. "Put its Animations into the folder Clips: Idle, Walk, WindUp, Strike, Defeated"
end

local selected = 0
for _, object in game:GetService("Selection"):Get() do
	if object:IsA("Model") then
		selected += 1
		print(prepare(object))
	end
end
if selected == 0 then
	print("Select the imported model in the Explorer first")
else
	game:GetService("ChangeHistoryService"):SetWaypoint("Prepare enemy")
end
