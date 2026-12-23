--!strict
-- Design tokens. Screens never write a colour, radius or font by hand: they ask the theme.
export type Corners = { tl: number, tr: number, br: number, bl: number }
export type Theme = {
	ink: Color3, base: Color3, surface: Color3, raised: Color3, line: Color3,
	text: Color3, muted: Color3, onAccent: Color3,
	accent: Color3, accentDeep: Color3, gold: Color3, good: Color3, bad: Color3, energy: Color3,
	display: Font, body: Font, strong: Font,
	corner: (size: number) -> Corners,
	outline: number,      -- dark contour around controls (0 = none)
	bevel: number,        -- height of the darker lip under buttons, in px
	shadow: number,       -- shadow transparency
	uppercase: boolean,
}

local function rgb(hex: string): Color3
	return Color3.fromHex(hex)
end
local function family(name: string, weight: Enum.FontWeight): Font
	return Font.new(`rbxasset://fonts/families/{name}.json`, weight)
end
local function even(radius: (number) -> number): (number) -> Corners
	return function(size)
		local r = radius(size)
		return { tl = r, tr = r, br = r, bl = r }
	end
end

local themes: { [string]: Theme } = {
	-- Combat, RPG, anime. The cut corner (small, big, small, big) is the signature of the whole interface.
	epico = {
		ink = rgb("#0A0D17"), base = rgb("#121728"), surface = rgb("#1B2238"), raised = rgb("#27304D"), line = rgb("#3A4670"),
		text = rgb("#F3F5FF"), muted = rgb("#B0BADC"), onAccent = rgb("#1B0E05"),
		accent = rgb("#FF9A3D"), accentDeep = rgb("#E4512B"), gold = rgb("#FFD166"), good = rgb("#43D9A3"), bad = rgb("#FF4D6A"), energy = rgb("#4CC9FF"),
		display = family("Oswald", Enum.FontWeight.Bold), body = family("Montserrat", Enum.FontWeight.Medium), strong = family("Montserrat", Enum.FontWeight.Bold),
		corner = function(size)
			local big, small = math.clamp(size * 0.24, 6, 26), math.clamp(size * 0.06, 2, 5)
			return { tl = big, tr = small, br = big, bl = small }
		end,
		outline = 0, bevel = 0, shadow = 0.45, uppercase = true,
	},
	-- Simulators and pet games. Thick contour, lip under every control, rounded everything.
	doce = {
		ink = rgb("#2B1A3D"), base = rgb("#FFF6E9"), surface = rgb("#FFFFFF"), raised = rgb("#FFE9CC"), line = rgb("#2B1A3D"),
		text = rgb("#2B1A3D"), muted = rgb("#6A5780"), onAccent = rgb("#FFFFFF"),
		accent = rgb("#13944A"), accentDeep = rgb("#0C7A3D"), gold = rgb("#FFB400"), good = rgb("#28C76F"), bad = rgb("#FF4757"), energy = rgb("#2F9BFF"),
		display = family("FredokaOne", Enum.FontWeight.Regular), body = family("FredokaOne", Enum.FontWeight.Regular), strong = family("FredokaOne", Enum.FontWeight.Regular),
		corner = even(function(size)
			return math.clamp(size * 0.24, 8, 24)
		end),
		outline = 3, bevel = 6, shadow = 0.75, uppercase = false,
	},
	-- Roleplay, social, building. Quiet surfaces, one accent, thin lines.
	limpo = {
		ink = rgb("#0F1115"), base = rgb("#16181D"), surface = rgb("#1F2229"), raised = rgb("#2A2E37"), line = rgb("#363B46"),
		text = rgb("#F5F6F8"), muted = rgb("#B3B9C5"), onAccent = rgb("#08130E"),
		accent = rgb("#7CE0B8"), accentDeep = rgb("#4DBE93"), gold = rgb("#F2C66D"), good = rgb("#7CE0B8"), bad = rgb("#F2777A"), energy = rgb("#7FB4FF"),
		display = family("Montserrat", Enum.FontWeight.Bold), body = family("Montserrat", Enum.FontWeight.Medium), strong = family("Montserrat", Enum.FontWeight.SemiBold),
		corner = even(function(size)
			return math.clamp(size * 0.2, 6, 16)
		end),
		outline = 0, bevel = 0, shadow = 0.6, uppercase = false,
	},
}

-- Rarity is told by colour AND by the number of pips, so it survives colour blindness and small screens.
local Rarity: { [string]: { color: Color3, deep: Color3, pips: number } } = {
	Common = { color = rgb("#A9B4C9"), deep = rgb("#5E6A84"), pips = 1 },
	Uncommon = { color = rgb("#5FD98A"), deep = rgb("#1F8A55"), pips = 2 },
	Rare = { color = rgb("#4DB4FF"), deep = rgb("#1C5FC2"), pips = 3 },
	Epic = { color = rgb("#C07BFF"), deep = rgb("#6A2BC9"), pips = 4 },
	Legendary = { color = rgb("#FFC23D"), deep = rgb("#D9650F"), pips = 5 },
	Mythic = { color = rgb("#FF5C8A"), deep = rgb("#A3123F"), pips = 6 },
}

return { themes = themes, Rarity = Rarity }
