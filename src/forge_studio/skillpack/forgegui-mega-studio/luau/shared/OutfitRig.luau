--!strict
-- Dresses an R6 character with the pieces of an outfit made in blender/creatures (see vaqueiro.py). The names of the pieces are the names of the limbs.
local OutfitRig = {}

local CENTER: { [string]: Vector3 } = { -- middle of each limb of a standing R6 body, feet on the ground: the pose the outfit was modelled on
	Head = Vector3.new(0, 4.5, 0), Torso = Vector3.new(0, 3, 0),
	["Right Arm"] = Vector3.new(1.5, 3, 0), ["Left Arm"] = Vector3.new(-1.5, 3, 0),
	["Right Leg"] = Vector3.new(0.5, 1, 0), ["Left Leg"] = Vector3.new(-0.5, 1, 0),
}
local NAME = "ForgeOutfit"

local function vec(v: { number }): Vector3
	return Vector3.new(v[1], v[2], v[3])
end

function OutfitRig.remove(character: Model)
	local worn = character:FindFirstChild(NAME)
	if worn then
		worn:Destroy()
	end
end

-- Run it on the server, so everyone sees it. Returns the folder of the outfit, or nil when the body is not R6.
function OutfitRig.wear(character: Model, data: any, source: Instance): Folder?
	OutfitRig.remove(character)
	if not character:FindFirstChild("Right Arm") then
		warn(`[Forge] {data.name}: {character.Name} is not R6`)
		return nil
	end
	local folder = Instance.new("Folder")
	folder.Name = NAME
	for _, piece in data.pieces do
		local limb = character:FindFirstChild(piece.name)
		local center = CENTER[piece.name]
		if limb and limb:IsA("BasePart") and center then
			for _, info in piece.parts do
				local mesh = source:FindFirstChild(info.name, true)
				if mesh and mesh:IsA("BasePart") then
					local part = mesh:Clone()
					part.Size = vec(info.size)
					part.Anchored, part.CanCollide, part.CanTouch, part.CanQuery, part.Massless = false, false, false, false, true
					local weld = Instance.new("Weld")
					weld.Part0, weld.Part1 = limb, part
					weld.C0 = CFrame.new(vec(piece.pivot) + vec(info.center) - center)
					weld.Parent = part
					part.Parent = folder
				else
					warn(`[Forge] {data.name}: mesh {info.name} not found in {source:GetFullName()}`)
				end
			end
		end
	end
	folder.Parent = character
	return folder
end

return OutfitRig
