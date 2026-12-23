"""Runs the Roblox side offline under Lune.   python verify_runtime.py <lune binary>
1. ClipPlayer.sample against the Python source, for every joint and for the weapon in the hand.
2. The server rules, with a fake clock: timings of every configured clip, drawing twice, combo, blocking,
   ammunition, damage once per swing, team rules."""
import json
import math
import os
import subprocess
import sys
import tempfile

import numpy as np

import clips
from rig import JOINTS, angle_axis

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAMPLE = r'''
local fs, serde, luau, roblox = require("@lune/fs"), require("@lune/serde"), require("@lune/luau"), require("@lune/roblox")
local ROOT = "@ROOT@"
local env = { game = { GetService = function() return {} end }, CFrame = roblox.CFrame, Vector3 = roblox.Vector3 }
local player = luau.load(fs.readFile(ROOT .. "/assets/luau/shared/ClipPlayer.luau"), { environment = env })()
local out = {}
for _, file in fs.readDir(ROOT .. "/assets/clips") do
	local clip = luau.load(fs.readFile(ROOT .. "/assets/clips/" .. file))()
	local rows = {}
	for i = 0, 120 do
		local row = {}
		for joint, track in clip.tracks do row[joint] = { player.sample(track, clip.length * i / 120):GetComponents() } end
		table.insert(rows, row)
	end
	out[clip.name] = rows
end
print(serde.encode("json", out))
'''
SERVER = r'''
local fs, luau, roblox = require("@lune/fs"), require("@lune/luau"), require("@lune/roblox")
local ROOT, R = "@ROOT@", roblox :: any
local V3, CF = R.Vector3, R.CFrame
local clock, waiting, sent = 0, {}, {}
local function signal()
	local list = {}
	return { Connect = function(_, f) table.insert(list, f) return {} end, fire = function(...) for _, f in list do f(...) end end }
end
local taskStub = {
	wait = function(t) table.insert(waiting, { at = clock + (t or 1 / 60), thread = coroutine.running() }) return coroutine.yield() end,
	delay = function(t, f, ...) local args = { ... } table.insert(waiting, { at = clock + t, thread = coroutine.create(function() f(table.unpack(args)) end) }) end,
	spawn = function(f, ...) assert(coroutine.resume(coroutine.create(f), ...)) end,
}
local function advance(seconds)
	local finish = clock + seconds
	while true do
		table.sort(waiting, function(a, b) return a.at < b.at end)
		local nextOne = waiting[1]
		if not nextOne or nextOne.at > finish then break end
		table.remove(waiting, 1)
		clock = math.max(clock, nextOne.at)
		assert(coroutine.resume(nextOne.thread))
	end
	clock = finish
end
local world = {}
local function person(name, position, team)
	local humanoid = { Health = 100 }
	function humanoid.TakeDamage(self, n) self.Health = math.max(0, self.Health - n) end
	local character = {}
	local root = { CFrame = CF.new(position), Position = position, IsA = function() return true end, FindFirstAncestorOfClass = function() return character end }
	character.FindFirstChildOfClass = function() return humanoid end
	character.FindFirstChild = function() return root end
	character.GetPivot = function() return root.CFrame end
	local attributes = {}
	local player = { Name = name, Character = character, Team = team, CharacterAdded = signal(), humanoid = humanoid, root = root }
	player.GetAttribute = function(_, k) return attributes[k] end
	player.SetAttribute = function(_, k, v) attributes[k] = v end
	player.GetAttributeChangedSignal = function() return signal() end
	table.insert(world, root)
	return player
end
local a, b, c = person("A", V3.new(0, 3, 0), "red"), person("B", V3.new(0, 3, -4), "blue"), person("C", V3.new(1, 3, -4), "red")
b.root.CFrame = CF.new(b.root.Position) * CF.Angles(0, math.pi, 0) -- B faces A
local remote = { OnServerEvent = signal(), FireAllClients = function(_, player, kind, data) table.insert(sent, { player = player, kind = kind, data = data, at = clock }) end }
local modules = {}
local function load(path) modules[path] = modules[path] or luau.load(fs.readFile(ROOT .. "/assets/" .. path .. ".luau"), { environment = { Vector3 = V3, Color3 = R.Color3, math = math } })() return modules[path] end
local folder = { WaitForChild = function(_, name)
	if name == "Clips" then return { WaitForChild = function(_, clip) return "clips/" .. clip end } end
	return "luau/shared/" .. name
end }
local env = {
	game = { GetService = function(_, name)
		if name == "Players" then return { PlayerAdded = signal(), PlayerRemoving = signal(), GetPlayers = function() return { a, b, c } end,
			GetPlayerFromCharacter = function(_, m) for _, p in { a, b, c } do if p.Character == m then return p end end return nil end } end
		return { WaitForChild = function() return folder end }
	end },
	Instance = { new = function() return remote end }, require = load, task = taskStub, os = { clock = function() return clock end },
	OverlapParams = { new = function() return {} end }, RaycastParams = { new = function() return {} end },
	Enum = { RaycastFilterType = { Exclude = 1 } }, Vector3 = V3, CFrame = CF, typeof = roblox and typeof,
	workspace = {
		GetPartBoundsInBox = function(_, frame, size, params)
			local found = {}
			for _, part in world do
				local p = frame:PointToObjectSpace(part.Position)
				if part.FindFirstAncestorOfClass() ~= params.FilterDescendantsInstances[1] and math.abs(p.X) <= size.X / 2 + 1 and math.abs(p.Y) <= size.Y / 2 + 1 and math.abs(p.Z) <= size.Z / 2 + 0.5 then table.insert(found, part) end
			end
			return found
		end,
		Raycast = function() return { Position = b.root.Position, Instance = b.root } end,
	},
}
env.typeof = function(v) local ok, x = pcall(function() return v.X and v.Magnitude end) return if ok and x then "Vector3" else type(v) end
luau.load(fs.readFile(ROOT .. "/assets/luau/server/WeaponService.server.luau"), { environment = env })()
local passed = 0
local function check(label, ok) if not ok then error("FAILED: " .. label, 0) end passed += 1 print("  ok " .. label) end
local function act(player, action, aim) remote.OnServerEvent.fire(player, action, aim) end
local function clips(player) local n = {} for _, e in sent do if e.kind == "Clip" and e.player == player then table.insert(n, e.data) end end return n end

local Config, Timing = load("luau/shared/WeaponConfig"), load("luau/shared/Timing")
for name, w in Config.weapons do
	local list = { w.draw, w.store, w.idle, w.run, w.block, w.hurt, w.reload }
	for _, n in w.attacks do table.insert(list, n) end
	for _, n in list do
		local clip = load("clips/" .. n)
		local t = Timing.of(clip)
		for _, m in clip.markers do
			if m.name == "Grab" or m.name == "Store" then check(`{name} {n}: free only after {m.name}`, t.lock > m.time) end
		end
	end
	check(`{name}: one damage value per attack`, #w.damage == #w.attacks)
	for _, n in w.attacks do check(`{name} {n}: has a hit marker`, Timing.of(load("clips/" .. n)).hit ~= nil) end
	for _, n in { w.idle, w.run, w.block } do check(`{name} {n}: loops`, load("clips/" .. n).loop) end
end
advance(1)
act(a, "Attack") check("no attack with the weapon stored", #clips(a) == 0)
act(a, "Toggle") advance(0.1) act(a, "Toggle") check("second press while drawing is ignored", #clips(a) == 1)
advance(2) act(a, "Attack") advance(1)
check("one swing hurts once", b.humanoid.Health == 100 - Config.weapons.Katana.damage[1])
check("same team is safe", c.humanoid.Health == 100)
advance(2) sent = {}
act(a, "Attack") advance(0.2) act(a, "Attack") advance(0.6) act(a, "Attack") advance(1.5)
check("early press is kept: combo goes 1, 2, 3", table.concat(clips(a), " ") == "combo_1 combo_2 combo_3")
advance(3) act(b, "Toggle") advance(2) act(b, "Block") advance(0.2)
local before = b.humanoid.Health
act(a, "Attack") advance(1)
check("block from the front reduces damage", math.abs(before - b.humanoid.Health - 14 * (1 - Config.blockReduction)) < 0.01)
b.root.CFrame = CF.new(b.root.Position) advance(2) before = b.humanoid.Health
act(a, "Attack") advance(1) check("block does not protect the back", before - b.humanoid.Health == 14)
act(b, "Unblock") advance(1)
b.SetAttribute(nil, "Weapon", "Pistol") b.CharacterAdded.fire() b.humanoid.Health = 100 advance(0.5)
act(b, "Toggle") advance(2) act(b, "Attack", V3.new(0, 0, 1)) check("cannot shoot backwards", b.GetAttribute(nil, "Ammo") == 12)
act(b, "Attack", V3.new(0 / 0, 0, 0)) advance(0.1) check("NaN aim is refused", b.GetAttribute(nil, "Ammo") == 12)
for _ = 1, 12 do act(b, "Attack", V3.new(0, 0, -1)) advance(0.3) end
check("magazine empties", b.GetAttribute(nil, "Ammo") == 0)
act(b, "Attack", V3.new(0, 0, -1)) advance(2) check("empty trigger reloads", b.GetAttribute(nil, "Ammo") == 12)
print(`server: {passed} checks`)
'''


def run(source):
    with tempfile.NamedTemporaryFile("w", suffix=".luau", delete=False) as f:
        f.write(source.replace("@ROOT@", ROOT))
    r = subprocess.run([sys.argv[1], "run", f.name], capture_output=True, text=True)
    os.unlink(f.name)
    if r.returncode:
        sys.exit(r.stdout + r.stderr)
    return r.stdout


worst = (0, "")
data = json.loads(run(SAMPLE))
for name, rows in data.items():
    clip = clips.CLIPS[name]
    for i, row in enumerate(rows):
        t = clip.length * i / 120
        p = clip.at(t)
        want = dict(p.local)
        if clip.weapon != "none" and clip.attached(t) == "hand":   # hidden before Grab, so it does not matter
            want["Grip"] = p.grip[0]
        for joint, R in want.items():
            got = np.array(row[joint][3:]).reshape(3, 3) if joint in row else np.eye(3)
            worst = max(worst, (math.degrees(angle_axis(got.T @ R)[0]), f"{name} {joint} {t:.3f}s"))
missing = set(clips.CLIPS) - set(data)
print(f"player: {len(data)} clips, largest difference {worst[0]:.1f} degrees ({worst[1]})")
if missing:
    sys.exit(f"not exported: {sorted(missing)}")
if worst[0] > 12:
    sys.exit("too different: export again")
print(run(SERVER), end="")
