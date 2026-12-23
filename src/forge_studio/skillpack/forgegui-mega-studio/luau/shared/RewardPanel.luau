--!strict
-- Daily rewards window. It draws what the server answers and never decides a reward.
local Decor = require(script.Parent.Decor)
local RewardConfig = require(script.Parent.RewardConfig)
local RewardLogic = require(script.Parent.RewardLogic)
local Strings = require(script.Parent.Strings)
local Themes = require(script.Parent.Themes)
local Ui = require(script.Parent.Ui)

local CASCADE = 0.06 -- seconds between one card and the next
local COLUMNS, GAP = 4, 12
local CARD_H = 196

export type Source = {
	status: () -> (boolean, RewardLogic.Status?), -- both may yield; false means the request failed
	claim: () -> (boolean, RewardLogic.Status?),
}
type Card = { face: Ui.Face, action: Ui.Face, label: TextLabel, day: TextLabel, icon: Ui.Box, color: string }

local RewardPanel = {}

local function clock(seconds: number): string
	local s = math.max(0, math.floor(seconds))
	return string.format("%02d:%02d:%02d", s // 3600, s // 60 % 60, s % 60)
end

local function makeCard(parent: Ui.Box, theme: Ui.Theme, index: number, slot: number, span: number, reward: RewardConfig.Reward, onPress: () -> ()): Card
	local column, row = (slot - 1) % COLUMNS, (slot - 1) // COLUMNS
	local width = (parent.w - GAP * (COLUMNS - 1) - 8) / COLUMNS
	local w = width * span + GAP * (span - 1)
	local face = Ui.face(parent, theme, reward.color, 4 + column * (width + GAP), 4 + row * (CARD_H + GAP), w, CARD_H, { lip = math.min(theme.lip, 5), name = "Day" .. index })
	local box = face.root
	local ink = theme.paints[reward.color].ink or Ui.WHITE
	Ui.shine(Ui.put(box, "CanvasGroup", 0, 0, w, CARD_H - 5, { ZIndex = 5 }), w / 2, 96, if span > 1 then 420 else 230, Ui.WHITE, if span > 1 then 0.25 else 0.55, 1)
	local icon = Ui.icon(box, reward.icon, w / 2, 97, if span > 1 then 122 else 98, { ZIndex = 6 })
	local day = Ui.tag(box, theme, string.format(Strings.Day, index), 8, 8, w - 16, 22, ink)
	Ui.text(box, theme, if reward.wide then Strings.Jackpot else reward.label, 8, 29, w - 16, if span > 1 then 28 else 24, { z = 9, color = if theme.textLine > 0 then Color3.fromHex("#fff07a") else ink, font = theme.title })
	if reward.wide then
		Ui.text(box, theme, reward.label, w * 0.62, 88, w * 0.35, 24, { z = 9, color = ink })
	end
	local action, label = Ui.action(box, theme, "Grey", 10, CARD_H - 53, w - 20, 40, Strings.Locked, nil, onPress)
	return { face = face, action = action, label = label, day = day, icon = icon, color = reward.color }
end

-- Opens the window. Returns a function that closes it.
function RewardPanel.open(gui: ScreenGui, themeName: string, source: Source): () -> ()
	local theme = Themes[themeName]
	local upper = theme.upper
	local function say(label: TextLabel, content: string)
		label.Text = if upper then Ui.upper(content) else content
	end
	local closed, busy = false, false
	local status: RewardLogic.Status? = nil
	local received = 0
	local cards: { Card } = {}
	local clockThread: thread? = nil
	local window: Ui.Window

	local function close()
		if closed then
			return
		end
		closed = true
		if clockThread then
			task.cancel(clockThread)
		end
		window.close()
	end
	local total = #RewardConfig.days
	window = Ui.window(gui, theme, Strings.DailyTitle, "Calendar", 860, theme.header.height + CARD_H * 2 + GAP + 84, close)
	local body = window.body
	local footerRow = Ui.row(body, theme, 4, body.h - 38, body.w - 8, 38)
	local footerLabel = Ui.text(footerRow, theme, "", 20, 8, 470, 22, { align = "left", color = theme.words.main })
	local setBar = Ui.bar(footerRow, theme, "Gold", footerRow.w - 296, 7, 288, 24)
	local streak = Ui.text(footerRow, theme, "", footerRow.w - 296, 9, 288, 19, { z = 9, color = Ui.WHITE, line = 2, ink = Color3.fromHex("#20141c") })
	local notice, noticeLabel = Ui.action(body, theme, "Blue", body.w / 2 - 230, body.h / 2 - 60, 460, 76, Strings.Loading, nil, function() end)

	local function footer()
		local now = status
		if now then
			local left = now.wait - (os.clock() - received)
			say(footerLabel, if now.ready then string.format(Strings.ReadyFooter, now.next) else string.format(Strings.WaitFooter, clock(left)))
		end
	end
	local function refresh(instant: boolean)
		local now = status :: RewardLogic.Status
		say(streak, string.format(Strings.Streak, now.claimed, total))
		setBar(now.claimed / total, instant)
		for index, card in cards do
			local done = index <= now.claimed
			card.face.paint(if done then "Grey" else card.color)
			say(card.day, if index == now.next and now.ready then Strings.Today elseif index == now.claimed + 1 then Strings.Tomorrow else string.format(Strings.Day, index))
			if done then
				card.action.paint("Grey")
				say(card.label, Strings.Claimed)
				if not card.face.root.gui:FindFirstChild("Check") then
					local check = Ui.icon(card.face.root, "Codes", card.face.root.w / 2, 98, 84, { ZIndex = 12, Name = "Check", Rotation = -8 })
					if not instant then
						Ui.pop(check.gui, 0.12)
					end
				end
			elseif index == now.next and now.ready then
				card.action.paint("Green")
				say(card.label, Strings.Claim)
			else
				card.action.paint("Grey")
				say(card.label, Strings.Locked)
			end
		end
		footer()
	end

	local function build()
		notice.root.gui:Destroy()
		local slot = 1
		for index, reward in RewardConfig.days do
			local span = if reward.wide then COLUMNS - (slot - 1) % COLUMNS else 1
			cards[index] = makeCard(body, theme, index, slot, span, reward, function()
				local now = status
				if busy or closed or not now or not now.ready or index ~= now.next then
					return
				end
				busy = true
				cards[index].label.Text = "..."
				local ok, after = source.claim()
				busy = false
				if closed then
					return
				end
				if ok and after then
					status, received = after, os.clock()
					Ui.sound("Claim")
					Ui.celebrate(cards[index].face.root.gui, { theme.paints[reward.color].light, Color3.fromHex("#ffdc46"), Color3.fromHex("#ff5aa0"), Color3.fromHex("#5adcff") })
					refresh(false)
				else
					refresh(false)
					say(footerLabel, Strings.Failed)
				end
			end)
			Ui.pop(cards[index].face.root.gui, 0.12 + CASCADE * (index - 1))
			slot += span
		end
		refresh(true)
		clockThread = task.spawn(function()
			while true do
				task.wait(1)
				local now = status
				if now and not now.ready and now.wait - (os.clock() - received) <= 0 and not busy then
					local ok, fresh = source.status()
					if ok and fresh then
						status, received = fresh, os.clock()
						refresh(false)
					end
				end
				footer()
			end
		end)
	end

	local function load()
		if busy or closed or status then
			return
		end
		busy = true
		say(noticeLabel, Strings.Loading)
		local ok, answer = source.status()
		busy = false
		if closed then
			return
		end
		if ok and answer then
			status, received = answer, os.clock()
			build()
		else
			say(noticeLabel, Strings.Failed)
		end
	end
	if notice.button then
		notice.button.Activated:Connect(load)
	end
	Decor.window(gui, window, themeName)
	window.open()
	task.spawn(load)
	return close
end

return RewardPanel
