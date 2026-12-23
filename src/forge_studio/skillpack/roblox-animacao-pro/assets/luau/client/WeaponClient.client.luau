--!strict
-- Mounts weapons on every character and plays what the server announces.
-- F draw / store, click attack, Q (hold) block, R reload, C dodge. Touch buttons appear by themselves.
-- Weapon models go in ReplicatedStorage.Weapons (Katana, Saya, ...), PrimaryPart set, pivot at the grip.
local ContextActionService = game:GetService("ContextActionService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local UserInputService = game:GetService("UserInputService")

local folder = ReplicatedStorage:WaitForChild("Animation")
local ClipPlayer = require(folder:WaitForChild("ClipPlayer")) :: any
local WeaponRig = require(folder:WaitForChild("WeaponRig")) :: any
local Config = require(folder:WaitForChild("WeaponConfig")) :: any
local remote = ReplicatedStorage:WaitForChild("WeaponAction") :: RemoteEvent
local localPlayer = Players.LocalPlayer

type Actor = { character: Model, clips: any, rig: any, weapon: any, moving: boolean, loop: string?, destroy: () -> () }
local actors: { [Player]: Actor } = {}

-- Optional: with the roblox-vfx-pro kit in the game, hits and blocks get sparks and shock waves.
local vfx: any = nil
task.spawn(function()
	local kit = ReplicatedStorage:FindFirstChild("Vfx")
	if kit then
		vfx = {
			Stage = require(kit:WaitForChild("Stage")) :: any,
			Effects = require(kit:WaitForChild("Effects")) :: any,
			Config = require(kit:WaitForChild("VfxConfig")) :: any,
		}
	end
end)
local function spark(position: Vector3, palette: string, size: number)
	if vfx then
		vfx.Stage.play(1.2, function(stage: any)
			vfx.Effects.impact(stage, 0, position, vfx.Config.palettes[palette], size)
		end)
	end
end

local function clip(name: string): any
	return require(folder:WaitForChild("Clips"):WaitForChild(name)) :: any
end

local function setTrail(rig: any, enabled: boolean)
	if rig then
		for _, item in rig.held:GetDescendants() do
			if item:IsA("Trail") then
				item.Enabled = enabled
			end
		end
	end
end

-- The loop under the actions follows the state: block, run, idle or nothing.
local function refreshLoop(player: Player, actor: Actor)
	local wanted: string? = nil
	if player:GetAttribute("WeaponDrawn") then
		if player:GetAttribute("Blocking") and actor.weapon.block then
			wanted = actor.weapon.block
		elseif actor.moving and actor.weapon.run then
			wanted = actor.weapon.run
		else
			wanted = actor.weapon.idle
		end
	end
	if wanted == actor.loop then
		return
	end
	actor.loop = wanted
	if wanted then
		actor.clips:play(clip(wanted), { base = true, upperBody = true, fadeIn = if wanted == actor.weapon.block then 0.07 else 0.18 })
	else
		actor.clips:stopBase(0.2)
	end
end

local function play(player: Player, name: string)
	local actor = actors[player]
	if not actor then
		return
	end
	local rig, weapon = actor.rig, actor.weapon
	if rig then
		-- An interrupted clip may never reach its Grab or Store marker, so each clip states where it starts.
		rig.setDrawn(name ~= weapon.draw)
	end
	setTrail(rig, false)
	local root = actor.character:FindFirstChild("HumanoidRootPart") :: BasePart?
	actor.clips:play(clip(name), {
		upperBody = actor.moving and name ~= "esquiva", -- keep running while drawing
		onMarker = function(marker: string)
			if marker == "Grab" and rig then
				rig.setDrawn(true)
			elseif marker == "Store" and rig then
				rig.setDrawn(false)
			elseif marker == "Whoosh" then
				setTrail(rig, true)
			elseif marker == "HitEnd" or marker == "Cancel" or marker == "Slide" then
				setTrail(rig, false)
			elseif marker == "DashStart" and player == localPlayer and root then
				local back = -root.CFrame.LookVector * Config.dodgeSpeed
				root.AssemblyLinearVelocity = Vector3.new(back.X, root.AssemblyLinearVelocity.Y, back.Z)
			end
		end,
		onEnd = function()
			setTrail(rig, false)
		end,
	})
end

remote.OnClientEvent:Connect(function(player: Player, kind: string, data: any)
	local actor = actors[player]
	if kind == "Clip" then
		play(player, data)
	elseif kind == "Hit" and actor then
		actor.clips:hitStop(Config.hitStop)
		for _, position in data do
			spark(position + Vector3.new(0, 0.6, 0), "sagrado", 3)
		end
	elseif kind == "Block" then
		if actor then
			actor.clips:play(clip("aparar"), { upperBody = true, fadeIn = 0.02 })
		end
		spark(data + Vector3.new(0, 1, 0), "gelo", 2.4)
	elseif kind == "Shot" and actor and actor.rig then
		spark(data, "fogo", 1.6)
	end
end)

local function bind(player: Player, character: Model)
	local old = actors[player]
	if old then
		old.destroy()
		actors[player] = nil
	end
	local humanoid = character:WaitForChild("Humanoid", 10) :: Humanoid?
	if not humanoid or not character:WaitForChild("RightHand", 10) or humanoid.RigType ~= Enum.HumanoidRigType.R15 then
		warn(`[Animation] {player.Name}: these clips need an R15 character`)
		return
	end
	local name = tostring(player:GetAttribute("Weapon"))
	local weapon: any = Config.weapons[name]
	if not weapon or player.Character ~= character then
		return
	end
	local models = ReplicatedStorage:FindFirstChild("Weapons")
	local template = models and models:FindFirstChild(name)
	local rig: any = nil
	if template then
		local sheath = if weapon.sheath then (models :: Instance):FindFirstChild(weapon.sheath) else nil
		rig = WeaponRig.mount(character, template, sheath, weapon.slot, weapon.trail)
	else
		warn(`[Animation] ReplicatedStorage.Weapons.{name} not found: animating without a weapon`)
	end
	local clips = ClipPlayer.new(character)
	local connections: { RBXScriptConnection } = {}
	local actor: Actor
	actor = {
		character = character, clips = clips, rig = rig, weapon = weapon, moving = false, loop = nil :: string?,
		destroy = function()
			for _, connection in connections do
				connection:Disconnect()
			end
			clips:destroy()
			if rig then
				rig.destroy()
			end
		end,
	}
	actors[player] = actor
	local function refresh()
		refreshLoop(player, actor)
	end
	table.insert(connections, humanoid.Running:Connect(function(speed)
		actor.moving = speed > 1
		refresh()
	end))
	table.insert(connections, player:GetAttributeChangedSignal("WeaponDrawn"):Connect(refresh))
	table.insert(connections, player:GetAttributeChangedSignal("Blocking"):Connect(refresh))
	if player:GetAttribute("WeaponDrawn") and rig then -- joined while someone already had it out
		rig.setDrawn(true)
	end
	refresh()
end

local function watch(player: Player)
	local function start()
		if player.Character then
			task.spawn(bind, player, player.Character)
		end
	end
	player.CharacterAdded:Connect(start)
	player:GetAttributeChangedSignal("Weapon"):Connect(start)
	start()
end
Players.PlayerAdded:Connect(watch)
Players.PlayerRemoving:Connect(function(player)
	local actor = actors[player]
	if actor then
		actor.destroy()
		actors[player] = nil
	end
end)
for _, player in Players:GetPlayers() do
	watch(player)
end

-- ---------------------------------------------------------------- input
-- Direction from the shoulder to whatever is under the pointer (or the screen centre on touch).
local function aimDirection(): Vector3?
	local camera, character = workspace.CurrentCamera, localPlayer.Character
	local root = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
	if not camera or not character or not root then
		return nil
	end
	local spot = if UserInputService.PreferredInput == Enum.PreferredInput.KeyboardAndMouse then UserInputService:GetMouseLocation() else camera.ViewportSize / 2
	local ray = camera:ViewportPointToRay(spot.X, spot.Y)
	local params = RaycastParams.new()
	params.FilterType, params.FilterDescendantsInstances = Enum.RaycastFilterType.Exclude, { character :: Instance }
	local result = workspace:Raycast(ray.Origin, ray.Direction * 500, params)
	local point = if result then result.Position else ray.Origin + ray.Direction * 500
	return (point - (root.Position + Vector3.new(0, 1.5, 0))).Unit
end

local function onAction(action: string, state: Enum.UserInputState): Enum.ContextActionResult
	if action == "Block" then
		remote:FireServer(if state == Enum.UserInputState.Begin then "Block" else "Unblock")
	elseif state == Enum.UserInputState.Begin then
		remote:FireServer(action, if action == "Attack" then aimDirection() else nil)
	end
	return Enum.ContextActionResult.Pass
end

local BINDINGS: { { name: string, title: string, inputs: { any } } } = {
	{ name = "Toggle", title = "Arma", inputs = { Enum.KeyCode.F, Enum.KeyCode.ButtonY } },
	{ name = "Attack", title = "Atacar", inputs = { Enum.UserInputType.MouseButton1, Enum.KeyCode.ButtonR2 } },
	{ name = "Block", title = "Defesa", inputs = { Enum.KeyCode.Q, Enum.KeyCode.ButtonL2 } },
	{ name = "Reload", title = "Recarga", inputs = { Enum.KeyCode.R, Enum.KeyCode.ButtonX } },
	{ name = "Dodge", title = "Esquiva", inputs = { Enum.KeyCode.C, Enum.KeyCode.ButtonB } },
}
for _, binding in BINDINGS do
	ContextActionService:BindAction(binding.name, onAction, true, table.unpack(binding.inputs))
	ContextActionService:SetTitle(binding.name, binding.title)
end
