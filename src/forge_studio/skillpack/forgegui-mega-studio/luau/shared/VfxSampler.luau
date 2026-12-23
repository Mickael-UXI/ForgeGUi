--!strict
-- Pure math: an effect at time t becomes a list of shapes to draw. The game and the offline preview share this file.
local AnimMath = require(script.Parent.AnimMath)

-- Every layer lives from `from` to `to` (seconds). Pairs {a, b} go from a to b during that life.
export type Layer = {
	shape: string,
	motion: string, -- still | place | expand | vortex | burst | rain | helix | slash | fan | chain | gather | orbit
	from: number,
	to: number,
	size: { number }, -- width, height, depth in studs
	colors: { string }, -- hex; more than one is spread over the items
	count: number?,
	seed: number?,
	radius: { number }?,
	height: { number }?,
	spin: number?, -- turns per second
	tilt: { number }?, -- degrees away from the center
	arc: { number }?, -- degrees covered, for slash and fan
	at: { number }?, -- offset x, y, z from the origin of the effect
	turn: { number }?, -- fixed rotation in degrees
	grow: string?, -- ease used to appear
	appear: number?, -- seconds to reach full size
	vanish: number?, -- seconds to leave
	stagger: number?, -- the last item starts this much later than the first
	jitter: number?, -- 0..1, how uneven sizes and places are
	speed: { number }?, -- burst: slowest and fastest, studs per second
	gravity: number?,
	fade: { number }?, -- transparency at birth and at death
	matte: boolean?, -- true: painted plastic instead of Neon
	face: boolean?, -- true: always turned to the camera, for flat drawings
	flap: { number }?, -- fan: degrees, times per second
	jump: number?, -- times per second everything random is drawn again: lightning, sparks
	flicker: { number }?, -- times per second and how much the width changes: beams, flames
	turns: number?, -- chain: coils around the center
	head: string?,
	tail: string?,
}
export type Effect = { duration: number, layers: { Layer }, marks: { { any } }?, light: { any }? }
export type Item = { shape: string, cf: CFrame, size: Vector3, color: string, transparency: number, matte: boolean, face: boolean }

local TAU = 2 * math.pi
local VfxSampler = {}

-- Repeatable random number in 0..1 for item i and purpose k: no state, so any frame can be drawn alone.
local function noise(seed: number, i: number, k: number): number
	local x = math.sin(i * 12.9898 + k * 78.233 + seed * 37.719) * 43758.5453
	return x - math.floor(x)
end

local function lerp(pair: { number }?, x: number, rest: number): number
	return if pair then pair[1] + ((pair[2] or pair[1]) - pair[1]) * x else rest
end

local function around(angle: number): CFrame -- faces outward from the center
	return CFrame.fromOrientation(0, angle, 0)
end

-- Rotation whose up vector is `up`; used for things that point somewhere.
local function pointing(up: Vector3): CFrame
	local y = up.Unit
	local x = if math.abs(y.Y) > 0.99 then Vector3.xAxis else Vector3.yAxis:Cross(y).Unit
	return CFrame.fromMatrix(Vector3.zero, x, y, x:Cross(y))
end

function VfxSampler.count(effect: Effect, quality: number): number
	local total = 0
	for _, layer in effect.layers do
		local n = layer.count or 1
		total += if n > 8 then math.ceil(n * quality) else n
	end
	return total
end

local function chainPoint(layer: Layer, s: number): Vector3 -- s: 0 tail end .. 1 head end of the path
	local a = s * (layer.turns or 2) * TAU + math.rad(104)
	local r = lerp(layer.radius, s, 5)
	return Vector3.new(math.sin(a) * r, lerp(layer.height, s ^ 1.15, 0) + math.sin(s * 9) * 0.25, -math.cos(a) * r)
end

-- Appends the items of the effect at time t to `out`.
function VfxSampler.sample(effect: Effect, t: number, quality: number, out: { Item }): { Item }
	table.clear(out)
	for layerIndex, layer in effect.layers do
		if t < layer.from or t > layer.to then
			continue
		end
		local asked = layer.count or 1
		local count = if asked > 8 then math.ceil(asked * quality) else asked
		local seed = layer.seed or layerIndex
		local jitter = layer.jitter or 0
		local appear, vanish = layer.appear or 0.25, layer.vanish or 0.25
		local grow = AnimMath.Ease[layer.grow or "outBack"]
		local stagger = layer.stagger or 0
		local at = layer.at or { 0, 0, 0 }
		local turn = layer.turn or { 0, 0, 0 }
		local base = CFrame.new(at[1], at[2], at[3]) * CFrame.fromOrientation(math.rad(turn[1]), math.rad(turn[2]), math.rad(turn[3]))
		local spin = (layer.spin or 0) * TAU
		local size = Vector3.new(layer.size[1], layer.size[2], layer.size[3])
		for i = 1, count do
			local k = if count > 1 then (i - 1) / (count - 1) else 0
			local born = layer.from + stagger * k
			local age, life = t - born, layer.to - born
			if age < 0 or life <= 0 then
				continue
			end
			local x = math.clamp(age / life, 0, 1)
			local roll = if layer.jump then seed + 17 * math.floor(age * layer.jump) else seed
			local n1, n2, n3 = noise(roll, i, 1), noise(roll, i, 2), noise(roll, i, 3)
			local scale = (1 + (n1 - 0.5) * jitter)
				* grow(math.clamp(age / math.max(appear, 1e-3), 0, 1))
				* math.clamp((layer.to - t) / math.max(vanish, 1e-3), 0, 1)
			local shape, cf = layer.shape, CFrame.identity
			local dims = size
			local flicker = layer.flicker
			if flicker then
				local wide = 1 + (noise(seed + math.floor(age * flicker[1]), i, 4) - 0.5) * 2 * flicker[2]
				dims = Vector3.new(size.X * wide, size.Y, size.Z * wide)
			end
			local motion = layer.motion
			local turnAngle = TAU * ((i - 1) / count) + (n2 - 0.5) * jitter * TAU / count
			if motion == "still" then
				cf = CFrame.fromOrientation(0, spin * age, 0)
			elseif motion == "place" then
				local r = lerp(layer.radius, if jitter > 0 then n3 else k, 4)
				local tilt = lerp(layer.tilt, AnimMath.Ease.outCubic(math.clamp(age / math.max(appear * 2.5, 1e-3), 0, 1)), 0)
				cf = around(turnAngle + spin * age) * CFrame.new(0, lerp(layer.height, n1, 0), -r) * CFrame.fromOrientation(math.rad(-tilt), 0, 0)
			elseif motion == "expand" then
				local d = lerp(layer.radius, AnimMath.Ease.outExpo(x), 1) * 2
				dims = Vector3.new(size.X * d, size.Y, size.Z * d)
				cf = CFrame.new(0, lerp(layer.height, x, 0), 0) * CFrame.fromOrientation(0, spin * age + n1 * TAU, 0)
				scale = 1
			elseif motion == "vortex" then
				local climb = (n1 + age * (0.12 + 0.1 * n2)) % 1
				local r = lerp(layer.radius, climb, 5) * (1 - jitter * 0.45 * n3)
				local a = turnAngle + spin * age * (0.8 + 0.5 * n3)
				cf = around(a)
					* CFrame.new(0, lerp(layer.height, climb, 0), -r)
					* CFrame.fromOrientation(age * (2 + 4 * n1), age * (1 + 3 * n2) + n3 * TAU, n1 * TAU)
				scale *= math.min(1, climb * 7, (1 - climb) * 7)
			elseif motion == "burst" then
				local speed = lerp(layer.speed, n1, 20)
				local up = math.rad(lerp(layer.tilt, n2, 35))
				local dir = around(turnAngle) * Vector3.new(0, math.sin(up), -math.cos(up))
				local drag = 1 - math.exp(-3 * age)
				local p = dir * speed * drag / 3 - Vector3.yAxis * (layer.gravity or 0) * age * age / 2
				p = Vector3.new(p.X, math.max(p.Y, -at[2] + 0.1), p.Z)
				cf = CFrame.new(p) * (if layer.gravity then CFrame.fromOrientation(age * 9 * n1, age * 7 * n2, n3 * TAU) else pointing(dir))
				scale *= 1 - x * 0.6
			elseif motion == "rain" then
				local fall = (n1 + age * (0.5 + 0.35 * n2)) % 1
				local r = math.sqrt(n3) * lerp(layer.radius, 0, 8)
				cf = around(turnAngle * 7.31) * CFrame.new(0, lerp(layer.height, fall, 0), -r) * CFrame.fromOrientation(0, n2 * TAU, 0)
				scale *= math.min(1, fall * 6, (1 - fall) * 6)
			elseif motion == "gather" then -- pulled to the center on a closing spiral, faster and faster
				local pull = AnimMath.Ease.inCubic(x)
				local r = lerp(layer.radius, pull, 8) * (0.7 + 0.6 * n3)
				local high = lerp(layer.height, n1, 0)
				cf = around(turnAngle + spin * age * (1 + pull)) * CFrame.new(0, high * (1 - pull), -r) * CFrame.fromOrientation(math.rad(90 * pull), 0, math.rad((n2 - 0.5) * 70))
				scale *= math.min(1, (1 - x) * 5)
			elseif motion == "orbit" then -- thin streaks, each on a tilted ring of its own
				local r = lerp(layer.radius, x, 5) * (1 - jitter * 0.4 * n3)
				local lean = math.rad(lerp(layer.tilt, n1, 25))
				cf = CFrame.new(0, lerp(layer.height, n2, 0), 0) * around(n3 * TAU) * CFrame.fromOrientation(lean, 0, 0) * CFrame.fromOrientation(0, spin * age * (0.8 + 0.5 * n1) + turnAngle, 0)
				dims = Vector3.new(size.X * r * 2, size.Y, size.Z * r * 2)
			elseif motion == "helix" then
				cf = CFrame.new(0, lerp(layer.height, x, 0), 0) * CFrame.fromOrientation(0, spin * age + TAU * (i - 1) / count, 0)
				local r = lerp(layer.radius, AnimMath.Ease.outCubic(math.clamp(age / 0.6, 0, 1)), 1)
				dims = Vector3.new(size.X * r, size.Y, size.Z * r)
			elseif motion == "slash" then
				local a = lerp(layer.arc, AnimMath.Ease.outCubic(x), 0)
				cf = CFrame.fromOrientation(0, math.rad(a), 0)
				scale = 1
				dims = Vector3.new(size.X, size.Y * (1 - x * 0.7), size.Z)
			elseif motion == "fan" then
				local spread = lerp(layer.arc, k, 0)
				local flap = layer.flap or { 0, 0 }
				local beat = flap[1] * math.sin(TAU * flap[2] * age - k * 0.9)
				cf = CFrame.fromOrientation(0, 0, math.rad(spread + beat * (0.4 + 0.6 * k))) * CFrame.new(0, size.Y * 0.5 * scale + lerp(layer.radius, k, 0), k * 0.25)
				dims = size * (0.6 + 0.4 * math.sin(math.pi * (0.25 + 0.6 * k)))
			elseif motion == "chain" then
				-- item 1 is the head. The body follows the same spiral a fixed distance behind.
				local reach = AnimMath.Ease.inOutSine(math.clamp(age / appear, 0, 1))
				local gap = 0.94 / count
				local s = reach - (i - 1) * gap
				if s <= 0.005 then
					continue
				end
				local p, q = chainPoint(layer, s), chainPoint(layer, s + 0.012)
				local forward = (q - p).Unit
				local sideAxis = forward:Cross(Vector3.yAxis).Unit
				cf = CFrame.fromMatrix(p, sideAxis, sideAxis:Cross(forward), -forward)
				if i == 1 then
					shape = layer.head or shape
					cf *= CFrame.fromOrientation(math.rad(-4 + 7 * math.sin(age * 3)), math.rad(6 * math.sin(age * 2.1)), 0)
					dims = size * 2.35
				elseif i == count then
					shape = layer.tail or shape
				else
					local thin = 1 - 0.7 * k ^ 1.6
					dims = Vector3.new(size.X * thin, size.Y * thin, size.Z)
				end
				scale = math.clamp((layer.to - t) / math.max(vanish, 1e-3) * 1.6 - k * 0.6, 0, 1)
			else
				error(`unknown motion {motion}`)
			end
			if scale > 0.01 then
				table.insert(out, {
					shape = shape,
					cf = base * cf,
					size = dims * scale,
					color = layer.colors[1 + math.floor(n2 * #layer.colors) % #layer.colors],
					transparency = math.clamp(lerp(layer.fade, x, 0), 0, 1),
					matte = layer.matte == true,
					face = layer.face == true,
				})
			end
		end
	end
	return out
end

return VfxSampler
