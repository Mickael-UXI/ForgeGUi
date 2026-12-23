--!strict
--[[
	Cleaner: collects what has to end together, such as all that belongs to one player, one round or one
	open window. A connection that nobody ends keeps its player in memory for as long as the server runs.

		local cleaner = Cleaner.new()
		cleaner.add(button.Activated:Connect(buy))
		cleaner.add(task.spawn(blink))
		cleaner.clean() -- ends all of it, the newest first; a second call does nothing
]]
export type Thing = RBXScriptConnection | Instance | thread | () -> ()
export type Cleaner = { add: (thing: Thing) -> (), clean: () -> () }

local Cleaner = {}

local function finish(thing: Thing)
	if type(thing) == "function" then
		thing()
	elseif type(thing) == "thread" then
		if coroutine.status(thing) == "suspended" then
			task.cancel(thing)
		end
	elseif typeof(thing) == "Instance" then
		thing:Destroy()
	else
		(thing :: RBXScriptConnection):Disconnect()
	end
end

function Cleaner.new(): Cleaner
	local things: { Thing } = {}
	local cleaner = {} :: Cleaner

	function cleaner.add(thing)
		table.insert(things, thing)
	end

	function cleaner.clean()
		local all = things
		things = {}
		for index = #all, 1, -1 do
			local ok, problem = pcall(finish, all[index])
			if not ok then
				warn(`Cleaner: {problem}`) -- the others still have to end
			end
		end
	end

	return cleaner
end

return Cleaner
