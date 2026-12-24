--[[
	Runs the installed plugin outside of Roblox Studio, against the running app.
	lune run tests/luau/studio_host.luau <plugin.rbxmx> <port>
	Instances and their properties are Lune's, which know the real classes; the services of Studio
	are small stand-ins. It is no proof that the plugin behaves the same in Roblox Studio.
]]
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local net = require("@lune/net")
local process = require("@lune/process")
local roblox = require("@lune/roblox")
local serde = require("@lune/serde")
local task = require("@lune/task")

local plugin = roblox.deserializeModel(fs.readFile(process.args[1]))[1]
local game = roblox.Instance.new("DataModel")
local workspace = game:GetService("Workspace")

local function event()
	local handlers = {}
	return {
		Connect = function(_, handler)
			table.insert(handlers, handler)
		end,
		fire = function(...)
			for _, handler in handlers do
				task.spawn(handler, ...)
			end
		end,
	}
end

-- What Lune's instances cannot do. The numbers are simple, because only the calls are tried here.
local moved = {}
for _, class in { "Model", "BasePart" } do
	roblox.implementMethod(class, "GetPivot", function(self)
		return moved[self.Name] or roblox.CFrame.new(0, 5, 0)
	end)
	roblox.implementMethod(class, "PivotTo", function(self, to)
		moved[self.Name] = to
	end)
end
local scales = {}
roblox.implementMethod("Model", "GetBoundingBox", function()
	return roblox.CFrame.new(0, 5, 0), roblox.Vector3.new(4, 10, 4)
end)
roblox.implementMethod("Model", "GetScale", function()
	return 1
end)
roblox.implementMethod("Model", "ScaleTo", function(self, scale)
	scales[self.Name] = scale
end)
roblox.implementMethod("Workspace", "Raycast", function()
	return { Position = roblox.Vector3.new(0, 3, 0) }
end)

local history = { steps = {}, open = nil, blocked = false }
local selected = {}
local services = {
	HttpService = {
		RequestAsync = function(_, asked)
			local answer = net.request({
				url = asked.Url, method = asked.Method, headers = asked.Headers, body = asked.Body,
			})
			return { StatusCode = answer.statusCode, Body = answer.body, Success = answer.ok }
		end,
		JSONEncode = function(_, value)
			return serde.encode("json", value)
		end,
		JSONDecode = function(_, text)
			return serde.decode("json", text)
		end,
	},
	RunService = {
		IsEdit = function() return true end,
		IsRunning = function() return false end,
	},
	ChangeHistoryService = {
		TryBeginRecording = function(_, _, title)
			if history.blocked or history.open then
				return nil
			end
			history.open = title
			return title
		end,
		FinishRecording = function(_, step, how)
			assert(step == history.open, "another step was finished")
			table.insert(history.steps, `{how}: {step}`)
			history.open = nil
		end,
	},
	ScriptEditorService = {
		GetEditorSource = function(_, one)
			return one.Source
		end,
		UpdateSourceAsync = function(_, one, change)
			assert(one:IsDescendantOf(game), "a script outside of the game cannot be edited")
			one.Source = change(one.Source)
		end,
	},
	InsertService = {
		LoadAsset = function(_, id)
			assert(id ~= 404, "Asset is not trusted for this place")
			local holder = roblox.Instance.new("Model")
			local model = roblox.Instance.new("Model")
			model.Name = `Asset{id}`
			model.Parent = holder
			return holder
		end,
	},
	Selection = {
		Get = function() return selected end,
		Set = function(_, now) selected = now end,
	},
	CollectionService = {
		AddTag = function(_, one, tag) one:AddTag(tag) end,
	},
	StudioService = { StudioLocaleId = "pt_BR" },
}

local gameSeen = setmetatable({}, {
	__index = function(_, name)
		if name == "GetService" then
			return function(_, service)
				return services[service] or game:GetService(service)
			end
		elseif name == "Name" then
			return "Test place"
		elseif name == "PlaceId" then
			return 0
		end
		return game[name]
	end,
})
workspace.CurrentCamera = roblox.Instance.new("Camera")
workspace.CurrentCamera.Parent = workspace

-- What a new game of the template Baseplate has.
local function template()
	local function add(class, parent, props)
		local one = roblox.Instance.new(class)
		for name, value in props do
			one[name] = value
		end
		one.Parent = parent
	end
	local Vector3, CFrame = roblox.Vector3, roblox.CFrame
	add("Part", workspace, { Name = "Baseplate", Size = Vector3.new(2048, 16, 2048), CFrame = CFrame.new(0, -8, 0) })
	add("SpawnLocation", workspace, { Name = "SpawnLocation", Size = Vector3.new(12, 1, 12), CFrame = CFrame.new(0, 0.5, 0) })
	for _, class in { "Sky", "Atmosphere", "SunRaysEffect", "BloomEffect", "DepthOfFieldEffect" } do
		add(class, game:GetService("Lighting"), {})
	end
end

local held -- an instance that the test keeps an eye on
local function at(path)
	local here = game
	for name in path:gmatch("[^/]+") do
		here = here:FindFirstChild(name)
	end
	return here
end

-- The window of the plugin takes any property, so its instances are plain tables here.
local function widgetPart(class)
	local part = { ClassName = class }
	if class == "TextButton" then
		part.Activated = event()
	end
	return part
end
local panelParts = {}

local kept = {}
local toolbarButton = { Click = event(), active = false, SetActive = function(self, on) self.active = on end }
local pluginSeen = {
	CreateToolbar = function()
		return { CreateButton = function() return toolbarButton end }
	end,
	CreateDockWidgetPluginGuiAsync = function() return {} end,
	GetSetting = function(_, name) return kept[name] end,
	SetSetting = function(_, name, value) kept[name] = value end,
	Unloading = event(),
}
local theme = { GetColor = function() return roblox.Color3.new(1, 1, 1) end }

local loaded = {}
local enumSeen = setmetatable({
	FinishRecordingOperation = { Commit = "Commit", Cancel = "Cancel" },
	InitialDockState = { Right = "Right" },
	StudioStyleGuideColor = { MainBackground = 1, MainText = 2, DimmedText = 3 },
}, { __index = function(_, name) return roblox.Enum[name] end })

local run
local function required(module)
	if loaded[module.Name] == nil then
		loaded[module.Name] = run(module)
	end
	return loaded[module.Name]
end
function run(instance)
	local environment = {
		game = gameSeen, workspace = workspace, script = instance, plugin = pluginSeen,
		require = required, task = task, Enum = enumSeen,
		settings = function() return { Studio = { Theme = theme, ThemeChanged = event() } } end,
		DockWidgetPluginGuiInfo = { new = function() return {} end },
	}
	for _, name in { "Vector3", "Vector2", "Color3", "CFrame", "UDim", "UDim2", "NumberRange", "NumberSequence",
		"NumberSequenceKeypoint", "ColorSequence", "ColorSequenceKeypoint", "Rect", "BrickColor", "Instance" } do
		environment[name] = roblox[name]
	end
	if instance.Name == "Panel" then
		environment.Instance = { new = function(class)
			local part = widgetPart(class)
			table.insert(panelParts, part)
			return part
		end }
	end
	return luau.load(instance.Source, { debugName = instance.Name, environment = environment })()
end

-- What is in the game and in the plugin's window.
local function everything()
	local all = {}
	for _, one in game:GetDescendants() do
		local told = { path = one:GetFullName(), class = one.ClassName }
		if one:IsA("LuaSourceContainer") then
			told.source = one.Source
		elseif one:IsA("BasePart") then
			local size, color = one.Size, one.Color
			told.size = { size.X, size.Y, size.Z }
			told.color = color:ToHex()
			told.material = one.Material.Name
		elseif one:IsA("Sound") then
			told.sound = tostring(one.SoundId)
		end
		table.insert(all, told)
	end
	local places = {}
	for name, at in moved do
		places[name] = { at.X, at.Y, at.Z }
	end
	local words = {}
	for _, part in panelParts do
		if part.Text and part.Text ~= "" then
			table.insert(words, part.Text)
		end
	end
	local light, camera = game:GetService("Lighting"), workspace.CurrentCamera
	return {
		held = if held then #held:GetDescendants() else nil,
		light = { TimeOfDay = light.TimeOfDay, Brightness = light.Brightness },
		camera = { camera.CFrame:GetComponents() },
		all = all, steps = history.steps, moved = places, scales = scales, kept = kept,
		active = toolbarButton.active, words = words,
	}
end

run(plugin)
-- The test asks here what happened, and presses buttons.
net.serve(tonumber(process.args[2]) :: number, function(request)
	if request.path == "/block" then
		history.blocked = not history.blocked
	elseif request.path == "/template" then
		template()
	elseif request.path:match("^/hold/") then
		held = at(request.path:gsub("^/hold/", ""))
	elseif request.path == "/press" then
		for _, part in panelParts do
			if part.ClassName == "TextButton" then
				part.Activated.fire()
			end
		end
		task.wait(0.05)
	end
	return { status = 200, body = serde.encode("json", everything()) }
end)
