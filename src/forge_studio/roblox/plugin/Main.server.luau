--!strict
-- Forge Studio's plugin. It works only while a place is being edited, never in a playtest.

local RunService = game:GetService("RunService")

if not RunService:IsEdit() then
	return
end

local Jobs = require(script.Jobs)
local Link = require(script.Link)
local Panel = require(script.Panel)
local Texts = require(script.Texts)

local REMEMBER = "ForgeStudioOn"
local QUIET = { look = true, read = true, selection = true } -- they change nothing

local toolbar = plugin:CreateToolbar(Texts.title)
local button = toolbar:CreateButton("ForgeStudio", Texts.tip, "", Texts.title)
button.ClickableWhenViewportHidden = true
local widget = plugin:CreateDockWidgetPluginGuiAsync(
	"ForgeStudio",
	DockWidgetPluginGuiInfo.new(Enum.InitialDockState.Right, false, false, 300, 320, 240, 220)
)
widget.Title = Texts.title

local stop: (() -> ())? = nil
local panel: Panel.Panel

local function handle(job: Link.Job): { [string]: any }
	local ok, answer = pcall(Jobs.run, job.kind, job.args)
	if not QUIET[job.kind] then
		panel.arrived(job.title or job.kind, if ok then nil else tostring(answer))
	end
	if not ok then
		error(answer, 0)
	end
	return answer
end

local function connect()
	stop = Link.start(handle, function(state: Link.State)
		panel.state(state)
		button:SetActive(state == "on")
	end)
end

panel = Panel.create(widget, function()
	local on = stop == nil
	plugin:SetSetting(REMEMBER, on)
	if stop then
		stop()
		stop = nil
	else
		panel.state("looking" :: Link.State)
		connect()
	end
end)

button.Click:Connect(function()
	widget.Enabled = not widget.Enabled
end)

plugin.Unloading:Connect(function()
	if stop then
		stop()
	end
end)

if plugin:GetSetting(REMEMBER) == false then
	panel.state("off")
else
	panel.state("looking")
	connect()
end
