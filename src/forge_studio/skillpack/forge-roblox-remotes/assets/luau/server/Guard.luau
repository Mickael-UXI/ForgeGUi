--!strict
--[[
	Guard: the door between a client and the server.

	A client can fire any remote, with any arguments, as often as it likes. So each remote gets a list
	of checks (one for each argument) and a limit, and the handler only sees what passed both.

		Guard.event(remotes.BuyEgg, {
			checks = { Guard.oneOf({ "Forest", "River" }) },
			limit = { burst = 3, perSecond = 1 },
		}, function(player, egg)
			-- egg is one of the two words. Price, stock and slots are still the server's to look up.
		end)
]]
local Players = game:GetService("Players")

local Guard = {}

export type Check = (value: unknown) -> boolean
export type Limit = { burst: number, perSecond: number }
export type Limiter = { allow: (player: Player) -> boolean, forget: (player: Player) -> () }
export type Rule = {
	checks: { Check },
	limit: Limit,
	-- A second call of the same player waits outside until the first is done. For handlers that yield.
	oneAtATime: boolean?,
}
export type Refusal = "arguments" | "limit" | "busy"

-- Called for each refused call: count them for each player, and look before you punish anybody.
Guard.onRefused = nil :: ((player: Player, remote: string, why: Refusal) -> ())?

local limiters: { Limiter } = {}

-- Checks ---------------------------------------------------------------------------------------------

local function finite(value: unknown): boolean
	return type(value) == "number" and value == value and math.abs(value) ~= math.huge
end

-- Text of a length in bytes. Broken UTF-8 is refused: a data store cannot save it.
function Guard.text(longest: number, shortest: number?): Check
	return function(value)
		return type(value) == "string"
			and #value <= longest
			and #value >= (shortest or 1)
			and utf8.len(value) ~= nil
	end
end

function Guard.number(lowest: number, highest: number): Check
	return function(value)
		return finite(value) and (value :: number) >= lowest and (value :: number) <= highest
	end
end

function Guard.whole(lowest: number, highest: number): Check
	local inside = Guard.number(lowest, highest)
	return function(value)
		return inside(value) and (value :: number) % 1 == 0
	end
end

function Guard.flag(value: unknown): boolean
	return type(value) == "boolean"
end

function Guard.oneOf(words: { string }): Check
	local known: { [unknown]: boolean } = {}
	for _, word in words do
		known[word] = true
	end
	return function(value)
		return type(value) == "string" and known[value] == true
	end
end

function Guard.optional(check: Check): Check
	return function(value)
		return value == nil or check(value)
	end
end

-- A list without gaps, with at most this many entries.
function Guard.list(check: Check, most: number): Check
	return function(value)
		if type(value) ~= "table" then
			return false
		end
		local count = 0
		for key, entry in value :: { [unknown]: unknown } do
			count += 1
			if count > most or type(key) ~= "number" or not check(entry) then
				return false
			end
		end
		return count == #(value :: { unknown })
	end
end

-- A table with exactly these fields. A field that you did not name is refused, not ignored.
function Guard.shape(fields: { [string]: Check }): Check
	return function(value)
		if type(value) ~= "table" then
			return false
		end
		local given = value :: { [unknown]: unknown }
		for key in given do
			if type(key) ~= "string" or fields[key] == nil then
				return false
			end
		end
		for name, check in fields do
			if not check(given[name]) then
				return false
			end
		end
		return true
	end
end

-- A point of the world. How far the player may reach is a question for the handler.
function Guard.position(farthest: number): Check
	return function(value)
		if typeof(value) ~= "Vector3" then
			return false
		end
		local point = value :: Vector3
		return finite(point.X) and finite(point.Y) and finite(point.Z) and point.Magnitude <= farthest
	end
end

-- A real Instance, of this class, inside of this folder. A table that looks like one does not pass.
function Guard.instance(className: string, inside: Instance): Check
	return function(value)
		if typeof(value) ~= "Instance" then
			return false
		end
		local object = value :: Instance
		return object:IsA(className) and object:IsDescendantOf(inside)
	end
end

-- How often -------------------------------------------------------------------------------------------

-- A bucket for each player: it holds `burst` calls and fills up again by `perSecond`.
function Guard.limiter(limit: Limit): Limiter
	local buckets: { [Player]: { left: number, at: number } } = {}
	local limiter = {
		allow = function(player: Player): boolean
			local now = os.clock()
			local bucket = buckets[player] or { left = limit.burst, at = now }
			local left = math.min(limit.burst, bucket.left + (now - bucket.at) * limit.perSecond)
			local allowed = left >= 1
			buckets[player] = { left = if allowed then left - 1 else left, at = now }
			return allowed
		end,
		forget = function(player: Player)
			buckets[player] = nil
		end,
	}
	table.insert(limiters, limiter)
	return limiter
end

Players.PlayerRemoving:Connect(function(player)
	for _, limiter in limiters do
		limiter.forget(player)
	end
end)

-- Remotes ---------------------------------------------------------------------------------------------

local function fits(checks: { Check }, given: { [number]: unknown, n: number }): boolean
	if given.n > #checks then
		return false
	end
	for index, check in checks do
		if not check(given[index]) then
			return false
		end
	end
	return true
end

local function refuse(player: Player, remote: string, why: Refusal): boolean
	local told = Guard.onRefused
	if told then
		told(player, remote, why)
	end
	return false
end

-- Runs the handler if the call may pass. The first result says whether it ran.
local function gate(name: string, rule: Rule, handler: (Player, ...any) -> ...any)
	local limiter = Guard.limiter(rule.limit)
	local busy: { [Player]: true } = {}
	return function(player: Player, ...: unknown): (boolean, ...any)
		if not limiter.allow(player) then
			return refuse(player, name, "limit")
		elseif not fits(rule.checks, table.pack(...)) then
			return refuse(player, name, "arguments")
		elseif rule.oneAtATime and busy[player] then
			return refuse(player, name, "busy")
		end
		if not rule.oneAtATime then
			return true, handler(player, ...)
		end
		busy[player] = true
		local result = table.pack(pcall(handler, player, ...))
		busy[player] = nil
		if not result[1] then
			error(result[2], 0)
		end
		return table.unpack(result, 1, result.n)
	end
end

function Guard.event(remote: RemoteEvent, rule: Rule, handler: (Player, ...any) -> ()): RBXScriptConnection
	local call = gate(remote.Name, rule, handler)
	return remote.OnServerEvent:Connect(function(player, ...)
		call(player, ...)
	end)
end

-- The client gets `true` and the results of the handler, or `false` when the call was refused.
function Guard.answer(remote: RemoteFunction, rule: Rule, handler: (Player, ...any) -> ...any)
	remote.OnServerInvoke = gate(remote.Name, rule, handler)
end

return Guard
