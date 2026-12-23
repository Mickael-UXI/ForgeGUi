--!strict
-- Bag of pets: a list that reuses its cells on the left, the chosen pet on the right. Every change is asked to the server and drawn from its answer.
local Decor = require(script.Parent.Decor)
local PetLogic = require(script.Parent.PetLogic)
local Strings = require(script.Parent.Strings)
local Themes = require(script.Parent.Themes)
local Ui = require(script.Parent.Ui)

type Box = Ui.Box
type Cell = { box: Box, icon: Box, rim: UIStroke, tint: UIGradient, power: TextLabel, check: Box, lock: Box, mark: TextLabel }
export type Source = {
	status: () -> (boolean, PetLogic.Bag?), -- both may yield; false means the request failed
	change: (action: string, uid: string?) -> (boolean, PetLogic.Bag?), -- "equip" "lock" "release" "best"
	hatch: () -> (), -- the button of the empty bag
}

local W, TALL, SHORT = 900, 566, 480
local COLUMNS, CELL_W, CELL_H, GAP = 5, 104, 122, 8
local SURE = 2.5 -- seconds in which a second touch confirms the release
local SLOT = Color3.fromHex("#161a30")

local PetsScreen = {}

function PetsScreen.open(gui: ScreenGui, themeName: string, source: Source): () -> ()
	local theme = Themes[themeName]
	local open, busy = true, false
	local bag: PetLogic.Bag? = nil
	local list: { PetLogic.Pet } = {}
	local chosen: string? = nil
	local sure = 0
	local window: Ui.Window
	local function close()
		if open then
			open = false
			window.close()
		end
	end
	window = Ui.window(gui, theme, Strings.Names.Pets, "Paw", W, if Ui.compact() then SHORT else TALL, close)
	local body = window.body
	local gridW = COLUMNS * (CELL_W + GAP)
	local sideX = gridW + 16
	local sideW = body.w - sideX

	-- top line: who is working, and the shortcut everyone uses
	local team = Ui.text(body, theme, "", 4, 6, 170, 28, { align = "left", color = theme.words.main })
	local total = Ui.text(body, theme, "", 180, 6, 150, 28, { align = "left", color = theme.words.good })
	local bestFace = Ui.action(body, theme, "Blue", gridW - 226, 0, 218, 42, Strings.EquipBest, nil, function() end)

	-- right side
	local sheet = Ui.row(body, theme, sideX, 0, sideW, body.h)
	local stage = Ui.put(sheet, "CanvasGroup", 0, 0, sideW, body.h - 232, { ZIndex = 3 })
	local tall = body.h - 232
	local halo = Ui.texture(stage, "glow", sideW / 2 - 190, tall / 2 - 190, 380, 380, { ZIndex = 1, ImageTransparency = 0.35 })
	Ui.shine(stage, sideW / 2, tall / 2, 420, Ui.WHITE, 0.72, 2)
	local size = math.min(tall - 8, sideW - 40)
	local portrait = Ui.icon(stage, "Paw", sideW / 2, tall / 2, size, { ZIndex = 4 })
	local base = portrait.gui.Position
	Ui.forever(portrait.gui, function(clock)
		portrait.gui.Position = base + UDim2.fromScale(0, 0.014 * math.sin(clock * 2))
	end)
	local name = Ui.text(sheet, theme, "", 12, body.h - 230, sideW - 24, 34, { font = theme.title, z = 6 })
	local rarity = Ui.text(sheet, theme, "", 12, body.h - 196, sideW - 24, 24, { z = 6 })
	local power = Ui.text(sheet, theme, "", 12, body.h - 170, sideW - 24, 28, { z = 6, color = theme.words.good })
	local ask: (action: string, uid: string?) -> ()
	local free: () -> ()
	local equipFace, equipLabel = Ui.action(sheet, theme, "Green", 12, body.h - 134, sideW - 24, 62, Strings.Equip, nil, function()
		ask("equip", chosen)
	end)
	local half = (sideW - 32) / 2
	local _, lockLabel = Ui.action(sheet, theme, "Purple", 12, body.h - 62, half, 50, Strings.Lock, nil, function()
		ask("lock", chosen)
	end)
	local freeFace, freeLabel = Ui.action(sheet, theme, "Orange", 20 + half, body.h - 62, half, 50, Strings.Release, nil, function()
		free()
	end)

	-- list
	local cells: { Cell } = {}
	local refresh: () -> ()
	local setCount: (count: number) -> ()
	local function choose(uid: string)
		if chosen ~= uid then
			chosen, sure = uid, 0
			Ui.pop(portrait.gui).Scale = 0.8
			refresh()
		end
	end
	setCount = Ui.grid(body, theme, 0, 52, gridW, body.h - 52, { columns = COLUMNS, w = CELL_W, h = CELL_H, gap = GAP }, function(box, indexOf)
		Ui.corner(box.gui, box, math.max(theme.corner, 6))
		local cell: Cell = {
			box = box,
			tint = Ui.gradient(box.gui, { SLOT, SLOT }),
			rim = Ui.line(box.gui, 3, Ui.WHITE, true),
			icon = Ui.icon(box, "Paw", CELL_W / 2, 50, 84, { ZIndex = 4 }),
			power = Ui.text(box, theme, "", 6, 94, CELL_W - 12, 23, { z = 6, color = Ui.WHITE, line = 2, ink = Color3.fromHex("#0c1024"), raw = true }),
			check = Ui.icon(box, "Codes", CELL_W - 16, 17, 32, { ZIndex = 7 }),
			lock = Ui.icon(box, "Lock", 16, 17, 28, { ZIndex = 7 }),
			mark = Ui.text(box, theme, "", 6, 74, CELL_W - 12, 19, { z = 7, color = Ui.WHITE, line = 2, ink = Color3.fromHex("#0c1024") }),
		}
		table.insert(cells, cell)
		local hit = Ui.put(box, "TextButton", 0, 0, CELL_W, CELL_H, { Text = "", ZIndex = 12, AutoButtonColor = false }).gui
		hit.Activated:Connect(function()
			local pet = list[indexOf()]
			if pet then
				Ui.sound("Press")
				choose(pet.uid)
			end
		end)
		return function(index: number)
			local pet = list[index]
			if not pet then
				return
			end
			local paint = theme.paints[PetLogic.rarityOf[pet.rarity].paint]
			local mutation = PetLogic.mutationOf[pet.mutation]
			cell.tint.Color = ColorSequence.new(SLOT, SLOT:Lerp(paint.base, 0.75))
			cell.rim.Color = if pet.uid == chosen then Ui.WHITE else paint.base
			Ui.setIcon(cell.icon.gui, pet.kind)
			cell.power.Text = string.format(Strings.PerSecond, Ui.short(PetLogic.power(pet)))
			cell.check.gui.Visible, cell.lock.gui.Visible = pet.equipped, pet.locked
			cell.mark.Text = if mutation.times > 1 then Strings.Mutation[pet.mutation] else ""
			cell.mark.TextColor3 = if mutation.color then Color3.fromHex(mutation.color) else Ui.WHITE
		end
	end)

	-- loading, failed and empty share one button in the middle
	local notice, noticeLabel = Ui.action(body, theme, "Blue", gridW / 2 - 200, body.h / 2 - 20, 400, 70, Strings.Loading, nil, function() end)

	local function find(): PetLogic.Pet?
		for _, pet in list do
			if pet.uid == chosen then
				return pet
			end
		end
		return nil
	end
	local function say(label: TextLabel, content: string)
		label.Text = if theme.upper then Ui.upper(content) else content
	end
	function refresh()
		local now = bag
		if not now then
			return
		end
		list = PetLogic.sorted(now)
		local count, sum = PetLogic.team(now)
		local pet = find() or list[1]
		chosen = if pet then pet.uid else nil
		say(team, string.format(Strings.Team, count, now.slots))
		total.Text = string.format(Strings.PerSecond, Ui.short(sum))
		setCount(#list)
		bestFace.root.gui.Visible, sheet.gui.Visible = pet ~= nil, pet ~= nil
		notice.root.gui.Visible = pet == nil
		if not pet then
			notice.paint("Green")
			say(noticeLabel, Strings.NoPets)
			return
		end
		local info, mutation = PetLogic.rarityOf[pet.rarity], PetLogic.mutationOf[pet.mutation]
		local paint = theme.paints[info.paint]
		if halo then
			halo.gui.ImageColor3 = paint.light
		end
		Ui.setIcon(portrait.gui, pet.kind)
		say(name, Strings.Names[pet.kind])
		say(rarity, Strings.Rarity[pet.rarity] .. (if mutation.times > 1 then `  •  {Strings.Mutation[pet.mutation]} x{mutation.times}` else ""))
		rarity.TextColor3 = if theme.words.main == Ui.WHITE then paint.light:Lerp(Ui.WHITE, 0.3) else paint.dark
		power.Text = string.format(Strings.PerSecond, Ui.short(PetLogic.power(pet)))
		local full = not pet.equipped and count >= now.slots
		equipFace.paint(if pet.equipped then "Red" elseif full then "Grey" else "Green")
		say(equipLabel, if pet.equipped then Strings.Unequip elseif full then Strings.TeamFull else Strings.Equip)
		say(lockLabel, if pet.locked then Strings.Unlock else Strings.Lock)
		freeFace.paint(if pet.locked or pet.equipped then "Grey" else "Orange")
		say(freeLabel, if sure > os.clock() then Strings.Sure else Strings.Release)
	end

	function ask(action: string, uid: string?)
		if busy or not open or not bag then
			return
		end
		busy = true
		local ok, after = source.change(action, uid)
		busy = false
		if not open then
			return
		end
		if ok and after then
			bag = after
			Ui.sound("Claim")
			Ui.pop(portrait.gui).Scale = 0.85
		else -- refused: a short shake, nothing changes
			for i, turn in { 8, -7, 5, 0 } do
				Ui.tween(portrait.gui, 0.05, { Rotation = turn }, nil, nil, 0.05 * (i - 1))
			end
		end
		refresh()
	end
	if bestFace.button then
		bestFace.button.Activated:Connect(function()
			ask("best")
		end)
	end
	function free()
		local pet = find()
		if not pet or pet.locked or pet.equipped then
			return
		elseif sure > os.clock() then
			sure = 0
			ask("release", chosen)
		else -- a pet does not come back: ask twice
			sure = os.clock() + SURE
			refresh()
			task.delay(SURE, function()
				if open then
					refresh()
				end
			end)
		end
	end

	local function load()
		if busy or not open then
			return
		end
		busy = true
		say(noticeLabel, Strings.Loading)
		local ok, answer = source.status()
		busy = false
		if not open then
			return
		end
		if ok and answer then
			bag = answer
			refresh()
		else
			say(noticeLabel, Strings.Failed)
		end
	end
	if notice.button then
		notice.button.Activated:Connect(function()
			if bag then
				close()
				source.hatch()
			else
				load()
			end
		end)
	end
	bestFace.root.gui.Visible, sheet.gui.Visible = false, false
	Decor.window(gui, window, themeName)
	window.open()
	task.spawn(load)
	return close
end

return PetsScreen
