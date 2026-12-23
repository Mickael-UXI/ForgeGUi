--!strict
-- Showroom to test in Studio. Delete it in the real game.
-- 1 to 5 effects | F G H hits | C summon | T awakening | V outfit (R6) | B boss arrival | M next light mood
-- L store | E event store | P character selection | O settings | K skill tree | R daily rewards | I pets | J hatch an egg | N next theme
-- After the boss arrives, F G H also take life from its bar (only here: in the game the server says how much is left).
-- With the map built (MapBuilder), its blades, clouds and lights start by themselves.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local UserInputService = game:GetService("UserInputService")
local Workspace = game:GetService("Workspace")
local Forge = ReplicatedStorage:WaitForChild("Forge")
local function get(name: string): any
	return require(Forge:WaitForChild(name)) :: any
end
local AnimPlayer, Awakening, BossIntro, ComicCombat, CreatureRig = get("AnimPlayer"), get("Awakening"), get("BossIntro"), get("ComicCombat"), get("CreatureRig")
local MapBuilder, MapLife, OutfitRig, SelectScreen, Summon, SummonConfig = get("MapBuilder"), get("MapLife"), get("OutfitRig"), get("SelectScreen"), get("Summon"), get("SummonConfig")
local HudScreen, Moods, Quality, Remotes, RewardPanel = get("HudScreen"), get("Moods"), get("Quality"), get("Remotes"), get("RewardPanel")
local BossBar, BossConfig, HatchScreen, PetsScreen = get("BossBar"), get("BossConfig"), get("HatchScreen"), get("PetsScreen")
local SettingsScreen, SkillTreeScreen, StoreScreen, Ui, VfxDirector = get("SettingsScreen"), get("SkillTreeScreen"), get("StoreScreen"), get("Ui"), get("VfxDirector")

local MOODS = { "Showcase", "Blossom", "Drought", "Wetland", "Plateau", "NightForest", "StormTeal", "EffectNight", "BossNight" }
local THEMES = { "Studs", "Natal", "Assombrado", "Tinta", "Papel", "Arena" }
local EFFECTS = { [Enum.KeyCode.One] = "IpeStorm", [Enum.KeyCode.Two] = "IaraLotus", [Enum.KeyCode.Three] = "BoitataCoil", [Enum.KeyCode.Four] = "RaioTupa", [Enum.KeyCode.Five] = "Muiraquita" }
local HITS = { [Enum.KeyCode.F] = "Light", [Enum.KeyCode.G] = "Heavy", [Enum.KeyCode.H] = "Final" }
local DAMAGE: { [string]: number } = { Light = 300, Heavy = 900, Final = 2600 }
local EGG = "Mata"
local WORDS: { [string]: string } = { Heavy = "TCHAK!", Final = "CRAAASH!" }
local SPACING = 22
local START_MONEY, GAIN = 1284000, 25000

local player = Players.LocalPlayer
local playerGui = player:WaitForChild("PlayerGui")
local assets = ReplicatedStorage:WaitForChild("ForgeAssets"):WaitForChild("Creatures")
local rigs: { [string]: { rig: any, player: any, ground: CFrame } } = {}

-- Any ModuleScript called <Name>Rig in ForgeAssets.Creatures is shown on the baseplate; outfits have no Idle and wait for a body.
local datas: { [string]: any } = {}
local position = 0
for _, module in assets:GetDescendants() do
	if module:IsA("ModuleScript") and module.Name:match("Rig$") then
		local data = (require :: any)(module)
		datas[data.name] = data
		if not data.anims.Idle then
			continue
		end
		local rig = CreatureRig.build(data, assets:FindFirstChild(data.name) or assets)
		local ground = CFrame.new(position, 0, -45) * CFrame.fromOrientation(0, math.pi, 0)
		CreatureRig.place(rig, ground)
		rig.model.Parent = Workspace
		local animation = AnimPlayer.new(rig)
		animation:play("Idle")
		rigs[data.name] = { rig = rig, player = animation, ground = ground }
		position += SPACING
	end
end

local windows = Ui.screen(playerGui, "ForgeWindows", 10)
local theme, mood, busy = 1, 0, false
local closeCurrent: (() -> ())? = nil
local hud: any = nil
local money = START_MONEY
local fight: { bar: any, health: number }? = nil

local function ask(remote: RemoteFunction, ...: any): (boolean, any, any)
	local ok, first, second = pcall(remote.InvokeServer, remote, ...)
	return ok and first ~= nil, first, second
end
local open: (id: string) -> ()
function open(id: string)
	if closeCurrent then
		closeCurrent()
		closeCurrent = nil
	end
	local name = THEMES[theme]
	local function bought(item: string)
		print("[Demo] buy request:", item) -- the real game calls MarketplaceService here
		money += GAIN
		hud.setCash(money)
	end
	if id == "Store" then
		closeCurrent = StoreScreen.open(windows, name, bought)
	elseif id == "Rewards" then
		closeCurrent = StoreScreen.openEvent(windows, name, bought)
	elseif id == "Select" then
		closeCurrent = SelectScreen.open(windows, name, function(hero: string)
			print("[Demo] chosen:", hero)
			if closeCurrent then
				closeCurrent()
				closeCurrent = nil
			end
		end)
	elseif id == "Settings" then
		closeCurrent = SettingsScreen.open(windows, name, {
			Shake = if Quality.allows("Shake") then 1 else 0,
			Flashes = if Quality.allows("Flashes") then 1 else 0,
		}, function(key: string, value: number)
			if key == "Shake" or key == "Flashes" then
				Quality.set(key, value > 0.5)
			end
		end)
	elseif id == "Pets" then
		closeCurrent = PetsScreen.open(windows, name, {
			status = function()
				return ask(Remotes.PetStatus)
			end,
			change = function(action: string, uid: string?)
				return ask(Remotes.PetChange, action, uid)
			end,
			hatch = function()
				open("Hatch")
			end,
		})
	elseif id == "Hatch" then
		local ok, result = ask(Remotes.EggHatch, EGG)
		if ok then
			closeCurrent = HatchScreen.open(windows, name, result, function(choice: string)
				closeCurrent = nil
				if choice == "again" then
					open("Hatch")
				end
			end)
		end
	elseif id == "Daily" then
		closeCurrent = RewardPanel.open(windows, name, {
			status = function()
				return ask(Remotes.RewardStatus)
			end,
			claim = function()
				return ask(Remotes.RewardClaim)
			end,
		})
	elseif id == "Tree" then
		local ok, levels, cash = ask(Remotes.SkillStatus)
		if ok then
			closeCurrent = SkillTreeScreen.open(playerGui, name, {
				levels = levels,
				money = cash,
				buy = function(skill: string)
					local done, after, left = ask(Remotes.SkillBuy, skill)
					return if done then after else nil, left
				end,
			})
		end
	end
end
local function showHud()
	if hud then
		hud.destroy()
	end
	hud = HudScreen.open(playerGui, THEMES[theme], open)
	hud.setCash(money, true)
	hud.quiet(fight ~= nil)
end
showHud()

local SCREENS = { [Enum.KeyCode.L] = "Store", [Enum.KeyCode.E] = "Rewards", [Enum.KeyCode.O] = "Settings", [Enum.KeyCode.K] = "Tree", [Enum.KeyCode.R] = "Daily", [Enum.KeyCode.P] = "Select", [Enum.KeyCode.I] = "Pets", [Enum.KeyCode.J] = "Hatch" }
Remotes.SummonShow.OnClientEvent:Connect(function(name: string, feet: CFrame)
	local data = datas[SummonConfig[name].creature]
	if data then
		Summon.play(name, data, assets:FindFirstChild(data.name) or assets, feet)
	end
end)
if Workspace:FindFirstChild(MapBuilder.NAME) then
	MapLife.start()
end

UserInputService.InputBegan:Connect(function(input, handled)
	local root = player.Character and player.Character:FindFirstChild("HumanoidRootPart") :: BasePart?
	if handled or not root then
		return
	end
	local key = input.KeyCode
	if EFFECTS[key] then
		VfxDirector.play(EFFECTS[key], root.CFrame * CFrame.new(0, -3, 0))
	elseif HITS[key] then
		ComicCombat.slash(root)
		ComicCombat.hit({ power = HITS[key], at = root.CFrame * CFrame.new(0, 0, -4), attacker = player.Character, word = WORDS[HITS[key]] })
		if fight then
			fight.health -= DAMAGE[HITS[key]]
			fight.bar.set(fight.health)
			if fight.health <= 0 then
				fight.bar.destroy()
				fight = nil
				hud.quiet(false)
			end
		end
	elseif SCREENS[key] then
		open(SCREENS[key])
	elseif key == Enum.KeyCode.C then
		Remotes.SummonCast:InvokeServer("BoiBumba")
	elseif key == Enum.KeyCode.T and not busy then
		busy = true
		Awakening.play("Noturna", player.Character, "Showcase")
		busy = false
	elseif key == Enum.KeyCode.V and datas.Vaqueiro then
		OutfitRig.wear(player.Character, datas.Vaqueiro, assets:FindFirstChild("Vaqueiro") or assets) -- only this client sees it; the game does it on the server
	elseif key == Enum.KeyCode.M then
		mood = mood % #MOODS + 1
		Moods.apply(MOODS[mood], 1)
	elseif key == Enum.KeyCode.N then
		theme = theme % #THEMES + 1
		showHud()
	elseif key == Enum.KeyCode.B and not busy then
		local boss = rigs["Boitata"]
		if boss then
			busy = true
			BossIntro.play("Boitata", boss.rig, boss.player, boss.ground)
			busy = false
			if not fight then
				local intro = BossConfig.Boitata
				hud.quiet(true)
				fight = { health = intro.health, bar = BossBar.open(playerGui, THEMES[theme], { name = intro.title, subtitle = intro.subtitle, icon = intro.icon, phases = intro.phases, health = intro.health }) }
			end
		end
	end
end)
