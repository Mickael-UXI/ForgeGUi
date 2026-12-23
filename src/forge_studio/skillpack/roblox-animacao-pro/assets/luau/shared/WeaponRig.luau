--!strict
-- Mounts a weapon as two copies: one resting in its sheath, one in the hand. The clips put both in the
-- same place at the "Grab" and "Store" markers, so switching visibility there cannot be noticed.
-- No joint is re-parented, which avoids the one-frame jump and replication races of Part0 swaps.
local Storage = require(script.Parent.Storage)

local GRIP_ROTATION = CFrame.Angles(-math.pi / 2, 0, 0) -- weapon +Y = blade, -Z = edge or barrel
local PALM = Vector3.new(0, -0.15, 0)
local CLASSIC_SIZE: { [string]: Vector3 } = {
	RightHand = Vector3.new(1, 0.3, 1),
	LowerTorso = Vector3.new(2, 0.4, 1),
	UpperTorso = Vector3.new(2, 1.6, 1),
}

export type Rig = {
	joint: Motor6D,
	held: Model,
	stored: Model,
	setDrawn: (drawn: boolean) -> (),
	isDrawn: () -> boolean,
	destroy: () -> (),
}

local WeaponRig = {}

local function scaled(part: BasePart, offset: Vector3): Vector3
	local classic = CLASSIC_SIZE[part.Name]
	return if classic then offset * part.Size / classic else offset
end

local function parts(model: Model): { BasePart }
	local list = {}
	for _, item in model:GetDescendants() do
		if item:IsA("BasePart") then
			table.insert(list, item)
		end
	end
	return list
end

local function prepare(template: Model, name: string, parent: Instance): (Model, BasePart)
	local model = template:Clone()
	model.Name = name
	local root = model.PrimaryPart
	assert(root, `{template:GetFullName()} needs a PrimaryPart`)
	for _, part in parts(model) do
		part.Anchored, part.CanCollide, part.CanTouch, part.CanQuery, part.Massless = false, false, false, false, true
		if part ~= root then
			local weld = Instance.new("WeldConstraint")
			weld.Part0, weld.Part1 = root, part
			weld.Parent = part
		end
	end
	root.Name = template.Name -- the animation looks the part up by this name
	model.Parent = parent
	return model, root
end

-- A trail along the blade when the model brings none: from just above the guard to the tip.
local function addTrail(root: BasePart, color: Color3)
	local grip = root.PivotOffset.Position
	local function point(y: number): Attachment
		local attachment = Instance.new("Attachment")
		attachment.Position = Vector3.new(grip.X, y, grip.Z)
		attachment.Parent = root
		return attachment
	end
	local trail = Instance.new("Trail")
	trail.Name = "SwingTrail"
	trail.Attachment0, trail.Attachment1 = point(root.Size.Y / 2), point(grip.Y + (root.Size.Y / 2 - grip.Y) * 0.45)
	trail.Lifetime, trail.MinLength = 0.11, 0.05
	trail.Color = ColorSequence.new(Color3.new(1, 1, 1), color)
	trail.Transparency = NumberSequence.new(0.25, 1)
	trail.LightEmission, trail.LightInfluence, trail.FaceCamera = 0.9, 0, false
	trail.Enabled = false
	trail.Parent = root
end

local function show(model: Model, visible: boolean)
	for _, item in model:GetDescendants() do
		if item:IsA("BasePart") then
			item.LocalTransparencyModifier = if visible then 0 else 1
		elseif item:IsA("Trail") or item:IsA("ParticleEmitter") or item:IsA("Light") then
			(item :: any).Enabled = visible and item:GetAttribute("AlwaysOn") == true
		end
	end
end

-- `weapon` and `sheath` are Models whose PrimaryPart pivot sits at the centre of the grip.
function WeaponRig.mount(character: Model, weapon: Model, sheath: Model?, slotName: string, trail: Color3?): Rig
	local slot = Storage[slotName]
	assert(slot, `unknown storage slot {slotName}`)
	local hand = character:WaitForChild("RightHand") :: BasePart
	local body = character:WaitForChild(slot.part) :: BasePart
	local folder = Instance.new("Folder")
	folder.Name = "WeaponRig"
	folder.Parent = character

	local held, heldRoot = prepare(weapon, "Held", folder)
	if trail and not held:FindFirstChildWhichIsA("Trail", true) then
		addTrail(heldRoot, trail)
	end
	local joint = Instance.new("Motor6D")
	joint.Name = "Grip"
	joint.Part0, joint.Part1 = hand, heldRoot
	joint.C0 = CFrame.new(scaled(hand, PALM)) * GRIP_ROTATION
	joint.C1 = heldRoot.PivotOffset
	joint.Parent = hand

	local up = slot.blade.Unit
	local back = -(slot.edge - up * up:Dot(slot.edge)).Unit
	local rest = CFrame.fromMatrix(scaled(body, slot.position), up:Cross(back), up, back)
	local function attach(template: Model, name: string): Model
		local model, root = prepare(template, name, folder)
		local weld = Instance.new("Weld")
		weld.Part0, weld.Part1 = body, root
		weld.C0, weld.C1 = rest, root.PivotOffset
		weld.Parent = root
		return model
	end
	local stored = attach(weapon, "Stored")
	if sheath then
		attach(sheath, "Sheath")
	end

	local drawn = false
	local function setDrawn(value: boolean)
		drawn = value
		show(held, value)
		show(stored, not value)
	end
	setDrawn(false)
	return {
		joint = joint,
		held = held,
		stored = stored,
		setDrawn = setDrawn,
		isDrawn = function()
			return drawn
		end,
		destroy = function()
			joint:Destroy()
			folder:Destroy()
		end,
	}
end

return WeaponRig
