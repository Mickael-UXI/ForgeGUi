--!strict
--[[
	The plots of the map and what each one shows. What is not there yet is taken out of the world, so
	that nobody can see it, stand on it or walk into it. The names and tags are those of the map.
]]
local Players = game:GetService("Players")

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Config = require(ReplicatedStorage.Shared.Config)

local Plots = {}

export type Plot = {
	id: number,
	model: Instance,
	owner: Player?,
	machines: { Instance }, -- in the order they are bought
	pads: { Instance },
	claim: Instance?,
	cash: BasePart?,
	screen: TextLabel?, -- of the till
	sign: TextLabel?,
	signWords: string,
	gate: BasePart?,
	prices: { TextLabel }, -- over the pads, in their order
}

export type Words = {
	owned: (player: Player) -> string,
	free: string,
	price: (order: number, kind: string, rebirths: number) -> string,
	claim: string,
}

local function partOf(model: Instance?, name: string): BasePart?
	local found = model and model:FindFirstChild(name)
	return if found and found:IsA("BasePart") then found :: BasePart else nil
end

local function labelOf(model: Instance?): TextLabel?
	local found = model and model:FindFirstChildWhichIsA("TextLabel", true)
	return found :: TextLabel?
end

local function tagged(model: Instance, tag: string): { Instance }
	local found: { Instance } = {}
	for _, child in model:GetChildren() do
		if child:HasTag(tag) then
			table.insert(found, child)
		end
	end
	table.sort(found, function(a: Instance, b: Instance)
		return (a:GetAttribute("Order") :: number? or 0) < (b:GetAttribute("Order") :: number? or 0)
	end)
	return found
end

local function billboard(part: BasePart, words: string, height: number): TextLabel
	local gui = Instance.new("BillboardGui")
	gui.Size = UDim2.fromScale(8, 3)
	gui.StudsOffsetWorldSpace = Vector3.new(0, height, 0)
	gui.MaxDistance = 90
	local text = Instance.new("TextLabel")
	text.Size = UDim2.fromScale(1, 1)
	text.BackgroundTransparency = 1
	text.Font = Enum.Font.FredokaOne
	text.TextColor3 = Color3.fromRGB(255, 255, 255)
	text.TextStrokeColor3 = Color3.fromRGB(30, 20, 60)
	text.TextStrokeTransparency = 0
	text.TextScaled = true
	text.Text = words
	text.Parent = gui
	gui.Parent = part
	return text
end

-- Whether somebody at this position stands on a round or square pad.
local function on(part: BasePart, position: Vector3): boolean
	local reach = part.Size.Z / 2 + Config.REACH_MARGIN
	local offset = position - part.CFrame.Position
	return math.abs(offset.Y) <= Config.REACH_HEIGHT and offset.X * offset.X + offset.Z * offset.Z <= reach * reach
end

function Plots.new(map: Instance, words: Words)
	local folder = map:WaitForChild("Plots")
	local places = map:WaitForChild("Places")
	local plots: { Plot } = {}
	for _, model in folder:GetChildren() do
		if not model:HasTag("Plot") then
			continue
		end
		local id = model:GetAttribute("PlotId") :: number
		local sign = labelOf(model:FindFirstChild("Sign"))
		local till = model:FindFirstChild("Till")
		local cash = model:FindFirstChild("Cash")
		table.insert(plots, {
			id = id,
			model = model,
			owner = nil,
			machines = tagged(model, "Machine"),
			pads = tagged(model, "BuyPad"),
			claim = model:FindFirstChild("Claim"),
			cash = partOf(cash, "Pad"),
			screen = labelOf(till),
			sign = sign,
			signWords = if sign then sign.Text else "",
			gate = partOf(places, "Plot" .. id),
			prices = {},
		})
		local still = model:FindFirstChild("Cargo") -- the screens of the players show moving cargo
		if still then
			still:Destroy()
		end
	end
	table.sort(plots, function(a: Plot, b: Plot)
		return a.id < b.id
	end)

	-- Every plot sells the same machines in the same order.
	local kinds: { string } = {}
	for order, machine in if plots[1] then plots[1].machines else {} do
		kinds[order] = machine:GetAttribute("Kind") :: string
	end

	for _, plot in plots do
		for order, one in plot.pads do
			local part = partOf(one, "Pad")
			if part then
				plot.prices[order] = billboard(part, words.price(order, kinds[order] or "", 0), 3.5)
			end
		end
		local claim = partOf(plot.claim, "Pad")
		if claim then
			billboard(claim, words.claim, 5)
		end
	end

	local byPlayer: { [Player]: Plot } = {}
	local api = { kinds = kinds, all = plots }

	function api.of(player: Player): Plot?
		return byPlayer[player]
	end

	-- Writes what the machines cost for an owner with this many rebirths.
	function api.price(plot: Plot, rebirths: number)
		for order, label in plot.prices do
			label.Text = words.price(order, kinds[order] or "", rebirths)
		end
	end

	-- Machines up to `bought`; the pad of the next one only for an owner; the claim pad only when free.
	function api.show(plot: Plot, bought: number)
		for order, machine in plot.machines do
			machine.Parent = if plot.owner and order <= bought then plot.model else nil
		end
		for order, one in plot.pads do
			one.Parent = if plot.owner and order == bought + 1 then plot.model else nil
		end
		if plot.claim then
			plot.claim.Parent = if plot.owner then nil else plot.model
		end
	end

	-- The first free plot on whose claim pad this position is.
	function api.freeUnder(position: Vector3): Plot?
		for _, plot in plots do
			local part = partOf(plot.claim, "Pad")
			if not plot.owner and part and on(part, position) then
				return plot
			end
		end
		return nil
	end

	function api.claim(plot: Plot, player: Player, bought: number, rebirths: number)
		plot.owner = player
		byPlayer[player] = plot
		if plot.sign then
			plot.sign.Text = words.owned(player)
		end
		api.price(plot, rebirths)
		api.show(plot, bought)
	end

	function api.release(player: Player)
		local plot = byPlayer[player]
		if not plot then
			return
		end
		byPlayer[player] = nil
		plot.owner = nil
		if plot.sign then
			plot.sign.Text = words.free
		end
		if plot.screen then
			plot.screen.Text = ""
		end
		api.price(plot, 0)
		api.show(plot, 0)
	end

	function api.onPad(plot: Plot, order: number, position: Vector3): boolean
		local part = partOf(plot.pads[order], "Pad")
		return part ~= nil and on(part, position)
	end

	function api.onCash(plot: Plot, position: Vector3): boolean
		return plot.cash ~= nil and on(plot.cash, position)
	end

	for _, plot in plots do
		api.show(plot, 0)
		if plot.sign then
			plot.sign.Text = words.free
		end
		if plot.screen then
			plot.screen.Text = ""
		end
	end
	Players.PlayerRemoving:Connect(api.release)
	return api
end

return Plots
