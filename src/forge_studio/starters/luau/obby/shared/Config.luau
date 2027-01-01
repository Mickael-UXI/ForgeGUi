--!strict
-- Every number of the obby. Change them here; the scripts only read them.
local Config = {}

export type Trail = { id: string, price: number, from: Color3, to: Color3 }

-- Coins: a checkpoint pays the first time in each run to the goal (restarting does not pay it again),
-- the goal pays each time. A skip costs more than the stage would pay.
Config.STAGE_COINS = 15
Config.WIN_COINS = 100
Config.SKIP_PRICE = 150

-- What the shop sells, in the order of the shop: a trail behind the player, in two colours.
Config.TRAILS = {
	{ id = "Sunset", price = 200, from = Color3.fromRGB(255, 120, 80), to = Color3.fromRGB(255, 196, 40) },
	{ id = "Ocean", price = 600, from = Color3.fromRGB(56, 136, 240), to = Color3.fromRGB(47, 196, 242) },
	{ id = "Lime", price = 1200, from = Color3.fromRGB(63, 207, 98), to = Color3.fromRGB(147, 217, 48) },
	{ id = "Grape", price = 2500, from = Color3.fromRGB(154, 91, 255), to = Color3.fromRGB(217, 91, 255) },
	{ id = "Gold", price = 5000, from = Color3.fromRGB(255, 176, 46), to = Color3.fromRGB(255, 250, 235) },
	{ id = "Rainbow", price = 10000, from = Color3.fromRGB(255, 109, 179), to = Color3.fromRGB(62, 151, 255) },
} :: { Trail }

-- A checkpoint counts when the player stands this close to it, and no sooner than the way to it takes
-- at this speed. Nobody walks faster, so a stage that was teleported through is not counted.
Config.REACH = 10 -- studs across
Config.REACH_HEIGHT = 10
Config.FASTEST_SPEED = 30 -- studs a second

Config.PLACE_ABOVE = 3 -- studs above the mark of a checkpoint where a player is put
Config.SENT_BACK_AFTER = 0.3 -- seconds between two send-backs of a player

-- The turning bar, as each screen judges it: how far above or below, and how far beside its axis.
Config.HIT_HEIGHT = 3
Config.HIT_WIDTH = 1.5
Config.HIT_EVERY = 1 -- seconds between two reports

Config.THINK_EVERY = 0.1 -- seconds between two looks of the server at everybody
Config.BOARD_EVERY = 5
Config.REMOTE_LIMIT = { burst = 5, perSecond = 3 }
Config.HIT_LIMIT = { burst = 3, perSecond = 1 }
Config.STORE_NAME = "Obby_v1"

return Config
