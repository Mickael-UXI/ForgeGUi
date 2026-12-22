--!strict
-- Script in ServerScriptService. Studio only: plays an unpublished clip on an NPC rig.
local AnimationClipProvider = game:GetService("AnimationClipProvider")
local RunService = game:GetService("RunService")

local RIG_NAME = "Rig"
local CLIP_NAME = "R6_Wave_Right"

if not RunService:IsStudio() then
	return
end

local rig = workspace:WaitForChild(RIG_NAME)
local saves = rig:WaitForChild("AnimSaves")
local clip = saves:WaitForChild(CLIP_NAME) :: KeyframeSequence
local humanoid = rig:WaitForChild("Humanoid") :: Humanoid

local animator = humanoid:FindFirstChildOfClass("Animator")
if not animator then
	animator = Instance.new("Animator")
	animator.Parent = humanoid
end

local animation = Instance.new("Animation")
animation.AnimationId = AnimationClipProvider:RegisterAnimationClip(clip)
local track = (animator :: Animator):LoadAnimation(animation)

track:GetMarkerReachedSignal("footstep"):Connect(function(side: string)
	print("footstep", side)
end)

while true do
	track:Play()
	if track.Looped then
		break
	end
	track.Stopped:Wait()
	task.wait(1)
end
