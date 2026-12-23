--!strict
-- Shows a summon on this client. Damage is not here: the server checks the boxes of SummonConfig.hits at the same seconds.
local RunService = game:GetService("RunService")
local Workspace = game:GetService("Workspace")
local AnimPlayer = require(script.Parent.AnimPlayer)
local ComicCombat = require(script.Parent.ComicCombat)
local CreatureRig = require(script.Parent.CreatureRig)
local SummonConfig = require(script.Parent.SummonConfig)
local SummonMath = require(script.Parent.SummonMath)
local VfxDirector = require(script.Parent.VfxDirector)

local FEEL: { [string]: { number } } = { Step = { 0.12, 0 }, Hit = { 0.9, 8 } } -- marks of the animation that shake the camera: studs, degrees

local Summon = {}

-- origin: feet of the caster, looking at the enemy. data and source: the <Name>Rig module and the folder with its meshes. Returns a function that ends it early.
function Summon.play(name: string, data: any, source: Instance, origin: CFrame): () -> ()
	local summon = SummonConfig[name]
	if not summon then
		error(`unknown summon {name}`)
	end
	local rig = CreatureRig.build(data, source, summon.size)
	local player = AnimPlayer.new(rig)
	local durations: { [string]: number } = {}
	for key, anim in data.anims do
		durations[key] = anim.duration
	end
	local parts: { BasePart } = {}
	for _, part in rig.model:GetDescendants() do
		if part:IsA("BasePart") and part ~= rig.root and part.Transparency < 1 then
			table.insert(parts, part)
		end
	end
	local seen = -1
	local function show(value: number)
		if math.abs(value - seen) > 0.01 or (value ~= seen and (value == 0 or value == 1)) then
			seen = value
			for _, part in parts do
				part.Transparency = 1 - value
			end
		end
	end
	local function move(spot: Vector3)
		CreatureRig.place(rig, origin * CFrame.new(spot))
	end
	player:onMark(function(mark)
		local feel = FEEL[mark]
		if feel then
			ComicCombat.punch(feel[1], feel[2])
		end
	end)
	show(0)
	move(SummonMath.at(summon, durations, 0).place)
	rig.model.Parent = Workspace

	local time, act, effect = 0, 1, 1
	local link: RBXScriptConnection
	local done = false
	local function finish()
		if done then
			return
		end
		done = true
		link:Disconnect()
		player:destroy()
		rig.model:Destroy()
	end
	link = RunService.PreSimulation:Connect(function(dt)
		time += dt
		if time >= summon.duration or not rig.model.Parent then
			finish()
			return
		end
		while summon.acts[act] and summon.acts[act].at <= time do
			player:play(summon.acts[act].name, summon.acts[act].after, 0.12)
			act += 1
		end
		local state = SummonMath.at(summon, durations, time)
		move(state.place)
		show(state.seen)
		while summon.effects[effect] and summon.effects[effect].at <= time do
			local entry = summon.effects[effect]
			local offset = entry.offset or { 0, 0, 0 }
			local at = if entry.follow then origin * CFrame.new(state.place) else origin
			VfxDirector.play(entry.effect, at * CFrame.new(offset[1], offset[2], offset[3]))
			effect += 1
		end
	end)
	return finish
end

return Summon
