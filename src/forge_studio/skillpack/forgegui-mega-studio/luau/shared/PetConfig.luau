--!strict
-- Pets, eggs and odds. Kind, rarity and mutation are rolled apart, on the server; the client only shows the answer.
export type Rarity = { id: string, weight: number, power: number, paint: string, shakes: number, beat: number }
export type Mutation = { id: string, weight: number, times: number, color: string? }
export type Egg = { price: number, seconds: number, kinds: { string } }

return {
	slots = 5, -- pets that work at the same time
	capacity = 100, -- pets in the bag
	-- from the most common to the rarest. shakes and beat: how long the egg makes the player wait
	rarities = {
		{ id = "Common", weight = 60, power = 1, paint = "Grey", shakes = 2, beat = 0.28 },
		{ id = "Uncommon", weight = 25, power = 3, paint = "Green", shakes = 2, beat = 0.3 },
		{ id = "Rare", weight = 10, power = 10, paint = "Blue", shakes = 3, beat = 0.32 },
		{ id = "Epic", weight = 4, power = 40, paint = "Purple", shakes = 3, beat = 0.42 },
		{ id = "Legendary", weight = 0.9, power = 200, paint = "Gold", shakes = 4, beat = 0.5 },
		{ id = "Mythic", weight = 0.1, power = 1000, paint = "Red", shakes = 5, beat = 0.56 },
	} :: { Rarity },
	mutations = {
		{ id = "Normal", weight = 85, times = 1 },
		{ id = "Golden", weight = 8, times = 2, color = "#ffd23c" },
		{ id = "Neon", weight = 4, times = 3, color = "#5affd2" },
		{ id = "Dark", weight = 2, times = 4, color = "#b07aff" },
		{ id = "Glitch", weight = 0.9, times = 6, color = "#ff5ad2" },
		{ id = "Rainbow", weight = 0.1, times = 10, color = "#ff8a5a" },
	} :: { Mutation },
	-- after this many eggs without it, the next one is at least this rare
	pity = { { rarity = "Legendary", eggs = 500 }, { rarity = "Epic", eggs = 50 } },
	kinds = { "TatuBola", "LoboGuara", "Arara", "MicoLeao", "BotoRosa", "Tamandua" }, -- the id is also the name of the icon and of the creature
	eggs = {
		Mata = { price = 100, seconds = 30, kinds = { "TatuBola", "Arara", "MicoLeao" } },
		Rio = { price = 2500, seconds = 300, kinds = { "BotoRosa", "Tamandua", "LoboGuara" } },
	} :: { [string]: Egg },
}
