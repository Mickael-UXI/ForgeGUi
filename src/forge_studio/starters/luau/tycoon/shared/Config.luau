--!strict
-- Every number of the factory. Change them here; the scripts only read them.
local Config = {}

export type Machine = { adds: number?, times: number?, offlineHours: number?, collectsEvery: number? }
export type Upgrade = { id: string, base: number, growth: number, levels: number }

-- The machines, by the "Kind" of the model on the map: `adds` is money per second and `times`
-- multiplies all of it.
Config.MACHINES = {
	Dropper = { adds = 2 },
	Upgrader = { times = 1.5 },
	Vault = { adds = 3, offlineHours = 2 },
	Generator = { adds = 10 },
	Furnace = { adds = 25 },
	Tank = { times = 1.5 },
	Crane = { adds = 60 },
	Radar = { times = 2, collectsEvery = 5 },
} :: { [string]: Machine }
Config.OTHER_MACHINE = { adds = 5 } :: Machine -- for a kind that is not in the list

-- The first machine is free, the second costs this much and each next one `PRICE_GROWTH` times more.
Config.SECOND_PRICE = 50
Config.PRICE_GROWTH = 3

-- Away from the game the factory works at this share of its speed, for these hours at most. A vault
-- adds its own hours.
Config.OFFLINE_SHARE = 0.5
Config.OFFLINE_HOURS = 2

-- Each rebirth starts the factory again. It adds this much to what the factory makes, and the same
-- share to the price of every machine: the numbers grow, but a new factory takes about as long as the
-- last one. A higher price share slows it down; a lower one makes each rebirth faster than the last,
-- which runs away.
Config.REBIRTH_BONUS = 0.5
Config.REBIRTH_PRICE = 0.5

-- What the shop sells, in the order of the shop. Kept through a rebirth.
Config.UPGRADES = {
	{ id = "Boost", base = 500, growth = 4, levels = 10 },
	{ id = "Speed", base = 300, growth = 3, levels = 5 },
	{ id = "AutoCollect", base = 5000, growth = 1, levels = 1 },
} :: { Upgrade }
Config.BOOST_PER_LEVEL = 0.1 -- more money per level
Config.SPEED_PER_LEVEL = 2 -- studs a second more per level
Config.WALK_SPEED = 16
Config.COLLECTS_EVERY = 5 -- seconds, with the upgrade

-- How far beyond the edge of a pad somebody still stands on it, and how high above it.
Config.REACH_MARGIN = 1.2
Config.REACH_HEIGHT = 8

Config.THINK_EVERY = 0.1 -- seconds between two looks of the server at everybody
Config.BOARD_EVERY = 5
Config.REMOTE_LIMIT = { burst = 5, perSecond = 3 }
Config.STORE_NAME = "Factory_v1"

return Config
