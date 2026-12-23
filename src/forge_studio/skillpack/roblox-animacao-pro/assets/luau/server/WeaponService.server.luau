--!strict
-- Owns the fight: what is drawn, when the next action is allowed, ammunition, blocking and damage.
-- Clients send an intention ("Attack") and, for guns, a direction. They never say who was hit.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local shared_ = ReplicatedStorage:WaitForChild("Animation")
local Config = require(shared_:WaitForChild("WeaponConfig")) :: any
local Timing = require(shared_:WaitForChild("Timing")) :: any
local clips = shared_:WaitForChild("Clips")

local DODGE = "esquiva"
local remote = Instance.new("RemoteEvent")
remote.Name = "WeaponAction"
remote.Parent = ReplicatedStorage

type State = { drawn: boolean, blocking: boolean, freeAt: number, step: number, last: number, dodgeAt: number, ammo: number, swing: number, queued: boolean }
local states: { [Player]: State } = {}
local timings: { [string]: any } = {}

local function timing(name: string): any
	if not timings[name] then
		timings[name] = Timing.of(require(clips:WaitForChild(name)) :: any)
	end
	return timings[name]
end

local function weaponOf(player: Player): any
	return Config.weapons[player:GetAttribute("Weapon")]
end

local function announce(player: Player, clip: string)
	remote:FireAllClients(player, "Clip", clip)
end

local function setBlocking(player: Player, state: State, value: boolean)
	if state.blocking ~= value then
		state.blocking = value
		player:SetAttribute("Blocking", value)
	end
end

local function reset(player: Player)
	local weapon = weaponOf(player)
	states[player] = { drawn = false, blocking = false, freeAt = 0, step = 0, last = 0, dodgeAt = 0, ammo = weapon and weapon.magazine or 0, swing = 0, queued = false }
	player:SetAttribute("WeaponDrawn", false)
	player:SetAttribute("Blocking", false)
	player:SetAttribute("Ammo", weapon and weapon.magazine or nil)
end

-- ---------------------------------------------------------------- damage
local function alive(character: Model?): (Humanoid?, BasePart?)
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	local root = character and character:FindFirstChild("HumanoidRootPart")
	if humanoid and humanoid.Health > 0 and root and root:IsA("BasePart") then
		return humanoid, root
	end
	return nil, nil
end

local function mayHurt(attacker: Player, victim: Player?): boolean
	if not victim then
		return true -- NPC
	end
	return victim ~= attacker and (Config.friendlyFire or attacker.Team == nil or attacker.Team ~= victim.Team)
end

-- Returns true when the hit counted. `from` is where the blow comes from, for blocking.
local function hurt(attacker: Player, character: Model, amount: number, from: Vector3): boolean
	local humanoid, root = alive(character)
	local victim = Players:GetPlayerFromCharacter(character)
	if not humanoid or not root or not mayHurt(attacker, victim) then
		return false
	end
	local state = victim and states[victim]
	if state and state.blocking then
		local toAttacker = (from - root.Position) * Vector3.new(1, 0, 1)
		if toAttacker.Magnitude > 0.1 and root.CFrame.LookVector:Dot(toAttacker.Unit) > math.cos(math.rad(Config.blockArc / 2)) then
			humanoid:TakeDamage(amount * (1 - Config.blockReduction))
			remote:FireAllClients(victim, "Block", root.Position)
			return true
		end
	end
	humanoid:TakeDamage(amount) -- respects ForceField
	if victim and state and state.drawn and humanoid.Health > 0 then
		local weapon = weaponOf(victim)
		if weapon and weapon.hurt then
			announce(victim, weapon.hurt)
		end
	end
	return true
end

local function swing(player: Player, state: State, weapon: any, index: number, clip: any)
	state.swing += 1
	local id, touched = state.swing, {} :: { [Model]: boolean }
	task.wait(clip.hit)
	local finish = os.clock() + math.max(clip.hitEnd - clip.hit, 0.03)
	repeat -- the box is checked during the whole active window, each target once
		local _, root = alive(player.Character)
		if not root or state.swing ~= id or not state.drawn then
			return
		end
		local params = OverlapParams.new()
		params.FilterType, params.FilterDescendantsInstances = Enum.RaycastFilterType.Exclude, { player.Character :: Instance }
		local places = {}
		for _, part in workspace:GetPartBoundsInBox(root.CFrame * CFrame.new(0, 0, -weapon.reach.Z / 2), weapon.reach, params) do
			local model = part:FindFirstAncestorOfClass("Model")
			if model and not touched[model] and model:FindFirstChildOfClass("Humanoid") then
				touched[model] = true
				if hurt(player, model, weapon.damage[index], root.Position) then
					table.insert(places, model:GetPivot().Position)
				end
			end
		end
		if #places > 0 then
			remote:FireAllClients(player, "Hit", places)
		end
		task.wait()
	until os.clock() >= finish
end

local function shoot(player: Player, weapon: any, index: number, aim: Vector3)
	local _, root = alive(player.Character)
	if not root then
		return
	end
	local from = root.Position + Vector3.new(0, 1.5, 0)
	local params = RaycastParams.new()
	params.FilterType, params.FilterDescendantsInstances = Enum.RaycastFilterType.Exclude, { player.Character :: Instance }
	local result = workspace:Raycast(from, aim * weapon.range, params)
	remote:FireAllClients(player, "Shot", result and result.Position or from + aim * weapon.range)
	local model = result and result.Instance:FindFirstAncestorOfClass("Model")
	if result and model and hurt(player, model, weapon.damage[index], from) then
		remote:FireAllClients(player, "Hit", { result.Position })
	end
end

-- ---------------------------------------------------------------- requests
local function direction(value: unknown, root: BasePart): Vector3?
	if typeof(value) ~= "Vector3" or value.X ~= value.X or value.Y ~= value.Y or value.Z ~= value.Z or value.Magnitude < 0.5 or value.Magnitude > 2 then
		return nil
	end
	local aim = value.Unit
	return if aim:Dot(root.CFrame.LookVector) > -0.2 then aim else nil -- nobody shoots behind the back
end

local actions: { [string]: (Player, State, any, BasePart, unknown, number) -> () } = {}

function actions.Toggle(player, state, weapon, _, _, now)
	if now < state.freeAt then
		return
	end
	state.drawn = not state.drawn
	setBlocking(player, state, false)
	local clip = if state.drawn then weapon.draw else weapon.store
	state.freeAt, state.step = now + timing(clip).lock, 0
	player:SetAttribute("WeaponDrawn", state.drawn)
	announce(player, clip)
end

function actions.Attack(player, state, weapon, root, aim, now)
	if not state.drawn or state.blocking then
		return
	end
	local early = state.freeAt - now
	if early > 0 then -- pressed a little too soon: keep one press and use it the moment the character is free
		if early <= Config.inputBuffer and not state.queued then
			state.queued = true
			task.delay(early, function()
				state.queued = false
				local _, body = alive(player.Character)
				if states[player] == state and body then
					actions.Attack(player, state, weapon, body, aim, os.clock())
				end
			end)
		end
		return
	end
	local toward = nil
	if weapon.range then
		toward = direction(aim, root)
		if not toward then
			return
		elseif state.ammo <= 0 then
			actions.Reload(player, state, weapon, root, nil, now)
			return
		end
		state.ammo -= 1
		player:SetAttribute("Ammo", state.ammo)
	end
	state.step = if now - state.freeAt > Config.comboWindow then 1 else state.step % #weapon.attacks + 1
	local name = weapon.attacks[state.step]
	state.freeAt = now + timing(name).lock
	announce(player, name)
	if toward then
		shoot(player, weapon, state.step, toward)
	else
		task.spawn(swing, player, state, weapon, state.step, timing(name))
	end
end

function actions.Reload(player, state, weapon, _, _, now)
	if not state.drawn or not weapon.reload or now < state.freeAt or state.ammo >= weapon.magazine then
		return
	end
	local clip = timing(weapon.reload)
	state.freeAt = now + clip.lock
	announce(player, weapon.reload)
	task.delay(clip.reload or clip.length, function()
		if states[player] == state and state.drawn then -- a new state means a new life
			state.ammo = weapon.magazine
			player:SetAttribute("Ammo", state.ammo)
		end
	end)
end

function actions.Block(player, state, weapon, _, _, now)
	if state.drawn and weapon.block and now >= state.freeAt then
		setBlocking(player, state, true)
	end
end

function actions.Unblock(player, state)
	setBlocking(player, state, false)
end

function actions.Dodge(player, state, _, _, _, now)
	if not state.drawn or now < state.freeAt or now < state.dodgeAt then
		return
	end
	setBlocking(player, state, false)
	state.dodgeAt, state.freeAt = now + Config.dodgeCooldown, now + timing(DODGE).lock
	announce(player, DODGE)
end

remote.OnServerEvent:Connect(function(player: Player, action: unknown, aim: unknown)
	local state, weapon = states[player], weaponOf(player)
	local run = if type(action) == "string" then actions[action] else nil
	local _, root = alive(player.Character)
	local now = os.clock()
	if not state or not weapon or not run or not root then
		return
	end
	if action ~= "Unblock" then -- letting go must always work
		if now - state.last < Config.minInterval then
			return
		end
		state.last = now
	end
	run(player, state, weapon, root, aim, now)
end)

local function onPlayer(player: Player)
	if player:GetAttribute("Weapon") == nil then
		player:SetAttribute("Weapon", "Katana")
	end
	reset(player)
	player.CharacterAdded:Connect(function()
		reset(player)
	end)
	player:GetAttributeChangedSignal("Weapon"):Connect(function()
		reset(player)
	end)
end
Players.PlayerAdded:Connect(onPlayer)
Players.PlayerRemoving:Connect(function(player)
	states[player] = nil
end)
for _, player in Players:GetPlayers() do
	onPlayer(player)
end
