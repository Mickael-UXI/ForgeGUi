--!strict
-- Magic circles drawn with Frames and strokes on a SurfaceGui: crisp at any size, any colour, no uploads.
local Config = require(script.Parent.VfxConfig) :: any
local Stage = require(script.Parent.Stage) :: any

local CANVAS = 1000
-- An invented alphabet: strokes on a 4 x 6 grid. Real scripts carry meaning you may not intend.
local GLYPHS: { { { number } } } = {
	{ { 1, 0, 1, 6 }, { 1, 1, 3, 3 }, { 3, 3, 1, 4 } },
	{ { 0, 0, 2, 3 }, { 4, 0, 2, 3 }, { 2, 3, 2, 6 } },
	{ { 2, 0, 0, 3 }, { 0, 3, 2, 6 }, { 2, 6, 4, 3 }, { 4, 3, 2, 0 } },
	{ { 0, 0, 0, 6 }, { 4, 0, 4, 6 }, { 0, 2, 4, 4 } },
	{ { 2, 0, 2, 6 }, { 0, 1, 4, 1 }, { 0, 4, 2, 6 }, { 4, 4, 2, 6 } },
	{ { 0, 6, 2, 0 }, { 2, 0, 4, 6 }, { 1, 3, 3, 3 } },
	{ { 3, 0, 1, 2 }, { 1, 2, 3, 4 }, { 3, 4, 1, 6 } },
	{ { 0, 0, 4, 0 }, { 2, 0, 2, 4 }, { 0, 6, 2, 4 }, { 4, 6, 2, 4 } },
}

export type Circle = { part: Part, pose: (open: number, elapsed: number, fade: number) -> () }
type Drawn = { frame: Frame, spin: number, delay: number, strokes: { UIStroke }, widths: { number }, fills: { Frame } }

local MagicCircle = {}

-- Drawing a circle creates a few hundred objects. Finished circles are kept and reused, so casting the same
-- spell again costs almost nothing.
local POOL_SIZE = 4
local pool: { [string]: { { part: Part, sets: { { Drawn } } } } } = {}

local function draw(gui: SurfaceGui, layers: any, palette: any): { Drawn }
	local drawn = {}
	for index, layer in layers do
		local color = palette[layer.color or "main"]
		local frame = Instance.new("Frame")
		frame.Name = layer.kind
		frame.BackgroundTransparency, frame.BorderSizePixel = 1, 0
		frame.AnchorPoint, frame.Position = Vector2.new(0.5, 0.5), UDim2.fromScale(0.5, 0.5)
		frame.Size, frame.ZIndex = UDim2.fromScale(1, 1), index
		frame.Parent = gui
		local strokes, widths, fills = {}, {}, {}
		local function line(x0: number, y0: number, x1: number, y1: number, width: number, parent: Instance)
			local bar = Instance.new("Frame")
			local dx, dy = x1 - x0, y1 - y0
			bar.AnchorPoint, bar.BorderSizePixel, bar.BackgroundColor3 = Vector2.new(0.5, 0.5), 0, color
			bar.Position = UDim2.fromScale((x0 + x1) / 2, (y0 + y1) / 2)
			bar.Size = UDim2.new(math.sqrt(dx * dx + dy * dy), width, 0, width)
			bar.Rotation = math.deg(math.atan2(dy, dx))
			bar.Parent = parent
			table.insert(fills, bar)
		end
		local function ring(x: number, y: number, diameter: number, width: number)
			local hoop = Instance.new("Frame")
			hoop.BackgroundTransparency, hoop.BorderSizePixel, hoop.AnchorPoint = 1, 0, Vector2.new(0.5, 0.5)
			hoop.Position, hoop.Size = UDim2.fromScale(x, y), UDim2.fromScale(diameter, diameter)
			local corner = Instance.new("UICorner")
			corner.CornerRadius = UDim.new(0.5, 0)
			corner.Parent = hoop
			local stroke = Instance.new("UIStroke")
			stroke.Color, stroke.Thickness = color, width
			stroke.Parent = hoop
			hoop.Parent = frame
			table.insert(strokes, stroke)
			table.insert(widths, width)
		end
		local r, count, width = layer.r / 2, layer.count or 1, layer.width or 4
		local function spot(i: number, radius: number): (number, number)
			local a = math.pi * 2 * i / count - math.pi / 2
			return 0.5 + math.cos(a) * radius, 0.5 + math.sin(a) * radius
		end
		if layer.kind == "ring" then
			ring(0.5, 0.5, layer.r, width)
		elseif layer.kind == "ticks" then
			for i = 0, count - 1 do
				local long = if i % 6 == 0 then 1.9 else 1 -- every sixth is longer: rhythm instead of a comb
				local x0, y0 = spot(i, r)
				local x1, y1 = spot(i, r - layer.size * long / CANVAS)
				line(x0, y0, x1, y1, width, frame)
			end
		elseif layer.kind == "polygon" or layer.kind == "star" then
			for i = 0, count - 1 do
				local x0, y0 = spot(i, r)
				local x1, y1 = spot(i + (layer.step or 1), r)
				line(x0, y0, x1, y1, width, frame)
			end
		elseif layer.kind == "nodes" then
			for i = 0, count - 1 do
				local x, y = spot(i, r)
				ring(x, y, layer.size / CANVAS, width)
			end
		elseif layer.kind == "petals" then
			for i = 0, count - 1 do
				local x, y = spot(i, r / 2)
				ring(x, y, layer.size / CANVAS, width)
			end
		elseif layer.kind == "dash" then
			for i = 0, count - 1 do -- arcs approximated by three short chords
				for k = -1, 1 do
					local span = layer.size / 360 * count
					local x0, y0 = spot(i + (k - 0.5) * span / 3, r)
					local x1, y1 = spot(i + (k + 0.5) * span / 3, r)
					line(x0, y0, x1, y1, width, frame)
				end
			end
		elseif layer.kind == "runes" then
			local h = layer.size / CANVAS
			for i = 0, count - 1 do
				local x, y = spot(i, r)
				local holder = Instance.new("Frame")
				holder.BackgroundTransparency, holder.AnchorPoint = 1, Vector2.new(0.5, 0.5)
				holder.Position, holder.Size, holder.Rotation = UDim2.fromScale(x, y), UDim2.fromScale(h * 0.55, h), 360 * i / count
				holder.Parent = frame
				-- line() needs a square space, so a square box is centred in the holder
				local square = Instance.new("Frame")
				square.BackgroundTransparency, square.AnchorPoint = 1, Vector2.new(0.5, 0.5)
				square.Position, square.Size = UDim2.fromScale(0.5, 0.5), UDim2.fromScale(1 / 0.55, 1)
				square.Parent = holder
				for _, s in GLYPHS[(i * 5 + index) % #GLYPHS + 1] do
					line(0.18 + s[1] * 0.16, 0.05 + s[2] * 0.15, 0.18 + s[3] * 0.16, 0.05 + s[4] * 0.15, math.max(3, layer.size * 0.06), square)
				end
			end
		else
			error(`unknown circle layer {layer.kind}`)
		end
		table.insert(drawn, { frame = frame, spin = layer.spin or 0, delay = layer.delay or 0, strokes = strokes, widths = widths, fills = fills })
	end
	return drawn
end

-- cframe: centre of the circle, UpVector = the side it faces. bothSides for circles standing in the air.
function MagicCircle.new(stage: any, design: string, paletteName: string, cframe: CFrame, diameter: number, bothSides: boolean?): Circle
	local palette, layers = Config.palettes[paletteName], Config.circles[design]
	assert(palette and layers, `unknown circle {design} or palette {paletteName}`)
	local key = `{design}|{paletteName}|{tostring(bothSides == true)}`
	local spare = pool[key] or {}
	pool[key] = spare
	local reused = table.remove(spare)
	local part: Part
	local sets: { { Drawn } } = {}
	if reused then
		part, sets = reused.part, reused.sets
		part.Size, part.CFrame, part.Parent = Vector3.new(diameter, 0.05, diameter), cframe, stage.folder
	else
		part = stage.add("Part", {
		Name = "MagicCircle", Anchored = true, CanCollide = false, CanQuery = false, CanTouch = false, CastShadow = false,
		Transparency = 1, Size = Vector3.new(diameter, 0.05, diameter), CFrame = cframe,
	})
	for _, face in if bothSides then { Enum.NormalId.Top, Enum.NormalId.Bottom } else { Enum.NormalId.Top } do
		local gui = stage.add("SurfaceGui", {
			Face = face, SizingMode = Enum.SurfaceGuiSizingMode.FixedSize, CanvasSize = Vector2.new(CANVAS, CANVAS),
			LightInfluence = 0, Brightness = 2.5, ClipsDescendants = false, ZOffset = 1, ResetOnSpawn = false,
		}, part)
		table.insert(sets, draw(gui, layers, palette))
	end
	end
	stage.onEnd(function()
		if #spare < POOL_SIZE then
			part.Parent = nil
			table.insert(spare, { part = part, sets = sets })
		end
	end)
	local circle: Circle
	circle = {
		part = part,
		-- Pure function of its arguments: open 0..1 (build-up), elapsed seconds (rotation), fade 0..1 (leaving).
		pose = function(open: number, elapsed: number, fade: number)
			for side, drawnLayers in sets do
				for _, layer in drawnLayers do
					local t = math.clamp((open - layer.delay * 0.7) / 0.3, 0, 1)
					local grow = Stage.ease.back(t)
					local scale = (0.35 + 0.65 * grow) * (1 + fade * 0.25)
					layer.frame.Visible = t > 0 and fade < 1
					layer.frame.Size = UDim2.fromScale(scale, scale)
					-- extra turn while opening, then a steady spin; the back face mirrors it
					layer.frame.Rotation = ((1 - Stage.ease.out(t)) * 120 + layer.spin * elapsed) * (if side == 2 then -1 else 1)
					local see = 1 - math.min(t * 2, 1) * (1 - fade)
					for index, stroke in layer.strokes do
						stroke.Transparency = see
						stroke.Thickness = layer.widths[index] * (1 + (1 - t) * 3) * (1 - fade * 0.7)
					end
					for _, fill in layer.fills do
						fill.BackgroundTransparency = see
					end
				end
			end
		end,
	}
	circle.pose(0, 0, 0)
	return circle
end

-- The usual life of a circle: opens, turns, leaves.
function MagicCircle.play(stage: any, design: string, palette: string, cframe: CFrame, diameter: number, start: number, open: number, hold: number, close: number, bothSides: boolean?): Circle
	local circle = MagicCircle.new(stage, design, palette, cframe, diameter, bothSides)
	stage.during(start, open + hold + close, function(_: number, elapsed: number)
		circle.pose(math.min(elapsed / open, 1), elapsed, math.clamp((elapsed - open - hold) / close, 0, 1))
	end)
	return circle
end

return MagicCircle
