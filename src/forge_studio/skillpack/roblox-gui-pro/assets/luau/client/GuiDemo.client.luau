--!strict
-- Press Play: combat HUD, click a skill to see its cooldown. B shop, J quests, K settings. Change THEME to compare.
local ContextActionService = game:GetService("ContextActionService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local UserInputService = game:GetService("UserInputService")

local THEME = "epico" -- epico | doce | limpo
local folder = ReplicatedStorage:WaitForChild("Gui")
local Kit = require(folder:WaitForChild("Kit")) :: any
local Screens = require(folder:WaitForChild("Screens")) :: any
local Demo = require(folder:WaitForChild("Demo")) :: any

local playerGui = Players.LocalPlayer:WaitForChild("PlayerGui")
local kit = Kit.new(THEME)
local hudRoot, menuRoot = kit:screen(playerGui, "Hud", 1), kit:screen(playerGui, "Menu", 2)

local state = Demo.hud(kit.theme)
local hud
local hits = 0
for index, skill in state.skills do
	skill.remaining, skill.total = nil, nil
	skill.onUse = function()
		hud.slots[index].cooldown(if skill.ultimate then 12 else 4)
		state.health = math.max(200, state.health - 240)
		hud.health.set(state.health, state.maxHealth)
		hits += 1
		hud.setCombo(hits)
		kit:damage(hudRoot, math.random(120, 900), skill.ultimate == true, UDim2.fromScale(0.5 + math.random(-10, 10) / 100, 0.45))
	end
end
hud = Screens.combat(kit, hudRoot, state, UserInputService.PreferredInput == Enum.PreferredInput.Touch)

local open: any = nil
local function toggle(build: () -> any)
	if open then
		open.close()
		return
	end
	open = build()
end
local function closed(panel: any): any
	panel.frame:GetPropertyChangedSignal("Visible"):Connect(function()
		if not panel.frame.Visible then
			panel.frame:Destroy()
			open = nil
		end
	end)
	return panel
end

local windows: { { name: string, title: string, key: Enum.KeyCode, build: () -> any } } = {
	{ name = "Shop", title = "Loja", key = Enum.KeyCode.B, build = function()
		return closed((Screens.shop(kit, menuRoot, {
			title = "Arsenal", tabs = { "Tudo", "Armas", "Defesa", "Relíquias" }, items = Demo.items, selected = Demo.items[1], coins = state.coins,
			onBuy = function(item) -- in the real game: fire a Remote with the id and wait for the server's answer
				kit:toast(menuRoot, `{item.name} é sua!`, "check", kit.theme.good)
			end,
		})))
	end },
	{ name = "Quests", title = "Missões", key = Enum.KeyCode.J, build = function()
		return closed(Screens.quests(kit, menuRoot, { title = "Missões do dia", quests = Demo.quests, onClaim = function(quest)
			kit:toast(menuRoot, `+{Kit.short(quest.reward)} moedas`, "coin", kit.theme.gold)
		end }))
	end },
	{ name = "Settings", title = "Ajustes", key = Enum.KeyCode.K, build = function()
		return closed(Screens.settings(kit, menuRoot, { title = "Configurações", settings = Demo.settings, onChange = function(id, value)
			if id == "reduced" then
				Kit.Motion.reduced = value
			end
		end }))
	end },
}
for _, window in windows do
	ContextActionService:BindAction(window.name, function(_, input)
		if input == Enum.UserInputState.Begin then
			toggle(window.build)
		end
		return Enum.ContextActionResult.Sink
	end, true, window.key)
	ContextActionService:SetTitle(window.name, window.title)
end
