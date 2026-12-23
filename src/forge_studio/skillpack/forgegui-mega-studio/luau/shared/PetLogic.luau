--!strict
-- Pure rules of the bag and of the eggs. The server decides with them; the client uses them only to sort and to write numbers.
-- Every function returns a new bag, or nil when the request makes no sense. The one it received never changes.
local PetConfig = require(script.Parent.PetConfig)

export type Pet = { uid: string, kind: string, rarity: string, mutation: string, equipped: boolean, locked: boolean }
export type Bag = { pets: { Pet }, slots: number, capacity: number }
export type Pity = { [string]: number } -- eggs since the last pet of that rarity or better
type Weighted = { id: string, weight: number }
export type Hatched = { kind: string, rarity: string, mutation: string }

local RARITIES: { PetConfig.Rarity } = PetConfig.rarities
local rank: { [string]: number } = {}
local rarityOf: { [string]: PetConfig.Rarity } = {}
for i, rarity in RARITIES do
	rank[rarity.id], rarityOf[rarity.id] = i, rarity
end
local mutationOf: { [string]: PetConfig.Mutation } = {}
for _, mutation in PetConfig.mutations do
	mutationOf[mutation.id] = mutation
end

local PetLogic = { rarityOf = rarityOf, mutationOf = mutationOf }

function PetLogic.new(): Bag
	return { pets = {}, slots = PetConfig.slots, capacity = PetConfig.capacity }
end

function PetLogic.power(pet: Pet): number
	return rarityOf[pet.rarity].power * mutationOf[pet.mutation].times
end

function PetLogic.team(bag: Bag): (number, number) -- how many work, and what they make each second
	local count, power = 0, 0
	for _, pet in bag.pets do
		if pet.equipped then
			count += 1
			power += PetLogic.power(pet)
		end
	end
	return count, power
end

-- Working ones first, then the strongest. The uid breaks ties, so the list never dances.
function PetLogic.sorted(bag: Bag): { Pet }
	local list = table.clone(bag.pets)
	table.sort(list, function(a: Pet, b: Pet)
		if a.equipped ~= b.equipped then
			return a.equipped
		end
		local pa, pb = PetLogic.power(a), PetLogic.power(b)
		return if pa ~= pb then pa > pb else a.uid < b.uid
	end)
	return list
end

local function with(bag: Bag, pets: { Pet }): Bag
	return { pets = pets, slots = bag.slots, capacity = bag.capacity }
end

local function change(bag: Bag, uid: unknown, edit: (pet: Pet) -> Pet?): Bag?
	for i, pet in bag.pets do
		if pet.uid == uid then
			local after = edit(table.clone(pet))
			if not after then
				return nil
			end
			local pets = table.clone(bag.pets)
			pets[i] = after
			return with(bag, pets)
		end
	end
	return nil
end

function PetLogic.equip(bag: Bag, uid: unknown): Bag?
	return change(bag, uid, function(pet)
		if not pet.equipped and PetLogic.team(bag) >= bag.slots then
			return nil
		end
		pet.equipped = not pet.equipped
		return pet
	end)
end

function PetLogic.lock(bag: Bag, uid: unknown): Bag?
	return change(bag, uid, function(pet)
		pet.locked = not pet.locked
		return pet
	end)
end

function PetLogic.release(bag: Bag, uid: unknown): Bag?
	for i, pet in bag.pets do
		if pet.uid == uid then
			if pet.locked or pet.equipped then
				return nil
			end
			local pets = table.clone(bag.pets)
			table.remove(pets, i)
			return with(bag, pets)
		end
	end
	return nil
end

function PetLogic.best(bag: Bag): Bag
	local strongest = table.clone(bag.pets)
	table.sort(strongest, function(a: Pet, b: Pet)
		local pa, pb = PetLogic.power(a), PetLogic.power(b)
		return if pa ~= pb then pa > pb else a.uid < b.uid
	end)
	local chosen: { [string]: boolean } = {}
	for i = 1, math.min(bag.slots, #strongest) do
		chosen[strongest[i].uid] = true
	end
	local pets = {}
	for i, pet in bag.pets do
		local copy = table.clone(pet)
		copy.equipped = chosen[pet.uid] == true
		pets[i] = copy
	end
	return with(bag, pets)
end

function PetLogic.add(bag: Bag, uid: string, hatched: Hatched): Bag?
	if #bag.pets >= bag.capacity then
		return nil
	end
	local pets = table.clone(bag.pets)
	table.insert(pets, { uid = uid, kind = hatched.kind, rarity = hatched.rarity, mutation = hatched.mutation, equipped = false, locked = false })
	return with(bag, pets)
end

local function pick(list: { Weighted }, value: number): string
	local total = 0
	for _, entry in list do
		total += entry.weight
	end
	local left = value * total
	for _, entry in list do
		left -= entry.weight
		if left < 0 then
			return entry.id
		end
	end
	return list[#list].id
end

-- random: a function that answers 0 to 1. luck 1 is normal, 1.5 makes everything above Common 50% heavier.
function PetLogic.roll(eggId: unknown, pity: Pity, luck: number, random: () -> number): (Hatched?, Pity?)
	local egg = if type(eggId) == "string" then PetConfig.eggs[eggId] else nil
	if not egg then
		return nil, nil
	end
	local floor = 1
	for _, rule in PetConfig.pity do
		if (pity[rule.rarity] or 0) + 1 >= rule.eggs then
			floor = math.max(floor, rank[rule.rarity])
		end
	end
	local open: { Weighted } = {}
	for i, rarity in RARITIES do
		if i >= floor then
			table.insert(open, { id = rarity.id, weight = rarity.weight * (if i > 1 then math.max(luck, 1) else 1) })
		end
	end
	local rarity = pick(open, random())
	local after: Pity = {}
	for _, rule in PetConfig.pity do
		after[rule.rarity] = if rank[rarity] >= rank[rule.rarity] then 0 else (pity[rule.rarity] or 0) + 1
	end
	local kind = egg.kinds[math.min(math.floor(random() * #egg.kinds) + 1, #egg.kinds)]
	return { kind = kind, rarity = rarity, mutation = pick(PetConfig.mutations :: any, random()) }, after
end

-- "1 em 1.250": the chance of this rarity with this mutation, without luck.
function PetLogic.oneIn(hatched: Hatched): number
	local function share(list: { any }, id: string): number
		local total, own = 0, 0
		for _, entry in list do
			total += entry.weight
			own += if entry.id == id then entry.weight else 0
		end
		return own / total
	end
	return math.floor(1 / (share(PetConfig.rarities, hatched.rarity) * share(PetConfig.mutations, hatched.mutation)) + 0.5)
end

return PetLogic
