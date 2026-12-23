--!strict
--[[
	Plays the clips of the enemies on each client, only for those that are near. The server says what an
	enemy does with the attribute "Act"; the clips are Animations of these names in a folder "Clips" of the
	model: Idle, Walk, WindUp, Strike, Defeated. One that is missing is left out. A clip that holds warning
	and strike in one is called WindUp; without a Strike it simply goes on.
]]
local CollectionService = game:GetService("CollectionService")

local TAG = "Enemy"
local NEAR = 150
local FADE = 0.15
local LOOPED: { [string]: boolean } = { Idle = true, Walk = true }

type Player = { tracks: { [string]: AnimationTrack }, connection: RBXScriptConnection, playing: AnimationTrack? }
local known: { [Instance]: Player } = {}

local function show(model: Model)
	local entry = known[model]
	local name = model:GetAttribute("Act")
	local camera = workspace.CurrentCamera
	if not entry or type(name) ~= "string" or not camera then
		return
	end
	local track = entry.tracks[name]
	if name == "Strike" and not track then
		return
	end
	if (model:GetPivot().Position - camera.CFrame.Position).Magnitude > NEAR then
		track = nil :: any
	end
	if track == entry.playing and (not track or track.IsPlaying) then
		return
	end
	if entry.playing then
		entry.playing:Stop(FADE)
	end
	entry.playing = track
	if track then
		track:Play(FADE)
	end
end

local function add(model: Instance)
	if known[model] or not model:IsA("Model") then
		return
	end
	local humanoid = model:WaitForChild("Humanoid", 10)
	local animator = humanoid and humanoid:WaitForChild("Animator", 10)
	if known[model] or not animator or not animator:IsA("Animator") then
		return
	end
	local tracks: { [string]: AnimationTrack } = {}
	local clips = model:FindFirstChild("Clips")
	for _, clip in if clips then clips:GetChildren() else {} do
		if clip:IsA("Animation") then
			local track = animator:LoadAnimation(clip)
			track.Looped = LOOPED[clip.Name] == true
			tracks[clip.Name] = track
		end
	end
	known[model] = {
		tracks = tracks,
		playing = nil,
		connection = model:GetAttributeChangedSignal("Act"):Connect(function()
			show(model)
		end),
	}
	show(model)
end

CollectionService:GetInstanceAddedSignal(TAG):Connect(add)
CollectionService:GetInstanceRemovedSignal(TAG):Connect(function(model)
	local entry = known[model]
	if entry then
		entry.connection:Disconnect()
		for _, track in entry.tracks do
			track:Stop(0)
			track:Destroy()
		end
		known[model] = nil
	end
end)
for _, model in CollectionService:GetTagged(TAG) do
	task.spawn(add, model)
end

while true do -- somebody walked up to one that was too far away
	for model in known do
		show(model :: Model)
	end
	task.wait(0.5)
end
