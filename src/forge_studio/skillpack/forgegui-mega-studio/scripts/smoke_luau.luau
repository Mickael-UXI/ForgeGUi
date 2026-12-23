-- lune run scripts/smoke_luau.luau <build folder>
-- Runs the map, effects, animation, comic hits and a whole boss arrival on a stand-in engine with a simulated clock.
-- It catches runtime errors and leaks (parts, connections). It does not show how anything looks.
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local process = require("@lune/process")
local roblox = require("@lune/roblox") :: any
local build = process.args[1] or "build"

local now, threads = 0, {}
local function resume(thread, ...)
	local ok, message = coroutine.resume(thread, ...)
	if not ok then
		error(`{message}\n{debug.traceback(thread)}`)
	end
end
local task = {
	spawn = function(f, ...) local t = coroutine.create(f) resume(t, ...) return t end,
	defer = function(f, ...) local args = { ... } table.insert(threads, { at = now, thread = coroutine.create(function() f(table.unpack(args)) end) }) end,
	delay = function(s, f, ...) local args = { ... } table.insert(threads, { at = now + s, thread = coroutine.create(function() f(table.unpack(args)) end) }) end,
	wait = function(s) table.insert(threads, { at = now + (s or 0.001), thread = coroutine.running() }) coroutine.yield() return s end,
	cancel = function() end,
}
local links = 0
local function newSignal()
	local signal = { list = {} }
	function signal:Connect(f)
		local entry = { f = f }
		self.list[entry] = true
		links += 1
		return { Disconnect = function() if self.list[entry] then self.list[entry] = nil links -= 1 end end }
	end
	function signal:Once(f)
		local link
		link = self:Connect(function(...) link.Disconnect() f(...) end)
		return link
	end
	function signal:Wait()
		local thread = coroutine.running()
		self:Once(function(...) resume(thread, ...) end)
		return coroutine.yield()
	end
	function signal:Fire(...)
		for entry in table.clone(self.list) do
			if self.list[entry] then
				task.spawn(entry.f, ...)
			end
		end
	end
	return signal
end

local SIGNALS = { Destroying = true, Activated = true, Completed = true, MouseButton1Down = true, Changed = true, Ended = true, MouseEnter = true, MouseLeave = true, MouseButton1Up = true }
local CLASS = { Part = "BasePart", MeshPart = "BasePart", Frame = "GuiObject", TextLabel = "GuiObject", TextButton = "GuiObject" }
local alive = 0
local methods, meta = {}, {}
local DEFAULT = { Transparency = 0, Scale = 1, Value = 0, FieldOfView = 70, Brightness = 0, Thickness = 1, BackgroundTransparency = 0, ZIndex = 1 }
meta.__index = function(self, key)
	local v = rawget(self, "p")[key]
	if v ~= nil then return v end
	if SIGNALS[key] then
		local s = newSignal()
		rawget(self, "p")[key] = s
		return s
	end
	if methods[key] then return methods[key] end
	if key == "Position" and rawget(self, "p").CFrame then return rawget(self, "p").CFrame.Position end
	return DEFAULT[key]
end
meta.__newindex = function(self, key, value)
	if key == "Parent" then
		local old = rawget(self, "p").Parent
		if old and old.kids then old.kids[self] = nil end
		if value and value.kids then value.kids[self] = true end
	end
	rawget(self, "p")[key] = value
end
local function new(class)
	alive += 1
	return setmetatable({ p = { ClassName = class, Name = class, CFrame = if CLASS[class] == "BasePart" then roblox.CFrame.new() else nil }, kids = {}, attributes = {} }, meta)
end
function methods.IsA(self, c) return self.ClassName == c or CLASS[self.ClassName] == c end
function methods.FindFirstChild(self, name, deep)
	for k in self.kids do
		if k.Name == name then return k end
		local found = if deep then k:FindFirstChild(name, true) else nil
		if found then return found end
	end
	return nil
end
function methods.WaitForChild(self, name) return self:FindFirstChild(name) or error(`missing {name}`) end
function methods.FindFirstChildWhichIsA() return nil end
function methods.GetFullName(self) return self.Name end
function methods.IsDescendantOf(self, root)
	local o = self
	while o do
		if o == root then return true end
		o = rawget(o, "p").Parent
	end
	return false
end
function methods.GetDescendants(self)
	local out = {}
	local function walk(object)
		for child in object.kids do table.insert(out, child) walk(child) end
	end
	walk(self)
	return out
end
function methods.Destroy(self)
	if rawget(self, "dead") then return end
	rawset(self, "dead", true)
	alive -= 1
	self.Destroying:Fire()
	for name in SIGNALS do -- Destroy disconnects the events of the object
		local event = rawget(self, "p")[name]
		if type(event) == "table" and event.list then
			for entry in table.clone(event.list) do
				event.list[entry] = nil
				links -= 1
			end
		end
	end
	for k in table.clone(self.kids) do k:Destroy() end
	self.Parent = nil
end
function methods.Clone(self)
	local c = new(self.ClassName)
	for k, v in self.p do if k ~= "Parent" and not SIGNALS[k] then c[k] = v end end
	return c
end
function methods.SetAttribute(self, k, v) self.attributes[k] = v end
function methods.GetAttribute(self, k) return self.attributes[k] end

local game = new("DataModel")
local workspace, replicated, lighting, terrain = new("Workspace"), new("ReplicatedStorage"), new("Lighting"), new("Terrain")
for _, o in { workspace, replicated, lighting } do o.Parent = game end
terrain.Name, terrain.Parent, workspace.p.Terrain = "Terrain", workspace, terrain
local camera = new("Camera")
camera.Name, camera.Parent, camera.CFrame = "Camera", workspace, roblox.CFrame.new(0, 5, 20)
camera.CameraType = "Custom"
workspace.p.CurrentCamera = camera
local moves = 0
function methods.BulkMoveTo(_, parts, frames)
	assert(#parts == #frames, "BulkMoveTo needs the same number of parts and frames")
	moves += #parts
end
local bound = {}
local run = { RenderStepped = newSignal(), PreSimulation = newSignal(), PreRender = newSignal(), Heartbeat = newSignal(), BindToRenderStep = function(_, n, _, f) bound[n] = f end, UnbindFromRenderStep = function(_, n) bound[n] = nil end }
local gui = new("PlayerGui")
gui.Name, gui.Parent = "PlayerGui", game
local localPlayer = new("Player")
gui.p.Parent, localPlayer.kids[gui] = localPlayer, true
localPlayer.Parent = game
local tween = { Create = function(_, object, info, goal)
	local t = { Completed = newSignal() }
	function t:Play()
		task.delay(info.time + info.wait, function()
			for k, v in goal do object[k] = v end
			t.Completed:Fire()
		end)
	end
	return t
end }
local tagged, tagAdded, tagRemoved = {}, newSignal(), newSignal()
local collection = {
	AddTag = function(_, object, tag) assert(tag) table.insert(tagged, object) end,
	GetTagged = function() return table.clone(tagged) end,
	GetInstanceAddedSignal = function() return tagAdded end,
	GetInstanceRemovedSignal = function() return tagRemoved end,
}
local services = { CollectionService = collection, RunService = run, Workspace = workspace, ReplicatedStorage = replicated, Lighting = lighting, TweenService = tween, Players = { LocalPlayer = localPlayer }, UserInputService = { TouchEnabled = false, KeyboardEnabled = true } }
rawset(methods, "GetService", function(_, n) return services[n] end)

local Enum = setmetatable({}, { __index = function(_, g) return setmetatable({}, { __index = function(_, n) return if g == "RenderPriority" then { Value = 200 } else `{g}.{n}` end }) end })
local env = { game = game, Enum = Enum, task = task, Instance = { new = new }, warn = function(m) print("warn:", m) end, typeof = function(v) local t = typeof(v) return if type(v) == "table" and getmetatable(v) == meta then "Instance" else t end,
	os = { clock = function() return now end }, TweenInfo = { new = function(t, _, _, _, _, w) return { time = t or 1, wait = w or 0 } end },
	Random = { new = function() return { NextNumber = function(_, a, b) return (a or 0) + ((b or 1) - (a or 0)) * math.random() end, NextInteger = function(_, a, b) return math.random(a, b) end } end },
	UserSettings = function() return { GetService = function() return { SavedQualityLevel = { Value = 0 } } end } end }
for _, k in { "CFrame", "Vector2", "Vector3", "UDim", "UDim2", "NumberSequence", "NumberSequenceKeypoint", "ColorSequence", "Font" } do env[k] = roblox[k] end
env.Color3 = setmetatable({ fromHex = function(h) return roblox.Color3.fromHex(h) end }, { __index = roblox.Color3 })
local cache = {}
local function load(name)
	if cache[name] == nil then
		local own = table.clone(env) :: any
		own.script = { Parent = setmetatable({}, { __index = function(_, k) return k end }) }
		own.require = load
		cache[name] = luau.load(fs.readFile(`luau/shared/{name}.luau`), { debugName = name, environment = own })()
	end
	return cache[name]
end
local FRAME = 1 / 30
local function frames(seconds)
	for _ = 1, math.ceil(seconds / FRAME) do
		now += FRAME
		for i = #threads, 1, -1 do
			if threads[i].at <= now then
				local t = table.remove(threads, i)
				resume(t.thread)
			end
		end
		for _, f in table.clone(bound) do f(FRAME) end
		run.PreRender:Fire(FRAME) run.PreSimulation:Fire(FRAME) run.RenderStepped:Fire(FRAME) run.Heartbeat:Fire(FRAME)
	end
end

-- map: every piece placed once, movers near the camera move, the light follows the player
local props, sources = load("MapProps"), new("Folder")
for _, prop in props do
	for _, info in prop.parts do
		local part = new("MeshPart")
		part.Name, part.Parent = info.name, sources
	end
end
local layout = load("MapPlan").build()
local map = load("MapBuilder").build(workspace, sources)
local expected = 0
for _, prop in layout.props do
	expected += #props[prop.name].parts
end
local placed = 0
local function count(object)
	placed += if object.ClassName == "MeshPart" then 1 else 0
	for child in object.kids do count(child) end
end
count(map)
assert(placed == expected, `{placed} of {expected} meshes placed`)
local walker, body = new("Model"), new("Part")
walker.p.PrimaryPart, localPlayer.p.Character = body, walker
local visited = {}
local stop = load("MapLife").start(function(zone) table.insert(visited, zone) end)
for _, zone in layout.zones do
	body.CFrame = roblox.CFrame.new(0, 3, (zone.from + zone.to) / 2)
	camera.CFrame = body.CFrame
	frames(0.6)
end
assert(#visited == #layout.zones, `{#visited} biomes noticed`)
assert(moves > 0, "nothing moved in the map")
stop()
assert(links == 0, `{links} connections left after the map`)
map:Destroy()
localPlayer.p.Character = nil
print(`map: {placed} meshes placed, {#tagged} moving pieces, biomes noticed: {table.concat(visited, ", ")}`)

-- effects
local assets, vfx = new("Folder"), new("Folder")
assets.Name, vfx.Name, assets.Parent, vfx.Parent = "ForgeAssets", "Vfx", replicated, assets
for shape in load("VfxShapes") do
	local part = new("MeshPart")
	part.Name, part.Parent = shape, vfx
end
local Director = load("VfxDirector")
local heard = {}
for name, effect in load("VfxConfig") do
	Director.play(name, roblox.CFrame.new(3, 0, 0), function(mark) heard[mark] = true end)
	frames(effect.duration + 0.3)
end
assert(heard.Bloom and heard.Roar, "marks of the effects were not heard")
assert(links == 0, `{links} connections left after the effects`)
local still = alive
for name, effect in load("VfxConfig") do
	Director.play(name, roblox.CFrame.new())
	frames(effect.duration + 0.3)
end
assert(alive <= still + 5, `parts leak: {alive - still}`)
print(`effects: {moves} moves, {alive} objects kept in the pool`)

-- creature, animation, comic hit, boss arrival
local data = luau.load(fs.readFile(`{build}/BoitataRig.luau`))()
local source = new("Folder")
for _, piece in data.pieces do
	for _, info in piece.parts do
		local part = new("MeshPart")
		part.Name, part.Parent = info.name, source
	end
end
local rig = load("CreatureRig").build(data, source, 1.5)
rig.model.Parent = workspace
local player = load("AnimPlayer").new(rig)
local marks = {}
player:onMark(function(mark) table.insert(marks, mark) end)
player:play("Bite", "Idle")
frames(3)
assert(table.concat(marks, " ") == "Windup Hit Recover", table.concat(marks, " "))
assert(player.name == "Idle", "Idle must follow Bite")
load("ComicCombat").hit({ power = "Final", at = roblox.CFrame.new(), target = rig.model, word = "CRASH!" })
frames(3)
local before = links
local done = false
local intro = load("BossIntro") -- reading files yields, so it can not happen inside the simulated thread
task.spawn(function()
	intro.play("Boitata", rig, player, roblox.CFrame.new(0, 0, -40))
	done = true
end)
frames(load("BossConfig").Boitata.duration + 1)
assert(done, "the arrival did not end")
frames(3)
assert(links == before, `{links - before} connections left after the arrival`)
assert(camera.CameraType == "Custom" and math.abs(camera.FieldOfView - 70) < 0.01, "the camera did not come back")
-- summon: creature, path, effects; awakening of a character; outfit on an R6 body
local function meshesOf(data)
	local folder = new("Folder")
	for _, piece in data.pieces do
		for _, info in piece.parts do
			local part = new("MeshPart")
			part.Name, part.Parent = info.name, folder
		end
	end
	return folder
end
local ox = luau.load(fs.readFile(`{build}/BoiBumbaRig.luau`))()
local Summon, summons = load("Summon"), load("SummonConfig")
local cut = Summon.play("BoiBumba", ox, meshesOf(ox), roblox.CFrame.new())
frames(1)
cut() -- ended early
Summon.play("BoiBumba", ox, meshesOf(ox), roblox.CFrame.new())
frames(summons.BoiBumba.duration + 2.5)
assert(workspace:FindFirstChild("BoiBumba") == nil, "the summoned creature stayed in the world")
local hero, heroRoot = new("Model"), new("Part")
heroRoot.Name, heroRoot.Parent, heroRoot.CFrame, hero.Parent = "HumanoidRootPart", hero, roblox.CFrame.new(0, 3, 0), workspace
local Awakening, woke = load("Awakening"), false
task.spawn(function()
	Awakening.play("Noturna", hero, "Showcase")
	woke = true
end)
frames(load("AwakeningConfig").Noturna.duration + 8)
assert(woke and not heroRoot.Anchored, "the awakening did not give the character back")
assert(camera.CameraType == "Custom" and math.abs(camera.FieldOfView - 70) < 0.01, "the camera did not come back from the awakening")
for _, limb in { "Head", "Torso", "Right Arm", "Left Arm", "Right Leg", "Left Leg" } do
	local part = new("Part")
	part.Name, part.Parent = limb, hero
end
local leather = luau.load(fs.readFile(`{build}/VaqueiroRig.luau`))()
local worn = load("OutfitRig").wear(hero, leather, meshesOf(leather))
local pieces = 0
for _ in worn.kids do pieces += 1 end
assert(pieces == 6, `{pieces} pieces of the outfit`)
print("summon, awakening and outfit ran to the end")
player:destroy()
rig.model:Destroy()
frames(1)
assert(links == 0, `{links} connections left at the end`)
print("creature, animation marks, comic hit and boss arrival ran to the end; camera returned; nothing left connected")
