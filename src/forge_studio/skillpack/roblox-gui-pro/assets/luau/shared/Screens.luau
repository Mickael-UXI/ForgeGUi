--!strict
-- Complete screens built only from Kit components. Copy one and swap the data.
local Kit = require(script.Parent.Kit) :: any
local Strings = require(script.Parent.Strings) :: any

local Screens = {}

export type HudState = { name: string, level: number, health: number, maxHealth: number, energy: number, maxEnergy: number, coins: number, gems: number, boss: { name: string, health: number, max: number }?, combo: number?, skills: { any } }

function Screens.combat(kit: any, root: Frame, s: HudState, touch: boolean?)
	local t = kit.theme
	local compact = kit.compact
	-- Top left: who I am. Kept away from the Roblox menu buttons.
	local badgeSize, long = if compact then 56 else 72, if compact then 190 else 270
	local me = kit:box(root, { Position = UDim2.fromOffset(24, if compact then 58 else 64), Size = UDim2.fromOffset(360, 84) })
	local badge = kit:box(me, { BackgroundTransparency = 0, Size = UDim2.fromOffset(badgeSize, badgeSize) })
	kit:round(badge, 90)
	kit:gradient(badge, t.accent, t.accentDeep, 110)
	kit:text(badge, tostring(s.level), "display", { TextSize = badgeSize / 2, TextColor3 = t.onAccent, TextXAlignment = Enum.TextXAlignment.Center, Size = UDim2.new(1, 0, 1, -10) })
	kit:text(badge, Strings.level, "tag", { TextSize = 11, TextColor3 = t.onAccent, TextXAlignment = Enum.TextXAlignment.Center, Position = UDim2.new(0, 0, 1, -20), Size = UDim2.new(1, 0, 0, 14) })
	kit:worldText(me, s.name, 18, Color3.new(1, 1, 1), { TextXAlignment = Enum.TextXAlignment.Left, Position = UDim2.fromOffset(badgeSize + 14, -5), Size = UDim2.fromOffset(long, 24) })
	local health = kit:bar(me, { size = UDim2.fromOffset(long, 28), position = UDim2.fromOffset(badgeSize + 12, 21), color = t.good, value = s.health, max = s.maxHealth, showText = true })
	local energy = kit:bar(me, { size = UDim2.fromOffset(long * 0.78, 16), position = UDim2.fromOffset(badgeSize + 12, 53), color = t.energy, value = s.energy, max = s.maxEnergy })

	local money = kit:box(root, { AnchorPoint = Vector2.new(1, 0), Position = UDim2.new(1, -24, 0, if compact then 12 else 20), Size = UDim2.fromOffset(340, 44) })
	kit:row(money, 12, "Right")
	if not compact then -- on a phone only the currency being earned stays
		kit:wallet(money, "gem", s.gems, t.energy, function() end)
	end
	local _, setCoins = kit:wallet(money, "coin", s.coins, t.gold, nil)

	local boss = nil
	if s.boss then
		local width = if compact then 260 else 460
		local holder = kit:box(root, { AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0, if compact then 4 else 22), Size = UDim2.fromOffset(width, 62) })
		kit:worldText(holder, s.boss.name, if compact then 19 else 26, Color3.new(1, 1, 1), { Size = UDim2.new(1, 0, 0, if compact then 26 else 32) })
		boss = kit:bar(holder, { size = UDim2.fromOffset(width, if compact then 18 else 24), position = UDim2.fromOffset(0, if compact then 28 else 34), color = t.bad, value = s.boss.health, max = s.boss.max })
	end
	local combo = kit:box(root, { Name = "Combo", AnchorPoint = Vector2.new(1, 0.5), Position = UDim2.new(1, -40, if touch then 0.3 else 0.42, 0), Size = UDim2.fromOffset(200, 110), Rotation = -5, Visible = false })
	local count = kit:worldText(combo, "0", if compact then 52 else 78, t.gold, { TextXAlignment = Enum.TextXAlignment.Right, Size = UDim2.new(1, 0, 0, if compact then 54 else 80) })
	kit:worldText(combo, Strings.hits, if compact then 17 else 22, Color3.new(1, 1, 1), { TextXAlignment = Enum.TextXAlignment.Right, Position = UDim2.fromOffset(0, if compact then 52 else 76), Size = UDim2.new(1, 0, 0, 28) })
	local comboRun = 0
	local function setCombo(hits: number)
		comboRun += 1
		local id = comboRun
		count.Text = tostring(hits)
		if hits < 2 then
			combo.Visible = false
			return
		end
		Kit.Motion.enter(combo)
		task.delay(2, function() -- a stale combo is noise
			if id == comboRun then
				combo.Visible = false
			end
		end)
	end
	setCombo(s.combo or 0)

	local slots = {}
	local bar = root
	if not touch then
		bar = kit:box(root, { AnchorPoint = Vector2.new(0.5, 1), Position = UDim2.new(0.5, 0, 1, -34), Size = UDim2.fromOffset(520, 92) })
		kit:row(bar, 16, "Center")
	end
	for index, skill in s.skills do
		local size = if touch then (if skill.ultimate then 76 else 62) elseif skill.ultimate then 92 else 72
		slots[index] = kit:skill(bar, { icon = skill.icon, key = if touch then "" else skill.key, color = skill.color, size = size, onUse = skill.onUse, remaining = skill.remaining, total = skill.total })
		slots[index].button.LayoutOrder = index
		if touch then -- an arc around the Roblox jump button, inside the reach of the right thumb
			local inner = index <= 3
			local angle = math.rad(if inner then 178 - (index - 1) * 46 else 155 - (index - 4) * 46)
			local reach = if inner then 122 else 205
			slots[index].button.AnchorPoint = Vector2.new(0.5, 0.5)
			slots[index].button.Position = UDim2.new(1, -72 + math.cos(angle) * reach, 1, -66 - math.sin(angle) * reach)
		end
	end
	return { health = health, energy = energy, boss = boss, slots = slots, setCoins = setCoins, setCombo = setCombo }
end

function Screens.shop(kit: any, root: Frame, o: { title: string, tabs: { string }, items: { any }, selected: any, coins: number, onBuy: (any) -> () })
	local t = kit.theme
	local compact = kit.compact
	local detail = if compact then 232 else 288
	local panel = kit:panel(root, { title = o.title, icon = "cart", size = UDim2.fromOffset(1116, 600) })
	local wallet = kit:wallet(panel.header, "coin", o.coins, t.gold, if compact then nil else function() end)
	wallet.AnchorPoint, wallet.Position = Vector2.new(1, 0.5), UDim2.new(1, -52, 0.5, 0)
	kit:tabs(panel.body, o.tabs, 1, function() end)
	local grid = kit:grid(panel.body, UDim2.new(1, -detail - 16, 1, -54), UDim2.fromOffset(0, 54), Strings.emptyShop)

	-- Detail column: one big picture, one sentence, one button.
	local side = kit:box(panel.body, { Name = "Detail", BackgroundTransparency = 0, BackgroundColor3 = t.surface, AnchorPoint = Vector2.new(1, 0), Position = UDim2.fromScale(1, 0), Size = UDim2.new(0, detail, 1, 0) })
	kit:round(side, 100)
	if t.outline > 0 then
		kit:stroke(side, t.ink, t.outline)
	end
	local item = o.selected
	local r = kit.Rarity[item.rarity]
	local art = kit:box(side, { BackgroundTransparency = 0, Position = UDim2.fromOffset(12, 12), Size = UDim2.new(1, -24, 0, if compact then 104 else 186) })
	kit:round(art, 90)
	kit:gradient(art, r.color:Lerp(t.base, 0.25), r.deep:Lerp(t.ink, 0.2), 105)
	kit:icon(art, item.icon, if compact then 64 else 112, Color3.new(1, 1, 1), { AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5) })
	local y = if compact then 122 else 210
	kit:text(side, Strings.rarity[item.rarity], "tag", { TextColor3 = if t.bevel > 0 then r.deep:Lerp(Color3.new(0, 0, 0), 0.3) else r.color, Position = UDim2.fromOffset(20, y), Size = UDim2.new(1, -40, 0, 18) })
	kit:text(side, item.name, "title", { TextSize = if compact then 20 else 26, Position = UDim2.fromOffset(20, y + 18), Size = UDim2.new(1, -40, 0, if compact then 26 else 34) })
	if not compact then -- the phone keeps name, numbers and price; the story waits for a larger screen
		kit:text(side, item.about, "body", { TextColor3 = t.muted, TextWrapped = true, TextYAlignment = Enum.TextYAlignment.Top, Position = UDim2.fromOffset(20, y + 58), Size = UDim2.new(1, -40, 0, 66), TextTruncate = Enum.TextTruncate.None })
	end
	for index, stat in item.stats do
		local line = kit:box(side, { Position = UDim2.fromOffset(20, y + (if compact then 48 else 126) + (index - 1) * 24), Size = UDim2.new(1, -40, 0, 22) })
		kit:text(line, stat[1], "note", { Size = UDim2.fromScale(0.6, 1) })
		kit:text(line, stat[2], "heading", { TextSize = 16, Size = UDim2.fromScale(1, 1), TextXAlignment = Enum.TextXAlignment.Right })
	end
	local affordable = o.coins >= item.price
	kit:button(side, {
		text = if affordable then `{Strings.buy} · {Kit.short(item.price)}` else `{Strings.missing} {Kit.short(item.price - o.coins)}`,
		icon = "coin", kind = if affordable then "primary" else "secondary", height = if compact then 48 else 54, size = UDim2.new(1, -24, 0, if compact then 48 else 54),
		props = { AnchorPoint = Vector2.new(0.5, 1), Position = UDim2.new(0.5, 0, 1, -12) },
		onClick = function()
			if affordable then
				o.onBuy(item)
			else
				Kit.Motion.shake(wallet)
			end
		end,
	})
	grid.fill(o.items, function() end)
	panel.open()
	return panel, grid
end

function Screens.reward(kit: any, root: Frame, o: { item: any, onClaim: () -> () })
	local t = kit.theme
	local r = kit.Rarity[o.item.rarity]
	local veil = kit:box(root, { Name = "Reward", BackgroundTransparency = 0.25, BackgroundColor3 = t.ink, Size = UDim2.fromScale(1, 1) })
	local center = kit:box(veil, { AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.44), Size = UDim2.fromOffset(560, 560) })
	for i = 0, 11 do -- rays: two lengths, fading outwards
		local ray = kit:box(center, { AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromOffset(if i % 2 == 0 then 34 else 18, if i % 2 == 0 then 760 else 620), Rotation = i * 15, BackgroundTransparency = 0, BackgroundColor3 = r.color })
		Kit.make("UIGradient", ray, { Rotation = 90, Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 1), NumberSequenceKeypoint.new(0.35, 0.86), NumberSequenceKeypoint.new(0.5, 0.45), NumberSequenceKeypoint.new(0.65, 0.86), NumberSequenceKeypoint.new(1, 1) }) })
	end
	local plateSize = if kit.compact then 150 else 230
	local plate = kit:box(center, { AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromOffset(plateSize, plateSize), BackgroundTransparency = 0, ZIndex = 2 })
	kit:round(plate, 200)
	kit:gradient(plate, r.color, r.deep, 115)
	kit:stroke(plate, Color3.new(1, 1, 1), 4)
	Kit.make("UIShadow", plate, { BlurRadius = UDim.new(0, 70), Color = r.color, Transparency = 0.2, Offset = UDim2.new() })
	kit:icon(plate, o.item.icon, plateSize * 0.6, Color3.new(1, 1, 1), { AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5) })
	kit:worldText(veil, Strings.rarity[o.item.rarity], 30, r.color, { AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0.08, 0), Size = UDim2.fromOffset(500, 40) })
	kit:worldText(veil, o.item.name, if kit.compact then 38 else 58, Color3.new(1, 1, 1), { AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0.7, 0), Size = UDim2.fromOffset(900, 72) })
	kit:button(veil, { text = Strings.continue, kind = "primary", height = 58, size = UDim2.fromOffset(260, 58), onClick = o.onClaim, props = { AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0.84, 0) } })
	Kit.Motion.enter(plate)
	return veil
end

export type Quest = { id: string, icon: string, text: string, progress: number, goal: number, reward: number, claimed: boolean? }

function Screens.quests(kit: any, root: Frame, o: { title: string, quests: { Quest }, onClaim: (Quest) -> () })
	local t = kit.theme
	local panel = kit:panel(root, { title = o.title, icon = "star", size = UDim2.fromOffset(720, 560) })
	local list = Kit.make("ScrollingFrame", panel.body, {
		BackgroundTransparency = 1, BorderSizePixel = 0, Size = UDim2.fromScale(1, 1), CanvasSize = UDim2.new(), AutomaticCanvasSize = Enum.AutomaticSize.Y,
		ScrollBarThickness = 6, ScrollBarImageColor3 = t.muted, ScrollingDirection = Enum.ScrollingDirection.Y,
	})
	kit:pad(list, 4, 4)
	kit:row(list, 10, nil, true)
	if #o.quests == 0 then
		kit:text(list, Strings.emptyQuests, "body", { TextColor3 = t.muted, TextXAlignment = Enum.TextXAlignment.Center, Size = UDim2.new(1, 0, 0, 120) })
	end
	local function rank(q: Quest): number -- ready to claim, then in progress, then done
		return if q.claimed then 2 elseif q.progress >= q.goal then 0 else 1
	end
	local sorted = table.clone(o.quests)
	table.sort(sorted, function(a, b)
		if rank(a) ~= rank(b) then
			return rank(a) < rank(b)
		end
		return a.progress / a.goal > b.progress / b.goal
	end)
	for index, quest in sorted do
		local ready = rank(quest) == 0
		local row = kit:box(list, { Name = quest.id, LayoutOrder = index, BackgroundTransparency = if quest.claimed then 0.5 else 0, BackgroundColor3 = t.surface, Size = UDim2.new(1, -10, 0, 78) })
		kit:round(row, 60)
		kit:stroke(row, if ready then t.accent elseif t.outline > 0 then t.ink else t.line, if ready then math.max(2, t.outline) elseif t.outline > 0 then t.outline else 1)
		kit:icon(row, quest.icon, 34, if quest.claimed then t.muted else t.accent, { AnchorPoint = Vector2.new(0, 0.5), Position = UDim2.new(0, 18, 0.5, 0) })
		kit:text(row, quest.text, "heading", { TextSize = 17, Position = UDim2.fromOffset(68, 14), Size = UDim2.new(1, -240, 0, 24), TextColor3 = if quest.claimed then t.muted else t.text })
		local bar = kit:bar(row, { size = UDim2.new(1, -382, 0, 14), position = UDim2.fromOffset(68, 46), color = t.good, value = quest.progress, max = quest.goal })
		bar.frame.Name = "Progress"
		kit:text(row, `{Kit.short(math.min(quest.progress, quest.goal))} / {Kit.short(quest.goal)}`, "note", { Position = UDim2.new(1, -304, 0, 42), Size = UDim2.fromOffset(136, 22) })
		if ready then
			kit:button(row, { text = Strings.claim, height = 46, size = UDim2.fromOffset(146, 46), kind = "primary", onClick = function()
				o.onClaim(quest)
			end, props = { AnchorPoint = Vector2.new(1, 0.5), Position = UDim2.new(1, -14, 0.5, 0) } })
		else
			local prize = kit:box(row, { AnchorPoint = Vector2.new(1, 0.5), Position = UDim2.new(1, -18, 0.5, 0), Size = UDim2.fromOffset(140, 40) })
			kit:row(prize, 6, "Right")
			kit:icon(prize, if quest.claimed then "check" else "coin", 22, if quest.claimed then t.good else t.gold)
			kit:text(prize, if quest.claimed then Strings.claimed else Kit.short(quest.reward), if quest.claimed then "note" else "number", { AutomaticSize = Enum.AutomaticSize.X, Size = UDim2.fromScale(0, 1), TextTruncate = Enum.TextTruncate.None, LayoutOrder = 2 })
		end
	end
	panel.open()
	return panel
end

export type Setting = { id: string, label: string, value: any, min: number?, max: number? } -- boolean = toggle, number = slider

function Screens.settings(kit: any, root: Frame, o: { title: string, settings: { Setting }, onChange: (string, any) -> () })
	local t = kit.theme
	local panel = kit:panel(root, { title = o.title, icon = "gear", size = UDim2.fromOffset(620, 100 + #o.settings * 58) })
	local list = Kit.make("ScrollingFrame", panel.body, {
		BackgroundTransparency = 1, BorderSizePixel = 0, Size = UDim2.fromScale(1, 1), CanvasSize = UDim2.new(), AutomaticCanvasSize = Enum.AutomaticSize.Y, ScrollBarThickness = 6, ScrollBarImageColor3 = t.muted,
	})
	kit:row(list, 0, nil, true)
	for index, setting in o.settings do
		local row = kit:box(list, { Name = setting.id, LayoutOrder = index, Size = UDim2.new(1, -10, 0, 56) })
		kit:text(row, setting.label, "body", { TextSize = 16, Size = UDim2.fromScale(0.5, 1) })
		if index > 1 then
			kit:box(row, { BackgroundTransparency = 0.4, BackgroundColor3 = t.line, Size = UDim2.new(1, 0, 0, 1) })
		end
		local function changed(value: any)
			o.onChange(setting.id, value)
		end
		if type(setting.value) == "boolean" then
			local toggle = kit:toggle(row, setting.value, changed)
			toggle.AnchorPoint, toggle.Position = Vector2.new(1, 0.5), UDim2.fromScale(1, 0.5)
		else
			kit:slider(row, { value = setting.value, min = setting.min or 0, max = setting.max or 100, size = UDim2.new(0.5, 0, 0, 44), onChange = changed, props = { AnchorPoint = Vector2.new(1, 0.5), Position = UDim2.fromScale(1, 0.5) } })
		end
	end
	panel.open()
	return panel
end

return Screens
