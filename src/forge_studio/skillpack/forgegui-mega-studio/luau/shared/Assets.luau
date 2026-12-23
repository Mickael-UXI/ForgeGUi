--!strict
-- Every image id of the interface, filled after uploading assets/ui. Empty = that layer is skipped and the interface still works.
-- `slice` is the 9-slice margin in pixels, `tile` the size of one repeat in design pixels.
export type Texture = { id: string, slice: number?, tile: number? }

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
}

local icons: { [string]: string } = {
	Cash = "", Coin = "", Gem = "", GemRed = "", GemGreen = "", Gift = "", GiftBlue = "", GiftGreen = "", Crown = "", Potion = "", PotionGreen = "", PotionOrange = "",
	Egg = "", Chest = "", Gear = "", Calendar = "", Book = "", Backpack = "", Basket = "", Pin = "", Star = "", StarBlue = "", Trophy = "", Magnet = "", Fire = "", Clock = "",
	Wheel = "", Rebirth = "", Lock = "", Shield = "", Boot = "", Clover = "", Ticket = "", Codes = "", Paw = "",
	Mapinguari = "", Onca = "", Boitata = "", TejuJagua = "", BoiBumba = "", Raizame = "", LoboGuara = "", TatuBola = "", Arara = "",
}

local emoji: { [string]: string } = { -- shown while the icon has no id
	Cash = "💵", Coin = "🪙", Gem = "💎", GemRed = "♦️", GemGreen = "💚", Gift = "🎁", GiftBlue = "🎁", GiftGreen = "🎁", Crown = "👑", Potion = "🧪", PotionGreen = "🧪", PotionOrange = "🧪",
	Egg = "🥚", Chest = "🧰", Gear = "⚙️", Calendar = "📅", Book = "📘", Backpack = "🎒", Basket = "🧺", Pin = "📍", Star = "⭐", StarBlue = "🌟", Trophy = "🏆", Magnet = "🧲", Fire = "🔥", Clock = "⏰",
	Wheel = "🎡", Rebirth = "🔄", Lock = "🔒", Shield = "🛡️", Boot = "👟", Clover = "🍀", Ticket = "🎟️", Codes = "✅", Paw = "🐾",
	Mapinguari = "👹", Onca = "🐆", Boitata = "🐍", TejuJagua = "🦎", BoiBumba = "🐂", Raizame = "🌳", LoboGuara = "🦊", TatuBola = "🐾", Arara = "🦜",
}

return {
	textures = textures,
	icons = icons,
	emoji = emoji,
	sounds = { Open = "", Hover = "", Press = "", Claim = "" } :: { [string]: string },
}
