--!strict
-- Plays the generated clip modules straight on the joints, after the Animator. Good for iterating and for
-- games that do not want to upload every animation. Runs per client: Transform does not replicate.
-- Two channels: a base loop (idle, run, block) and one action on top. An action fades out over the loop, so
-- nothing pops back to the default pose in between.
-- Works with Motor6D and with the AnimationConstraint joints of the Avatar Joint Upgrade.
local RunService = game:GetService("RunService")

export type Marker = { time: number, name: string }
export type Clip = { name: string, length: number, loop: boolean, markers: { Marker }, tracks: { [string]: { number } } }
export type Options = { speed: number?, fadeIn: number?, fadeOut: number?, upperBody: boolean?, base: boolean?, onMarker: ((name: string) -> ())?, onEnd: (() -> ())? }
export type Playing = { clip: Clip, time: number, speed: number, stop: (fade: number?) -> (), hitStop: (seconds: number) -> () }

type Joint = Motor6D | AnimationConstraint
type Layer = { state: Playing, weight: number, fadeIn: number, fadeOut: number, stopping: boolean, frozen: number, options: Options, next: number }

local STRIDE = 7
local LEGS = { Root = true, LeftHip = true, RightHip = true, LeftKnee = true, RightKnee = true, LeftAnkle = true, RightAnkle = true }
-- Joint names differ between rigs, so joints are found by the part they move.
local MOVES: { [string]: string } = {
	LowerTorso = "Root", UpperTorso = "Waist", Head = "Neck",
	RightUpperArm = "RightShoulder", RightLowerArm = "RightElbow", RightHand = "RightWrist",
	LeftUpperArm = "LeftShoulder", LeftLowerArm = "LeftElbow", LeftHand = "LeftWrist",
	RightUpperLeg = "RightHip", RightLowerLeg = "RightKnee", RightFoot = "RightAnkle",
	LeftUpperLeg = "LeftHip", LeftLowerLeg = "LeftKnee", LeftFoot = "LeftAnkle",
}

local ClipPlayer = {}
ClipPlayer.__index = ClipPlayer

local function readKey(track: { number }, index: number): CFrame
	local i = (index - 1) * STRIDE
	local axis = Vector3.new(track[i + 5], track[i + 6], track[i + 7])
	local angle = axis.Magnitude
	local position = CFrame.new(track[i + 2], track[i + 3], track[i + 4])
	return if angle > 1e-5 then position * CFrame.fromAxisAngle(axis / angle, angle) else position
end

function ClipPlayer.sample(track: { number }, time: number): CFrame
	local count = #track // STRIDE
	local low, high = 1, count
	while high - low > 1 do
		local middle = (low + high) // 2
		if track[(middle - 1) * STRIDE + 1] <= time then
			low = middle
		else
			high = middle
		end
	end
	local t0, t1 = track[(low - 1) * STRIDE + 1], track[(high - 1) * STRIDE + 1]
	local alpha = if t1 > t0 then math.clamp((time - t0) / (t1 - t0), 0, 1) else 0
	return readKey(track, low):Lerp(readKey(track, high), alpha)
end

local function findJoints(character: Model): { [string]: Joint }
	local joints: { [string]: Joint } = {}
	for _, item in character:GetDescendants() do
		if item:IsA("Motor6D") or item:IsA("AnimationConstraint") then
			local moved = item.Part1
			local name = if item.Name == "Grip" then "Grip" elseif moved then MOVES[moved.Name] else nil
			if name then
				joints[name] = item
			end
		end
	end
	return joints
end

function ClipPlayer.new(character: Model)
	local self = setmetatable({
		character = character,
		joints = findJoints(character),
		layers = {} :: { Layer },
		connections = {} :: { RBXScriptConnection },
		dirty = false,
	}, ClipPlayer)
	local function rescan(item: Instance)
		if item:IsA("Motor6D") or item:IsA("AnimationConstraint") then
			self.dirty = true -- weapon mounted, avatar rebuilt
		end
	end
	table.insert(self.connections, character.DescendantAdded:Connect(rescan))
	table.insert(self.connections, character.DescendantRemoving:Connect(rescan))
	table.insert(self.connections, RunService.PreSimulation:Connect(function(dt)
		self:step(dt)
	end))
	return self
end

export type ClipPlayer = typeof(ClipPlayer.new(Instance.new("Model")))

function ClipPlayer.step(self: ClipPlayer, dt: number)
	if self.dirty then
		self.dirty = false
		self.joints = findJoints(self.character)
	end
	for index = #self.layers, 1, -1 do
		local layer = self.layers[index]
		local state, clip = layer.state, layer.state.clip
		local advance = dt
		if layer.frozen > 0 then
			advance = math.max(0, dt - layer.frozen)
			layer.frozen -= dt
		end
		state.time += advance * state.speed
		while layer.next <= #clip.markers and state.time >= clip.markers[layer.next].time do
			local marker = clip.markers[layer.next]
			layer.next += 1
			if layer.options.onMarker then
				layer.options.onMarker(marker.name)
			end
		end
		if clip.loop and state.time >= clip.length then
			state.time %= clip.length
			layer.next = 1
		elseif state.time >= clip.length and not layer.stopping then
			state.time = clip.length
			layer.stopping = true
			if layer.options.onEnd then
				layer.options.onEnd()
			end
		end
		local rate = if layer.stopping then -dt / layer.fadeOut else dt / layer.fadeIn
		layer.weight = math.clamp(layer.weight + rate, 0, 1)
		if layer.stopping and layer.weight <= 0 then
			table.remove(self.layers, index)
		end
	end
	for _, layer in self.layers do -- sorted: base loops first, actions on top
		local time = math.min(layer.state.time, layer.state.clip.length)
		for name, track in layer.state.clip.tracks do
			local joint = self.joints[name]
			if joint and not (layer.options.upperBody and LEGS[name]) then
				-- The grip never blends: a half-faded weapon would drift out of the hand.
				local weight = if name == "Grip" then 1 else layer.weight
				joint.Transform = joint.Transform:Lerp(ClipPlayer.sample(track, time), weight)
			end
		end
	end
end

function ClipPlayer.play(self: ClipPlayer, clip: Clip, options: Options?): Playing
	local o: Options = options or {}
	local layer: Layer
	local state: Playing = {
		clip = clip,
		time = 0,
		speed = o.speed or 1,
		stop = function(fade: number?)
			layer.stopping = true
			layer.fadeOut = math.max(fade or layer.fadeOut, 1e-3)
		end,
		hitStop = function(seconds: number)
			layer.frozen = math.max(layer.frozen, seconds)
		end,
	}
	for _, other in self.layers do -- crossfade within the channel: the older clip leaves once this one has arrived
		if (other.options.base == true) == (o.base == true) then
			other.stopping = true
			other.fadeOut = math.max(o.fadeIn or 0.08, 1e-3) * 1.5
		end
	end
	layer = {
		state = state,
		weight = 0,
		fadeIn = math.max(o.fadeIn or 0.08, 1e-3),
		fadeOut = math.max(o.fadeOut or 0.18, 1e-3),
		stopping = false,
		frozen = 0,
		options = o,
		next = 1,
	}
	local place = #self.layers + 1
	if o.base then
		while place > 1 and not self.layers[place - 1].options.base do
			place -= 1
		end
	end
	table.insert(self.layers, place, layer)
	return state
end

function ClipPlayer.stopBase(self: ClipPlayer, fade: number?)
	for _, layer in self.layers do
		if layer.options.base then
			layer.state.stop(fade)
		end
	end
end

function ClipPlayer.hitStop(self: ClipPlayer, seconds: number)
	for _, layer in self.layers do
		if not layer.options.base and not layer.stopping then
			layer.state.hitStop(seconds)
		end
	end
end

function ClipPlayer.destroy(self: ClipPlayer)
	for _, connection in self.connections do
		connection:Disconnect()
	end
	table.clear(self.layers)
end

return ClipPlayer
