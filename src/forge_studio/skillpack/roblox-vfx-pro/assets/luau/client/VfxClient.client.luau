--!strict
-- Draws what the server announces. Keys 1-5 (or the touch buttons) ask to cast towards the pointer.
-- Any character with the attribute "Aura" (a palette name, set by the server) wears that aura.
local ContextActionService = game:GetService("ContextActionService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local UserInputService = game:GetService("UserInputService")

local folder = ReplicatedStorage:WaitForChild("Vfx")
local Abilities = require(folder:WaitForChild("Abilities")) :: any
local Aura = require(folder:WaitForChild("Aura")) :: any
local CameraFx = require(script.Parent:WaitForChild("CameraFx")) :: any
local remote = ReplicatedStorage:WaitForChild("CastAbility") :: RemoteEvent
local player = Players.LocalPlayer

remote.OnClientEvent:Connect(function(name: string, origin: CFrame, target: Vector3, seed: number)
	local camera = workspace.CurrentCamera
	if camera and (camera.CFrame.Position - target).Magnitude > 260 then
		return -- too far to matter
	end
	Abilities.play(name, {
		origin = origin, target = target,
		shake = function(power: number, seconds: number)
			CameraFx.shake(power, seconds, target)
		end,
		frame = CameraFx.impactFrame,
	}, seed)
end)

local function watchAura(owner: Player)
	local function wear(character: Model)
		local root = character:WaitForChild("HumanoidRootPart", 10) :: BasePart?
		if not root then
			return
		end
		local stop: (() -> ())? = nil
		local function refresh()
			if stop then
				stop()
				stop = nil
			end
			local palette = character:GetAttribute("Aura")
			if type(palette) == "string" then
				stop = Aura.attach(root, palette, tonumber(character:GetAttribute("AuraPower")) or 1)
			end
		end
		character:GetAttributeChangedSignal("Aura"):Connect(refresh)
		refresh()
	end
	owner.CharacterAdded:Connect(wear)
	if owner.Character then
		task.spawn(wear, owner.Character)
	end
end
Players.PlayerAdded:Connect(watchAura)
for _, owner in Players:GetPlayers() do
	watchAura(owner)
end

local function aim(): Vector3?
	local camera, character = workspace.CurrentCamera, player.Character
	if not camera or not character then
		return nil
	end
	local ray: Ray
	if UserInputService.PreferredInput == Enum.PreferredInput.Touch then
		ray = camera:ViewportPointToRay(camera.ViewportSize.X / 2, camera.ViewportSize.Y / 2)
	else
		local mouse = UserInputService:GetMouseLocation()
		ray = camera:ViewportPointToRay(mouse.X, mouse.Y)
	end
	local params = RaycastParams.new()
	params.FilterDescendantsInstances, params.FilterType = { character }, Enum.RaycastFilterType.Exclude
	local result = workspace:Raycast(ray.Origin, ray.Direction * 300, params)
	return if result then result.Position else nil
end

local ORDER = { "meteoro", "arsenal", "corte_vazio", "prisao", "tempestade" }
local KEYS = { Enum.KeyCode.One, Enum.KeyCode.Two, Enum.KeyCode.Three, Enum.KeyCode.Four, Enum.KeyCode.Five }
for index, name in ORDER do
	ContextActionService:BindAction(name, function(_, state)
		if state == Enum.UserInputState.Begin then
			local target = aim()
			if target then
				remote:FireServer(name, target)
			end
		end
		return Enum.ContextActionResult.Sink
	end, true, KEYS[index])
	ContextActionService:SetTitle(name, tostring(index))
end
