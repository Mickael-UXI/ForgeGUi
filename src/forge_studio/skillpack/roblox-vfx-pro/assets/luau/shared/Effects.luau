--!strict
-- Building blocks: each one is a function (stage, start time, where, look). Abilities only combine them.
-- Lines and blades are Beams without texture: tapered at the ends, dark layer behind, white core in front.
local Stage = require(script.Parent.Stage) :: any
local Config = require(script.Parent.VfxConfig) :: any

type Palette = { core: Color3, main: Color3, deep: Color3, dark: Color3 }
local ease = Stage.ease

local Effects = {}

local function solid(color: Color3): ColorSequence
	return ColorSequence.new(color)
end

-- Invisible anchored part whose only job is to hold attachments.
local function anchor(stage: any, cframe: CFrame): Part
	return stage.add("Part", {
		Name = "Anchor", Anchored = true, CanCollide = false, CanQuery = false, CanTouch = false, CastShadow = false,
		Transparency = 1, Size = Vector3.new(0.2, 0.2, 0.2), CFrame = cframe,
	})
end

local function beam(stage: any, a: Attachment, b: Attachment, color: Color3, light: number, z: number, segments: number): Beam
	return stage.add("Beam", {
		Attachment0 = a, Attachment1 = b, Color = solid(color), LightEmission = light, LightInfluence = 0, Brightness = if light > 0 then 2 else 1,
		FaceCamera = true, Segments = segments, ZOffset = z, Width0 = 0, Width1 = 0, Transparency = NumberSequence.new(0),
	}, a.Parent)
end

-- Straight streak that tapers at both ends: spears, speed lines, sparks. Returns its setter.
export type Streak = (from: Vector3, to: Vector3, width: number, alpha: number) -> ()
function Effects.streak(stage: any, color: Color3, light: number, z: number): Streak
	local part = anchor(stage, CFrame.identity)
	local a, m, b = stage.add("Attachment", {}, part), stage.add("Attachment", {}, part), stage.add("Attachment", {}, part)
	local first, second = beam(stage, a, m, color, light, z, 1), beam(stage, m, b, color, light, z, 1)
	return function(from, to, width, alpha)
		a.WorldPosition, m.WorldPosition, b.WorldPosition = from, from:Lerp(to, 0.62), to
		first.Width1, second.Width0 = width, width
		local see = NumberSequence.new(1 - alpha)
		first.Transparency, second.Transparency = see, see
		first.Enabled, second.Enabled = alpha > 0.01, alpha > 0.01
	end
end

-- Crescent slash. cframe: centre of the swing, LookVector = direction of the cut, UpVector = normal of its plane.
-- from/to in degrees around that normal (0 = straight ahead, + = left).
export type Slash = { radius: number, from: number, to: number, width: number, time: number, linger: number }
function Effects.slash(stage: any, start: number, cframe: CFrame, palette: Palette, o: Slash)
	local layers = {
		{ color = palette.dark, light = 0, width = 1.5, radius = 1.03, z = -0.2, late = 0.05 },
		{ color = palette.deep, light = 0.6, width = 1.15, radius = 1.0, z = 0, late = 0.02 },
		{ color = palette.main, light = 1, width = 0.72, radius = 0.98, z = 0.2, late = 0 },
		{ color = palette.core, light = 1, width = 0.26, radius = 1.0, z = 0.4, late = 0 },
	}
	for _, layer in layers do
		local part = anchor(stage, cframe)
		local points = {}
		for i = 1, 3 do
			points[i] = stage.add("Attachment", {}, part)
		end
		local one, two = beam(stage, points[1], points[2], layer.color, layer.light, layer.z, 14), beam(stage, points[2], points[3], layer.color, layer.light, layer.z, 14)
		one.Enabled, two.Enabled = false, false
		local radius = o.radius * layer.radius
		stage.during(start + layer.late, o.time + o.linger, function(_: number, elapsed: number)
			local swing = ease.snap(math.min(elapsed / o.time, 1))
			local leave = math.clamp((elapsed - o.time * 0.7) / o.linger, 0, 1)
			-- The head races ahead, the tail follows: the blade eats its own trail.
			local head = o.from + (o.to - o.from) * swing
			local tail = o.from + (o.to - o.from) * ease.out(leave) * 0.92
			local bulge = tail + (head - tail) * 0.66 -- thickest near the head
			for i, degrees in { tail, bulge, head } do
				local a = math.rad(degrees)
				local out = Vector3.new(-math.sin(a), 0, -math.cos(a))
				local along = Vector3.new(-math.cos(a), 0, math.sin(a)) * math.sign(o.to - o.from)
				points[i].CFrame = CFrame.fromMatrix(out * radius * (1 + leave * 0.12), along, Vector3.yAxis)
			end
			local function handle(d: number): number
				return 4 / 3 * math.tan(math.rad(math.abs(d)) / 4) * radius
			end
			one.CurveSize0, one.CurveSize1 = handle(bulge - tail), handle(bulge - tail)
			two.CurveSize0, two.CurveSize1 = handle(head - bulge), handle(head - bulge)
			local width = o.width * layer.width * (1 - leave) ^ 1.4
			one.Width1, two.Width0 = width, width
			one.Enabled, two.Enabled = leave < 1, leave < 1
			-- the tail end fades; the head stays sharp
			one.Transparency = NumberSequence.new(math.min(1, 0.55 + leave * 0.45), leave * leave)
			two.Transparency = NumberSequence.new(leave * leave)
		end)
	end
end

-- Column of light between two points: grows thin -> thick -> thread.
function Effects.pillar(stage: any, start: number, from: Vector3, to: Vector3, palette: Palette, width: number, time: number)
	-- Many thin steps of transparency give a soft edge without any texture.
	local layers = {
		{ color = palette.dark, light = 0, width = 1.5, z = -0.4, see = 0.55 }, { color = palette.deep, light = 0.8, width = 1.32, z = -0.1, see = 0.8 },
		{ color = palette.deep, light = 0.8, width = 1.14, z = 0, see = 0.7 }, { color = palette.deep, light = 0.9, width = 0.96, z = 0.1, see = 0.6 },
		{ color = palette.main, light = 1, width = 0.78, z = 0.2, see = 0.6 }, { color = palette.main, light = 1, width = 0.6, z = 0.3, see = 0.5 },
		{ color = palette.core, light = 1, width = 0.42, z = 0.5, see = 0.35 }, { color = palette.core, light = 1, width = 0.24, z = 0.6, see = 0 },
	}
	for _, layer in layers do
		local part = anchor(stage, CFrame.identity)
		local a, b = stage.add("Attachment", {}, part), stage.add("Attachment", {}, part)
		a.WorldPosition, b.WorldPosition = from, to
		local ray = beam(stage, a, b, layer.color, layer.light, layer.z, 1)
		ray.Transparency = NumberSequence.new(layer.see)
		stage.during(start, time, function(alpha: number, elapsed: number)
			local body = if alpha < 0.18 then ease.out(alpha / 0.18) else (1 - (alpha - 0.18) / 0.82) ^ 1.6
			local flicker = 1 + 0.08 * math.sin(elapsed * 70 + layer.width * 9)
			ray.Width0, ray.Width1 = width * layer.width * body * flicker, width * layer.width * body * flicker * 1.12
			ray.Enabled = alpha < 1
			b.WorldPosition = from:Lerp(to, math.min(1, alpha / 0.1))
		end)
	end
end

-- Threads winding around a column: they give direction and speed to a flat beam of light.
function Effects.helix(stage: any, start: number, foot: Vector3, height: number, palette: Palette, radius: number, threads: number, time: number)
	for i = 1, threads do
		local streaks = {}
		for k = 1, 7 do
			streaks[k] = Effects.streak(stage, if i % 2 == 0 then palette.core else palette.main, 1, 0.4)
			streaks[k](foot, foot, 0, 0)
		end
		local phase = math.pi * 2 * i / threads
		stage.during(start, time, function(alpha: number, elapsed: number)
			local function place(k: number): Vector3
				local h = k / 7
				local angle = phase + h * 4.2 - elapsed * 13
				local r = radius * (1 + alpha * 0.8) * (0.75 + 0.25 * h)
				return foot + Vector3.new(math.cos(angle) * r, h * height * ease.out(math.min(alpha * 3, 1)), math.sin(angle) * r)
			end
			for k = 1, 7 do
				streaks[k](place(k - 1), place(k + 0.25), 0.55 * (1 - alpha), (1 - alpha) * 0.95)
			end
		end)
	end
end

-- Expanding ring on a surface. cframe.UpVector = normal.
function Effects.shockwave(stage: any, start: number, cframe: CFrame, color: Color3, diameter: number, time: number, thickness: number?)
	local part = stage.add("Part", { Name = "Shockwave", Anchored = true, CanCollide = false, CanQuery = false, CanTouch = false, CastShadow = false, Transparency = 1, Size = Vector3.new(diameter, 0.05, diameter), CFrame = cframe })
	local gui = stage.add("SurfaceGui", { Face = Enum.NormalId.Top, SizingMode = Enum.SurfaceGuiSizingMode.FixedSize, CanvasSize = Vector2.new(500, 500), LightInfluence = 0, Brightness = 2.5, ZOffset = 2 }, part)
	local hoop = stage.add("Frame", { AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), BackgroundTransparency = 1, Size = UDim2.fromScale(0, 0) }, gui)
	stage.add("UICorner", { CornerRadius = UDim.new(0.5, 0) }, hoop)
	local stroke = stage.add("UIStroke", { Color = color, Thickness = 0, Transparency = 1 }, hoop)
	stage.during(start, time, function(alpha: number)
		local k = ease.out(alpha)
		hoop.Size = UDim2.fromScale(k * 0.94, k * 0.94)
		stroke.Thickness = (thickness or 46) * (1 - alpha) ^ 1.5
		stroke.Transparency = alpha ^ 3
	end)
end

-- Star-shaped flash: long and short spikes of different angles. Reads as "hit" in two frames.
function Effects.flare(stage: any, start: number, position: Vector3, palette: Palette, size: number, time: number)
	for i = 1, 9 do
		local direction = stage.random:NextUnitVector()
		direction = Vector3.new(direction.X, math.abs(direction.Y) * 0.9 + 0.1, direction.Z).Unit
		local reach = size * (if i % 3 == 0 then 1 else stage.random:NextNumber(0.35, 0.65))
		local streak = Effects.streak(stage, if i % 2 == 0 then palette.core else palette.main, 1, 0.5)
		streak(position, position, 0, 0)
		stage.during(start, time, function(alpha: number)
			local k = ease.snap(alpha)
			streak(position + direction * reach * alpha * 0.5, position + direction * reach * k, size * 0.13 * (1 - alpha), 1 - alpha ^ 3)
		end)
	end
end

-- Sparks that fly on their own arc and point where they are going.
function Effects.sparks(stage: any, start: number, position: Vector3, palette: Palette, count: number, speed: number, time: number)
	for i = 1, math.max(3, math.floor(count * Config.quality)) do
		local direction = stage.random:NextUnitVector()
		local velocity = Vector3.new(direction.X, math.abs(direction.Y) + 0.25, direction.Z).Unit * speed * stage.random:NextNumber(0.45, 1.1)
		local life = time * stage.random:NextNumber(0.6, 1)
		local streak = Effects.streak(stage, if i % 3 == 0 then palette.core else palette.main, 1, 0.3)
		streak(position, position, 0, 0)
		stage.during(start, life, function(alpha: number, elapsed: number)
			local function place(t: number): Vector3
				return position + velocity * t + Vector3.new(0, -34 * t * t, 0)
			end
			streak(place(math.max(0, elapsed - 0.05)), place(elapsed), 0.28 * (1 - alpha), 1 - alpha ^ 2)
		end)
	end
end

-- Rocks thrown up around the hit, in uneven sizes. They sell the weight of the blow.
function Effects.debris(stage: any, start: number, position: Vector3, color: Color3, count: number, radius: number, time: number)
	for i = 1, math.max(4, math.floor(count * Config.quality)) do
		local size = stage.random:NextNumber(0.35, 1) * (if i % 4 == 0 then 1.9 else 1)
		local wedge = stage.add("WedgePart", { Name = "Rock", Anchored = true, CanCollide = false, CanQuery = false, CanTouch = false, Material = Enum.Material.Slate, Color = color, Transparency = 1, Size = Vector3.new(size, size * 0.7, size * 1.2) })
		local angle, away = math.pi * 2 * (i / count) + stage.random:NextNumber(-0.3, 0.3), stage.random:NextNumber(0.5, 1.15)
		local out = Vector3.new(math.cos(angle), 0, math.sin(angle))
		local up, turn = stage.random:NextNumber(16, 34), stage.random:NextNumber(3, 9)
		stage.during(start, time, function(alpha: number, elapsed: number)
			local height = up * elapsed - 48 * elapsed * elapsed
			wedge.CFrame = CFrame.new(position + out * radius * away * ease.out(alpha) + Vector3.new(0, math.max(height, -size), 0)) * CFrame.Angles(turn * elapsed, angle, turn * elapsed * 0.7)
			wedge.Transparency = math.clamp((alpha - 0.75) / 0.25, 0, 1)
		end)
	end
end

function Effects.light(stage: any, start: number, position: Vector3, color: Color3, brightness: number, range: number, time: number)
	local part = anchor(stage, CFrame.new(position))
	local lamp = stage.add("PointLight", { Color = color, Range = range, Brightness = 0, Shadows = false }, part)
	stage.during(start, time, function(alpha: number)
		lamp.Brightness = brightness * (1 - alpha) ^ 2
	end)
end

-- Streaks of light converging on a point: the "gather" beat. spread = how long the starts are scattered over.
function Effects.gather(stage: any, start: number, centre: Vector3, palette: Palette, radius: number, count: number, spread: number)
	for i = 1, math.max(5, math.floor(count * Config.quality)) do
		local angle = math.pi * 2 * i / count + stage.random:NextNumber(-0.2, 0.2)
		local rim = centre + Vector3.new(math.cos(angle), 0, math.sin(angle)) * radius
		local streak = Effects.streak(stage, if i % 3 == 0 then palette.core else palette.main, 1, 0.2)
		streak(rim, rim, 0, 0)
		stage.during(start + stage.random:NextNumber(0, spread), 0.42, function(alpha: number)
			local head = ease.inn(math.min(alpha * 1.25, 1))
			local rise = Vector3.new(0, 0.3 + math.sin(alpha * math.pi) * 2.5, 0)
			streak(rim:Lerp(centre, ease.inn(alpha)) + rise, rim:Lerp(centre, head) + rise, 0.3, math.sin(alpha * math.pi))
		end)
	end
end

-- Lightning: a broken line that jumps to a new shape every few hundredths, never eased, with thinner branches.
-- Built when it strikes and removed when it ends, because abilities fire many of them in a row.
function Effects.lightning(stage: any, start: number, from: Vector3, to: Vector3, palette: Palette, width: number, time: number, branches: number?)
	local SEGMENTS, BRANCH, JUMP = 9, 4, 0.045
	local axis = to - from
	local side = axis:Cross(if math.abs(axis.Unit.Y) > 0.9 then Vector3.xAxis else Vector3.yAxis).Unit
	local other = axis.Unit:Cross(side)
	local sway = axis.Magnitude * 0.07
	local random = stage.random
	stage.at(start, function()
		local part = anchor(stage, CFrame.new(from))
		local lines: { { joints: { Attachment }, beams: { any }, parent: number? } } = {}
		local function line(count: number, thickness: number, parent: number?)
			local joints: { Attachment }, beams: { any } = {}, {}
			for k = 1, count + 1 do
				joints[k] = stage.add("Attachment", {}, part)
			end
			for _, look in { { palette.dark, 0, -0.2, 2.4 }, { palette.main, 1, 0.1, 1.25 }, { palette.core, 1, 0.4, 0.5 } } :: { { any } } do
				for k = 1, count do
					local w = thickness * look[4]
					local taper = if parent then 1 - (k - 1) / count else 1 -- branches thin out, the main channel does not
					local rest = if parent then 1 - k / count else 1
					table.insert(beams, { beam = beam(stage, joints[k], joints[k + 1], look[1], look[2], look[3], 1), first = w * taper, last = w * rest })
				end
			end
			table.insert(lines, { joints = joints, beams = beams, parent = parent })
		end
		line(SEGMENTS, width)
		for _ = 1, branches or 2 do
			line(BRANCH, width * 0.5, random:NextInteger(3, SEGMENTS - 2))
		end
		local shape = -1
		stage.during(start, time, function(alpha: number, elapsed: number)
			if alpha >= 1 then
				part:Destroy()
				return
			end
			if math.floor(elapsed / JUMP) ~= shape then
				shape = math.floor(elapsed / JUMP)
				for _, item in lines do
					local count = #item.joints - 1
					local origin, goal, loose = from, to, sway
					if item.parent then
						origin = lines[1].joints[item.parent + 1].WorldPosition
						goal = origin + axis * random:NextNumber(0.16, 0.3) + (side * random:NextNumber(-1, 1) + other * random:NextNumber(-1, 1)) * axis.Magnitude * 0.22
						loose = sway * 0.4
					end
					for k = 0, count do
						local fixed = k == 0 or (k == count and not item.parent)
						item.joints[k + 1].WorldPosition = origin:Lerp(goal, k / count) + (side * random:NextNumber(-1, 1) + other * random:NextNumber(-1, 1)) * (if fixed then 0 else loose)
					end
				end
			end
			local power = (1 - alpha) ^ 0.7 * (if shape % 3 == 1 then 0.6 else 1) -- flickers instead of fading smoothly
			local see = NumberSequence.new(1 - power)
			for _, item in lines do
				for _, piece in item.beams do
					piece.beam.Width0, piece.beam.Width1, piece.beam.Transparency = piece.first * power, piece.last * power, see
				end
			end
		end)
	end)
end

-- One tongue of fire: wide and see-through at the root, solid and pointed at the tip, bent by `lean`.
export type Flame = (root: Vector3, tip: Vector3, lean: Vector3, width: number, alpha: number) -> ()
function Effects.flame(stage: any, palette: Palette): Flame
	local part = anchor(stage, CFrame.identity)
	local a, b = stage.add("Attachment", {}, part), stage.add("Attachment", {}, part)
	local layers = {
		{ beam = beam(stage, a, b, palette.dark, 0, -0.3, 8), width = 1.45, see = 0.35 }, { beam = beam(stage, a, b, palette.deep, 0.8, -0.1, 8), width = 1.15, see = 0.35 },
		{ beam = beam(stage, a, b, palette.main, 1, 0.1, 8), width = 0.75, see = 0.2 }, { beam = beam(stage, a, b, palette.core, 1, 0.3, 8), width = 0.28, see = 0.1 },
	}
	local function aim(attachment: Attachment, position: Vector3, direction: Vector3)
		local x = direction.Unit
		local z = x:Cross(if math.abs(x.X) > 0.9 then Vector3.yAxis else Vector3.xAxis).Unit
		attachment.WorldCFrame = CFrame.fromMatrix(position, x, z:Cross(x))
	end
	return function(root, tip, lean, width, alpha)
		local along = tip - root
		aim(a, root, along + lean)
		aim(b, tip, along - lean * 1.4)
		for _, layer in layers do
			layer.beam.Enabled = alpha > 0.02
			layer.beam.CurveSize0, layer.beam.CurveSize1 = along.Magnitude * 0.4, along.Magnitude * 0.4
			layer.beam.Width0 = width * layer.width
			layer.beam.Transparency = NumberSequence.new(1, 1 - alpha * (1 - layer.see))
		end
	end
end

-- Fading copies of the body, for dashes. Call it a few times along the way: at 0, 0.05, 0.1 s.
function Effects.afterimage(stage: any, start: number, character: Model, color: Color3, time: number)
	stage.at(start, function()
		local ghosts: { BasePart } = {}
		for _, part in character:GetChildren() do
			if part:IsA("BasePart") and part.Name ~= "HumanoidRootPart" then
				local ghost = part:Clone()
				ghost:ClearAllChildren()
				ghost.Anchored, ghost.CanCollide, ghost.CanQuery, ghost.CanTouch, ghost.CastShadow = true, false, false, false, false
				ghost.Material, ghost.Color, ghost.Transparency = Enum.Material.Neon, color, 0.45
				ghost.CFrame, ghost.Parent = part.CFrame, stage.folder
				table.insert(ghosts, ghost)
			end
		end
		stage.during(start, time, function(alpha: number)
			for _, ghost in ghosts do
				ghost.Transparency = 0.45 + 0.55 * alpha
			end
		end)
	end)
end

-- The complete hit: anything that lands uses this, scaled.
function Effects.impact(stage: any, start: number, position: Vector3, palette: Palette, size: number)
	local flat = CFrame.new(position + Vector3.new(0, 0.12, 0))
	Effects.flare(stage, start, position, palette, size * 1.5, 0.28)
	Effects.shockwave(stage, start, flat, palette.core, size * 2.4, 0.38, 60)
	Effects.shockwave(stage, start + 0.07, flat, palette.main, size * 3.4, 0.62, 30)
	Effects.sparks(stage, start, position, palette, 16, size * 4.5, 0.7)
	Effects.light(stage, start, position + Vector3.new(0, 2, 0), palette.main, 9, size * 4, 0.6)
	if size >= 5 then
		Effects.debris(stage, start, position, palette.dark:Lerp(Color3.fromRGB(120, 112, 104), 0.7), 14, size, 0.95)
	end
end

return Effects
