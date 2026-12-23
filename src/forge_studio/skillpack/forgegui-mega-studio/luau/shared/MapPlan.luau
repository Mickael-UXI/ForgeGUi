--!strict
-- Pure layout: MapConfig in, a list of pieces and solid blocks out. The game builds it and the offline pictures draw it, from this same file.
-- The lane runs to -z. The lobby is on the +z side, stage 1 starts at z = 0.
local MapConfig = require(script.Parent.MapConfig)
local MapProps = require(script.Parent.MapProps)

export type Prop = { name: string, x: number, y: number, z: number, turn: number, scale: number, zone: string }
export type Solid = { x: number, y: number, z: number, w: number, h: number, d: number, zone: string }
export type Paint = { x: number, y: number, z: number, w: number, h: number, d: number, color: string }
export type Zone = { id: string, mood: string, from: number, to: number } -- from is nearer the lobby, so from > to
export type Plan = { props: { Prop }, solids: { Solid }, paint: { Paint }, zones: { Zone }, stages: { number }, spawn: { number }, length: number }

local MapPlan = {}
local GOLDEN = 0.618034

function MapPlan.build(config: typeof(MapConfig)?): Plan
	local C = config or MapConfig
	local row, half = C.row, C.half
	local one, two = C.terrace[1], C.terrace[2]
	local plan: Plan = { props = {}, solids = {}, paint = {}, zones = {}, stages = {}, spawn = { 0, 5, row * (C.lobby.rows - 1.25) }, length = 0 }
	local drawn = 0
	local function roll(low: number?, high: number?): number -- same seed, same map
		drawn += 1
		local x = math.sin(drawn * 12.9898 + C.seed * 78.233) * 43758.5453
		x -= math.floor(x)
		local a = low or 0
		return a + ((high or 1) - a) * x
	end
	local function choose(list: { MapConfig.Choice }): string
		local total = 0
		for _, option in list do
			total += option.weight
		end
		local x = roll(0, total)
		for _, option in list do
			x -= option.weight
			if x <= 0 then
				return option.prop
			end
		end
		return list[#list].prop
	end
	local zone = "Lobby"
	local function put(name: string, x: number, y: number, z: number, turn: number?, scale: number?)
		table.insert(plan.props, { name = name, x = x, y = y, z = z, turn = turn or 0, scale = scale or 1, zone = zone })
	end
	local function solid(x: number, y: number, z: number, w: number, h: number, d: number)
		table.insert(plan.solids, { x = x, y = y, z = z, w = w, h = h, d = d, zone = zone })
	end
	local function quarter(): number -- studs stay square to the ground, so only quarter turns
		return math.floor(roll(0, 3.999)) * 90
	end

	-- things already standing, so nothing grows inside a house
	local taken: { { x: number, z: number, r: number } } = {}
	local function free(x: number, z: number, r: number): boolean
		for i = #taken, math.max(1, #taken - 260), -1 do
			local other = taken[i]
			if (other.x - x) ^ 2 + (other.z - z) ^ 2 < (other.r + r) ^ 2 then
				return false
			end
		end
		return true
	end
	local function radius(name: string, tight: number): number
		local size = MapProps[name].size
		return math.max(size[1], size[3]) / 2 * tight
	end
	-- A tree may touch the next crown (tight < 1), a house may not.
	local function plant(name: string, x: number, y: number, z: number, tight: number, turn: number?): boolean
		local r = radius(name, tight)
		if not free(x, z, r) then
			return false
		end
		table.insert(taken, { x = x, z = z, r = r })
		put(name, x, y, z, turn or quarter())
		return true
	end

	local function ground(id: string, z: number, wide: number, previous: string?)
		for x = -wide + row / 2, wide - row / 2, row do
			-- the first slabs of a biome still show the one before, in a broken line
			put("Chao" .. (if previous and roll() < 0.45 then previous else id), x, -2, z, quarter())
		end
		solid(0, -2, z, wide * 2, 4, row)
		for _, side in { -1, 1 } do
			local edge = side * wide
			local face = side * 90 -- the front of every piece looks at the lane
			put((if roll() < 0.5 then "Barranco" else "Barranco2") .. id, edge, one.height - 20, z, face)
			local inner = edge + side * 6
			put("ChaoLonge" .. id, inner + side * 16, one.height - 4, z, quarter())
			solid(edge + side * (one.depth + 6) / 2 - side * 1, one.height / 2, z, one.depth + 6, one.height, row)
			local back = edge + side * one.depth
			put((if roll() < 0.5 then "Barranco" else "Barranco2") .. id, back, two.height - 20, z, face)
			put("ChaoLonge" .. id, back + side * 22, two.height - 4, z, quarter())
			put("ChaoLonge" .. id, back + side * 54, two.height - 4, z, quarter())
			solid(back + side * two.depth / 2, two.height / 2, z, two.depth, two.height, row)
		end
	end

	-- one side of one row: fence, flowers in clumps, trees with room between them
	local function dress(biome: MapConfig.Biome, z: number, side: number, wide: number)
		local edge = side * wide
		local shelf, top = one.height, two.height
		for k = 0, 3 do
			if roll() < 0.7 then
				put("Cerca", edge + side * 3.5, shelf, z - row / 2 + 4 + k * 8, 90)
			end
		end
		for _ = 1, 2 do
			local x, at = edge + side * roll(18, one.depth - 7), z + roll(-15, 15)
			plant(choose(biome.ledge), x, shelf, at, 0.62)
		end
		for _ = 1, 3 do -- a clump, then empty grass: evenly spread flowers look like wallpaper
			local x, at, kind = edge + side * roll(7, one.depth - 5), z + roll(-15, 15), choose(biome.garden)
			for _ = 1, math.floor(roll(1, 3.99)) do
				plant(if roll() < 0.7 then kind else choose(biome.garden), x + roll(-4, 4), shelf, at + roll(-4, 4), 0.7)
			end
		end
		local back = edge + side * one.depth
		for _ = 1, 7 do
			local tree = choose(biome.crowd)
			plant(if MapProps[tree .. "Longe"] then tree .. "Longe" else tree, back + side * roll(9, two.depth - 5), top, z + roll(-16, 16), 0.72)
		end
		for _ = 1, 4 do
			plant(choose(biome.garden), back + side * roll(5, 40), top, z + roll(-16, 16), 0.8)
		end
	end

	-- lobby: a wide square with stalls, a path to the lane and the two houses of the village
	local home = C.biomes[1]
	for i = 1, C.lobby.rows do
		local z = (i - 0.5) * row
		ground(C.lobby.biome, z, C.lobby.half)
		for _, side in { -1, 1 } do
			if i == 2 then
				plant(if side < 0 then "CasaTelha" else "CasaAzul", side * (C.lobby.half + 20), one.height, z, 1, side * 90)
			end
		end
	end
	for i = 1, C.lobby.rows - 1 do
		put("Caminho", 0, -1.9, (i - 0.5) * row)
	end
	for i, stall in { "Barraca", "BarracaAzul" } do
		local side = if i == 1 then -1 else 1
		plant(stall, side * 34, 0, row * 1.6, 1, side * 90)
		plant("Mangueira", side * 48, 0, row * 2.7, 0.8)
		plant("IpeRosa", side * 49, 0, row * 0.55, 0.8)
		plant("Feno", side * 52, 0, row * 1.95, 1, 90)
		plant("Lampiao", side * 19, 0, row * 0.5, 1, side * 90)
		plant("Lampiao", side * 19, 0, row * 2.2, 1, side * 90)
		put((if i == 1 then "Barranco" else "Barranco2") .. C.lobby.biome, side * (half + 16), one.height - 20, 0, 180) -- shoulders where the square becomes the lane
		put("Barranco" .. C.lobby.biome, side * (half + 48), one.height - 20, 0, 180)
	end
	plant("Poco", -30, 0, row * 3.1, 1)
	for i = 1, 14 do
		plant(choose(home.low), (if i % 2 == 0 then 1 else -1) * roll(20, 56), 0, roll(6, row * C.lobby.rows - 12), 1)
	end
	for i = 1, C.lobby.rows do
		for _, side in { -1, 1 } do
			dress(home, (i - 0.5) * row, side, C.lobby.half)
		end
	end
	for k = 0, 3 do -- the village is closed behind the spawn
		put("Barranco" .. C.lobby.biome, -48 + 32 * k, one.height - 20, C.lobby.rows * row, 0)
	end
	solid(0, one.height / 2, C.lobby.rows * row + 3, C.lobby.half * 2, one.height, 6)
	table.insert(plan.zones, { id = "Lobby", mood = home.mood, from = C.lobby.rows * row, to = 0 })

	-- the lane
	local z, stage, story = 0, 0, 0
	for index, biome in C.biomes do
		zone = biome.id
		local length = biome.stages * C.stage
		local first = z
		table.insert(plan.zones, { id = biome.id, mood = biome.mood, from = z, to = z - length })
		put(biome.gate, 0, 0, z - 1, 180)
		solid(-22, 10, z - 1, 5, 20, 5)
		solid(22, 10, z - 1, 5, 20, 5)
		-- the landmark stands on the side the eye is not used to, at the middle of the biome
		local side = if index % 2 == 0 then -1 else 1
		local high = biome.landmark == "Balao"
		local mark = side * (half + one.depth + 24)
		if not high then
			table.insert(taken, { x = mark, z = z - length * 0.55, r = radius(biome.landmark, 0.9) })
		end
		put(biome.landmark, mark, if high then two.height + 34 else two.height, z - length * 0.55, side * 90)
		if biome.landmark == "Moinho" then
			put("MoinhoPas", mark - side * 7, two.height + 15, z - length * 0.55, side * 90)
		end
		for i = 1, length / row do
			local at = first - (i - 0.5) * row
			ground(biome.id, at, half, if index > 1 and i == 1 then C.biomes[index - 1].id else nil)
			for _, s in { -1, 1 } do
				if i % 3 == 1 then -- built things first, so the plants grow around them
					story += 1
					plant(biome.stories[(story - 1) % #biome.stories + 1], s * (half + 21), one.height, at + roll(-6, 6), 1, s * 90)
				end
				-- trees at the foot of the cliff: one at a time, never in front of each other
				if biome.river and s < 0 then
					put("Rio" .. biome.id, -half + 6, -1.7, at)
					if roll() < 0.8 then
						put("Vitoria", -half + 5 + roll(-1, 1), 0, at + roll(-12, 12), quarter())
					end
					if i % 4 == 2 then
						put("Canoa", -half + 6, 0, at, 0)
					end
				elseif (i + (if s < 0 then 0 else 1)) % 2 == 0 then
					plant(choose(biome.foot), s * (half - roll(4.5, 7)), 0, at + roll(-9, 9), 0.8)
				else
					plant(choose(biome.low), s * (half - roll(4, 9)), 0, at + roll(-9, 9), 1)
				end
				dress(biome, at, s, half)
			end
			for k = 1, 4 do -- inside the lane only knee-high plants, away from the running line
				local x = ((k * GOLDEN + i * 0.37) % 1 * 2 - 1) * (half - 9)
				if math.abs(x) > 5 then
					plant(choose(biome.low), x, 0, at + roll(-15, 15), 1)
				end
			end
			for _, s in { -1, 1 } do -- a near range and a taller far one, half a step apart, so the horizon has no holes
				local far = i % 2 == 0
				put((if roll() < 0.5 then "Serra" else "Serra2") .. biome.id, s * (half + one.depth + two.depth + (if far then roll(62, 84) else roll(16, 28))), two.height - 14, at + roll(-10, 10), s * 90, if far then roll(1.3, 1.8) else roll(0.7, 1.05))
			end
			if roll() < 0.8 then
				put(if roll() < 0.4 then "NuvemGrande" else "Nuvem", (if roll() < 0.5 then -1 else 1) * roll(40, 170), roll(92, 138), at + roll(-14, 14), if roll() < 0.5 then 0 else 180)
			end
		end
		for i = 0, biome.stages - 1 do
			local line = first - i * C.stage
			stage += 1
			table.insert(plan.stages, line)
			table.insert(plan.paint, { x = 0, y = 0.06, z = line, w = half * 2 - 6, h = 0.12, d = 1, color = C.lines })
			for _, s in { -1, 1 } do
				put("Mastro", s * (half + 5), one.height, line - 0.5)
			end
			if i == 0 or i == 2 then
				put("Bandeirinhas", 0, one.height + 8, line - 0.5)
			end
		end
		z -= length
	end
	plan.length = -z

	-- the end: a wall, a wide view and the trophy
	local last = C.biomes[#C.biomes].id
	put("Trofeu", 0, 0, z + 34, 180)
	put("Barranco" .. last, -16, 0, z, 180)
	put("Barranco2" .. last, 16, 0, z, 180)
	put("Chao" .. last, -16, one.height - 2, z - 22)
	put("Chao" .. last, 16, one.height - 2, z - 22)
	put("Serra" .. last, 0, one.height - 10, z - 70, 180, 1.6)
	solid(0, one.height, z - 3, half * 2, one.height * 2, 6)
	return plan
end

-- Which stage a player reached, from the position alone: nothing to touch, nothing to fake with a Touched event.
function MapPlan.stageAt(plan: Plan, z: number): number
	local reached = 0
	for i, line in plan.stages do
		if z <= line then
			reached = i
		end
	end
	return reached
end

function MapPlan.zoneAt(plan: Plan, z: number): Zone
	for _, zone in plan.zones do
		if z > zone.to then
			return zone
		end
	end
	return plan.zones[#plan.zones]
end

return MapPlan
