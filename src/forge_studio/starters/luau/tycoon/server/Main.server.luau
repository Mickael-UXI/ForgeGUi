--!strict
--[[
	The factory game. The server holds all the money: it earns for each owner, sells the next machine
	to whoever stands on its pad, empties the till on the cash pad and checks every remote.
]]
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Workspace = game:GetService("Workspace")

local Shared = ReplicatedStorage.Shared
local Config = require(Shared.Config)
local Economy = require(Shared.Economy)
local Remotes = require(Shared.Remotes)
local Rules = require(Shared.Rules)
local Texts = require(Shared.Texts)

local Server = script.Parent
local Boards = require(Server.Boards)
local Guard = require(Server.Guard)
local Plots = require(Server.Plots)
local Saves = require(Server.Saves)
local Store = require(Server.Store)

local map = Workspace:WaitForChild("Map")

local function money(value: number): string
	return string.format(Texts.money, Economy.short(value))
end

local plots = Plots.new(map, {
	owned = function(player: Player)
		return string.format(Texts.signOwned, player.DisplayName)
	end,
	free = Texts.signFree,
	price = function(order: number, kind: string, rebirths: number)
		local price = Rules.price(order, rebirths)
		local name = (Texts.machines :: { [string]: string })[kind] or Texts.otherMachine
		return `{name}\n{if price > 0 then money(price) else Texts.free}`
	end,
	claim = Texts.claim,
})
local total = #plots.kinds

local saves = Saves.new({
	store = Store.open(Config.STORE_NAME),
	template = Rules.newData,
	steps = {},
	onProblem = function(player: Player, problem: string)
		player:Kick((Texts.problems :: { [string]: string })[problem])
	end,
})

-- Keeps what the screen reads up to date. Attributes reach the client by themselves.
local function set(player: Player, name: string, value: number)
	if player:GetAttribute(name) ~= value then
		player:SetAttribute(name, value)
	end
end

local function publish(player: Player, data: Rules.Data)
	local plot = plots.of(player)
	set(player, "Cash", math.floor(data.cash))
	set(player, "Till", math.floor(data.till))
	set(player, "PerSecond", if plot then Rules.income(plots.kinds, data) else 0)
	set(player, "Bought", data.bought)
	set(player, "Total", total)
	set(player, "Rebirths", data.rebirths)
	set(player, "PlotId", if plot then plot.id else 0)
	for _, upgrade in Config.UPGRADES do
		set(player, upgrade.id, Rules.level(data, upgrade.id))
	end
	if plot and plot.screen then
		local words = money(math.floor(data.till))
		if plot.screen.Text ~= words then
			plot.screen.Text = words
		end
	end
	local stats = player:FindFirstChild("leaderstats")
	if stats then
		local cash = stats:FindFirstChild(Texts.cashStat) :: StringValue
		local rebirths = stats:FindFirstChild(Texts.rebirthStat) :: IntValue
		cash.Value = Economy.short(math.floor(data.cash))
		rebirths.Value = data.rebirths
	end
end

local function leaderstats(player: Player)
	local folder = Instance.new("Folder")
	folder.Name = "leaderstats"
	local cash = Instance.new("StringValue")
	cash.Name = Texts.cashStat
	cash.Value = "0"
	cash.Parent = folder
	local rebirths = Instance.new("IntValue")
	rebirths.Name = Texts.rebirthStat
	rebirths.Parent = folder
	folder.Parent = player
end

local function walk(player: Player, data: Rules.Data)
	local character = player.Character
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	if humanoid then
		humanoid.WalkSpeed = Config.WALK_SPEED + Config.SPEED_PER_LEVEL * Rules.level(data, "Speed")
	end
end

-- Where a living character stands, or nil.
local function standing(player: Player): Vector3?
	local character = player.Character
	local root = character and character:FindFirstChild("HumanoidRootPart")
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	if not root or not humanoid or humanoid.Health <= 0 then
		return nil
	end
	return (root :: BasePart).CFrame.Position
end

local function spawned(player: Player, character: Model)
	character:WaitForChild("HumanoidRootPart", 10)
	character:WaitForChild("Humanoid", 10)
	local data = saves.get(player)
	if data then
		walk(player, data)
	end
	local plot = plots.of(player)
	if plot and plot.gate then
		local gate = plot.gate
		task.defer(function() -- after Roblox has put the character on a spawn
			if character.Parent then
				character:PivotTo(gate.CFrame + Vector3.new(0, 3, 0))
			end
		end)
	end
end

local function welcome(player: Player)
	leaderstats(player)
	player.CharacterAdded:Connect(function(character)
		spawned(player, character)
	end)
	local data = saves.wait(player)
	if not data then
		return
	end
	local away = Rules.away(plots.kinds, data, os.time())
	if away > 0 then
		Rules.earn(data, away)
		player:SetAttribute("Away", away)
	end
	data.seen = os.time()
	walk(player, data)
	publish(player, data)
end

Players.PlayerAdded:Connect(welcome)
for _, player in Players:GetPlayers() do
	task.spawn(welcome, player)
end

local collected: { [Player]: number } = {} -- os.clock() of the last time a till emptied itself
Players.PlayerRemoving:Connect(function(player)
	collected[player] = nil
end)

local function think(player: Player, data: Rules.Data, passed: number)
	data.seen = os.time()
	local position = standing(player)
	local plot = plots.of(player)
	if not plot then
		local free = position and plots.freeUnder(position)
		if free then
			plots.claim(free, player, data.bought, data.rebirths)
			plot = free
		end
	end
	if not plot then
		return
	end
	Rules.earn(data, Rules.income(plots.kinds, data) * passed)
	local every = Rules.collectsEvery(plots.kinds, data)
	if every and os.clock() - (collected[player] or 0) >= every then
		collected[player] = os.clock()
		Rules.collect(data)
	end
	if position then
		if plots.onCash(plot, position) then
			Rules.collect(data)
		end
		if plots.onPad(plot, data.bought + 1, position) and Rules.buy(data, total) then
			plots.show(plot, data.bought)
		end
	end
end

local ids: { string } = {}
for _, upgrade in Config.UPGRADES do
	table.insert(ids, upgrade.id)
end

Guard.answer(Remotes.BuyUpgrade, {
	checks = { Guard.oneOf(ids) },
	limit = Config.REMOTE_LIMIT,
	oneAtATime = true,
}, function(player: Player, id: string): (boolean, string?)
	local data = saves.get(player)
	if not data then
		return false, "loading"
	end
	local result = Rules.upgrade(data, id)
	if result ~= "bought" then
		return false, result
	end
	walk(player, data)
	publish(player, data)
	return true
end)

Guard.answer(Remotes.Rebirth, {
	checks = {},
	limit = Config.REMOTE_LIMIT,
	oneAtATime = true,
}, function(player: Player): (boolean, string?)
	local data = saves.get(player)
	if not data then
		return false, "loading"
	end
	if not Rules.rebirth(data, total) then
		return false, "not yet"
	end
	local plot = plots.of(player)
	if plot then
		plots.price(plot, data.rebirths)
		plots.show(plot, data.bought)
	end
	publish(player, data)
	return true
end)

local boards = Boards.new(map:WaitForChild("Square"))
local titles = { Texts.boardRich, Texts.boardReborn }
for index, board in boards do
	if titles[index] then
		board.title(titles[index])
	end
end

task.spawn(function()
	while true do
		local rich: { Boards.Row }, reborn: { Boards.Row } = {}, {}
		for _, player in Players:GetPlayers() do
			local data = saves.get(player)
			if data then
				table.insert(rich, { name = player.DisplayName, value = data.earned, text = money(data.earned) })
				local times = data.rebirths
				table.insert(reborn, { name = player.DisplayName, value = times, text = tostring(times) })
			end
		end
		if boards[1] then
			boards[1].write(rich)
		end
		if boards[2] then
			boards[2].write(reborn)
		end
		task.wait(Config.BOARD_EVERY)
	end
end)

local last = os.clock()
while true do
	task.wait(Config.THINK_EVERY)
	local now = os.clock()
	local passed = now - last
	last = now
	for _, player in Players:GetPlayers() do
		local data = saves.get(player)
		if data then
			think(player, data, passed)
			publish(player, data)
		end
	end
end
