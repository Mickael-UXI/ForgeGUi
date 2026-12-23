--!strict
-- Every image id of the interface, filled after uploading assets/ui. Empty = that layer is skipped and the interface still works.
-- `slice` is the 9-slice margin in pixels, `tile` the size of one repeat in design pixels.
export type Texture = { id: string, slice: number?, tile: number? }
-- Icons travel together, `columns` x `columns` in one picture, so three uploads bring all of them. scripts/pack_icons.py draws the pictures from these lists.
export type Sheet = { id: string, columns: number, cell: number, icons: { string } }

local textures: { [string]: Texture } = {
	studs = { id = "", tile = 44 },
	studs_panel = { id = "", tile = 72 },
	rays = { id = "" },
	glow = { id = "" },
	hex_fill = { id = "" },
	hex_ring = { id = "" },
	hex_glow = { id = "" },
	snow = { id = "" },
	candy = { id = "", tile = 64 },
	planks = { id = "", tile = 220 },
	torn = { id = "", slice = 24 },
	tape = { id = "", slice = 14 },
	chamfer = { id = "", slice = 40 },
	paper = { id = "", tile = 220 },
	garland = { id = "" },
	slant = { id = "" },
	arcs = { id = "" },
	halftone = { id = "" },
	bat = { id = "" },
	spider = { id = "" },
	egg = { id = "" },
	crack = { id = "" },
}

local sheets: { [string]: Sheet } = {
	icons1 = { id = "", columns = 5, cell = 204, icons = {
		"Cash", "Coin", "Gem", "GemRed", "GemGreen", "Gift", "GiftBlue", "GiftGreen", "Crown", "Potion", "PotionGreen", "PotionOrange", "Egg",
		"Chest", "Gear", "Calendar", "Book", "Backpack", "Basket", "Pin", "Star", "StarBlue", "Trophy", "Magnet", "Fire",
	} },
	icons2 = { id = "", columns = 5, cell = 204, icons = { "Clock", "Wheel", "Rebirth", "Lock", "Shield", "Boot", "Clover", "Ticket", "Codes", "Paw" } },
	creatures = { id = "", columns = 4, cell = 256, icons = {
		"Mapinguari", "Onca", "Boitata", "TejuJagua", "BoiBumba", "Raizame", "LoboGuara", "TatuBola", "Arara", "MicoLeao", "BotoRosa", "Tamandua",
	} },
}

-- A picture of its own wins over the sheet: write the id here when one icon was painted apart, for example in ForgeGUI.
local icons: { [string]: string } = {}

local emoji: { [string]: string } = { -- shown while there is no picture
	Cash = "💵", Coin = "🪙", Gem = "💎", GemRed = "♦️", GemGreen = "💚", Gift = "🎁", GiftBlue = "🎁", GiftGreen = "🎁", Crown = "👑", Potion = "🧪", PotionGreen = "🧪", PotionOrange = "🧪",
	Egg = "🥚", Chest = "🧰", Gear = "⚙️", Calendar = "📅", Book = "📘", Backpack = "🎒", Basket = "🧺", Pin = "📍", Star = "⭐", StarBlue = "🌟", Trophy = "🏆", Magnet = "🧲", Fire = "🔥", Clock = "⏰",
	Wheel = "🎡", Rebirth = "🔄", Lock = "🔒", Shield = "🛡️", Boot = "👟", Clover = "🍀", Ticket = "🎟️", Codes = "✅", Paw = "🐾",
	Mapinguari = "👹", Onca = "🐆", Boitata = "🐍", TejuJagua = "🦎", BoiBumba = "🐂", Raizame = "🌳", LoboGuara = "🦊", TatuBola = "🐾", Arara = "🦜", MicoLeao = "🐒", BotoRosa = "🐬", Tamandua = "🐜",
}

local places: { [string]: { sheet: Sheet, column: number, row: number } } = {}
for _, sheet in sheets do
	for i, name in sheet.icons do
		places[name] = { sheet = sheet, column = (i - 1) % sheet.columns, row = (i - 1) // sheet.columns }
	end
end

-- Image, and the part of it that holds the icon (nil = the whole picture). nil when nothing was uploaded yet.
local function icon(name: string): (string?, Vector2?, Vector2?)
	local own, place = icons[name], places[name]
	if own and own ~= "" then
		return own, nil, nil
	elseif place and place.sheet.id ~= "" then
		local cell = place.sheet.cell
		return place.sheet.id, Vector2.new(place.column * cell, place.row * cell), Vector2.new(cell, cell)
	end
	return nil, nil, nil
end

return {
	textures = textures,
	sheets = sheets,
	icons = icons,
	icon = icon,
	emoji = emoji,
	sounds = { Open = "", Hover = "", Press = "", Claim = "" } :: { [string]: string },
}
