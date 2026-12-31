--!strict
--[[
	The data store of the game. A place that was never published has none, and Studio only reaches it
	with "Studio Access to API Services" on. Without it the game still runs, but keeps what a player
	has only until it is closed, and says so in the output.
]]
local DataStoreService = game:GetService("DataStoreService")
local RunService = game:GetService("RunService")

local Store = {}

local WARNING = "Progress is not saved. Publish the game and turn on Game Settings > Security > "
	.. "Enable Studio Access to API Services."

-- Keeps the records in memory, with the one call that Saves makes.
local function memory(): DataStore
	local values: { [string]: unknown } = {}
	local made = {}
	function made.UpdateAsync(_: unknown, key: string, transform: (unknown, unknown) -> unknown): unknown
		local new = transform(values[key], nil)
		if new ~= nil then
			values[key] = new
		end
		return new
	end
	return (made :: any) :: DataStore
end

function Store.open(name: string): DataStore
	local ok, store = pcall(function()
		return DataStoreService:GetDataStore(name)
	end)
	if ok and not RunService:IsStudio() then
		return store :: DataStore
	end
	if ok and pcall(function()
		(store :: DataStore):GetAsync("probe")
	end) then
		return store :: DataStore
	end
	warn(WARNING)
	return memory()
end

return Store
