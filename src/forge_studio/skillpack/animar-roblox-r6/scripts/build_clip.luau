--!strict
-- Roblox Studio Command Bar: select an R6 rig, paste, press Enter.

type Pose6 = { rx: number?, ry: number?, rz: number?, x: number?, y: number?, z: number? }
type Key = {
	t: number,
	ease: { string }?,
	marker: { name: string, value: string? }?,
	joints: { [string]: Pose6 },
}
type Clip = { name: string, loop: boolean, priority: string, keys: { Key } }

local CLIP: Clip = {
	name = "R6_Wave_Right",
	loop = false,
	priority = "Action",
	keys = {
		{ t = 0.00, ease = { "CubicV2", "InOut" }, joints = { rightArm = {} } },
		{ t = 0.15, ease = { "CubicV2", "InOut" }, joints = { rightArm = { rx = -10, rz = -5 } } },
		{ t = 0.40, ease = { "CubicV2", "InOut" }, joints = { rightArm = { rz = 165 } } },
		{ t = 0.55, ease = { "CubicV2", "InOut" }, joints = { rightArm = { rz = 135 } } },
		{ t = 0.70, ease = { "CubicV2", "InOut" }, joints = { rightArm = { rz = 165 } } },
		{ t = 0.85, ease = { "CubicV2", "InOut" }, joints = { rightArm = { rz = 135 } } },
		{ t = 1.20, joints = { rightArm = {} } },
	},
}

local LIMBS = {
	{ key = "head", part = "Head", motor = "Neck" },
	{ key = "rightArm", part = "Right Arm", motor = "Right Shoulder" },
	{ key = "leftArm", part = "Left Arm", motor = "Left Shoulder" },
	{ key = "rightLeg", part = "Right Leg", motor = "Right Hip" },
	{ key = "leftLeg", part = "Left Leg", motor = "Left Hip" },
}

local selected = game:GetService("Selection"):Get()[1]
assert(selected and selected:IsA("Model"), "Select the R6 rig model in the Explorer first")
local rig = selected :: Model
local humanoid = rig:FindFirstChildOfClass("Humanoid")
assert(humanoid and humanoid.RigType == Enum.HumanoidRigType.R6, "The selected model is not an R6 rig")
local root = rig:FindFirstChild("HumanoidRootPart")
local torso = rig:FindFirstChild("Torso")
assert(root and torso, "HumanoidRootPart or Torso is missing")

local function findMotor(parent: Instance, name: string): Motor6D
	local motor = parent:FindFirstChild(name)
	assert(motor and motor:IsA("Motor6D"), "Missing Motor6D: " .. name)
	return motor :: Motor6D
end

local motors: { [string]: Motor6D } = { torso = findMotor(root :: Instance, "RootJoint") }
for _, limb in LIMBS do
	motors[limb.key] = findMotor(torso :: Instance, limb.motor)
end

local function toJointSpace(motor: Motor6D, pose: Pose6): CFrame
	local basis = motor.C0.Rotation
	local desired = CFrame.new(pose.x or 0, pose.y or 0, pose.z or 0)
		* CFrame.Angles(math.rad(pose.rx or 0), math.rad(pose.ry or 0), math.rad(pose.rz or 0))
	return basis:Inverse() * desired * basis
end

local function validate(clip: Clip)
	assert(#clip.keys >= 2, "A clip needs at least two keys")
	assert(clip.keys[1].t == 0, "The first key must be at t = 0")
	local used: { [string]: boolean } = {}
	for index, key in clip.keys do
		assert(index == 1 or key.t > clip.keys[index - 1].t, "Key times must increase")
		for joint in key.joints do
			assert(motors[joint], "Unknown joint: " .. joint)
			used[joint] = true
		end
	end
	local first, last = clip.keys[1], clip.keys[#clip.keys]
	for joint in used do
		local a, b = first.joints[joint], last.joints[joint]
		assert(a and b, joint .. " needs a pose in both the first and last key")
		if clip.loop then
			for _, field in { "rx", "ry", "rz", "x", "y", "z" } do
				local start = (a :: any)[field] or 0
				local finish = (b :: any)[field] or 0
				assert(start == finish, `Loop seam mismatch: {joint}.{field}`)
			end
		end
	end
end

local function makePose(name: string, key: Key, joint: string): Pose
	local pose = Instance.new("Pose")
	pose.Name = name
	local data = key.joints[joint]
	if data then
		pose.CFrame = toJointSpace(motors[joint], data)
		pose.Weight = 1
		local ease = key.ease or { "Linear", "InOut" }
		pose.EasingStyle = (Enum.PoseEasingStyle :: any)[ease[1]]
		pose.EasingDirection = (Enum.PoseEasingDirection :: any)[ease[2]]
	else
		-- Weight 0 keeps the hierarchy without overriding lower-priority tracks.
		pose.Weight = 0
	end
	return pose
end

validate(CLIP)

local sequence = Instance.new("KeyframeSequence")
sequence.Name = CLIP.name
sequence.Loop = CLIP.loop
sequence.Priority = (Enum.AnimationPriority :: any)[CLIP.priority]

for _, key in CLIP.keys do
	local keyframe = Instance.new("Keyframe")
	keyframe.Time = key.t

	local rootPose = Instance.new("Pose")
	rootPose.Name = "HumanoidRootPart"
	rootPose.Weight = 0

	local torsoPose = makePose("Torso", key, "torso")
	for _, limb in LIMBS do
		if key.joints[limb.key] then
			torsoPose:AddSubPose(makePose(limb.part, key, limb.key))
		end
	end
	rootPose:AddSubPose(torsoPose)
	keyframe:AddPose(rootPose)

	if key.marker then
		local marker = Instance.new("KeyframeMarker")
		marker.Name = key.marker.name
		marker.Value = key.marker.value or ""
		keyframe:AddMarker(marker)
	end
	sequence:AddKeyframe(keyframe)
end

local saves = rig:FindFirstChild("AnimSaves")
if not saves then
	saves = Instance.new("Model")
	saves.Name = "AnimSaves"
	saves.Parent = rig
end
local previous = saves:FindFirstChild(CLIP.name)
if previous then
	previous.Name = CLIP.name .. "_backup_" .. os.time()
end
sequence.Parent = saves

game:GetService("ChangeHistoryService"):SetWaypoint("Build " .. CLIP.name)
print(`Created {CLIP.name}: {#CLIP.keys} keys, {CLIP.keys[#CLIP.keys].t}s in {sequence:GetFullName()}`)
