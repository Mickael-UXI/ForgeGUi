--!strict
-- Light presets. Apply on the client to change the mood of one player, or on the server for everyone.
local Lighting = game:GetService("Lighting")
local TweenService = game:GetService("TweenService")

type Props = { [string]: any }
export type Mood = { Lighting: Props, Atmosphere: Props, Bloom: Props, Color: Props, Rays: Props }

local function hex(value: string): Color3
	return Color3.fromHex(value)
end

local Moods: { [string]: Mood } = {
	-- bright toy look of the creature showcases
	Showcase = {
		Lighting = { ClockTime = 13.4, Brightness = 2.6, Ambient = hex("#7d86b8"), OutdoorAmbient = hex("#9aa6d6"), EnvironmentDiffuseScale = 1, EnvironmentSpecularScale = 0.6, ExposureCompensation = 0.1 },
		Atmosphere = { Density = 0.22, Offset = 0.2, Color = hex("#cfe6ff"), Decay = hex("#7fb2e8"), Glare = 0, Haze = 0.6 },
		Bloom = { Intensity = 0.7, Size = 26, Threshold = 1.6 },
		Color = { Brightness = 0.02, Contrast = 0.1, Saturation = 0.18, TintColor = hex("#ffffff") },
		Rays = { Intensity = 0.04, Spread = 0.6 },
	},
	-- giant beast in a storm: teal fog, silver clouds, warm lanterns as the only hot color
	StormTeal = {
		Lighting = { ClockTime = 5.6, Brightness = 1.1, Ambient = hex("#1b2f36"), OutdoorAmbient = hex("#2a454c"), EnvironmentDiffuseScale = 0.7, EnvironmentSpecularScale = 0.5, ExposureCompensation = -0.15 },
		Atmosphere = { Density = 0.44, Offset = 0.05, Color = hex("#5f7d80"), Decay = hex("#16282d"), Glare = 0, Haze = 2.4 },
		Bloom = { Intensity = 0.9, Size = 34, Threshold = 1.1 },
		Color = { Brightness = -0.02, Contrast = 0.2, Saturation = -0.22, TintColor = hex("#d8f0ec") },
		Rays = { Intensity = 0.02, Spread = 0.9 },
	},
	-- stage for abilities: dark navy, only the effect shines
	EffectNight = {
		Lighting = { ClockTime = 0, Brightness = 0.6, Ambient = hex("#23263f"), OutdoorAmbient = hex("#1d2038"), EnvironmentDiffuseScale = 0.4, EnvironmentSpecularScale = 0.3, ExposureCompensation = 0 },
		Atmosphere = { Density = 0.3, Offset = 0, Color = hex("#1a2146"), Decay = hex("#0a0d20"), Glare = 0, Haze = 1.2 },
		Bloom = { Intensity = 1.3, Size = 40, Threshold = 0.95 },
		Color = { Brightness = 0, Contrast = 0.16, Saturation = 0.22, TintColor = hex("#ffffff") },
		Rays = { Intensity = 0, Spread = 0 },
	},
	-- boss arrival: violet night against red lanterns
	BossNight = {
		Lighting = { ClockTime = 0.4, Brightness = 0.9, Ambient = hex("#2b2350"), OutdoorAmbient = hex("#33296a"), EnvironmentDiffuseScale = 0.5, EnvironmentSpecularScale = 0.6, ExposureCompensation = -0.05 },
		Atmosphere = { Density = 0.36, Offset = 0, Color = hex("#5a4aa8"), Decay = hex("#120c2c"), Glare = 0.2, Haze = 1.9 },
		Bloom = { Intensity = 1.2, Size = 44, Threshold = 1 },
		Color = { Brightness = -0.01, Contrast = 0.24, Saturation = 0.12, TintColor = hex("#efe8ff") },
		Rays = { Intensity = 0.05, Spread = 0.8 },
	},
	-- ipe forest: pink haze, late morning
	Blossom = {
		Lighting = { ClockTime = 10.6, Brightness = 2.5, Ambient = hex("#8d7fb4"), OutdoorAmbient = hex("#b3a2d2"), EnvironmentDiffuseScale = 1, EnvironmentSpecularScale = 0.5, ExposureCompensation = 0.05 },
		Atmosphere = { Density = 0.26, Offset = 0.15, Color = hex("#ffdcf2"), Decay = hex("#c79be0"), Glare = 0.1, Haze = 1.1 },
		Bloom = { Intensity = 0.8, Size = 28, Threshold = 1.5 },
		Color = { Brightness = 0.02, Contrast = 0.1, Saturation = 0.2, TintColor = hex("#fff4fb") },
		Rays = { Intensity = 0.05, Spread = 0.7 },
	},
	-- caatinga: hard sun, dust on the horizon
	Drought = {
		Lighting = { ClockTime = 12.4, Brightness = 3, Ambient = hex("#a08a68"), OutdoorAmbient = hex("#c7ad84"), EnvironmentDiffuseScale = 1, EnvironmentSpecularScale = 0.5, ExposureCompensation = 0.12 },
		Atmosphere = { Density = 0.3, Offset = 0.25, Color = hex("#ffe3b0"), Decay = hex("#e6a45c"), Glare = 0.35, Haze = 1.8 },
		Bloom = { Intensity = 0.7, Size = 26, Threshold = 1.7 },
		Color = { Brightness = 0.02, Contrast = 0.14, Saturation = 0.12, TintColor = hex("#fff3dc") },
		Rays = { Intensity = 0.08, Spread = 0.5 },
	},
	-- pantanal: humid morning, green mist over the river
	Wetland = {
		Lighting = { ClockTime = 8.2, Brightness = 2.1, Ambient = hex("#5f8c86"), OutdoorAmbient = hex("#86b5aa"), EnvironmentDiffuseScale = 1, EnvironmentSpecularScale = 0.5, ExposureCompensation = 0.05 },
		Atmosphere = { Density = 0.34, Offset = 0.1, Color = hex("#c8f2e4"), Decay = hex("#6fb8a8"), Glare = 0.15, Haze = 2 },
		Bloom = { Intensity = 0.8, Size = 30, Threshold = 1.4 },
		Color = { Brightness = 0.01, Contrast = 0.1, Saturation = 0.16, TintColor = hex("#effff8") },
		Rays = { Intensity = 0.07, Spread = 0.9 },
	},
	-- chapada: golden end of the afternoon
	Plateau = {
		Lighting = { ClockTime = 16.9, Brightness = 2.5, Ambient = hex("#8f6f76"), OutdoorAmbient = hex("#c1937f"), EnvironmentDiffuseScale = 1, EnvironmentSpecularScale = 0.5, ExposureCompensation = 0.05 },
		Atmosphere = { Density = 0.28, Offset = 0.2, Color = hex("#ffd0a0"), Decay = hex("#d9705a"), Glare = 0.4, Haze = 1.5 },
		Bloom = { Intensity = 0.9, Size = 30, Threshold = 1.4 },
		Color = { Brightness = 0.02, Contrast = 0.14, Saturation = 0.18, TintColor = hex("#fff0e0") },
		Rays = { Intensity = 0.12, Spread = 0.6 },
	},
	-- night forest: violet dark where only mushrooms and flowers shine
	NightForest = {
		Lighting = { ClockTime = 23.4, Brightness = 1.1, Ambient = hex("#4a3c86"), OutdoorAmbient = hex("#5b4aa0"), EnvironmentDiffuseScale = 1, EnvironmentSpecularScale = 0.5, ExposureCompensation = 0.05 },
		Atmosphere = { Density = 0.34, Offset = 0, Color = hex("#6a55c8"), Decay = hex("#1c1246"), Glare = 0, Haze = 1.8 },
		Bloom = { Intensity = 1.3, Size = 40, Threshold = 0.95 },
		Color = { Brightness = 0.02, Contrast = 0.14, Saturation = 0.2, TintColor = hex("#f0eaff") },
		Rays = { Intensity = 0, Spread = 0 },
	},
	-- inside a domain: violet fog so thick that map and sky disappear
	Domain = {
		Lighting = { ClockTime = 0, Brightness = 1.4, Ambient = hex("#6a3fc0"), OutdoorAmbient = hex("#5a2fb0"), EnvironmentDiffuseScale = 0.3, EnvironmentSpecularScale = 0.2, ExposureCompensation = 0.1 },
		Atmosphere = { Density = 0.92, Offset = 0, Color = hex("#5b1fb8"), Decay = hex("#2c0a66"), Glare = 0, Haze = 10 },
		Bloom = { Intensity = 1.4, Size = 48, Threshold = 0.9 },
		Color = { Brightness = -0.02, Contrast = 0.22, Saturation = 0.1, TintColor = hex("#e2ccff") },
		Rays = { Intensity = 0, Spread = 0 },
	},
}

local CLASSES = { Atmosphere = "Atmosphere", Bloom = "BloomEffect", Color = "ColorCorrectionEffect", Rays = "SunRaysEffect" }

local MoodService = { Presets = Moods }

local function ensure(key: string): Instance
	local name = "Forge" .. key
	local found = Lighting:FindFirstChild(name)
	if found then
		return found
	end
	local made = Instance.new(CLASSES[key]) :: Instance
	made.Name = name
	made.Parent = Lighting
	return made
end

function MoodService.apply(name: string, seconds: number?)
	local mood = Moods[name]
	if not mood then
		error(`unknown mood {name}`)
	end
	local info = TweenInfo.new(seconds or 0, Enum.EasingStyle.Sine, Enum.EasingDirection.InOut)
	local function set(target: Instance, props: Props)
		if (seconds or 0) > 0 then
			TweenService:Create(target, info, props):Play()
		else
			for key, value in props do
				(target :: any)[key] = value
			end
		end
	end
	set(Lighting, mood.Lighting)
	set(ensure("Atmosphere"), mood.Atmosphere)
	set(ensure("Bloom"), mood.Bloom)
	set(ensure("Color"), mood.Color)
	set(ensure("Rays"), mood.Rays)
end

return MoodService
