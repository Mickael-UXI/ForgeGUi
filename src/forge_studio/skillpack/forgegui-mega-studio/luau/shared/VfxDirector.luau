--!strict
-- Draws the effects of VfxConfig on the client: pooled parts, one loop, moved in bulk.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local Workspace = game:GetService("Workspace")
local Quality = require(script.Parent.Quality)
local VfxConfig = require(script.Parent.VfxConfig)
local VfxSampler = require(script.Parent.VfxSampler)
local VfxShapes = require(script.Parent.VfxShapes)

local MAX_PARTS = 900 -- all effects together
local POOL_LIMIT = 600
local HIDDEN = CFrame.new(0, 1e5, 0)

export type Handle = {
	name: string,
	time: number,
	speed: number,
	origin: () -> CFrame,
	items: { VfxSampler.Item },
	parts: { [string]: { BasePart } },
	light: PointLight?,
	quality: number,
	onMark: ((mark: string) -> ())?,
	stop: (self: Handle) -> (),
}

local VfxDirector = {}
local pool: { [string]: { BasePart } } = {}
local pooled, used = 0, 0
local running: { [Handle]: true } = {}
local connection: RBXScriptConnection? = nil
local folder: Folder? = nil
local warned = false
local colorCache: { [string]: Color3 } = {}

local function home(): Folder
	local current = folder
	if not current or not current.Parent then
		current = Instance.new("Folder")
		current.Name = "ForgeVfx"
		current.Parent = Workspace
		folder = current
	end
	return current :: Folder
end

local function color(hex: string): Color3
	local value = colorCache[hex]
	if not value then
		value = Color3.fromHex(hex)
		colorCache[hex] = value
	end
	return value
end

local function template(shape: string): BasePart
	local assets = ReplicatedStorage:FindFirstChild("ForgeAssets")
	local vfx = assets and assets:FindFirstChild("Vfx")
	local found = vfx and vfx:FindFirstChild(shape, true)
	if found and found:IsA("BasePart") then
		return found
	end
	if not warned then
		warned = true
		warn("[Forge] import VfxShapes.glb into ReplicatedStorage.ForgeAssets.Vfx; using blocks until then")
	end
	return Instance.new("Part")
end

local function take(shape: string): BasePart
	local list = pool[shape]
	if list and #list > 0 then
		pooled -= 1
		return table.remove(list) :: BasePart
	end
	local part = template(shape):Clone()
	part.Name = shape
	part.Anchored, part.CanCollide, part.CanTouch, part.CanQuery, part.CastShadow = true, false, false, false, false
	part.CFrame = HIDDEN
	part.Parent = home()
	return part
end

local function give(shape: string, part: BasePart)
	if pooled >= POOL_LIMIT then
		part:Destroy()
		return
	end
	pooled += 1
	part.CFrame = HIDDEN
	local list = pool[shape]
	if not list then
		list = {}
		pool[shape] = list
	end
	table.insert(list, part)
end

local function release(self: Handle)
	for shape, parts in self.parts do
		for _, part in parts do
			used -= 1
			give(shape, part)
		end
	end
	table.clear(self.parts)
	if self.light then
		local holder = self.light.Parent
		if holder then
			holder:Destroy()
		end
		self.light = nil
	end
end

local function stop(self: Handle)
	if not running[self] then
		return
	end
	running[self] = nil
	release(self)
	if next(running) == nil and connection then
		connection:Disconnect()
		connection = nil
	end
end

local moved: { BasePart }, frames: { CFrame } = {}, {}

local function draw(self: Handle)
	local effect = VfxConfig[self.name]
	VfxSampler.sample(effect, self.time, self.quality, self.items)
	local origin = self.origin()
	local camera = Workspace.CurrentCamera
	local facing = if camera then camera.CFrame.Rotation else CFrame.identity
	local taken: { [string]: number } = {}
	for _, item in self.items do
		local index = (taken[item.shape] or 0) + 1
		taken[item.shape] = index
		local list = self.parts[item.shape]
		if not list then
			list = {}
			self.parts[item.shape] = list
		end
		local part = list[index]
		if not part then
			if used >= MAX_PARTS then
				continue
			end
			used += 1
			part = take(item.shape)
			list[index] = part
		end
		local info = VfxShapes[item.shape]
		local size = item.size
		part.Size = Vector3.new(size.X * info.size[1], size.Y * info.size[2], size.Z * info.size[3])
		part.Color = color(item.color)
		part.Transparency = item.transparency
		part.Material = if item.matte then Enum.Material.SmoothPlastic else Enum.Material.Neon
		local place = origin * item.cf
		if item.face then
			place = CFrame.new(place.Position) * facing * item.cf.Rotation
		end
		table.insert(moved, part)
		table.insert(frames, place * CFrame.new(size.X * info.center[1], size.Y * info.center[2], size.Z * info.center[3]))
	end
	for shape, list in self.parts do
		for i = #list, (taken[shape] or 0) + 1, -1 do
			used -= 1
			give(shape, list[i])
			list[i] = nil
		end
	end
	local light = self.light
	if light then
		(light.Parent :: BasePart).CFrame = origin * CFrame.new(0, 5, 0)
		local edge = math.min(self.time / 0.3, (effect.duration - self.time) / 0.5, 1)
		light.Brightness = light:GetAttribute("Peak") :: number * math.max(edge, 0)
	end
end

local function tick(dt: number)
	table.clear(moved)
	table.clear(frames)
	for handle in running do
		local effect = VfxConfig[handle.name]
		local before = handle.time
		handle.time += dt * handle.speed
		local listener = handle.onMark
		if listener and effect.marks then
			for _, mark in effect.marks do
				if mark[1] >= before and mark[1] < handle.time then
					task.spawn(listener, mark[2])
				end
			end
		end
		if handle.time >= effect.duration then
			handle:stop()
		else
			draw(handle)
		end
	end
	if #moved > 0 then
		Workspace:BulkMoveTo(moved, frames, Enum.BulkMoveMode.FireCFrameChanged)
	end
end

-- origin: a CFrame, or a part to follow. The effect stands on the origin and looks along -z.
function VfxDirector.play(name: string, origin: CFrame | BasePart, onMark: ((mark: string) -> ())?): Handle
	local effect = VfxConfig[name]
	if not effect then
		error(`unknown effect {name}`)
	end
	local self: Handle
	local last = if typeof(origin) == "CFrame" then origin else (origin :: BasePart).CFrame
	self = {
		name = name,
		time = 0,
		speed = 1,
		origin = function()
			if typeof(origin) ~= "CFrame" then
				local part = origin :: BasePart
				if part:IsDescendantOf(Workspace) then
					last = part.CFrame
				else
					task.defer(stop, self) -- the caster left: do not leave the effect floating
				end
			end
			return last
		end,
		items = {},
		parts = {},
		light = nil :: PointLight?,
		quality = Quality.effects(),
		onMark = onMark,
		stop = stop,
	}
	if effect.light then
		local holder = Instance.new("Part")
		holder.Name, holder.Anchored, holder.CanCollide, holder.CanQuery, holder.CanTouch = "Light", true, false, false, false
		holder.Transparency, holder.Size = 1, Vector3.one
		local light = Instance.new("PointLight")
		light.Color, light.Range, light.Brightness = color(effect.light[1]), effect.light[2], 0
		light:SetAttribute("Peak", effect.light[3])
		light.Parent = holder
		holder.Parent = home()
		self.light = light
	end
	running[self] = true
	if not connection then
		connection = RunService.RenderStepped:Connect(tick)
	end
	return self
end

function VfxDirector.stopAll()
	for handle in table.clone(running) do
		handle:stop()
	end
end

return VfxDirector
