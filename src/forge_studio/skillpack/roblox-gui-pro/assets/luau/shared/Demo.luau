--!strict
-- Realistic sample data, shared by the Studio demo and the offline preview.
local items = {
	{ id = "blade_dawn", name = "Lâmina da Aurora", icon = "sword", rarity = "Legendary", price = 48000, about = "Cada terceiro golpe abre um corte de luz que atravessa a guarda.", stats = { { "Dano", "184" }, { "Velocidade", "1,2 /s" } } },
	{ id = "scale_shield", name = "Escudo de Escama", icon = "shield", rarity = "Rare", price = 9200 },
	{ id = "storm_seal", name = "Selo da Tempestade", icon = "bolt", rarity = "Epic", price = 21500 },
	{ id = "ember_egg", name = "Ovo de Brasa", icon = "egg", rarity = "Uncommon", count = 3 },
	{ id = "ash_blade", name = "Lâmina de Cinza", icon = "sword", rarity = "Common", equipped = true },
	{ id = "moon_core", name = "Núcleo Lunar", icon = "gem", rarity = "Mythic", locked = "Nível 40" },
	{ id = "fox_charm", name = "Amuleto Raposa", icon = "paw", rarity = "Rare", price = 12000 },
	{ id = "wind_scroll", name = "Pergaminho do Vento", icon = "wind", rarity = "Uncommon", price = 3400 },
}
local quests = {
	{ id = "hatch", icon = "egg", text = "Choque 5 ovos", progress = 5, goal = 5, reward = 2500 },
	{ id = "boss", icon = "flame", text = "Derrote a Serpente de Obsidiana", progress = 0, goal = 1, reward = 12000 },
	{ id = "coins", icon = "coin", text = "Ganhe 50 mil moedas", progress = 32400, goal = 50000, reward = 4000 },
	{ id = "duel", icon = "sword", text = "Vença 3 duelos", progress = 1, goal = 3, reward = 3000 },
	{ id = "login", icon = "check", text = "Entre no jogo hoje", progress = 1, goal = 1, reward = 500, claimed = true },
}
local settings = {
	{ id = "music", label = "Música", value = 60 },
	{ id = "effects", label = "Efeitos sonoros", value = 85 },
	{ id = "shake", label = "Tremor da câmera", value = 50 },
	{ id = "flashes", label = "Clarões nos golpes", value = true },
	{ id = "reduced", label = "Menos movimento nas telas", value = false },
}
return {
	quests = quests,
	settings = settings,
	items = items,
	hud = function(theme: any)
		return {
			name = "Nextz", level = 27, health = 1840, maxHealth = 2600, energy = 64, maxEnergy = 100, coins = 128400, gems = 350, combo = 24,
			boss = { name = "Serpente de Obsidiana", health = 61000, max = 98000 },
			skills = {
				{ icon = "sword", key = "Q", color = theme.accent },
				{ icon = "wind", key = "E", color = theme.energy, remaining = 3.4, total = 6 },
				{ icon = "shield", key = "R", color = theme.good },
				{ icon = "magic", key = "F", color = theme.gold, remaining = 1.2, total = 9 },
				{ icon = "flame", key = "G", color = theme.bad, ultimate = true },
			},
		}
	end,
}
