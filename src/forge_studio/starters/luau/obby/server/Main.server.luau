--!strict
--[[
	The obby. The server holds where every player is and their coins: a checkpoint counts only in order
	and only after the time that the way to it takes, lava and falling send back, and every remote is
	checked.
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
local Course = require(Server.Course)
local Guard = require(Server.Guard)
local Saves = require(Server.Saves)
local Store = require(Server.Store)

local map = Workspace:WaitForChild("Map")

local saves = Saves.new({
	store = Store.open(Config.STORE_NAME),
	template = Rules.newData,
	steps = {},
	onProblem = function(player: Player, problem: string)
		player:Kick((Texts.problems :: { [string]: string })[problem])
	end,
})

-- The run that a player is on. Not saved: a run that was left does not count for the record.
type Run = {
	since: number, -- os.clock() when the player was last where they are now counted from
	started: number, -- os.clock() when the run began
	counts: boolean, -- false after a skip or after coming back with a saved stage
	sent: number, -- os.clock() when the player was last sent back
}
local runs: { [Player]: Run } = {}

local function rootOf(player: Player): BasePart?
	local character = player.Character
	local root = character and character:FindFirstChild("HumanoidRootPart")
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	if not root or not humanoid or humanoid.Health <= 0 then
		return nil
	end
	return root :: BasePart
end

local course: Course.Course

local function place(player: Player, data: Rules.Data)
	local root = rootOf(player)
	local mark = course.checkpoints[data.stage]
	if not root or not mark then
		return
	end
	local character = player.Character :: Model
	character:PivotTo(CFrame.new(mark + Vector3.new(0, Config.PLACE_ABOVE, 0)))
	root.AssemblyLinearVelocity = Vector3.zero
end

local function sendBack(player: Player)
	local data = saves.get(player)
	local run = runs[player]
	local now = os.clock()
	if not data or not run or now - run.sent < Config.SENT_BACK_AFTER then
		return
	end
	run.sent = now
	place(player, data)
end

course = Course.new(map, sendBack)

-- The trail behind the character, made by the server so that everybody sees it.
local function dress(player: Player, data: Rules.Data)
	local root = rootOf(player)
	if not root then
		return
	end
	for _, name in { "ForgeTrail", "TrailTop", "TrailBottom" } do
		local old = root:FindFirstChild(name)
		if old then
			old:Destroy()
		end
	end
	local trail = Rules.trail(data.trail)
	if not trail then
		return
	end
	local top = Instance.new("Attachment")
	top.Name = "TrailTop"
	top.Position = Vector3.new(0, 1, 0)
	top.Parent = root
	local bottom = Instance.new("Attachment")
	bottom.Name = "TrailBottom"
	bottom.Position = Vector3.new(0, -1, 0)
	bottom.Parent = root
	local made = Instance.new("Trail")
	made.Name = "ForgeTrail"
	made.Attachment0 = top
	made.Attachment1 = bottom
	made.Color = ColorSequence.new(trail.from, trail.to)
	made.Transparency = NumberSequence.new(0, 1)
	made.Lifetime = 0.6
	made.LightEmission = 0.5
	made.Parent = root
end

-- Keeps what the screen reads up to date. Attributes reach the client by themselves.
local function set(player: Player, name: string, value: number | string)
	if player:GetAttribute(name) ~= value then
		player:SetAttribute(name, value)
	end
end

local function publish(player: Player, data: Rules.Data)
	set(player, "Stages", course.total)
	set(player, "Stage", data.stage)
	set(player, "Coins", data.coins)
	set(player, "Wins", data.wins)
	set(player, "Best", data.best)
	set(player, "Trail", data.trail)
	local owned: { string } = {}
	for _, trail in Config.TRAILS do
		if data.trails[trail.id] then
			table.insert(owned, trail.id)
		end
	end
	set(player, "Trails", table.concat(owned, ","))
	local stats = player:FindFirstChild("leaderstats")
	if stats then
		local stage = stats:FindFirstChild(Texts.stageStat) :: IntValue
		local wins = stats:FindFirstChild(Texts.winStat) :: IntValue
		stage.Value, wins.Value = data.stage, data.wins
	end
end

local function leaderstats(player: Player)
	local folder = Instance.new("Folder")
	folder.Name = "leaderstats"
	for _, name in { Texts.stageStat, Texts.winStat } do
		local value = Instance.new("IntValue")
		value.Name = name
		value.Parent = folder
	end
	folder.Parent = player
end

-- A character comes with its trail, and beyond the first stage it starts at its checkpoint.
local function spawned(player: Player, character: Model)
	character:WaitForChild("HumanoidRootPart", 10)
	character:WaitForChild("Humanoid", 10)
	local data = saves.get(player)
	if not data then
		return
	end
	dress(player, data)
	if data.stage > 1 then
		task.defer(function() -- after Roblox has put the character on a spawn
			if character.Parent then
				place(player, data)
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
	Rules.clamp(data, course.total)
	local now = os.clock()
	runs[player] = { since = now, started = now, counts = data.stage == 1, sent = 0 }
	publish(player, data)
	player:SetAttribute("Ready", true) -- the screen tells only of what happens from here on
	if player.Character then
		spawned(player, player.Character)
	end
end

Players.PlayerAdded:Connect(welcome)
for _, player in Players:GetPlayers() do
	task.spawn(welcome, player)
end
Players.PlayerRemoving:Connect(function(player)
	runs[player] = nil
end)

-- Near a mark: across and above or below.
local function near(position: Vector3, mark: Vector3): boolean
	local across = Vector3.new(position.X - mark.X, 0, position.Z - mark.Z)
	return across.Magnitude <= Config.REACH and math.abs(position.Y - mark.Y) <= Config.REACH_HEIGHT
end

local function think(player: Player, data: Rules.Data, run: Run)
	local root = rootOf(player)
	if not root then
		return
	end
	local position = root.CFrame.Position
	if position.Y < course.bottom then
		sendBack(player)
		return
	end
	local now = os.clock()
	local here = course.checkpoints[data.stage]
	if data.stage == 1 and near(position, here) then
		-- The clock of a run starts when the player leaves the start.
		run.since, run.started, run.counts = now, now, true
		return
	end
	local mark = course.checkpoints[data.stage + 1] or course.goal
	if not near(position, mark) or now - run.since < (mark - here).Magnitude / Config.FASTEST_SPEED then
		return
	end
	run.since = now
	if data.stage < course.total then
		Rules.reach(data, data.stage + 1, course.total)
	elseif Rules.finish(data, if run.counts then now - run.started else nil, course.total) then
		run.started, run.counts = now, true
		place(player, data)
	end
end

-- What a remote does with the data of a player, or "loading" while there is none.
local function with(player: Player, work: (data: Rules.Data, run: Run) -> (boolean, string?)): (boolean, string?)
	local data = saves.get(player)
	local run = runs[player]
	if not data or not run then
		return false, "loading"
	end
	local done, why = work(data, run)
	publish(player, data)
	return done, why
end

Guard.answer(Remotes.Restart, {
	checks = {},
	limit = Config.REMOTE_LIMIT,
	oneAtATime = true,
}, function(player: Player): (boolean, string?)
	return with(player, function(data, run)
		Rules.restart(data)
		local now = os.clock()
		run.since, run.started, run.counts = now, now, true
		place(player, data)
		return true
	end)
end)

Guard.answer(Remotes.Skip, {
	checks = {},
	limit = Config.REMOTE_LIMIT,
	oneAtATime = true,
}, function(player: Player): (boolean, string?)
	return with(player, function(data, run)
		local result = Rules.skip(data, course.total)
		if result ~= "skipped" then
			return false, result
		end
		run.since, run.counts = os.clock(), false
		place(player, data)
		return true
	end)
end)

local ids: { string } = {}
for _, trail in Config.TRAILS do
	table.insert(ids, trail.id)
end

Guard.answer(Remotes.BuyTrail, {
	checks = { Guard.oneOf(ids) },
	limit = Config.REMOTE_LIMIT,
	oneAtATime = true,
}, function(player: Player, id: string): (boolean, string?)
	return with(player, function(data)
		local result = Rules.buyTrail(data, id)
		if result ~= "bought" then
			return false, result
		end
		dress(player, data)
		return true
	end)
end)

local worn = table.clone(ids)
table.insert(worn, "")

Guard.answer(Remotes.EquipTrail, {
	checks = { Guard.oneOf(worn) },
	limit = Config.REMOTE_LIMIT,
	oneAtATime = true,
}, function(player: Player, id: string): (boolean, string?)
	return with(player, function(data)
		if not Rules.wear(data, id) then
			return false, "not owned"
		end
		dress(player, data)
		return true
	end)
end)

Guard.event(Remotes.Hit, { checks = {}, limit = Config.HIT_LIMIT }, sendBack)

local boards = Boards.new(map:WaitForChild("Square"))
local titles = { Texts.boardFastest, Texts.boardWins }
for index, board in boards do
	if titles[index] then
		board.title(titles[index])
	end
end

task.spawn(function()
	while true do
		local fastest: { Boards.Row }, winners: { Boards.Row } = {}, {}
		for _, player in Players:GetPlayers() do
			local data = saves.get(player)
			if data then
				if data.best > 0 then
					-- The board puts the highest first, so a shorter time is a higher value.
					local row = { name = player.DisplayName, value = -data.best, text = Rules.clock(data.best) }
					table.insert(fastest, row)
				end
				if data.wins > 0 then
					local text = Economy.short(data.wins)
					table.insert(winners, { name = player.DisplayName, value = data.wins, text = text })
				end
			end
		end
		if boards[1] then
			boards[1].write(fastest)
		end
		if boards[2] then
			boards[2].write(winners)
		end
		task.wait(Config.BOARD_EVERY)
	end
end)

while true do
	task.wait(Config.THINK_EVERY)
	for _, player in Players:GetPlayers() do
		local data = saves.get(player)
		local run = runs[player]
		if data and run then
			think(player, data, run)
			publish(player, data)
		end
	end
end
