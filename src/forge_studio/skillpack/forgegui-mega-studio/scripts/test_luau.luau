-- lune run scripts/test_luau.luau [build folder]
-- Runs the pure modules and builds the rigs outside Studio. It does not prove how things look or perform in Roblox.
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local process = require("@lune/process")
local roblox = require("@lune/roblox")
local serde = require("@lune/serde")

local build = process.args[1]
local checks, failures = 0, 0
local function check(name: string, ok: boolean, detail: any?)
	checks += 1
	if not ok then
		failures += 1
		print(`FAIL {name} {detail or ""}`)
	end
end

local Enums = setmetatable({}, { __index = function(_, group) return setmetatable({}, { __index = function(_, item)
	local ok, value = pcall(function() return (roblox :: any).Enum[group][item] end)
	return if ok then value else item
end }) end })
local cache: { [string]: any } = {}
local function load(name: string): any
	if cache[name] == nil then
		local env: { [string]: any } = { Enum = Enums, script = { Parent = setmetatable({}, { __index = function(_, key) return key end }) }, require = load, warn = print }
		for _, key in { "CFrame", "Vector2", "Vector3", "Color3", "Instance" } do
			env[key] = (roblox :: any)[key]
		end
		env.Font = { new = function() return {} end } -- not part of Lune
		cache[name] = luau.load(fs.readFile(`luau/shared/{name}.luau`), { debugName = name, environment = env })()
	end
	return cache[name]
end

for _, folder in { "shared", "server", "client" } do
	for _, file in fs.readDir(`luau/{folder}`) do
		check(`compile {file}`, (pcall(luau.compile, fs.readFile(`luau/{folder}/{file}`))))
	end
end

-- effects: every shape exists, times are coherent, amount of parts is bounded
local Sampler, Vfx, Shapes = load("VfxSampler"), load("VfxConfig"), load("VfxShapes")
for name, effect in Vfx do
	local peak, items = 0, {}
	for index, layer in effect.layers do
		check(`{name}#{index} shape`, Shapes[layer.shape] ~= nil, layer.shape)
		for _, extra in { layer.head or false, layer.tail or false } do
			check(`{name}#{index} chain shape`, extra == false or Shapes[extra] ~= nil, extra)
		end
		check(`{name}#{index} time`, layer.from < layer.to and layer.to <= effect.duration, `{layer.from}-{layer.to} of {effect.duration}`)
	end
	for step = 0, 60 do
		Sampler.sample(effect, effect.duration * step / 60, 1, items)
		peak = math.max(peak, #items)
		for _, item in items do
			check(`{name} size`, item.size.X > 0 and item.size.Y > 0 and item.size.Z > 0 and item.size.X == item.size.X, item.shape)
		end
	end
	check(`{name} peak`, peak <= 420, peak)
	Sampler.sample(effect, effect.duration * 0.4, 0.27, items)
	print(`{name}: up to {peak} parts, {#items} on a weak phone`)
end

-- comic and boss data point to things that exist
for name, power in load("ComicConfig") do
	check(`comic {name}`, Vfx[power.effect] ~= nil, power.effect)
end
local CUES = { lightning = true, shake = true, rise = true, eyes = true, play = true, roar = true, title = true }
for name, intro in load("BossConfig") do
	local before = -1
	for _, shot in intro.shots do
		check(`{name} shot order`, shot.at > before and shot.at < intro.duration)
		before = shot.at
	end
	for _, cue in intro.cues do
		check(`{name} cue {cue.kind}`, CUES[cue.kind] == true and cue.at < intro.duration)
	end
end

-- daily reward
local Logic, Rewards = load("RewardLogic"), load("RewardConfig")
local DAY, now = Rewards.secondsPerDay, 1_800_000_000
local profile = Logic.new()
for day = 1, 7 do
	local after, reward = Logic.claim(profile, now)
	check(`reward day {day}`, after ~= nil and reward == Rewards.days[day] and after.claimed == day)
	check("reward input untouched", profile.claimed == day - 1)
	profile = after
	check("reward twice in a day", Logic.claim(profile, now + 5) == nil)
	check("reward wait", Logic.status(profile, now).wait > 0 and Logic.status(profile, now).wait <= DAY)
	now += DAY * (if day == 3 then 9 else 1) -- nine days away after day 3: the sequence continues
end
check("reward new round", Logic.status(profile, now).next == 1 and Logic.status(profile, now).claimed == 0)
check("reward clock going back", Logic.claim(profile, now - DAY * 3) == nil)

-- interface: every name, icon and color used by the screens exists in all themes
local Strings, Screens, Tree, TreeLogic, Assets = load("Strings"), load("ScreenConfig"), load("SkillTreeConfig"), load("SkillTreeLogic"), load("Assets")
local COLORS = { "Gold", "Green", "Red", "Blue", "Purple", "Pink", "Orange", "Grey", "Rainbow" }
for name, theme in load("Themes") do
	for _, color in COLORS do
		check(`theme {name} {color}`, theme.paints[color] ~= nil)
	end
	for _, texture in { theme.faceTexture or false, theme.window.texture or false, theme.window.shape or false, theme.header.texture or false } do
		check(`theme {name} texture`, texture == false or Assets.textures[texture] ~= nil, texture)
	end
end
for _, list in { Screens.menu, Screens.offers, Screens.travel, Screens.packs, Screens.passes, Screens.currency, Screens.event } do
	for _, item in list do
		check(`item {item.id}`, Strings.Names[item.id] ~= nil and Assets.emoji[item.icon] ~= nil and table.find(COLORS, item.color) ~= nil)
	end
end
for _, day in Rewards.days do
	check(`day {day.id}`, Assets.emoji[day.icon] ~= nil and table.find(COLORS, day.color) ~= nil)
end
for key, sheet in Assets.sheets do
	check(`sheet {key}`, fs.isFile(`assets/ui/{key}.png`) and #sheet.icons <= sheet.columns ^ 2 and sheet.columns * sheet.cell <= 1024)
	check(`sheet {key} without id`, Assets.icon(sheet.icons[1]) == nil)
	sheet.id = "rbxassetid://1"
	for i, icon in sheet.icons do
		local id, offset, size = Assets.icon(icon)
		check(`icon {icon}`, id == sheet.id and offset.X + size.X <= 1024 and offset.Y + size.Y <= 1024 and offset.X == (i - 1) % sheet.columns * sheet.cell)
		check(`picture {icon}`, fs.isFile(`assets/ui/icons/{icon}.png`) and Assets.emoji[icon] ~= nil)
	end
	sheet.id = ""
end
Assets.icons.Gem = "rbxassetid://2"
check("own picture wins", Assets.icon("Gem") == "rbxassetid://2" and select(2, Assets.icon("Gem")) == nil)
Assets.icons.Gem = nil

-- pets: chances add up, pity holds, the bag refuses what makes no sense and never changes the one it received
local Pets, Bag = load("PetConfig"), load("PetLogic")
for _, list in { Pets.rarities, Pets.mutations } do
	local total = 0
	for _, entry in list do
		total += entry.weight
	end
	check("chances add up to 100", math.abs(total - 100) < 1e-6, total)
end
for _, rarity in Pets.rarities do
	check(`rarity {rarity.id}`, Strings.Rarity[rarity.id] ~= nil and table.find(COLORS, rarity.paint) ~= nil)
end
for _, mutation in Pets.mutations do
	check(`mutation {mutation.id}`, Strings.Mutation[mutation.id] ~= nil)
end
for _, kind in Pets.kinds do
	check(`pet {kind}`, Strings.Names[kind] ~= nil and Assets.emoji[kind] ~= nil)
end
local seed = 7
local function dice(): number -- repeatable numbers from 0 to 1
	seed = (seed * 48271) % 2147483647
	return seed / 2147483647
end
for id, egg in Pets.eggs do
	for _, kind in egg.kinds do
		check(`egg {id}`, table.find(Pets.kinds, kind) ~= nil, kind)
	end
	local pity, seen, dry, longest = {}, {}, 0, 0
	for _ = 1, 40000 do
		local hatched, after = Bag.roll(id, pity, 1, dice)
		pity = after
		seen[hatched.rarity] = (seen[hatched.rarity] or 0) + 1
		dry = if hatched.rarity == "Epic" or hatched.rarity == "Legendary" or hatched.rarity == "Mythic" then 0 else dry + 1
		longest = math.max(longest, dry)
	end
	check(`egg {id} common`, math.abs(seen.Common / 40000 - 0.6) < 0.02, seen.Common)
	check(`egg {id} pity`, longest < 50, longest)
end
check("legendary pity", ({ Legendary = true, Mythic = true })[(Bag.roll("Mata", { Legendary = 499 }, 1, dice)).rarity])
check("luck never hurts", Bag.roll("Mata", {}, 0, function() return 0.7 end).rarity == Bag.roll("Mata", {}, 1, function() return 0.7 end).rarity)
for _, bad in { "Nope", 5, {}, false } do
	check("egg bad input", Bag.roll(bad :: any, {}, 1, dice) == nil)
end
local bag = Bag.new()
for i = 1, bag.capacity do
	bag = Bag.add(bag, `u{i}`, Bag.roll("Rio", {}, 1, dice))
end
check("bag is full", Bag.add(bag, "extra", Bag.roll("Rio", {}, 1, dice)) == nil)
local best = Bag.best(bag)
local working, sum = Bag.team(best)
check("best fills the team", working == bag.slots and Bag.team(bag) == 0)
local ranked = Bag.sorted(best)
check("sorted by strength", ranked[1].equipped and Bag.power(ranked[1]) >= Bag.power(ranked[2]) and sum >= Bag.power(ranked[1]))
check("team is full", Bag.equip(best, ranked[bag.slots + 1].uid) == nil)
check("equipped stays", Bag.release(best, ranked[1].uid) == nil)
local locked = Bag.lock(best, ranked[10].uid)
check("locked stays", Bag.release(locked, ranked[10].uid) == nil and #Bag.release(best, ranked[10].uid).pets == bag.capacity - 1)
for _, bad in { "nope", 5, {}, false } do
	check("bag bad input", Bag.equip(bag, bad :: any) == nil and Bag.lock(bag, bad :: any) == nil and Bag.release(bag, bad :: any) == nil)
end
for key in Assets.textures do
	check(`picture {key}`, fs.isFile(`assets/ui/{key}.png`))
end

-- skill tree: cells do not overlap, children touch their parent, rules resist bad input
local taken = { ["0,0"] = "hub" }
for id, skill in Tree.skills do
	local cell = `{skill.q},{skill.r}`
	check(`skill {id} place`, taken[cell] == nil, taken[cell])
	taken[cell] = id
	check(`skill {id} data`, Strings.Skills[id] ~= nil and Assets.emoji[skill.icon] ~= nil and Tree.paths[skill.path] ~= nil and Strings.Paths[skill.path] ~= nil)
	local from = if skill.parent then Tree.skills[skill.parent] else { q = 0, r = 0 }
	local dq, dr = skill.q - from.q, skill.r - from.r
	check(`skill {id} touches its parent`, math.max(math.abs(dq), math.abs(dr), math.abs(dq + dr)) == 1)
end
local levels, spent, cash = {}, 0, 1e9
check("skill locked", TreeLogic.buy(levels, "Breath", cash) == nil)
for _ = 1, 25 do
	local after, price = TreeLogic.buy(levels, "Claw", cash - spent)
	if after then
		levels, spent = after, spent + price
	end
end
check("skill stops at max", levels.Claw == Tree.skills.Claw.max)
check("skill unlocks child", TreeLogic.buy(levels, "Breath", cash) ~= nil)
check("skill without money", TreeLogic.buy({}, "Claw", 1) == nil)
for _, bad in { "Nope", 5, {}, false } do
	check("skill bad input", TreeLogic.buy(levels, bad :: any, cash) == nil)
end
check("skill level is clamped", TreeLogic.level({ Claw = 1e9 }, "Claw") == Tree.skills.Claw.max)

-- map: same seed gives the same map, every piece exists, the lane stays clear, biomes follow one another
local MapConfig, MapPlan, MapProps, MapMoods = load("MapConfig"), load("MapPlan"), load("MapProps"), fs.readFile("luau/shared/Moods.luau")
local plan, again = MapPlan.build(), MapPlan.build()
check("map repeats", #plan.props == #again.props)
for i, prop in plan.props do
	local twin = again.props[i]
	check("map piece repeats", prop.name == twin.name and prop.x == twin.x and prop.z == twin.z)
	local info = MapProps[prop.name]
	check(`map piece {prop.name}`, info ~= nil, prop.name)
	if info and prop.y == 0 and prop.z < 0 and prop.z > -plan.length and not prop.name:match("^Portal") and prop.name ~= "Trofeu" then
		check(`lane clear of {prop.name}`, math.abs(prop.x) >= MapConfig.clear or info.size[2] * prop.scale <= 7, prop.x)
		check(`{prop.name} inside the lane`, math.abs(prop.x) <= MapConfig.half, prop.x)
	end
	check("quarter turns", prop.turn % 90 == 0)
end
check("map budget", #plan.props < 3200, #plan.props)
for i, zone in plan.zones do
	check(`zone {zone.id}`, Strings.Zones[zone.id] ~= nil and MapMoods:find(`\n\t{zone.mood} = `, 1, true) ~= nil and (i == 1 or zone.from == plan.zones[i - 1].to))
	check(`zone at {zone.id}`, MapPlan.zoneAt(plan, (zone.from + zone.to) / 2).id == zone.id)
end
check("stage before the start", MapPlan.stageAt(plan, 50) == 0)
for i, line in plan.stages do
	check(`stage {i}`, MapPlan.stageAt(plan, line - 1) == i)
end
for name in MapConfig.solid do
	check(`solid {name}`, MapProps[name] ~= nil)
end
for name in MapConfig.moves do
	check(`moves {name}`, MapProps[name] ~= nil)
end
print(`map: {#plan.props} pieces, {#plan.solids} solid blocks, {#plan.stages} stages, {plan.length} studs`)

-- summons and scenes: everything they name exists, in order
local Effects = load("VfxConfig")
local function mood(name) return MapMoods:find(`\n\t{name} = `, 1, true) ~= nil end
for name, summon in load("SummonConfig") do
	for _, list in { summon.path, summon.acts, summon.effects, summon.hits } do
		for i = 2, #list do
			check(`summon {name} in order`, list[i].at >= list[i - 1].at)
		end
	end
	for _, entry in summon.effects do
		check(`summon {name} effect`, Effects[entry.effect] ~= nil, entry.effect)
	end
	check(`summon {name} ends hidden`, summon.vanish[2] <= summon.duration)
	if build and fs.isFile(`{build}/{summon.creature}Rig.luau`) then
		local anims = luau.load(fs.readFile(`{build}/{summon.creature}Rig.luau`))().anims
		for _, act in summon.acts do
			check(`summon {name} animation`, anims[act.name] ~= nil and (not act.after or anims[act.after] ~= nil), act.name)
		end
	end
end
for name, show in load("AwakeningConfig") do
	check(`awakening {name}`, mood(show.mood) and mood(show.domain) and Effects[show.aura] ~= nil and #show.words > 0)
	for _, list in { show.shots, show.cues } do
		for i = 2, #list do
			check(`awakening {name} in order`, list[i].at >= list[i - 1].at, list[i].at)
		end
	end
end
for name, intro in load("BossConfig") do
	check(`arrival {name}`, mood(intro.mood) and #intro.shots > 0 and Assets.emoji[intro.icon] ~= nil and intro.phases >= 1 and intro.health > 0)
end
for _, hero in Screens.heroes do
	check(`hero {hero.id}`, Strings.Names[hero.id] ~= nil and Assets.emoji[hero.icon] ~= nil and table.find(COLORS, hero.color) ~= nil)
end

-- creatures: joints of the Luau rig land where Blender put them, in every animation
if build then
	local AnimMath, CreatureRig = load("AnimMath"), load("CreatureRig")
	for _, file in fs.readDir(build) do
		local name = file:match("^(.+)%.parity%.json$")
		if not name then
			continue
		end
		local data = luau.load(fs.readFile(`{build}/{name}Rig.luau`), { debugName = name })()
		local truth = serde.decode("json", fs.readFile(`{build}/{file}`))
		local source = roblox.Instance.new("Folder")
		for _, piece in data.pieces do
			for _, info in piece.parts do
				local part = roblox.Instance.new("Part")
				part.Name, part.Parent = info.name, source
			end
		end
		local rig = CreatureRig.build(data, source)
		CreatureRig.place(rig, roblox.CFrame.new(0, data.low[2], 0))
		local worst = 0
		for _, case in truth do
			local world: { [string]: any } = {}
			for _, piece in data.pieces do
				local joint = rig.joints[piece.name]
				local delta, scale = AnimMath.delta(data.anims[case.anim], piece.name, case.t)
				CreatureRig.setScale(rig, joint, scale)
				local base = if piece.parent then world[piece.parent] else rig.root.CFrame
				world[piece.name] = base * joint.motor.C0 * delta * joint.motor.C1:Inverse()
				local center = world[piece.name].Position
				local want = case.centers[piece.name]
				worst = math.max(worst, (center - roblox.Vector3.new(want[1], want[2], want[3])).Magnitude)
			end
		end
		check(`{name} parity`, worst < 0.01, worst)
		print(`{name}: {#truth} poses compared with Blender, largest difference {string.format("%.5f", worst)} studs`)
	end
end

print(`{checks - failures}/{checks} checks passed`)
if failures > 0 then
	process.exit(1)
end
