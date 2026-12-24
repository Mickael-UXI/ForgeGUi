--!strict
-- The connection to Forge Studio on this computer. The plugin asks; the app never knocks.

local HttpService = game:GetService("HttpService")

local Config = require(script.Parent.Config)

local Link = {}

export type State = "off" | "looking" | "on" | "blocked"
export type Job = { id: string, kind: string, title: string?, args: { [string]: any } }
export type Handler = (job: Job) -> { [string]: any }

local GONE = 410 -- the app was opened again and does not know this session
local WRONG = 403 -- the app has another secret: the plugin has to be installed again
local FIRST_WAIT, LONGEST_WAIT = 2, 15

local function ask(port: number, path: string, body: { [string]: any }): (number, any)
	local ok, answer = pcall(function(): any
		return HttpService:RequestAsync({
			Url = `http://127.0.0.1:{port}/link/{path}`,
			Method = "POST",
			Headers = { ["Content-Type"] = "application/json", ["X-Forge-Token"] = Config.TOKEN },
			Body = HttpService:JSONEncode(body),
		})
	end)
	if not ok then
		return 0, tostring(answer)
	end
	local fine, decoded = pcall(function(): any
		return HttpService:JSONDecode(answer.Body)
	end)
	return answer.StatusCode, if fine then decoded else nil
end

-- Asks for work until `stop` is called. `tell` hears of every change of the state.
function Link.start(handle: Handler, tell: (state: State) -> ()): () -> ()
	local running = true
	local open: { port: number, session: string }? = nil

	local function hello(): State
		for _, port in Config.PORTS do
			local status, answer = ask(port, "hello", {
				version = Config.VERSION,
				name = game.Name,
				place = game.PlaceId,
			})
			if status == 200 and type(answer) == "table" then
				open = { port = port, session = answer.session }
				return "on"
			elseif status == WRONG then
				return "blocked"
			elseif status == 0 and tostring(answer):lower():find("permission", 1, true) then
				return "blocked"
			end
		end
		return "looking"
	end

	local function work(done: { [string]: any }?): { [string]: any }?
		local here = open :: { port: number, session: string }
		local status, answer = ask(here.port, "next", { session = here.session, done = done })
		if status ~= 200 or type(answer) ~= "table" then
			open = nil
			if status ~= GONE then
				task.wait(FIRST_WAIT)
			end
			return nil
		end
		if type(answer.job) ~= "table" then
			return nil
		end
		local job = answer.job :: Job
		local ok, result = pcall(handle, job)
		return { id = job.id, ok = ok, value = if ok then result else nil, problem = if ok then nil else tostring(result) }
	end

	task.spawn(function()
		local pause = FIRST_WAIT
		local done: { [string]: any }? = nil
		while running do
			if open then
				done = work(done)
				pause = FIRST_WAIT
			else
				local state = hello()
				if not running then
					break
				end
				tell(state)
				if not open then
					task.wait(pause)
					pause = math.min(pause * 1.5, LONGEST_WAIT)
				end
			end
		end
	end)

	return function()
		running = false
		if open then
			local here = open
			task.spawn(ask, here.port, "bye", { session = here.session })
			open = nil
		end
		tell("off")
	end
end

return Link
