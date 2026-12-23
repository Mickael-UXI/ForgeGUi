--!strict
-- Where weapons rest on the body. Must match STORAGE in scripts/rig.py, or the hand will miss the grip.
export type Slot = { part: string, position: Vector3, blade: Vector3, edge: Vector3 }

local Storage: { [string]: Slot } = {
	hip = { part = "LowerTorso", position = Vector3.new(-0.6, 0.24, -1.12), blade = Vector3.new(-0.5, -0.22, 0.84), edge = Vector3.new(0, 1, 0.26) },
	back = { part = "UpperTorso", position = Vector3.new(0.95, 1.25, 0.74), blade = Vector3.new(-0.52, -0.85, 0.03), edge = Vector3.new(0.85, -0.52, 0) },
	holster = { part = "LowerTorso", position = Vector3.new(1.18, 0.02, 0), blade = Vector3.new(0, 0.1, -1), edge = Vector3.new(0, -1, -0.1) },
}

return Storage
