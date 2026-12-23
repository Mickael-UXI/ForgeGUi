--!strict
-- Every text the player reads.
return {
	Robux = utf8.char(0xE002), -- Roblox fonts draw this character as the Robux symbol
	Skip = "Pular",
	Close = "X",
	-- biomes of the map
	Zones = { Lobby = "Vila", Campo = "Campo", Ipezal = "Ipezal", Caatinga = "Caatinga", Pantanal = "Pantanal", Chapada = "Chapada", Noturna = "Mata Noturna" },
	-- daily rewards
	DailyTitle = "Prêmios Diários",
	Streak = "Dia %d de %d",
	Day = "Dia %d",
	Today = "Hoje!",
	Tomorrow = "Amanhã",
	Claim = "Pegar!",
	Claimed = "Pego",
	Locked = "Fechado",
	Jackpot = "Prêmio máximo!",
	ReadyFooter = "O dia %d está pronto. Pegue agora!",
	WaitFooter = "Próximo prêmio em %s",
	Loading = "Carregando...",
	Failed = "Não carregou. Toque para tentar de novo.",
	-- store
	StoreTitle = "Loja",
	EventTitle = "Loja Limitada",
	EventLead = "Lendas da estação",
	EventText = "Só durante o evento. Não voltam mais!",
	Stock = "%d/%d",
	Sections = { packs = "Pacotes", passes = "Passes", currency = "Cuias" },
	BestValue = "Melhor valor!",
	-- selection
	SelectTitle = "Escolha sua lenda",
	Choosing = "Escolhendo: %s",
	ChooseHint = "Toque em uma lenda",
	Confirm = "Jogar",
	-- settings
	SettingsTitle = "Ajustes",
	Reset = "Padrão",
	Done = "Pronto",
	-- skill tree
	TreeTitle = "Caminhos do Dragão",
	TreeHint = "Arraste para mover  •  Role ou pince para o zoom  •  Toque para melhorar",
	Level = "Nível %d / %d",
	Max = "MÁX",
	Now = "Agora: ",
	Next = "Depois: ",
	Cost = "Custo: ",
	NotLearned = "ainda não aprendido",
	Needs = "Leve %s ao nível %d",
	-- names shown for ids
	Names = {
		TejuJagua = "Teju Jaguá", BoiBumba = "Boi Bumbá", Raizame = "Raizame", LoboGuara = "Lobo-Guará", TatuBola = "Tatu-Bola", Arara = "Arara",
		Store = "Loja", Rewards = "Prêmios", Daily = "Diário", Codes = "Códigos", Wheel = "Roleta da Sorte", Time = "Tempo", Index = "Índice", Pets = "Pets", Settings = "Ajustes", Rebirth = "Renascer", Teleport = "Viajar",
		Spins = "x5 Giros", Secret = "Pacote Secreto", CashPack = "100K Cuias", Base = "Base", Spawn = "Início",
		Starter = "Pacote Inicial", Mega = "Mega Pacote", Vip = "VIP", DoubleCash = "2x Cuias", Lucky = "Sorte +25%", Auto = "Auto Coleta",
		CashSmall = "24 mil", CashMedium = "200 mil", CashLarge = "800 mil",
		Mapinguari = "Mapinguari", Onca = "Onça Eclipse", Boitata = "Boitatá",
		Music = "Música", Effects = "Efeitos", Shake = "Tremor da câmera", Flashes = "Clarões fortes", Trades = "Aceitar trocas",
	} :: { [string]: string },
	Notes = {
		Starter = "+3 itens incomuns\n+2.500 cuias", Mega = "+4 raros a lendários\n+10 mil cuias", Vip = "Etiqueta, sala e +10% de tudo", DoubleCash = "Dobra as cuias para sempre!", Lucky = "Mais sorte em todo ovo", Auto = "Recolhe sozinho",
		Music = "Som de fundo", Effects = "Golpes, moedas e ovos",
	} :: { [string]: string },
	Rarity = { Common = "Comum", Uncommon = "Incomum", Rare = "Raro", Epic = "Épico", Legendary = "Lendário", Mythic = "Mítico" } :: { [string]: string },
	Paths = { Fire = "Fogo", Wealth = "Riqueza", Shell = "Casca", Nest = "Ninho" } :: { [string]: string },
	Skills = {
		Hub = { "Dragão", "" },
		Claw = { "Garra afiada", "+%d%% de dano" }, Breath = { "Sopro quente", "+%d%% de alcance" }, Fury = { "Fúria", "+%d%% de crítico" }, Comet = { "Cometa", "+%d%% de dano em chefes" },
		Coins = { "Mais cuias", "+%d%% de cuias" }, Offline = { "Cofre noturno", "+%d%% com o jogo fechado" }, Magnet = { "Ímã", "+%d%% de alcance de coleta" }, Trophy = { "Investidor", "+%d%% nas vendas" },
		Scales = { "Escamas", "+%d%% de vida" }, Lockbox = { "Trava", "+%d s de base fechada" }, Alarm = { "Alarme", "Ladrões %d%% mais lentos" }, Guard = { "Guardião", "+%d de guarda" },
		Hatch = { "Choco rápido", "-%d%% de tempo no ovo" }, Clover = { "Ovo da sorte", "+%d%% de sorte" }, Slots = { "Ninho maior", "+%d vagas" }, Shiny = { "Brilhante", "+%d%% de mutação" },
	} :: { [string]: { string } },
}
