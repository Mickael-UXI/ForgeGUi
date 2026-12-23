--!strict
-- Turns imported meshes plus the generated <Name>Rig module into a Model joined by Motor6D.
local AnimMath = require(script.Parent.AnimMath)

type RigData = AnimMath.RigData

local PLACEHOLDER = Color3.fromRGB(255, 0, 200) -- loud on purpose: a missing mesh must be noticed
local SCALE_EPSILON = 1e-3

export type Joint = { motor: Motor6D, main: BasePart, parts: { BasePart }, welds: { Weld }, data: AnimMath.PieceData, scale: number, children: { Joint } }
export type Rig = { model: Model, root: Part, joints: { [string]: Joint }, data: RigData, size: number }

local CreatureRig = {}

local function vec(v: { number }): Vector3
	return Vector3.new(v[1], v[2], v[3])
end

-- source: the folder that holds the imported meshes, at any depth, with the names from the GLB.
-- size: 1 keeps the authored height; 0.5 makes a half-size creature.
function CreatureRig.build(data: RigData, source: Instance, size: number?): Rig
	local k = size or 1
	local model = Instance.new("Model")
	model.Name = data.name
	local root = Instance.new("Part")
	root.Name, root.Transparency, root.Anchored, root.CanCollide, root.CanQuery = "Root", 1, true, false, false
	root.Size = Vector3.one * k
	root.Parent = model
	model.PrimaryPart = root

	local joints: { [string]: Joint } = {}
	local missing: { string } = {}
	for index, piece in data.pieces do
		local parts: { BasePart }, welds: { Weld } = {}, {}
		local list: { AnimMath.PartData } = piece.parts
		if #list == 0 then -- a pure joint, such as a pivot between two pieces
			list = { { name = piece.name .. "_Joint", center = { 0, 0, 0 }, size = { 0.05, 0.05, 0.05 }, tris = 0 } :: AnimMath.PartData }
		end
		for i, info in list do
			local found = source:FindFirstChild(info.name, true)
			local part: BasePart
			if found and found:IsA("BasePart") then
				part = found:Clone()
			else
				part = Instance.new("Part")
				if info.tris > 0 then
					table.insert(missing, info.name)
					part.Color = PLACEHOLDER
				else
					part.Transparency = 1
				end
			end
			part.Name = info.name
			part.Size = vec(info.size) * k
			part.Anchored, part.CanCollide, part.CanTouch, part.CanQuery, part.Massless = false, false, false, false, true
			if info.neon then
				part.Material = Enum.Material.Neon
				part.Color = Color3.new(info.neon[1], info.neon[2], info.neon[3])
				part.CastShadow = false
			end
			part.Parent = model
			parts[i] = part
			if i > 1 then
				local weld = Instance.new("Weld")
				weld.Name = "Weld_" .. info.name
				weld.Part0, weld.Part1 = parts[1], part
				weld.C0 = CFrame.new((vec(info.center) - vec(list[1].center)) * k)
				weld.Parent = parts[1]
				welds[i - 1] = weld
			end
		end
		local parent = if piece.parent then joints[piece.parent] else nil
		if piece.parent and not parent then
			error(`{data.name}: piece {piece.name} comes before its parent {piece.parent}`)
		end
		local motor = Instance.new("Motor6D")
		motor.Name = piece.name
		motor.Part0 = if parent then parent.main else root
		motor.Part1 = parts[1]
		motor.C0 = if parent
			then CFrame.new((vec(piece.pivot) - vec(parent.data.pivot) - vec(parent.data.parts[1].center)) * k)
			else CFrame.identity
		motor.C1 = CFrame.new(-vec(list[1].center) * k)
		motor.Parent = parts[1]
		joints[piece.name] = {
			motor = motor,
			main = parts[1],
			parts = parts,
			welds = welds,
			data = { name = piece.name, parent = piece.parent, pivot = piece.pivot, parts = list },
			scale = 1,
			children = {},
		}
		if parent then
			table.insert(parent.children, joints[piece.name])
		end
		if index == 1 and piece.parent then
			error(`{data.name}: the first piece must be the root`)
		end
	end
	if #missing > 0 then
		warn(`[Forge] {data.name}: {#missing} mesh(es) not found in {source:GetFullName()}: {table.concat(missing, ", ", 1, math.min(#missing, 6))}`)
	end
	return { model = model, root = root, joints = joints, data = data, size = k }
end

-- Puts the feet on a point of the ground, looking where the CFrame looks.
function CreatureRig.place(rig: Rig, ground: CFrame)
	local pivot = rig.data.pieces[1].pivot
	rig.root.CFrame = ground * CFrame.new(pivot[1] * rig.size, (pivot[2] - rig.data.low[2]) * rig.size, pivot[3] * rig.size)
end

-- Motor6D has no scale, so pieces that grow or vanish get their sizes and joint offsets rewritten.
function CreatureRig.setScale(rig: Rig, joint: Joint, scale: number)
	if math.abs(joint.scale - scale) < SCALE_EPSILON then
		return
	end
	joint.scale = scale
	local k = rig.size * scale
	local list = joint.data.parts
	for i, part in joint.parts do
		part.Size = vec(list[i].size) * k
		if i > 1 then
			joint.welds[i - 1].C0 = CFrame.new((vec(list[i].center) - vec(list[1].center)) * k)
		end
	end
	joint.motor.C1 = CFrame.new(-vec(list[1].center) * k)
	-- the children hang from the middle of this mesh, which has just moved: put their joints back
	for _, child in joint.children do
		child.motor.C0 = CFrame.new((vec(child.data.pivot) - vec(joint.data.pivot)) * rig.size - vec(list[1].center) * k)
	end
end

return CreatureRig
