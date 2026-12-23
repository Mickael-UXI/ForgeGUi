--!strict
-- Everything tunable. Clip names are the files in Clips/.
export type Weapon = {
	slot: string,
	sheath: string?,
	draw: string,
	store: string,
	idle: string?,
	run: string?,          -- upper body only: the legs stay with the default run
	block: string?,
	hurt: string?,
	reload: string?,
	attacks: { string },
	damage: { number },    -- one per attack
	reach: Vector3?,       -- melee box in front of the character: width, height, depth
	range: number?,        -- ranged weapons: studs
	magazine: number?,
	trail: Color3?,
}

return {
	comboWindow = 0.9,     -- seconds to press again before the combo restarts
	inputBuffer = 0.25,    -- a press this early is kept and used as soon as the character is free
	minInterval = 0.08,    -- server: fastest accepted request
	hitStop = 0.06,        -- freeze when a hit lands
	blockReduction = 0.8,  -- share of the damage a block takes away
	blockArc = 100,        -- degrees in front of the defender
	friendlyFire = false,  -- players of the same team
	dodgeSpeed = 42,
	dodgeCooldown = 1.2,
	weapons = {
		Katana = {
			slot = "hip", sheath = "Saya", draw = "katana_sacar", store = "katana_guardar", idle = "katana_idle", run = "correr_katana",
			block = "bloquear", hurt = "atingido", attacks = { "combo_1", "combo_2", "combo_3" }, damage = { 14, 14, 26 },
			reach = Vector3.new(8, 6, 7), trail = Color3.fromRGB(120, 215, 255),
		},
		Greatsword = {
			slot = "back", draw = "costas_sacar", store = "costas_guardar", idle = "espadao_idle",
			attacks = { "espadao_golpe_1", "espadao_golpe_2" }, damage = { 30, 48 },
			reach = Vector3.new(11, 7, 9), trail = Color3.fromRGB(255, 170, 90),
		},
		Pistol = {
			slot = "holster", draw = "pistola_sacar", store = "pistola_guardar", idle = "pistola_idle", reload = "pistola_recarregar",
			attacks = { "pistola_atirar" }, damage = { 18 }, range = 180, magazine = 12,
		},
	} :: { [string]: Weapon },
}
