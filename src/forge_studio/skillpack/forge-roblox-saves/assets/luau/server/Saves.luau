--!strict
--[[
	Saves: one record for each player, open on one server at a time.

	The record of a player is loaded once, lives in memory while they play and is written again from
	time to time, when they leave and when the server closes. It is locked while it is open, inside of
	the same UpdateAsync that reads it, so that two servers can never hold two versions of it.

		local saves = Saves.new({
			store = DataStoreService:GetDataStore("Players"),
			template = function(): PlayerData return { coins = 0, pets = {} } end,
			steps = {},
			onProblem = function(player, problem) player:Kick(Texts[problem]) end,
		})
		local data = saves.wait(player)   -- nil if it could not be opened or the player left
		if data then data.coins += 5 end  -- change it in place; nothing else has to be called

	Rules that this module keeps:
	  * A record that could not be read is never replaced by an empty one.
	  * A server that lost its lock never writes again.
	  * `once` does something exactly one time for an id: purchases, codes, rewards of a mission.
]]
local HttpService = game:GetService("HttpService")
local Players = game:GetService("Players")

local Saves = {}

-- locked: open on another server. broken: the record cannot be read. newer: written by a newer version
-- of the game. offline: the data store does not answer. lost: another server took the record over.
export type Problem = "locked" | "broken" | "newer" | "offline" | "lost"

export type Settings<T> = {
	store: DataStore,
	template: () -> T, -- a new table on each call
	-- How an old record becomes a new one: the first step leads from version 1 to 2, and so on.
	-- Add a step at the end when the form of the data changes. Never change or remove an old one.
	steps: { (old: { [string]: unknown }) -> { [string]: unknown } },
	onProblem: (player: Player, problem: Problem) -> (),
	saveEvery: number?,
	lockLasts: number?,
	waitForLock: number?,
}

export type Saves<T> = {
	get: (player: Player) -> T?,
	wait: (player: Player) -> T?,
	save: (player: Player) -> boolean,
	once: (player: Player, id: string, change: (data: T) -> ()) -> boolean,
	close: () -> (),
}

type Lock = { id: string, at: number }
type Record = {
	version: number,
	data: { [string]: unknown },
	done: { string }, -- the ids that `once` has seen, the oldest first
	lock: Lock?,
	by: string?, -- the session that wrote last
}
type Session = {
	id: string,
	key: string,
	state: "loading" | "open" | "closing" | "closed",
	data: { [string]: unknown },
	done: { string },
	written: { [string]: true }, -- the ids that are safely in the data store
	writing: boolean,
}

local SAVE_EVERY = 120 -- seconds; also keeps the lock fresh
local LOCK_LASTS = 300 -- a lock that nobody renewed for so long belongs to a server that is gone
local WAIT_FOR_LOCK = 60 -- the usual reason for a lock is the last server, which is still saving
local LOCK_PAUSE = 5
local TRIES = 5
local LONGEST_PAUSE = 8
local REMEMBERED = 200 -- ids of `once`; far more than a player can have open
local CLOSE_WITHIN = 28 -- Roblox stops a closing server after 30 seconds
local MOST_BYTES = 4_000_000 -- a little less than the 4,194,304 characters that a value may have

-- Tables ----------------------------------------------------------------------------------------------

local function copy(value: unknown): unknown
	if type(value) ~= "table" then
		return value
	end
	local new: { [unknown]: unknown } = {}
	for key, entry in value :: { [unknown]: unknown } do
		new[key] = copy(entry)
	end
	return new
end

-- Gives an old record the fields that are new in the template. Never changes one that is there.
local function fill(data: { [string]: unknown }, template: { [string]: unknown })
	for key, default in template do
		local present = data[key]
		if present == nil then
			data[key] = copy(default)
		elseif type(present) == "table" and type(default) == "table" and #(default :: { unknown }) == 0 then
			fill(present :: { [string]: unknown }, default :: { [string]: unknown })
		end
	end
end

-- Where a table holds something that a data store refuses, or nil. One bad value stops the whole record
-- from being saved, which is how items get doubled: trade, leave, and the save fails.
function Saves.problemIn(value: unknown, path: string?): string?
	local here = path or "data"
	local kind = typeof(value)
	if kind == "string" then
		return if utf8.len(value :: string) then nil else here .. " is not valid UTF-8"
	elseif kind == "number" then
		local number = value :: number
		return if number == number and math.abs(number) ~= math.huge then nil else here .. " is not a finite number"
	elseif kind == "boolean" or kind == "nil" then
		return nil
	elseif kind ~= "table" then
		return here .. " is a " .. kind
	end
	local entries = value :: { [unknown]: unknown }
	local count, list = 0, #(entries :: { unknown })
	for key, entry in entries do
		count += 1
		if type(key) ~= "string" and type(key) ~= "number" then
			return here .. " has a key that is a " .. typeof(key)
		elseif type(key) == "number" and (key % 1 ~= 0 or key < 1 or key > list) then
			return here .. " has a gap or a number as a key; use text"
		end
		local problem = Saves.problemIn(key, here .. ", a key,") or Saves.problemIn(entry, `{here}.{key}`)
		if problem then
			return problem
		end
	end
	return if list > 0 and count ~= list then here .. " has a gap, or mixes a list with named fields" else nil
end

-- Records ---------------------------------------------------------------------------------------------

local function isRecord(value: unknown): boolean
	if type(value) ~= "table" then
		return false
	end
	local record = value :: { [string]: unknown }
	return type(record.version) == "number" and type(record.data) == "table" and type(record.done) == "table"
end

-- Tries again after a pause that grows and differs between servers, so that they do not all come back at
-- the same moment.
local function insist<R>(work: () -> R): (boolean, R | string)
	local ok, result
	for try = 1, TRIES do
		ok, result = pcall(work)
		if ok then
			return true, result
		end
		if try < TRIES then
			task.wait(math.min(LONGEST_PAUSE, 2 ^ (try - 1)) * (0.5 + math.random() / 2))
		end
	end
	return false, tostring(result)
end

function Saves.new<T>(settings: Settings<T>): Saves<T>
	local store = settings.store
	local version = #settings.steps + 1
	local saveEvery = settings.saveEvery or SAVE_EVERY
	local lockLasts = settings.lockLasts or LOCK_LASTS
	local waitForLock = settings.waitForLock or WAIT_FOR_LOCK
	assert(lockLasts > 2 * saveEvery, "a lock has to outlive two saves, or a slow save loses it")

	local sessions: { [Player]: Session } = {}

	-- Reads the record and locks it in one step. Problem "locked" is worth another try.
	local function open(player: Player, session: Session): Problem?
		local problem: Problem? = nil
		local ok, result = insist(function()
			return store:UpdateAsync(session.key, function(old: unknown, info: DataStoreKeyInfo?)
				problem = nil
				local now = os.time()
				local record: Record
				if old == nil then
					record = { version = version, data = settings.template() :: any, done = {} } :: Record
				elseif not isRecord(old) then
					problem = "broken"
					return nil
				else
					record = old :: Record
				end
				local lock = record.lock
				if lock and lock.id ~= session.id and now - lock.at < lockLasts then
					problem = "locked"
					return nil
				elseif record.version > version then
					problem = "newer"
					return nil
				end
				for step = record.version, version - 1 do
					local worked, new = pcall(settings.steps[step], record.data)
					if not worked or type(new) ~= "table" then
						warn(`Saves: step {step} failed for {session.key}: {new}`)
						problem = "broken"
						return nil
					end
					record.data = new
				end
				fill(record.data, settings.template() :: any)
				record.version = version
				record.lock = { id = session.id, at = now }
				record.by = session.id
				return record, { player.UserId }, if info then info:GetMetadata() else nil
			end)
		end)
		if problem then
			return problem
		elseif not ok or not isRecord(result) then
			warn(`Saves: {session.key} could not be opened: {result}`)
			return "offline"
		end
		local record = result :: Record
		session.data, session.done = record.data, record.done
		for _, id in record.done do
			session.written[id] = true
		end
		return nil
	end

	-- Writes what is in memory. With `release` the record is free for the next server afterwards.
	local function write(player: Player, session: Session, release: boolean): boolean
		while session.writing do -- one after the other, or an old version could arrive last
			task.wait()
		end
		if session.state == "closed" then
			return false
		end
		local problem = Saves.problemIn(session.data)
		if not problem and #HttpService:JSONEncode(session.data) > MOST_BYTES then
			problem = "data is too large"
		end
		if problem then
			warn(`Saves: {session.key} cannot be saved: {problem}`)
			return false
		end
		session.writing = true
		local lost = false
		local included: { string } = {}
		local ok, result = insist(function()
			return store:UpdateAsync(session.key, function(old: unknown, info: DataStoreKeyInfo?)
				local before = old :: Record?
				local lock = before and before.lock
				-- Without a lock it is still ours if we wrote last: a call can arrive and yet report an error.
				local writer = if lock then lock.id elseif before then before.by else nil
				lost = not isRecord(old) or writer ~= session.id
				if lost then
					return nil
				end
				included = table.clone(session.done)
				local record: Record = {
					version = version,
					data = session.data,
					done = included,
					lock = if release then nil else { id = session.id, at = os.time() },
					by = session.id,
				}
				return record, { player.UserId }, if info then info:GetMetadata() else nil
			end)
		end)
		session.writing = false
		if lost then
			session.state = "closed"
			sessions[player] = nil
			warn(`Saves: another server took over {session.key}`)
			settings.onProblem(player, "lost")
			return false
		elseif not ok then
			warn(`Saves: {session.key} was not saved: {result}`)
			return false
		end
		for _, id in included do
			session.written[id] = true
		end
		return true
	end

	local function finish(player: Player, session: Session)
		if session.state ~= "open" then
			return
		end
		session.state = "closing"
		write(player, session, true)
		session.state = "closed"
		if sessions[player] == session then
			sessions[player] = nil
		end
	end

	local function start(player: Player)
		local session: Session = {
			id = HttpService:GenerateGUID(false),
			key = `User_{player.UserId}`,
			state = "loading",
			data = {},
			done = {},
			written = {},
			writing = false,
		}
		sessions[player] = session
		local giveUp = os.clock() + waitForLock
		local problem = open(player, session)
		while problem == "locked" and player.Parent and os.clock() < giveUp do
			task.wait(LOCK_PAUSE)
			problem = open(player, session)
		end
		if problem then
			session.state = "closed"
			sessions[player] = nil
			if player.Parent then
				settings.onProblem(player, problem)
			end
			return
		end
		session.state = "open"
		if not player.Parent then -- left while it was loading
			finish(player, session)
			return
		end
		task.wait(math.random() * saveEvery) -- so that the players of a server do not save together
		while session.state == "open" do
			write(player, session, false)
			task.wait(saveEvery)
		end
	end

	local saves = {} :: Saves<T>

	-- The data, or nil while it is not open. Do not keep the table for later: ask again.
	function saves.get(player)
		local session = sessions[player]
		return if session and session.state == "open" then session.data :: any else nil
	end

	function saves.wait(player)
		while player.Parent do
			local session = sessions[player]
			if session and session.state ~= "loading" then
				break
			end
			task.wait()
			if not session and not sessions[player] then
				break -- it could not be opened
			end
		end
		return saves.get(player)
	end

	function saves.save(player)
		local session = sessions[player]
		return session ~= nil and session.state == "open" and write(player, session, false)
	end

	-- Makes a change one time for this id and saves it. True only when it is safely stored. After `false`
	-- call it again with the same id: a change that was made already is not made twice.
	function saves.once(player, id, change)
		local session = sessions[player]
		if not session or session.state ~= "open" then
			return false
		end
		if not table.find(session.done, id) then
			local before = copy(session.data) :: { [string]: unknown }
			local thread = coroutine.create(change)
			local ok, problem = coroutine.resume(thread, session.data :: any)
			if ok and coroutine.status(thread) ~= "dead" then
				ok, problem = false, "the change must not wait"
				coroutine.close(thread)
			end
			if not ok then
				warn(`Saves: the change {id} failed: {problem}`)
				table.clear(session.data)
				for key, value in before do
					session.data[key] = value
				end
				return false
			end
			table.insert(session.done, id)
			while #session.done > REMEMBERED do
				table.remove(session.done, 1)
			end
		elseif session.written[id] then
			return true
		end
		write(player, session, false)
		return session.written[id] == true
	end

	function saves.close()
		local open = 0
		for player, session in table.clone(sessions) do
			open += 1
			task.spawn(function()
				finish(player, session)
				while session.state == "closing" do -- the player left at the same moment
					task.wait()
				end
				open -= 1
			end)
		end
		local giveUp = os.clock() + CLOSE_WITHIN
		while open > 0 and os.clock() < giveUp do
			task.wait()
		end
	end

	Players.PlayerAdded:Connect(start)
	for _, player in Players:GetPlayers() do -- those who came before this script ran
		task.spawn(start, player)
	end
	Players.PlayerRemoving:Connect(function(player)
		local session = sessions[player]
		if session then
			finish(player, session)
		end
	end)
	game:BindToClose(saves.close)
	return saves
end

return Saves
