--!strict
-- The forms that server and client agree on.

-- What is saved for a player. A new field also goes into the template in Main.server.luau. When an old
-- field changes its meaning, add a step for `Saves`.
export type PlayerData = {
	coins: number,
	owned: { [string]: number },
	paidAt: number, -- os.time() up to which the production has been paid
}

-- What the client may see of it.
export type View = {
	coins: number,
	perSecond: number,
	owned: { [string]: number },
}

export type Upgrade = { base: number, growth: number, perSecond: number, most: number }

return {}
