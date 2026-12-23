--!strict
-- Plays the generated animations on the client. One loop for every creature, slower for the distant ones.
local RunService = game:GetService("RunService")
local Workspace = game:GetService("Workspace")
local AnimMath = require(script.Parent.AnimMath)
local CreatureRig = require(script.Parent.CreatureRig)

local FADE = 0.18
local NEAR, FAR = 120, 320 -- studs
local MID_STEP, FAR_STEP = 1 / 30, 1 / 10

export type Player = {
	rig: CreatureRig.Rig,
	name: string?,
	time: number,
	speed: number,
	fade: number,
	from: { [string]: CFrame },
	queue: string?,
	debt: number,
	listeners: { (mark: string, anim: string) -> () },
	play: (self: Player, name: string, after: string?, fade: number?) -> (),
	onMark: (self: Player, listener: (mark: string, anim: string) -> ()) -> (),
	destroy: (self: Player) -> (),
}

local AnimPlayer = {}
local active: { [Player]: true } = {}
local connection: RBXScriptConnection? = nil

local function fire(self: Player, anim: AnimMath.Anim, name: string, from: number, to: number)
	for _, mark in anim.marks do
		if mark[1] >= from and mark[1] < to then
			for _, listener in self.listeners do
				task.spawn(listener, mark[2], name)
			end
		end
	end
end

local function step(self: Player, dt: number)
	local name = self.name
	if not name then
		return
	end
	local anim = self.rig.data.anims[name]
	local before = self.time
	local now = before + dt * self.speed
	if anim.loop then
		if now >= anim.duration then
			fire(self, anim, name, before, anim.duration)
			before, now = 0, now % anim.duration
		end
		fire(self, anim, name, before, now)
	else
		fire(self, anim, name, before, now)
		if now >= anim.duration then
			now = anim.duration
			if self.queue then
				self.time = now
				self:play(self.queue)
				return
			end
		end
	end
	self.time = now
	self.fade = math.min(1, self.fade + dt / FADE)
	local blend = AnimMath.Ease.inOutSine(self.fade)
	for piece, joint in self.rig.joints do
		local delta, scale = AnimMath.delta(anim, piece, now)
		if self.rig.size ~= 1 then
			delta = delta.Rotation + delta.Position * self.rig.size
		end
		if blend < 1 then
			delta = (self.from[piece] or CFrame.identity):Lerp(delta, blend)
		end
		joint.motor.Transform = delta
		CreatureRig.setScale(self.rig, joint, scale)
	end
end

local function tick(dt: number)
	local camera = Workspace.CurrentCamera
	local eye = if camera then camera.CFrame.Position else Vector3.zero
	for player in active do
		if not player.rig.model:IsDescendantOf(Workspace) then
			continue
		end
		local distance = (player.rig.root.Position - eye).Magnitude
		player.debt += dt
		local wait = if distance < NEAR then 0 elseif distance < FAR then MID_STEP else FAR_STEP
		if player.debt >= wait then
			step(player, player.debt)
			player.debt = 0
		end
	end
end

local function play(self: Player, name: string, after: string?, fade: number?)
	if not self.rig.data.anims[name] then
		error(`{self.rig.data.name} has no animation {name}`)
	end
	for piece, joint in self.rig.joints do
		self.from[piece] = joint.motor.Transform
	end
	self.name, self.time, self.queue = name, 0, after
	self.fade = if fade == 0 then 1 else 0
end

local function onMark(self: Player, listener: (mark: string, anim: string) -> ())
	table.insert(self.listeners, listener)
end

local function destroy(self: Player)
	active[self] = nil
	table.clear(self.listeners)
	if next(active) == nil and connection then
		connection:Disconnect()
		connection = nil
	end
end

function AnimPlayer.new(rig: CreatureRig.Rig): Player
	local self: Player = {
		rig = rig,
		name = nil,
		time = 0,
		speed = 1,
		fade = 1,
		from = {},
		queue = nil,
		debt = 0,
		listeners = {},
		play = play,
		onMark = onMark,
		destroy = destroy,
	}
	active[self] = true
	rig.model.Destroying:Once(function()
		self:destroy()
	end)
	if not connection then
		connection = RunService.PreSimulation:Connect(tick)
	end
	return self
end

return AnimPlayer
