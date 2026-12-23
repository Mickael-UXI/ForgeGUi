--!strict
--[[
	Counts what makes a place slow and names where to look first. It changes nothing.

	In Roblox Studio: select a model in the Explorer (or nothing, for all of the Workspace), paste all of
	this into the Command Bar (Ctrl+9) and press Run. The bar has to take more than one line: File, Beta
	Features, Multi-line Command Bar. The answer is in the Output window.

	It counts what is there, not what it costs: Render Stats (Shift+F2), the MicroProfiler (Ctrl+F6) and a
	real phone have the last word.
]]
local SMALL = 2 -- studs: nobody misses the shadow of something smaller
local SHOWN = 5

local selected = game:GetService("Selection"):Get()
local roots: { Instance } = if #selected > 0 then selected else { workspace :: Instance }

type Finding = { count: number, first: { string }, advice: string }
local findings: { [string]: Finding } = {}
local order: { string } = {}

local function find(what: string, advice: string, object: Instance)
	local finding = findings[what]
	if not finding then
		finding = { count = 0, first = {}, advice = advice }
		findings[what] = finding
		table.insert(order, what)
	end
	finding.count += 1
	if #finding.first < SHOWN then
		table.insert(finding.first, object:GetFullName())
	end
end

local parts, meshes, particles, humanoids = 0, 0, 0, 0
local looks: { [string]: number } = {} -- the same mesh with the same look is drawn together
local heavy: { [Instance]: number } = {}

local function part(object: BasePart)
	parts += 1
	local model = object:FindFirstAncestorOfClass("Model")
	if model and model ~= workspace then
		heavy[model] = (heavy[model] or 0) + 1
	end
	if object:IsA("MeshPart") then
		meshes += 1
		local appearance = object:FindFirstChildOfClass("SurfaceAppearance")
		local skin = if appearance then appearance.ColorMap else `{object.TextureID} {object.Material.Name}`
		local look = `{object.MeshId} {skin}`
		looks[look] = (looks[look] or 0) + 1
		if object.CanCollide and object.CollisionFidelity == Enum.CollisionFidelity.PreciseConvexDecomposition then
			find("meshes with precise collision", "use Box or Hull; keep precise for what is walked through", object)
		end
	elseif object:IsA("PartOperation") then
		find("unions", "make one mesh of each and copy it; copies of a mesh are drawn together", object)
	end
	if object.Transparency > 0 and object.Transparency < 1 then
		find("half transparent parts", "they are drawn over each other; use 0 or 1 where nobody notices", object)
	elseif object.Transparency == 1 and object.CastShadow then
		find("invisible parts with a shadow", "turn CastShadow off", object)
	elseif object.CastShadow and math.max(object.Size.X, object.Size.Y, object.Size.Z) < SMALL then
		find("small parts with a shadow", "turn CastShadow off", object)
	end
	if not object.Anchored and not (model and model:FindFirstChildOfClass("Humanoid")) then
		find("loose parts", "anchor what never moves; each loose one costs physics", object)
	elseif object.Anchored and object.CanTouch and not object:FindFirstChildOfClass("TouchTransmitter") then
		find("still parts that listen for touches", "turn CanTouch off where no script needs it", object)
	end
end

for _, root in roots do
	local all = root:GetDescendants()
	table.insert(all, root)
	for _, object in all do
		if object:IsA("BasePart") and not object:IsA("Terrain") then
			part(object)
		elseif object:IsA("ParticleEmitter") and object.Enabled then
			local alive = object.Rate * object.Lifetime.Max
			particles += alive
			if alive > 100 then
				find("emitters with more than 100 particles alive", "fewer and larger ones look the same", object)
			end
		elseif object:IsA("Light") and object.Enabled and object.Shadows then
			find("lights with shadows", "keep it for the one or two that matter", object)
		elseif object:IsA("Humanoid") then
			humanoids += 1
		end
	end
end

local different, alone = 0, 0
for _, count in looks do
	different += 1
	if count == 1 then
		alone += 1
	end
end
print(`{parts} parts, {meshes} of them meshes with {different} different looks ({alone} used only once), `
	.. `{math.floor(particles)} particles alive, {humanoids} humanoids`)
for _, what in order do
	local finding = findings[what]
	print(`{finding.count} {what}: {finding.advice}`)
	for _, name in finding.first do
		print(`    {name}`)
	end
end
local models: { Instance } = {}
for model in heavy do
	table.insert(models, model)
end
table.sort(models, function(a, b)
	return heavy[a] > heavy[b]
end)
if #models > 0 then
	print("The models with the most parts:")
	for index = 1, math.min(SHOWN, #models) do
		print(`    {heavy[models[index]]} in {models[index]:GetFullName()}`)
	end
end
