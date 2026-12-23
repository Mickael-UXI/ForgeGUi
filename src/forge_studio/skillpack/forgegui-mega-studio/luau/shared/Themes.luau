--!strict
-- A theme changes the whole interface: colors, line, corners, texture, lettering and ornament. The screens never name a color.
export type Paint = { light: Color3, base: Color3, dark: Color3, rim: { Color3 }, ink: Color3?, flat: { Color3 }? }
export type Theme = {
	title: Font, text: Font, upper: boolean,
	ink: Color3, line: number, textLine: number, -- line widths in design pixels
	corner: number, lip: number, inner: number, shine: boolean, lean: boolean,
	faceTexture: string?, faceFade: number,
	window: { top: Color3, bottom: Color3, rim: Color3, texture: string?, fade: number, shape: string? },
	header: { colors: { Color3 }, rim: { Color3 }, height: number, texture: string?, fade: number, ink: Color3, drop: number },
	row: { fill: Color3, rim: Color3, track: Color3 },
	words: { main: Color3, soft: Color3, good: Color3, warn: Color3 },
	paints: { [string]: Paint },
	decor: string,
}

local HEAVY, BOLD = Enum.FontWeight.Heavy, Enum.FontWeight.Bold
local MONTSERRAT, FREDOKA = "rbxasset://fonts/families/Montserrat.json", "rbxasset://fonts/families/FredokaOne.json"
local LUCKIEST = "rbxasset://fonts/families/LuckiestGuy.json"
local UPRIGHT, ITALIC = Enum.FontStyle.Normal, Enum.FontStyle.Italic

local function hex(value: string): Color3
	return Color3.fromHex(value)
end
local function list(...: string): { Color3 }
	local out = {}
	for _, value in { ... } do
		table.insert(out, hex(value))
	end
	return out
end
-- light on top, base below, dark for the lip; the rim goes from a saturated foot to white
local function paint(light: string, base: string, dark: string, rim: string, flat: { Color3 }?): Paint
	return { light = hex(light), base = hex(base), dark = hex(dark), rim = list(rim, "#ffffff"), flat = flat }
end

local CANDY: { [string]: Paint } = {
	Gold = paint("#ffe65a", "#ff9614", "#aa5f00", "#ffc828"),
	Green = paint("#a6ff5a", "#32cd28", "#147828", "#5aff64"),
	Red = paint("#ff6e7e", "#e1193c", "#8a0f22", "#ff3c5a"),
	Blue = paint("#7ae0ff", "#1690f0", "#0f3fa0", "#3cdcff"),
	Purple = paint("#d08cff", "#8a2be6", "#4a148c", "#c878ff"),
	Pink = paint("#ff9ad6", "#e83aa0", "#8c1660", "#ff6ec4"),
	Orange = paint("#ffc06a", "#f5691e", "#9c3608", "#ffa050"),
	Grey = paint("#b4b4bc", "#6a6a72", "#34343a", "#8c8c94"),
	Rainbow = paint("#ff4646", "#be50ff", "#5a1e8c", "#c878ff", list("#ff4646", "#ffbe28", "#50dc5a", "#3c96ff", "#be50ff")),
}
local function tinted(changes: { [string]: Paint }): { [string]: Paint }
	local out = table.clone(CANDY)
	for key, value in changes do
		out[key] = value
	end
	return out
end
local function plain(face: string, dark: string, ink: string?): Paint
	return { light = hex(face), base = hex(face), dark = hex(dark), rim = list(face, face), ink = if ink then hex(ink) else nil }
end

local Themes: { [string]: Theme } = {
	-- toy bricks: square corners, studs on every face, double line, slanted shine
	Studs = {
		title = Font.new(MONTSERRAT, HEAVY), text = Font.new(MONTSERRAT, HEAVY), upper = false,
		ink = hex("#0a0a0e"), line = 3, textLine = 2.5, corner = 3, lip = 6, inner = 3, shine = true, lean = true, faceTexture = "studs", faceFade = 0.45,
		window = { top = hex("#3a3a4c"), bottom = hex("#2a2a38"), rim = hex("#52526b"), texture = "studs_panel", fade = 0.55 },
		header = { colors = list("#46e6ff", "#466eff", "#a050ff"), rim = list("#78dcff", "#ffffff"), height = 72, texture = "studs", fade = 0.5, ink = hex("#ffffff"), drop = 4 },
		row = { fill = hex("#34435b"), rim = hex("#52526b"), track = hex("#1e2a39") },
		words = { main = hex("#ffffff"), soft = hex("#c8d4ea"), good = hex("#8cff6a"), warn = hex("#ffe05a") },
		paints = CANDY, decor = "none",
	},
	-- winter fair: boards, candy poles, snow on every edge
	Natal = {
		title = Font.new(FREDOKA), text = Font.new(FREDOKA), upper = false,
		ink = hex("#3a0f12"), line = 3.5, textLine = 3, corner = 16, lip = 7, inner = 3, shine = true, lean = true, faceTexture = nil, faceFade = 1,
		window = { top = hex("#e23a2e"), bottom = hex("#a81a1e"), rim = hex("#ff8d2e"), texture = "planks", fade = 0.35 },
		header = { colors = list("#ff9d3c", "#e06a16"), rim = list("#ffc06a", "#ffe9b8"), height = 78, texture = "planks", fade = 0.5, ink = hex("#ffffff"), drop = 4 },
		row = { fill = hex("#8c1519"), rim = hex("#ff8d2e"), track = hex("#4d0b10") },
		words = { main = hex("#ffffff"), soft = hex("#ffe2c4"), good = hex("#b8ff8a"), warn = hex("#ffe05a") },
		paints = tinted({ Green = paint("#7fe05a", "#1f9a3a", "#0d5a26", "#5aff64"), Blue = paint("#8fe6ff", "#2496e8", "#0f4fa0", "#9ae8ff") }), decor = "winter",
	},
	-- haunted night: violet bar, slanted capitals, sickly green and ember orange
	Assombrado = {
		title = Font.new(MONTSERRAT, HEAVY, ITALIC), text = Font.new(MONTSERRAT, HEAVY, ITALIC), upper = true,
		ink = hex("#0b0614"), line = 3.5, textLine = 3, corner = 6, lip = 5, inner = 3, shine = false, lean = true, faceTexture = nil, faceFade = 1,
		window = { top = hex("#34364e"), bottom = hex("#1a1b2c"), rim = hex("#565a7c"), texture = nil, fade = 1 },
		header = { colors = list("#9a3cf0", "#5a12b4"), rim = list("#7a20d8", "#d9a8ff"), height = 62, texture = "studs_panel", fade = 0.6, ink = hex("#ffffff"), drop = 3 },
		row = { fill = hex("#262842"), rim = hex("#565a7c"), track = hex("#12131f") },
		words = { main = hex("#ffffff"), soft = hex("#ffa03c"), good = hex("#6ef03c"), warn = hex("#ff8a1e") },
		paints = tinted({ Green = paint("#c4ff4a", "#2fa81e", "#12500f", "#a8ff5a") }), decor = "haunted",
	},
	-- ink and torn paper: charcoal sheet, paper labels, one burning color
	Tinta = {
		title = Font.new(LUCKIEST), text = Font.new(LUCKIEST), upper = true,
		ink = hex("#0c0a0a"), line = 0, textLine = 2, corner = 8, lip = 0, inner = 0, shine = false, lean = false, faceTexture = nil, faceFade = 1,
		window = { top = hex("#343130"), bottom = hex("#1d1b1b"), rim = hex("#8d8780"), texture = "paper", fade = 0.2, shape = "torn" },
		header = { colors = list("#ff7a14", "#e8140c"), rim = list("#ff7a14", "#e8140c"), height = 72, texture = "paper", fade = 0.3, ink = hex("#ffffff"), drop = 0 },
		row = { fill = hex("#24211f"), rim = hex("#6b655f"), track = hex("#100e0e") },
		words = { main = hex("#ffffff"), soft = hex("#d9cfbd"), good = hex("#2fe88a"), warn = hex("#ff8a1e") },
		paints = { Gold = plain("#f2e4c6", "#a08c68", "#1c1614"), Green = plain("#26a85e", "#0f5a30"), Red = plain("#f0402a", "#8a1408"), Blue = plain("#2f83d6", "#123f74"), Purple = plain("#7d48c8", "#3a1a70"),
			Pink = plain("#e0508c", "#7a1c44"), Orange = plain("#ff7a14", "#9a3a04"), Grey = plain("#4a4542", "#1c1a19"), Rainbow = plain("#ff7a14", "#9a3a04") },
		decor = "ink",
	},
	-- school notebook: cream sheets, one red, no outlines, soft shadow
	Papel = {
		title = Font.new(MONTSERRAT, BOLD), text = Font.new(MONTSERRAT, BOLD), upper = false,
		ink = hex("#c9a57a"), line = 0, textLine = 0, corner = 12, lip = 7, inner = 0, shine = false, lean = false, faceTexture = nil, faceFade = 1,
		window = { top = hex("#f6e6c8"), bottom = hex("#ecd3ab"), rim = hex("#c99a66"), texture = "paper", fade = 0.5 },
		header = { colors = list("#f6e6c8", "#f4e2c1"), rim = list("#e0c194", "#e0c194"), height = 78, texture = nil, fade = 1, ink = hex("#4a2a24"), drop = 0 },
		row = { fill = hex("#fbf0d8"), rim = hex("#dcc096"), track = hex("#d8cdbd") },
		words = { main = hex("#4a2a24"), soft = hex("#8f6d58"), good = hex("#2c8a4a"), warn = hex("#c22a34") },
		paints = { Gold = plain("#f7e7c6", "#c08e58", "#8a2029"), Green = plain("#3faa5a", "#22703a", "#ffffff"), Red = plain("#f0434d", "#a81a28", "#ffffff"), Blue = plain("#4c8fd0", "#2a5c92", "#ffffff"), Purple = plain("#8b68c4", "#573c88", "#ffffff"),
			Pink = plain("#eeb4b8", "#b8767e", "#7a2430"), Orange = plain("#ee8a4a", "#a85420", "#ffffff"), Grey = plain("#cdbfa9", "#94846c", "#4a2a24"), Rainbow = plain("#f0434d", "#a81a28", "#ffffff") },
		decor = "binder",
	},
	-- arena lobby: deep violet glass, cut corners, slanted capitals, one lime call to action
	Arena = {
		title = Font.new(MONTSERRAT, HEAVY, ITALIC), text = Font.new(MONTSERRAT, HEAVY, UPRIGHT), upper = true,
		ink = hex("#0d0824"), line = 0, textLine = 0, corner = 0, lip = 6, inner = 0, shine = true, lean = false, faceTexture = nil, faceFade = 1,
		window = { top = hex("#35297a"), bottom = hex("#1b1446"), rim = hex("#5a46c4"), texture = nil, fade = 1, shape = "chamfer" },
		header = { colors = list("#7650f0", "#5a35d0"), rim = list("#7650f0", "#7650f0"), height = 74, texture = nil, fade = 1, ink = hex("#ffffff"), drop = 0 },
		row = { fill = hex("#2a2064"), rim = hex("#4a3aa0"), track = hex("#120c30") },
		words = { main = hex("#ffffff"), soft = hex("#b9aef0"), good = hex("#b8f53c"), warn = hex("#ffd23c") },
		paints = { Gold = plain("#ffc93a", "#a06a08", "#2a1a00"), Green = plain("#b8f53c", "#5f9a10", "#18220a"), Red = plain("#ff3568", "#980f38", "#ffffff"), Blue = plain("#45a6ff", "#1a5aa8", "#ffffff"), Purple = plain("#7650f0", "#3a2098", "#ffffff"),
			Pink = plain("#ff6fc0", "#a02a74", "#ffffff"), Orange = plain("#ff9a3a", "#a84c08", "#2a1200"), Grey = plain("#f1eefc", "#a49ccc", "#2a2064"), Rainbow = plain("#b8f53c", "#5f9a10", "#18220a") },
		decor = "none",
	},
}

return Themes
