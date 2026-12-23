-- lune run scripts/preview_vfx.luau <out dir> [ability ...] [--times=0.3,0.8,1.2] [--play] [--view=side|behind]
-- Runs the real ability code with a stand-in world, projects every beam and circle and writes an HTML page:
-- a contact sheet of the given times, or (--play) an animation. render_vfx.py takes the screenshots.
-- It also audits each ability: is the brightest moment where the damage is, how many objects, is anything left.
local fs, luau, process, roblox, serde = require("@lune/fs"), require("@lune/luau"), require("@lune/process"), require("@lune/roblox"), require("@lune/serde")
local R = roblox :: any
local V3, CF = R.Vector3, R.CFrame
local SHARED = "assets/luau/shared/"
local outDir, names, options = "build", {}, {} :: { [string]: string }
for i, arg in process.args do
	local key, value = arg:match("^%-%-(%w+)=?(.*)$")
	if key then
		options[key] = value
	elseif i == 1 then
		outDir = arg
	else
		table.insert(names, arg)
	end
end

local Object, METHODS = {}, {}
local known: { [string]: any } = {}
local SKIP = { WorldPosition = true, Position = true, AssemblyLinearVelocity = true }
local BASE: { [string]: any } = { Rotation = 0, AnchorPoint = R.Vector2.zero, Position = R.UDim2.new(), Size = R.UDim2.new(), Visible = true, BackgroundTransparency = 0, Transparency = 0, CFrame = CF.identity, Enabled = true, CurveSize0 = 0, CurveSize1 = 0, AssemblyLinearVelocity = V3.zero }
function METHODS.GetChildren(self) return table.clone(rawget(self, "_kids")) end
function METHODS.Destroy(self) self.Parent = nil end
Object.__index = function(self, key)
	if METHODS[key] then return METHODS[key] end
	local p = rawget(self, "_p")
	if key == "WorldPosition" then return (p.Parent.CFrame * (p.CFrame or CF.identity)).Position end
	local value = p[key]
	return if value == nil then BASE[key] else value
end
Object.__newindex = function(self, key, value)
	local p = rawget(self, "_p")
	if key == "WorldCFrame" then
		p.CFrame = p.Parent.CFrame:Inverse() * value
		return
	elseif key == "WorldPosition" then
		p.CFrame = CF.new(p.Parent.CFrame:PointToObjectSpace(value))
		return
	elseif key == "Parent" then
		if p.Parent then
			local list = rawget(p.Parent, "_kids")
			local at = table.find(list, self)
			if at then table.remove(list, at) end
		end
		if value then table.insert(rawget(value, "_kids"), self) end
	elseif not SKIP[key] then
		known[p.ClassName] = known[p.ClassName] or R.Instance.new(p.ClassName)
		if not pcall(function() return known[p.ClassName][key] end) then
			error(`{p.ClassName}.{key} is not a property`, 2)
		end
	end
	p[key] = value
end
local function new(class: string)
	return setmetatable({ _p = { ClassName = class, Name = class }, _kids = {} }, Object)
end
local world = new("Folder")
local render: any = nil
-- Lune has no Random: a small generator with the same methods.
local RandomStub = { new = function(seed: number)
	local state = seed % 2147483647
	local function nextValue(): number
		state = state * 48271 % 2147483647
		return state / 2147483647
	end
	return {
		NextNumber = function(_, a: number?, b: number?) return (a or 0) + ((b or 1) - (a or 0)) * nextValue() end,
		NextInteger = function(_, a: number, b: number) return a + math.floor(nextValue() * (b - a + 1)) end,
		NextUnitVector = function()
			local z, a = nextValue() * 2 - 1, nextValue() * math.pi * 2
			local r = math.sqrt(1 - z * z)
			return V3.new(r * math.cos(a), z, r * math.sin(a))
		end,
	}
end }
local env: { [string]: any } = {
	game = { GetService = function() return { PreRender = { Connect = function(_, f) render = f return { Disconnect = function() render = nil end } end } } end },
	Instance = { new = new }, workspace = world, Random = RandomStub,
}
for _, key in { "Vector2", "Vector3", "CFrame", "Color3", "Enum", "UDim", "UDim2", "ColorSequence", "ColorSequenceKeypoint", "NumberSequence", "NumberSequenceKeypoint" } do
	env[key] = R[key]
end
env.NumberSequence = { new = function(a, b) return { a = a, b = b or a } end } -- Lune mixes up two-value sequences
env.script = { Parent = setmetatable({}, { __index = function(_, key) return key end }) }
local loaded: { [string]: any } = {}
env.require = function(name)
	loaded[name] = loaded[name] or luau.load(fs.readFile(SHARED .. name .. ".luau"), { debugName = name, environment = env })()
	return loaded[name]
end
local Abilities, Config = env.require("Abilities"), env.require("VfxConfig")
local Aura = env.require("Aura")

-- ---------------------------------------------------------------- camera
local W, H, FOV = 640, 400, 66
local origin = CF.new(0, 3, 0)
local target = V3.new(0, 0, -20)
-- From the side both people are seen. What opens around the caster needs the player's own view, from behind.
local VIEWS: { [string]: any } = {
	side = { eye = V3.new(-19, 9, 2), focus = V3.new(0, 6.5, -14) },
	behind = { eye = V3.new(-11, 10, 19), focus = V3.new(1, 6, -9) },
}
local BEST: { [string]: string } = { arsenal = "behind" }
local eye, f, r, u = V3.zero, V3.zero, V3.zero, V3.zero
local function look(from: string)
	local view = VIEWS[from] or error(`--view is side or behind, not {from}`)
	eye = view.eye
	f = (view.focus - eye).Unit
	r = f:Cross(V3.new(0, 1, 0)).Unit
	u = r:Cross(f)
end
look("side")
local scale = H / 2 / math.tan(math.rad(FOV / 2))
local function project(p): (number, number, number)
	local d = p - eye
	local z = math.max(d:Dot(f), 0.1)
	return W / 2 + d:Dot(r) / z * scale, H / 2 - d:Dot(u) / z * scale, z
end
type Poly = { number | string }
local function push(list, points, color, alpha: number, additive: boolean, bias: number)
	if alpha <= 0.01 then return end
	local out, depth = {}, 0
	for _, p in points do
		local x, y, z = project(p)
		table.insert(out, math.round(x * 10) / 10)
		table.insert(out, math.round(y * 10) / 10)
		depth += z
	end
	table.insert(list, { d = depth / #points - bias * 4, c = string.format("%d,%d,%d", color.R * 255, color.G * 255, color.B * 255), a = math.round(math.min(alpha, 1) * 100) / 100, l = if additive then 1 else 0, p = out })
end

local function drawBeam(list, b)
	if not b.Enabled or (b.Width0 < 0.01 and b.Width1 < 0.01) then return end
	local a0, a1 = b.Attachment0, b.Attachment1
	local c0, c1 = a0.Parent.CFrame * a0.CFrame, a1.Parent.CFrame * a1.CFrame
	local p0, p3 = c0.Position, c1.Position
	if (p3 - p0).Magnitude < 1e-3 then return end
	local p1, p2 = p0 + c0.RightVector * b.CurveSize0, p3 - c1.RightVector * b.CurveSize1
	local n = b.Segments
	local left, right, see = {}, {}, {}
	for i = 0, n do
		local t = i / n
		local s = 1 - t
		local p = p0 * (s * s * s) + p1 * (3 * s * s * t) + p2 * (3 * s * t * t) + p3 * (t * t * t)
		local d = (p1 - p0) * (3 * s * s) + (p2 - p1) * (6 * s * t) + (p3 - p2) * (3 * t * t)
		if d.Magnitude < 1e-4 then d = p3 - p0 end
		local side = d:Cross(p - eye)
		side = if side.Magnitude > 1e-5 then side.Unit else u
		local w = (b.Width0 + (b.Width1 - b.Width0) * t) / 2
		left[i], right[i], see[i] = p + side * w, p - side * w, b.Transparency.a + (b.Transparency.b - b.Transparency.a) * t
	end
	local color = b.Color.Keypoints[1].Value
	for i = 1, n do
		push(list, { left[i - 1], left[i], right[i], right[i - 1] }, color, 1 - (see[i - 1] + see[i]) / 2, b.LightEmission > 0.3, b.ZOffset + 1)
	end
end

local function drawGui(list, gui, part)
	local cf, size = part.CFrame, part.Size
	local facing = cf.UpVector:Dot(eye - cf.Position)
	if (gui.Face.Name == "Top") ~= (facing > 0) then return end
	local canvas = gui.CanvasSize.X
	local function place(x: number, y: number)
		return cf * V3.new((x / canvas - 0.5) * size.X, 0, (y / canvas - 0.5) * size.Z)
	end
	local function visit(node, cx: number, cy: number, w: number, h: number, turn: number)
		if not node.Visible then return end
		local s, p, a = node.Size, node.Position, node.AnchorPoint
		local nw, nh = w * s.X.Scale + s.X.Offset, h * s.Y.Scale + s.Y.Offset
		local ox = w * p.X.Scale + p.X.Offset - w / 2 + nw * (0.5 - a.X)
		local oy = h * p.Y.Scale + p.Y.Offset - h / 2 + nh * (0.5 - a.Y)
		local k, m = math.cos(math.rad(turn)), math.sin(math.rad(turn))
		local x, y = cx + ox * k - oy * m, cy + ox * m + oy * k
		local total = turn + node.Rotation
		local c, q = math.cos(math.rad(total)), math.sin(math.rad(total))
		if node.BackgroundTransparency < 1 then
			local corners = {}
			for _, e in { { -1, -1 }, { 1, -1 }, { 1, 1 }, { -1, 1 } } do
				local ex, ey = e[1] * nw / 2, e[2] * nh / 2
				table.insert(corners, place(x + ex * c - ey * q, y + ex * q + ey * c))
			end
			push(list, corners, node.BackgroundColor3, 1 - node.BackgroundTransparency, true, 0)
		end
		for _, kid in node:GetChildren() do
			if kid.ClassName == "UIStroke" then
				if (kid.Thickness or 1) > 0.1 then
					local steps = if nw > 400 then 56 else 14
					for i = 1, steps do
						local pts = {}
						for _, e in { { i - 1, 0 }, { i, 0 }, { i, 1 }, { i - 1, 1 } } do
							local angle, radius = e[1] / steps * math.pi * 2, nw / 2 + e[2] * kid.Thickness
							table.insert(pts, place(x + math.cos(angle) * radius, y + math.sin(angle) * radius))
						end
						push(list, pts, kid.Color, 1 - kid.Transparency, true, 0)
					end
				end
			elseif kid.ClassName == "Frame" then
				visit(kid, x, y, nw, nh, total)
			end
		end
	end
	for _, frame in gui:GetChildren() do
		if frame.ClassName == "Frame" then visit(frame, canvas / 2, canvas / 2, canvas, canvas, 0) end
	end
end

local function box(list, cf, size, color, alpha: number)
	local faces = { { "RightVector", "UpVector", "LookVector", size.X, size.Y, size.Z }, { "UpVector", "LookVector", "RightVector", size.Y, size.Z, size.X }, { "LookVector", "RightVector", "UpVector", size.Z, size.X, size.Y } }
	for _, face in faces do
		for sign = -1, 1, 2 do
			local n, a, b = (cf :: any)[face[1]] * sign, (cf :: any)[face[2]] * (face[5] / 2), (cf :: any)[face[3]] * (face[6] / 2)
			local c = cf.Position + n * (face[4] / 2)
			if n:Dot(eye - c) > 0 then
				local shade = 0.55 + 0.45 * math.max(0, n:Dot(V3.new(-0.4, 0.8, 0.45)))
				push(list, { c + a + b, c + a - b, c - a - b, c - a + b }, R.Color3.new(color.R * shade, color.G * shade, color.B * shade), alpha, false, 0)
			end
		end
	end
end

local SKIN, SHIRT, PANTS = R.Color3.fromHex("#E8BE92"), R.Color3.fromHex("#5B6CB0"), R.Color3.fromHex("#343D60")
local DUMMY, DUMMY_LEGS = R.Color3.fromHex("#B9A58A"), R.Color3.fromHex("#7F6F5B")
local function snapshot()
	local list = {}
	for _, part in { { 0, 1.6, 1.2, 1.2, 1.2, SKIN }, { 0, 0, 2, 2, 1, SHIRT }, { -1.5, 0, 1, 2, 1, SHIRT }, { 1.5, 0, 1, 2, 1, SHIRT }, { -0.5, -2, 1, 2, 1, PANTS }, { 0.5, -2, 1, 2, 1, PANTS } } do
		local at, size = CF.new(part[1], part[2], 0), V3.new(part[3], part[4], part[5])
		box(list, origin * at, size, part[6], 1)
		box(list, CF.new(target + V3.new(0, 3, 0)) * at, size, if part[2] < -1 then DUMMY_LEGS else DUMMY, 1)
	end
	for _, folder in world:GetChildren() do
		for _, part in folder:GetChildren() do
			if part.ClassName == "WedgePart" then
				box(list, part.CFrame, part.Size, part.Color, 1 - part.Transparency)
			elseif part.ClassName == "Part" then
				for _, kid in part:GetChildren() do
					if kid.ClassName == "Beam" then drawBeam(list, kid)
					elseif kid.ClassName == "SurfaceGui" then drawGui(list, kid, part) end
				end
			end
		end
	end
	table.sort(list, function(a, b) return a.d > b.d end)
	local flat = {}
	for _, item in list do table.insert(flat, { item.c, item.a, item.l, item.p }) end
	return flat
end
local function floor()
	local grid = {}
	for i = -8, 8 do
		for _, line in { { V3.new(i * 5, 0, -62), V3.new(i * 5, 0, 8) }, { V3.new(-40, 0, i * 4.4 - 27), V3.new(40, 0, i * 4.4 - 27) } } do
			local x0, y0 = project(line[1])
			local x1, y1 = project(line[2])
			table.insert(grid, { x0, y0, x1, y1 })
		end
	end
	return grid
end

fs.writeDir(outDir)
local everything = { "aura" }
for name in Config.abilities do table.insert(everything, name) end
table.sort(everything)

-- How much light there is around the target, to find the visual moment of the hit.
local tx, ty = project(target + V3.new(0, 1.5, 0))
local function area(shot): number
	local total = 0
	for _, item in shot do
		local p = item[4]
		local n = #p // 2
		if item[3] == 1 and math.abs(p[1] - tx) < 170 and math.abs(p[2] - ty) < 140 then
			local sum = 0
			for i = 1, n do
				local j = i % n + 1
				sum += p[2 * i - 1] * p[2 * j] - p[2 * j - 1] * p[2 * i]
			end
			total += math.min(math.abs(sum) / 2, 40000) * item[2]
		end
	end
	return total
end
local function count(node): number
	local n = 0
	for _, kid in node:GetChildren() do n += 1 + count(kid) end
	return n
end
local problems = 0

for _, name in if #names > 0 then names else everything do
	local config = if name == "aura" then { duration = 3, hit = 1.5 } else Config.abilities[name]
	local times, frames, labels, peak = {}, {}, {}, 0
	if options.play then
		for t = 0, config.duration - 0.02, 1 / 24 do table.insert(times, t) end
	elseif options.times then
		for t in options.times:gmatch("[%d%.]+") do table.insert(times, tonumber(t)) end
	else
		for _, k in { 0.35, 0.62, 0.9 } do table.insert(times, config.hit * k) end
		for _, k in { 0.03, 0.12, 0.4 } do table.insert(times, config.hit + k) end
	end
	local stop: (() -> ())? = nil
	local function begin()
		if name == "aura" then
			local root = new("Part")
			root.CFrame, root.Position, root.Size = origin, origin.Position, V3.new(2, 2, 1)
			root.Parent = new("Folder")
			stop = Aura.attach(root, "fogo", 1.3)
		else
			Abilities.play(name, { origin = origin, target = target }, 7)
		end
	end
	-- Audit run: the brightest growth must coincide with the damage, and the object count must stay sane.
	begin()
	local brightest, before, at, objects = 0, 0, 0, 0
	for step = 1, math.floor(config.duration * 60) - 1 do
		if render then render(1 / 60) end
		local now = area(snapshot())
		if now - before > brightest then brightest, at = now - before, step / 60 end
		before = now
		objects = math.max(objects, count(world))
	end
	if stop then stop() end
	for _ = 1, 60 do if render then render(1 / 30) end end
	local notes = {}
	if name ~= "aura" and math.abs(at - config.hit) > 0.12 then
		table.insert(notes, string.format("the picture lands at %.2f s but the damage is at %.2f s", at, config.hit))
	end
	if objects > 2200 then table.insert(notes, `{objects} objects at once (keep under 2200)`) end
	if #world:GetChildren() > 0 then table.insert(notes, "instances left behind") end
	problems += #notes
	print(`{if #notes == 0 then "ok  " else "VER "} {name}: hit seen at {string.format("%.2f", at)} s, {objects} objects at most`)
	for _, note in notes do print("       - " .. note) end
	look(options.view or BEST[name] or "side")
	begin()
	local clock = 0
	for _, time in times do
		while clock < time do
			clock += 1 / 120
			if render then render(1 / 120) end
		end
		local shot = snapshot()
		peak = math.max(peak, #shot)
		table.insert(frames, shot)
		table.insert(labels, string.format("%.2f s", time))
	end
	if stop then stop() end
	while render do render(1 / 30) end
	local html = fs.readFile("scripts/preview_vfx.html"):gsub("__DATA__", function()
		return serde.encode("json", { name = name, frames = frames, labels = labels, grid = floor(), w = W, h = H, play = options.play ~= nil })
	end)
	fs.writeFile(`{outDir}/{name}{if options.play then "_play" else ""}.html`, html)
	look("side")
end
print(`{problems} problemas`)
