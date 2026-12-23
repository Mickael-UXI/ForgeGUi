--!strict
-- The map as data: a lane between two rows of cliffs, one biome after the other. Pieces are the names in MapProps. Studs everywhere.
export type Choice = { prop: string, weight: number }
export type Biome = {
	id: string, -- also the suffix of its ground pieces: ChaoCampo, BarrancoCampo, SerraCampo, RioCampo
	stages: number, -- how many stages of `stage` studs
	mood: string, -- light preset in Moods
	gate: string,
	foot: { Choice }, -- trees at the foot of the cliff, beside the lane
	low: { Choice }, -- knee-high plants inside the lane
	ledge: { Choice }, -- trees of the first terrace
	garden: { Choice }, -- flowers and bushes of the terraces
	crowd: { Choice }, -- trees of the second terrace
	stories: { string }, -- built things, one per side and stage, in order; repeated when they end
	landmark: string, -- the one thing seen from the biome before
	river: boolean?,
}

local function mix(list: { [string]: number }): { Choice }
	local out: { Choice } = {}
	for prop, weight in list do
		table.insert(out, { prop = prop, weight = weight })
	end
	table.sort(out, function(a: Choice, b: Choice)
		return a.prop < b.prop -- tables have no order in Luau, and the map must come out the same every time
	end)
	return out
end

return {
	seed = 7,
	row = 32, -- length of a ground slab
	stage = 64, -- a white line and two poles every this many studs
	half = 32, -- half width of the lane
	clear = 20, -- half width kept free of anything taller than the knee
	lobby = { rows = 4, half = 64, biome = "Campo" },
	terrace = { { height = 20, depth = 38 }, { height = 32, depth = 70 } }, -- top of each terrace and how deep it is
	biomes = {
		{
			id = "Campo", stages = 4, mood = "Showcase", gate = "PortalVerde", landmark = "Moinho",
			foot = mix({ Mangueira = 3, Embauba = 3, Arbusto = 2 }), low = mix({ Tufo = 6, FlorBranca = 2, FlorRosa = 2, FlorVermelha = 1 }),
			ledge = mix({ Mangueira = 3, Embauba = 2, Umbrella = 2 }), garden = mix({ Tufo = 4, FlorVermelha = 3, FlorAzul = 3, FlorRosa = 2, Girassol = 3, Cogumelo = 2, Arbusto = 3, Pedra = 1 }),
			crowd = mix({ Umbrella = 4, Mangueira = 3, Embauba = 3 }), stories = { "CasaTelha", "Feno", "CasaAzul", "Poco", "Toco", "Feno" },
		},
		{
			id = "Ipezal", stages = 4, mood = "Blossom", gate = "PortalRosa", landmark = "Capela",
			foot = mix({ IpeAmarelo = 4, IpeRosa = 4, Arbusto = 1 }), low = mix({ Tufo = 5, FlorRosa = 4, FlorBranca = 2 }),
			ledge = mix({ IpeRosa = 4, IpeAmarelo = 4, IpeRoxo = 2 }), garden = mix({ FlorRosa = 4, FlorAzul = 2, FlorBranca = 3, Arbusto = 3, Tufo = 3, Toco = 1 }),
			crowd = mix({ IpeAmarelo = 3, IpeRosa = 3, IpeRoxo = 3, Umbrella = 1 }), stories = { "CasaAzul", "Poco", "Feno", "CasaTelha" },
		},
		{
			id = "Caatinga", stages = 4, mood = "Drought", gate = "Portal", landmark = "Balao",
			foot = mix({ Mandacaru = 5, PedraVermelha = 2, ArbustoSeco = 2 }), low = mix({ TufoSeco = 6, FlorVermelha = 1 }),
			ledge = mix({ Mandacaru = 4, IpeAmarelo = 1, ArbustoSeco = 2 }), garden = mix({ TufoSeco = 5, ArbustoSeco = 4, PedraVermelha = 2, Toco = 1 }),
			crowd = mix({ Mandacaru = 4, Buriti = 2, IpeAmarelo = 1 }), stories = { "CasaTelha", "Feno", "Poco", "Toco" },
		},
		{
			id = "Pantanal", stages = 4, mood = "Wetland", gate = "PortalVerde", landmark = "Samauma", river = true,
			foot = mix({ Buriti = 5, Junco = 3, Arbusto = 1 }), low = mix({ Tufo = 5, Junco = 2, FlorRosa = 2 }),
			ledge = mix({ Buriti = 5, Umbrella = 2 }), garden = mix({ Junco = 4, Tufo = 4, FlorRosa = 2, Arbusto = 3, Pedra = 1 }),
			crowd = mix({ Buriti = 4, Umbrella = 4 }), stories = { "Palafita", "Canoa", "Toco", "Palafita" },
		},
		{
			id = "Chapada", stages = 4, mood = "Plateau", gate = "Portal", landmark = "Moinho",
			foot = mix({ Araucaria = 4, PedraVermelha = 3 }), low = mix({ TufoSeco = 5, FlorVermelha = 2 }),
			ledge = mix({ Araucaria = 5, ArbustoSeco = 1 }), garden = mix({ TufoSeco = 4, PedraVermelha = 3, Arbusto = 2, FlorVermelha = 2 }),
			crowd = mix({ Araucaria = 6, IpeRoxo = 1 }), stories = { "CasaAzul", "Toco", "Feno", "Poco" },
		},
		{
			id = "Noturna", stages = 4, mood = "NightForest", gate = "PortalRosa", landmark = "Samauma",
			foot = mix({ Cogumelao = 4, CogumelaoRosa = 4, ArbustoRoxo = 2 }), low = mix({ TufoRoxo = 5, FlorLuz = 4 }),
			ledge = mix({ Cogumelao = 4, CogumelaoRosa = 3, IpeRoxo = 3 }), garden = mix({ TufoRoxo = 4, FlorLuz = 5, ArbustoRoxo = 4, Lampiao = 2 }),
			crowd = mix({ IpeRoxo = 4, Cogumelao = 3, CogumelaoRosa = 3 }), stories = { "Lampiao", "Toco", "Poco", "Lampiao" },
		},
	} :: { Biome },
	-- one color per stage line; the last ones repeat the pattern
	lines = "#ffffff",
	solid = { Cerca = true, CasaAzul = true, CasaTelha = true, Capela = true, Moinho = true, Poco = true, Feno = true, Barraca = true, BarracaAzul = true, Pedra = true, PedraVermelha = true, Toco = true, Trofeu = true, Palafita = true } :: { [string]: boolean },
	moves = { MoinhoPas = "Spin", Balao = "Bob", Nuvem = "Drift", NuvemGrande = "Drift", Bandeirinhas = "Wave" } :: { [string]: string },
}
