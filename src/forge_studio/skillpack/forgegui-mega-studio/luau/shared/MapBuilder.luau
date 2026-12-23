--!strict
-- Builds the map of MapPlan with the imported meshes. Run it once in the Command Bar of Studio and save the place:
--   require(game.ReplicatedStorage.Forge.MapBuilder).build(workspace, game.ReplicatedStorage.ForgeAssets.Map)
-- Until the meshes are imported the solid blocks are drawn in the color of each biome, so the lane can already be played.
local CollectionService = game:GetService("CollectionService")
local MapConfig = require(script.Parent.MapConfig)
local MapPlan = require(script.Parent.MapPlan)
local MapProps = require(script.Parent.MapProps)
local Strings = require(script.Parent.Strings)

local NAME = "ForgeMap"
local TAG = "ForgeMapMove"
local SHADOW_SIZE = 5 -- pieces smaller than this cast no shadow
local FALLBACK: { [string]: string } = { Lobby = "#4bcb28", Campo = "#4bcb28", Ipezal = "#76c93f", Caatinga = "#e8bf62", Pantanal = "#36b38b", Chapada = "#d97c42", Noturna = "#4e3ba8" }
local BOARD = { size = Vector3.new(31, 5.6, 0.1), y = 23, z = -2.06 } -- empty board of the gates, in studs from their feet

local MapBuilder = { TAG = TAG, NAME = NAME }

local function vec(v: { number }): Vector3
	return Vector3.new(v[1], v[2], v[3])
end

local function still(part: BasePart)
	part.Anchored, part.CanCollide, part.CanTouch, part.CanQuery = true, false, false, false
end

local function block(parent: Instance, name: string, cf: CFrame, size: Vector3): Part
	local part = Instance.new("Part")
	part.Name, part.CFrame, part.Size, part.Anchored, part.CanTouch = name, cf, size, true, false
	part.TopSurface, part.BottomSurface = Enum.SurfaceType.Smooth, Enum.SurfaceType.Smooth
	part.Parent = parent
	return part
end

local function board(parent: Instance, base: CFrame, content: string)
	local plate = block(parent, "Board", base * CFrame.new(0, BOARD.y, BOARD.z), BOARD.size)
	plate.Transparency, plate.CanCollide, plate.CanQuery = 1, false, false
	local gui = Instance.new("SurfaceGui")
	gui.Face, gui.SizingMode, gui.PixelsPerStud, gui.LightInfluence = Enum.NormalId.Front, Enum.SurfaceGuiSizingMode.PixelsPerStud, 24, 0.4
	local label = Instance.new("TextLabel")
	label.BackgroundTransparency, label.Size, label.Text, label.TextScaled = 1, UDim2.fromScale(1, 1), content, true
	label.FontFace, label.TextColor3 = Font.new("rbxasset://fonts/families/LuckiestGuy.json"), Color3.new(1, 1, 1)
	local line = Instance.new("UIStroke")
	line.Thickness, line.Color = 7, Color3.fromHex("#4c2814")
	line.Parent = label
	label.Parent = gui
	gui.Parent = plate
end

-- source: folder with the meshes of MapProps.glb, at any depth. Returns the folder of the map; an old one with the same name is replaced.
function MapBuilder.build(parent: Instance, source: Instance, plan: MapPlan.Plan?): Folder
	local layout = plan or MapPlan.build()
	local old = parent:FindFirstChild(NAME)
	if old then
		old:Destroy()
	end
	local map = Instance.new("Folder")
	map.Name = NAME

	local models: { [string]: { BasePart } } = {} -- empty list: not imported
	local missing: { string } = {}
	local function meshes(name: string): { BasePart }?
		local known = models[name]
		if known == nil then
			local found: { BasePart } = {}
			for i, info in MapProps[name].parts do
				local mesh = source:FindFirstChild(info.name, true)
				if not mesh or not mesh:IsA("BasePart") then
					break
				end
				local copy = mesh:Clone()
				copy.Name = info.name
				still(copy)
				local size = vec(info.size)
				copy.CastShadow = math.max(size.X, size.Y, size.Z) >= SHADOW_SIZE and not info.neon
				if info.neon then
					copy.Material, copy.Color = Enum.Material.Neon, Color3.fromHex(info.neon)
				end
				found[i] = copy
			end
			if #found < #MapProps[name].parts then
				found = {}
				table.insert(missing, name)
			end
			known = found
			models[name] = found
		end
		return if #known > 0 then known else nil
	end

	local folders: { [string]: Folder } = {}
	local function folder(zone: string): Folder
		local found = folders[zone]
		if not found then
			found = Instance.new("Folder")
			found.Name = zone
			found.Parent = map
			folders[zone] = found
		end
		return found
	end

	for _, prop in layout.props do
		local parts = meshes(prop.name)
		local info = MapProps[prop.name]
		local home = folder(prop.zone)
		local base = CFrame.new(prop.x, prop.y, prop.z) * CFrame.fromOrientation(0, math.rad(prop.turn), 0)
		if parts then
			for i, mesh in parts do
				local copy = mesh:Clone()
				local center = vec(info.parts[i].center) * prop.scale
				copy.Size = vec(info.parts[i].size) * prop.scale
				copy.CFrame = base * CFrame.new(center)
				local move = MapConfig.moves[prop.name]
				if move then
					copy:SetAttribute("Move", move)
					copy:SetAttribute("Center", center)
					CollectionService:AddTag(copy, TAG)
				end
				copy.Parent = home
			end
		end
		local solid = info.trunk or (if MapConfig.solid[prop.name] then info.size else nil)
		if solid then -- a simple invisible block: cheaper and fairer than the shape of the leaves
			local wall = block(home, "Solid", base * CFrame.new(0, solid[2] * prop.scale / 2, 0), vec(solid) * prop.scale)
			wall.Transparency, wall.CanQuery = 1, false
		end
	end
	for _, zone in layout.zones do
		local label = (Strings.Zones :: { [string]: string })[zone.id]
		if label and zone.id ~= "Lobby" then
			board(folder(zone.id), CFrame.new(0, 0, zone.from - 1) * CFrame.fromOrientation(0, math.pi, 0), label)
		end
	end
	local drawn = #missing == 0
	for _, solid in layout.solids do
		local part = block(folder(solid.zone), "Ground", CFrame.new(solid.x, solid.y, solid.z), Vector3.new(solid.w, solid.h, solid.d))
		part.Color = Color3.fromHex(FALLBACK[solid.zone] or FALLBACK.Lobby)
		part.Transparency = if drawn then 1 else 0
	end
	for i, line in layout.paint do
		local part = block(map, `Line_{i}`, CFrame.new(line.x, line.y, line.z), Vector3.new(line.w, line.h, line.d))
		part.Color, part.CanCollide, part.CastShadow = Color3.fromHex(line.color), false, false
	end
	local spawn = Instance.new("SpawnLocation")
	spawn.Name, spawn.Anchored, spawn.Transparency, spawn.Size = "Spawn", true, 1, Vector3.new(12, 1, 12)
	spawn.CFrame = CFrame.new(layout.spawn[1], 0.5, layout.spawn[3]) -- looks to -z, the way of the lane
	spawn.Parent = map
	map.Parent = parent
	if #missing > 0 then
		warn(`[Forge] {#missing} map piece(s) not found in {source:GetFullName()}, plain blocks drawn: {table.concat(missing, ", ", 1, math.min(#missing, 8))}`)
	end
	return map
end

return MapBuilder
