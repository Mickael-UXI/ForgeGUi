-- lune run tests/luau/run.luau [part of a name]
local fs = require("@lune/fs")
local process = require("@lune/process")
local task = require("@lune/task")

local wanted = process.args[1] or ""
local passed, failed = 0, 0
for _, file in fs.readDir("tests/luau") do
	local name = file:match("^test_(.+)%.luau$")
	if name then
		for test, work in require(`./test_{name}`) do
			local title = `{name}: {test:gsub("_", " ")}`
			if title:find(wanted, 1, true) then
				local ok, problem = nil, "a test may not wait for simulated time itself; use world.ask"
				task.spawn(function() -- reading a file really waits, for a moment
					ok, problem = xpcall(work, function(p)
						return debug.traceback(tostring(p), 2)
					end)
				end)
				local giveUp = os.clock() + 5
				while ok == nil and os.clock() < giveUp do
					task.wait()
				end
				if ok then
					passed += 1
				else
					failed += 1
					print(`FAILED {title}\n{problem}\n`)
				end
			end
		end
	end
end
print(`{passed} passed, {failed} failed`)
if failed > 0 or passed == 0 then
	error("some tests failed")
end
