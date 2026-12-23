--!strict
-- One vocabulary of movement for every screen. Durations live here and nowhere else.
local TweenService = game:GetService("TweenService")

local Motion = { reduced = false } -- set to true from a settings toggle: keeps fades, drops movement

local INFO = {
	press = TweenInfo.new(0.07, Enum.EasingStyle.Quad, Enum.EasingDirection.Out),
	release = TweenInfo.new(0.28, Enum.EasingStyle.Back, Enum.EasingDirection.Out),
	hover = TweenInfo.new(0.14, Enum.EasingStyle.Quad, Enum.EasingDirection.Out),
	enter = TweenInfo.new(0.34, Enum.EasingStyle.Back, Enum.EasingDirection.Out),
	exit = TweenInfo.new(0.16, Enum.EasingStyle.Quad, Enum.EasingDirection.In),
	fill = TweenInfo.new(0.22, Enum.EasingStyle.Quad, Enum.EasingDirection.Out),
	ghost = TweenInfo.new(0.5, Enum.EasingStyle.Quad, Enum.EasingDirection.InOut, 0, false, 0.28),
}

function Motion.to(object: Instance, preset: string, goal: { [string]: any }): Tween
	local tween = TweenService:Create(object, (INFO :: any)[preset], goal)
	tween:Play()
	return tween
end

local function scaleOf(object: GuiObject): UIScale
	local scale = object:FindFirstChildOfClass("UIScale")
	if not scale then
		scale = Instance.new("UIScale")
		assert(scale).Parent = object
	end
	return scale :: UIScale
end

function Motion.enter(object: GuiObject)
	local scale = scaleOf(object)
	object.Visible = true
	scale.Scale = if Motion.reduced then 1 else 0.86
	Motion.to(scale, "enter", { Scale = 1 })
end

function Motion.exit(object: GuiObject, done: (() -> ())?)
	local scale = scaleOf(object)
	Motion.to(scale, "exit", { Scale = if Motion.reduced then 1 else 0.9 }).Completed:Once(function()
		object.Visible = false
		if done then
			done()
		end
	end)
end

-- Hover, press and release for anything clickable. Works for mouse, touch and gamepad selection.
function Motion.pressable(button: GuiButton)
	local scale = scaleOf(button)
	local function set(preset: string, value: number)
		Motion.to(scale, preset, { Scale = if Motion.reduced then 1 else value })
	end
	button.MouseEnter:Connect(function()
		set("hover", 1.04)
	end)
	button.MouseLeave:Connect(function()
		set("hover", 1)
	end)
	button.SelectionGained:Connect(function()
		set("hover", 1.04)
	end)
	button.SelectionLost:Connect(function()
		set("hover", 1)
	end)
	button.MouseButton1Down:Connect(function()
		set("press", 0.94)
	end)
	button.MouseButton1Up:Connect(function()
		set("release", 1)
	end)
end

-- Several children one after another. Keep it under ~8 items: a long cascade feels slow.
function Motion.cascade(objects: { GuiObject }, gap: number?)
	for index, object in objects do
		if index > 8 or Motion.reduced then
			break
		end
		local scale = scaleOf(object)
		scale.Scale = 0
		task.delay((index - 1) * (gap or 0.035), function()
			Motion.to(scale, "enter", { Scale = 1 })
		end)
	end
end

function Motion.shake(object: GuiObject, strength: number?)
	if Motion.reduced then
		return
	end
	local home, power = object.Position, strength or 8
	task.spawn(function()
		for step = 5, 1, -1 do
			object.Position = home + UDim2.fromOffset((if step % 2 == 0 then 1 else -1) * power * step / 5, 0)
			task.wait(0.03)
		end
		object.Position = home
	end)
end

-- Numbers climb instead of jumping, which is what makes a reward feel received.
function Motion.count(label: TextLabel, from: number, to: number, format: (number) -> string, seconds: number?)
	local value = Instance.new("NumberValue")
	value.Value = from
	value.Changed:Connect(function(now)
		label.Text = format(math.floor(now + 0.5))
	end)
	local tween = TweenService:Create(value, TweenInfo.new(seconds or 0.6, Enum.EasingStyle.Quint, Enum.EasingDirection.Out), { Value = to })
	tween.Completed:Once(function()
		label.Text = format(to)
		value:Destroy()
	end)
	tween:Play()
end

return Motion
