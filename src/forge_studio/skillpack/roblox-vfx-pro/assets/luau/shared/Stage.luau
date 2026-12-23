--!strict
-- A tiny timeline. Every effect registers on a stage; the stage owns the instances and removes all of them
-- at the end, or at once when cancelled. One render connection drives every active effect. An error in one
-- effect ends that effect only: it is reported, cleaned up and the others keep playing.
local RunService = game:GetService("RunService")

type Span = { start: number, length: number, update: (alpha: number, elapsed: number) -> (), done: boolean }
type Event = { time: number, run: () -> (), done: boolean }
export type Stage = {
	time: number, folder: Folder, random: Random,
	during: (start: number, length: number, update: (alpha: number, elapsed: number) -> ()) -> (),
	at: (time: number, run: () -> ()) -> (),
	add: (className: string, props: { [string]: any }, parent: Instance?) -> any,
	onEnd: (run: () -> ()) -> (),   -- runs once, before the instances are destroyed
	cancel: () -> (),
}

local Stage = {}
local active: { [any]: (number) -> () } = {}
local connection: RBXScriptConnection? = nil

function Stage.step(dt: number)
	for stage, update in table.clone(active) do
		local ok, problem = pcall(update, dt)
		if not ok then
			warn(`[Vfx] effect stopped: {problem}`)
			stage.cancel()
		end
	end
	if next(active) == nil and connection then
		connection:Disconnect()
		connection = nil
	end
end

function Stage.play(duration: number, build: (Stage) -> (), seed: number?): Stage
	local folder = Instance.new("Folder")
	folder.Name = "Vfx"
	folder.Parent = workspace
	local spans: { Span }, events: { Event }, endings: { () -> () } = {}, {}, {}
	local over = false
	local stage: Stage
	stage = {
		time = 0, folder = folder, random = Random.new(seed or math.random(1, 1e6)),
		during = function(start: number, length: number, update: (number, number) -> ())
			table.insert(spans, { start = start, length = length, update = update, done = false })
		end,
		at = function(time: number, run: () -> ())
			table.insert(events, { time = time, run = run, done = false })
		end,
		add = function(className: string, props: { [string]: any }, parent: Instance?): any
			local object = Instance.new(className :: any) :: any
			for key, value in props do
				object[key] = value
			end
			object.Parent = parent or folder
			return object
		end,
		onEnd = function(run: () -> ())
			table.insert(endings, run)
		end,
		cancel = function()
			if over then
				return
			end
			over = true
			active[stage] = nil
			for _, run in endings do
				run()
			end
			folder:Destroy()
		end,
	}
	build(stage)
	active[stage] = function(dt: number)
		stage.time += dt
		for _, event in events do
			if not event.done and stage.time >= event.time then
				event.done = true
				event.run()
			end
		end
		for index = 1, #spans do -- spans added by an event start on the next frame
			local span = spans[index]
			if not span.done and stage.time >= span.start then
				local elapsed = stage.time - span.start
				local alpha = if span.length > 0 then math.min(elapsed / span.length, 1) else 1
				span.update(alpha, elapsed)
				span.done = alpha >= 1
			end
		end
		if stage.time >= duration then
			stage.cancel()
		end
	end
	if not connection then
		connection = RunService.PreRender:Connect(Stage.step)
	end
	return stage
end

-- Easing used by effects. Attack fast, leave slowly.
Stage.ease = {
	out = function(t: number): number
		return 1 - (1 - t) ^ 3
	end,
	snap = function(t: number): number
		return 1 - (1 - t) ^ 6
	end,
	inn = function(t: number): number
		return t * t * t
	end,
	back = function(t: number): number
		return 1 + 2.7 * (t - 1) ^ 3 + 1.7 * (t - 1) ^ 2
	end,
	bump = function(t: number): number -- 0 -> 1 -> 0, peak early
		return math.sin(math.pi * t ^ 0.55)
	end,
}

return Stage
