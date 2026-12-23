--!strict
-- The numbers of every kind of enemy. Lengths are studs, times are seconds.
export type Kind = {
	model: string, -- the name of the template in ServerStorage.Enemies
	health: number,
	speed: number,
	sight: number, -- sees a player from here
	leash: number, -- goes home when it is further from its place than this
	reach: number, -- how far its strike goes
	windUp: number, -- the player sees it coming for so long: the time to get away
	recover: number, -- it stands still after the strike: the time to hit back
	damage: number,
	comesBack: number, -- after it was defeated
}

local kinds: { [string]: Kind } = {
	Boar = {
		model = "Boar",
		health = 60,
		speed = 14,
		sight = 45,
		leash = 80,
		reach = 6,
		windUp = 0.6,
		recover = 1.1,
		damage = 12,
		comesBack = 20,
	},
	Guardian = {
		model = "Guardian",
		health = 900,
		speed = 9,
		sight = 60,
		leash = 70,
		reach = 12,
		windUp = 1.2,
		recover = 1.8,
		damage = 35,
		comesBack = 120,
	},
}

return {
	kinds = kinds,
	thoughtsPerSecond = 8,
	awakeWithin = 160, -- nobody closer than this: it does not think at all
	newPathAfter = 0.8,
	heightMatters = 8, -- a target this much higher or lower cannot be hit
}
