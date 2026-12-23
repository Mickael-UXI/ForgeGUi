--!strict
-- What makes the map alive, on each client: blades turn, balloon and bunting sway, clouds drift, the light follows the biome.
local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local Workspace = game:GetService("Workspace")
local MapBuilder = require(script.Parent.MapBuilder)
local MapPlan = require(script.Parent.MapPlan)
local Moods = require(script.Parent.Moods)

local REACH = 520 -- studs from the camera; farther things stand still
local CHECK = 0.4 -- seconds between looks at who is near and in which biome the player is
local SPIN = math.rad(42) -- radians per second
local DRIFT, TRAVEL = 3.2, 90 -- studs per second and studs before a cloud goes back

type Mover = { part: BasePart, base: CFrame, offset: CFrame, kind: string, phase: number }

local MapLife = {}

local WAYS: { [string]: (t: number, phase: number) -> CFrame } = {
	Spin = function(t)
		return CFrame.fromOrientation(0, 0, -t * SPIN)
	end,
	Bob = function(t, phase)
		return CFrame.new(0, math.sin(t * 0.6 + phase) * 2.4, 0) * CFrame.fromOrientation(math.sin(t * 0.5 + phase) * 0.03, 0, math.sin(t * 0.43 + phase) * 0.04)
	end,
	Drift = function(t, phase)
		return CFrame.new((t * DRIFT + phase * 20) % TRAVEL - TRAVEL / 2, math.sin(t * 0.3 + phase), 0)
	end,
	Wave = function(t, phase)
		return CFrame.fromOrientation(math.sin(t * 1.7 + phase) * 0.09, 0, 0)
	end,
}

-- Returns a function that stops everything. onZone hears the id of each biome the player enters.
function MapLife.start(onZone: ((id: string) -> ())?): () -> ()
	local plan = MapPlan.build()
	local movers: { [Instance]: Mover } = {}
	local near: { Mover } = {}
	local links: { RBXScriptConnection } = {}

	local function add(item: Instance)
		if not item:IsA("BasePart") then
			return
		end
		local center = item:GetAttribute("Center") :: Vector3
		local offset = CFrame.new(center)
		movers[item] = { part = item, base = item.CFrame * offset:Inverse(), offset = offset, kind = item:GetAttribute("Move") :: string, phase = item.Position.Z * 0.05 }
	end
	for _, item in CollectionService:GetTagged(MapBuilder.TAG) do
		add(item)
	end
	table.insert(links, CollectionService:GetInstanceAddedSignal(MapBuilder.TAG):Connect(add)) -- pieces that stream in later
	table.insert(links, CollectionService:GetInstanceRemovedSignal(MapBuilder.TAG):Connect(function(item)
		movers[item] = nil
	end))

	local time, wait, zone = 0, 0, ""
	local parts: { BasePart }, frames: { CFrame } = {}, {}
	table.insert(links, RunService.PreRender:Connect(function(dt)
		time += dt
		wait -= dt
		local camera = Workspace.CurrentCamera
		if not camera then
			return
		end
		if wait <= 0 then
			wait = CHECK
			table.clear(near)
			for _, mover in movers do
				if (mover.base.Position - camera.CFrame.Position).Magnitude < REACH then
					table.insert(near, mover)
				end
			end
			local character = Players.LocalPlayer.Character
			local root = character and character.PrimaryPart
			if root then
				local now = MapPlan.zoneAt(plan, root.Position.Z)
				if now.id ~= zone then
					Moods.apply(now.mood, if zone == "" then 0 else 1.6)
					zone = now.id
					if onZone then
						onZone(zone)
					end
				end
			end
		end
		table.clear(parts)
		table.clear(frames)
		for _, mover in near do
			if mover.part.Parent then
				table.insert(parts, mover.part)
				table.insert(frames, mover.base * WAYS[mover.kind](time, mover.phase) * mover.offset)
			end
		end
		Workspace:BulkMoveTo(parts, frames, Enum.BulkMoveMode.FireCFrameChanged)
	end))
	return function()
		for _, link in links do
			link:Disconnect()
		end
		table.clear(movers)
		table.clear(near)
	end
end

return MapLife
