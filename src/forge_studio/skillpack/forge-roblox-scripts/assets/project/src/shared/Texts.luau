--!strict
-- Every word that a player reads, in one place, so that it can be translated. Never save one of these:
-- records and remotes hold the ids on the left.
return {
	loading = "Loading...",
	coins = "%s coins, +%s a second",
	names = { Basket = "Basket", Garden = "Garden", Workshop = "Workshop" } :: { [string]: string },
	-- Why something was not bought.
	refused = {
		["too expensive"] = "Not enough coins yet",
		["sold out"] = "You have all of them",
		["not loaded"] = "Still loading, one moment",
		["no answer"] = "No answer from the server, try again",
	} :: { [string]: string },
	-- Why somebody cannot play right now; the keys are the problems of `Saves`.
	kicked = {
		locked = "Your progress is still open on another server. Please join again in a minute.",
		broken = "Your progress could not be read. Nothing was changed. Please tell the developers.",
		newer = "This server is older than your progress. Please join another one.",
		offline = "Roblox could not load your progress. Nothing was changed. Please join again later.",
		lost = "You joined another server.",
	} :: { [string]: string },
}
