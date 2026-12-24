--!strict
-- What Forge Studio may ask for in the open game. Each job that changes something is one step in
-- the history, so Ctrl+Z takes it back. Nothing here runs code that was sent.

local ChangeHistoryService = game:GetService("ChangeHistoryService")
local InsertService = game:GetService("InsertService")
local RunService = game:GetService("RunService")
local ScriptEditorService = game:GetService("ScriptEditorService")
local Selection = game:GetService("Selection")

local Build = require(script.Parent.Build)
local Tree = require(script.Parent.Tree)
local Values = require(script.Parent.Values)

local Jobs = {}

type Args = { [string]: any }
type Answer = { [string]: any }

local AHEAD = 24 -- studs in front of the camera
local MOST_SOURCE = 400_000
local GROUND = { Baseplate = true, SpawnLocation = true } -- what an empty game begins with

local function changed(title: string, work: () -> Answer): Answer
	if RunService:IsRunning() then
		error("stop the playtest first", 0)
	end
	local step = ChangeHistoryService:TryBeginRecording("ForgeStudio", title)
	if not step then
		error("Roblox Studio takes no changes right now; stop the playtest or finish the other plugin's work", 0)
	end
	local ok, answer = pcall(work)
	ChangeHistoryService:FinishRecording(
		step,
		if ok then Enum.FinishRecordingOperation.Commit else Enum.FinishRecordingOperation.Cancel
	)
	if not ok then
		error(answer, 0)
	end
	return answer
end

local function write(instance: Instance, source: string)
	ScriptEditorService:UpdateSourceAsync(instance :: any, function()
		return source
	end)
end

local function found(path: string): Instance
	local instance, missing = Tree.at(path)
	if not instance then
		error(`there is nothing at {if missing == "" then "an empty path" else missing}`, 0)
	end
	return instance :: Instance
end

local function scriptAt(path: string): LuaSourceContainer
	local instance = found(path)
	if not Tree.isScript(instance) then
		error(`{path} is a {instance.ClassName}, not a script`, 0)
	end
	return instance :: LuaSourceContainer
end

-- A name that nothing beside it has yet.
local function freeName(parent: Instance, name: string): string
	local free, number = name, 2
	while parent:FindFirstChild(free) do
		free = `{name}{number}`
		number += 1
	end
	return free
end

-- On the ground in front of the camera, upright.
local function inFront(model: PVInstance)
	local camera = workspace.CurrentCamera
	if not camera then
		return
	end
	local from = camera.CFrame.Position
	local look = camera.CFrame.LookVector
	local flat = Vector3.new(look.X, 0, look.Z)
	local ahead = if flat.Magnitude > 0.01 then flat.Unit else Vector3.new(0, 0, -1)
	local goal = from + ahead * AHEAD
	local box, size: Vector3 = nil :: any, nil :: any
	if model:IsA("Model") then
		box, size = (model :: Model):GetBoundingBox()
	else
		box, size = (model :: BasePart).CFrame, (model :: BasePart).Size
	end
	local hit = workspace:Raycast(goal + Vector3.new(0, 500, 0), Vector3.new(0, -2000, 0))
	local ground = if hit then hit.Position.Y else 0
	local pivot = model:GetPivot()
	local low = box.Position - Vector3.new(0, size.Y / 2, 0)
	model:PivotTo(pivot + (Vector3.new(goal.X, ground, goal.Z) - low))
end

-- Something new below `parent`. With `replace`, one of the same name and class makes room.
local function add(parent: Instance, node: Build.Node, replace: boolean?, front: boolean?): (Instance, { string })
	local new = Build.make(node)
	local old = parent:FindFirstChild(new.instance.Name)
	if old and replace and old.ClassName == new.instance.ClassName then
		old.Parent = nil -- not Destroy: undo brings it back whole
	elseif old then
		new.instance.Name = freeName(parent, new.instance.Name)
	end
	if front and new.instance:IsA("PVInstance") then
		inFront(new.instance :: PVInstance) -- before it is in the game, or it would stand on itself
	end
	new.instance.Parent = parent
	for instance, source in new.sources do
		write(instance, source)
	end
	return new.instance, new.notes
end

-- The flat ground of an empty game would cover the sea of a map, and one would start in two places.
-- Both make room ("out") as long as nobody has built anything; else they stay ("left").
local function clearGround(): string?
	if not workspace:FindFirstChild("Baseplate") then
		return nil
	end
	local ground = {}
	for _, one in workspace:GetChildren() do
		if GROUND[one.Name] then
			table.insert(ground, one)
		elseif not one:IsA("Camera") and not one:IsA("Terrain") then
			return "left"
		end
	end
	for _, one in ground do
		one.Parent = nil
	end
	return "out"
end

local JOBS: { [string]: (args: Args) -> Answer } = {}

function JOBS.look(args)
	if args.path == nil or args.path == "" then
		local places = {}
		local each = math.max(1, args.most // #Tree.PLACES)
		for _, name in Tree.PLACES do
			table.insert(places, Tree.look(game:GetService(name :: any), args.depth, each))
		end
		return { name = game.Name, class = "DataModel", children = places }
	end
	return Tree.look(found(args.path), args.depth, args.most) :: any
end

function JOBS.selection(_)
	local paths = {}
	for _, instance in Selection:Get() do
		table.insert(paths, { path = Tree.pathOf(instance), class = instance.ClassName })
	end
	return { selected = paths }
end

function JOBS.read(args)
	local instance = scriptAt(args.path)
	local source = ScriptEditorService:GetEditorSource(instance)
	return { source = source:sub(1, MOST_SOURCE), class = instance.ClassName }
end

function JOBS.put(args)
	return changed(`Forge Studio: {args.title}`, function()
		local parent = Tree.need(args.parent)
		local paths, notes, made = {}, {}, {}
		for _, node in args.nodes do
			local new, told = add(parent, node, args.replace, args.front)
			table.insert(made, new)
			table.insert(paths, Tree.pathOf(new))
			table.move(told, 1, #told, #notes + 1, notes)
		end
		Selection:Set(made)
		return { paths = paths, notes = notes }
	end)
end

-- A whole map around the middle of the world, with its light, and the camera where one sees all of it.
function JOBS.map(args)
	return changed(`Forge Studio: {args.title}`, function()
		local ground = clearGround()
		local map, notes = add(workspace, args.node, true)
		if args.light then
			local told = Build.dress(game:GetService("Lighting"), args.light)
			table.move(told, 1, #told, #notes + 1, notes)
		end
		local camera = workspace.CurrentCamera
		if camera then
			camera.CFrame = Values.read(args.eye, camera.CFrame) :: CFrame
			camera.Focus = Values.read(args.focus, camera.Focus) :: CFrame
		end
		Selection:Set({ map })
		return { paths = { Tree.pathOf(map) }, notes = notes, ground = ground }
	end)
end

-- A script at a path: what is there keeps its place and what is in it, and gets the new code.
local function place(path: string, class: string, source: string): string
	local above, name = path:match("^(.+)/([^/]+)$")
	if not above or not name then
		error(`{path} is no place for a script`, 0)
	end
	local parent = Tree.need(above)
	local old = parent:FindFirstChild(name)
	if old and old.ClassName == class then
		if ScriptEditorService:GetEditorSource(old :: any) == source then
			return "same"
		end
		write(old, source)
		return "changed"
	elseif old and not Tree.isScript(old) and not old:IsA("Folder") then
		error(`{path} is a {old.ClassName} and stays as it is`, 0)
	end
	local new = Instance.new(class :: any) :: Instance
	new.Name = name
	if old then -- a folder that becomes a script, or another kind of script
		for _, child in old:GetChildren() do
			child.Parent = new
		end
		old.Parent = nil
	end
	new.Parent = parent
	write(new, source)
	return if old then "changed" else "new"
end

-- Many scripts in one step, those above before those below.
function JOBS.scripts(args)
	return changed(`Forge Studio: {args.title}`, function()
		local told = {}
		for _, file in args.files do
			table.insert(told, { path = file.path, state = place(file.path, file.class, file.source) })
		end
		return { files = told }
	end)
end

-- The code of a script that is there. `old` has to be what it says now: nobody's work is lost.
function JOBS.write(args)
	return changed(`Forge Studio: {args.title}`, function()
		local instance = scriptAt(args.path)
		if args.old ~= nil and ScriptEditorService:GetEditorSource(instance) ~= args.old then
			error(`{args.path} was changed meanwhile; read it again`, 0)
		end
		write(instance, args.source)
		return { paths = { args.path } }
	end)
end

function JOBS.remove(args)
	return changed(`Forge Studio: {args.title}`, function()
		local instance = found(args.path)
		if instance.Parent and instance.Parent:IsA("DataModel") then
			error(`{args.path} is a service and stays`, 0)
		end
		instance.Parent = nil -- not Destroy: undo brings it back whole
		return { paths = { args.path } }
	end)
end

-- A model of the person's account, by its id.
function JOBS.insert(args)
	return changed(`Forge Studio: {args.title}`, function()
		local holder = InsertService:LoadAsset(args.asset)
		local inside = holder:GetChildren()
		local model: Instance = holder
		if #inside == 1 then
			model = inside[1]
		end
		local parent = Tree.need(args.parent)
		model.Name = freeName(parent, args.name)
		if args.height and model:IsA("Model") then
			local _, size = (model :: Model):GetBoundingBox()
			if size.Y > 0 then
				(model :: Model):ScaleTo((model :: Model):GetScale() * args.height / size.Y)
			end
		end
		if model:IsA("PVInstance") then
			inFront(model :: PVInstance)
		end
		model.Parent = parent
		Selection:Set({ model })
		return { paths = { Tree.pathOf(model) }, class = model.ClassName }
	end)
end

function Jobs.run(kind: string, args: Args): Answer
	local job = JOBS[kind]
	if not job then
		error("this plugin is older than Forge Studio; install it again there", 0)
	end
	return job(args)
end

return Jobs
