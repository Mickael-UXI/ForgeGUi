# Receitas R6

Cada bloco substitui a tabela `CLIP` de `scripts/build_clip.luau`. São pontos de partida: ajuste amplitude e tempo à personalidade do personagem. O aceno é o padrão do próprio script.

## Índice
Idle · Andar · Correr · Pular · Cair · Aterrissar · Soco

## Idle (loop, 3 s)
```lua
local CLIP: Clip = {
	name = "R6_Idle", loop = true, priority = "Idle",
	keys = {
		{ t = 0.0, ease = { "CubicV2", "InOut" }, joints = { torso = {}, head = {}, rightArm = { rz = 3 }, leftArm = { rz = -3 }, rightLeg = {}, leftLeg = {} } },
		{ t = 1.5, ease = { "CubicV2", "InOut" }, joints = { torso = { y = -0.06, rx = -2 }, head = { rx = 3 }, rightArm = { rz = 6, rx = 3 }, leftArm = { rz = -6, rx = 3 }, rightLeg = { rx = 2, y = 0.06 }, leftLeg = { rx = 2, y = 0.06 } } },
		{ t = 3.0, joints = { torso = {}, head = {}, rightArm = { rz = 3 }, leftArm = { rz = -3 }, rightLeg = {}, leftLeg = {} } },
	},
}
```

## Andar (loop, 0,8 s, natural ≈ 5,7 studs/s)
```lua
local CLIP: Clip = {
	name = "R6_Walk", loop = true, priority = "Movement",
	keys = {
		{ t = 0.0, ease = { "CubicV2", "In" }, marker = { name = "footstep", value = "right" }, joints = { torso = { y = -0.36, ry = 4 }, head = { ry = -4 }, rightArm = { rx = -30 }, leftArm = { rx = 30 }, rightLeg = { rx = 35, ry = -4 }, leftLeg = { rx = -35, ry = -4 } } },
		{ t = 0.2, ease = { "CubicV2", "Out" }, joints = { torso = {}, head = {}, rightArm = {}, leftArm = {}, rightLeg = {}, leftLeg = { y = 0.25 } } },
		{ t = 0.4, ease = { "CubicV2", "In" }, marker = { name = "footstep", value = "left" }, joints = { torso = { y = -0.36, ry = -4 }, head = { ry = 4 }, rightArm = { rx = 30 }, leftArm = { rx = -30 }, rightLeg = { rx = -35, ry = 4 }, leftLeg = { rx = 35, ry = 4 } } },
		{ t = 0.6, ease = { "CubicV2", "Out" }, joints = { torso = {}, head = {}, rightArm = {}, leftArm = {}, rightLeg = { y = 0.25 }, leftLeg = {} } },
		{ t = 0.8, joints = { torso = { y = -0.36, ry = 4 }, head = { ry = -4 }, rightArm = { rx = -30 }, leftArm = { rx = 30 }, rightLeg = { rx = 35, ry = -4 }, leftLeg = { rx = -35, ry = -4 } } },
	},
}
```

## Correr (loop, 0,5 s, natural ≈ 12 studs/s)
```lua
local CLIP: Clip = {
	name = "R6_Run", loop = true, priority = "Movement",
	keys = {
		{ t = 0.000, ease = { "CubicV2", "In" }, marker = { name = "footstep", value = "right" }, joints = { torso = { rx = -14, y = -0.3 }, head = { rx = 10 }, rightArm = { rx = -55, rz = 6 }, leftArm = { rx = 75, rz = -6 }, rightLeg = { rx = 62 }, leftLeg = { rx = -34 } } },
		{ t = 0.125, ease = { "CubicV2", "Out" }, joints = { torso = { rx = -14, y = 0.15 }, head = { rx = 10 }, rightArm = { rx = 10, rz = 8 }, leftArm = { rx = 10, rz = -8 }, rightLeg = { rx = 14 }, leftLeg = { rx = 14, y = 0.4 } } },
		{ t = 0.250, ease = { "CubicV2", "In" }, marker = { name = "footstep", value = "left" }, joints = { torso = { rx = -14, y = -0.3 }, head = { rx = 10 }, rightArm = { rx = 75, rz = 6 }, leftArm = { rx = -55, rz = -6 }, rightLeg = { rx = -34 }, leftLeg = { rx = 62 } } },
		{ t = 0.375, ease = { "CubicV2", "Out" }, joints = { torso = { rx = -14, y = 0.15 }, head = { rx = 10 }, rightArm = { rx = 10, rz = 8 }, leftArm = { rx = 10, rz = -8 }, rightLeg = { rx = 14, y = 0.4 }, leftLeg = { rx = 14 } } },
		{ t = 0.500, joints = { torso = { rx = -14, y = -0.3 }, head = { rx = 10 }, rightArm = { rx = -55, rz = 6 }, leftArm = { rx = 75, rz = -6 }, rightLeg = { rx = 62 }, leftLeg = { rx = -34 } } },
	},
}
```

## Pular (uma vez, segura a última pose)
```lua
local CLIP: Clip = {
	name = "R6_Jump", loop = false, priority = "Movement",
	keys = {
		{ t = 0.00, ease = { "CubicV2", "Out" }, joints = { torso = {}, head = {}, rightArm = {}, leftArm = {}, rightLeg = {}, leftLeg = {} } },
		{ t = 0.08, ease = { "CubicV2", "Out" }, joints = { torso = { rx = -12, y = -0.2 }, head = { rx = 8 }, rightArm = { rx = -40 }, leftArm = { rx = -40 }, rightLeg = { rx = 34 }, leftLeg = { rx = -10 } } },
		{ t = 0.30, joints = { torso = { rx = 5 }, head = { rx = 8 }, rightArm = { rx = 150, rz = 15 }, leftArm = { rx = 150, rz = -15 }, rightLeg = { rx = 20 }, leftLeg = { rx = -20 } } },
	},
}
```

## Cair (loop, 0,6 s)
```lua
local CLIP: Clip = {
	name = "R6_Fall", loop = true, priority = "Movement",
	keys = {
		{ t = 0.0, ease = { "CubicV2", "InOut" }, joints = { torso = { rx = -5 }, rightArm = { rz = 110 }, leftArm = { rz = -110 }, rightLeg = { rx = 20 }, leftLeg = { rx = -10 } } },
		{ t = 0.3, ease = { "CubicV2", "InOut" }, joints = { torso = { rx = -8 }, rightArm = { rz = 130 }, leftArm = { rz = -130 }, rightLeg = { rx = 10 }, leftLeg = { rx = 0 } } },
		{ t = 0.6, joints = { torso = { rx = -5 }, rightArm = { rz = 110 }, leftArm = { rz = -110 }, rightLeg = { rx = 20 }, leftLeg = { rx = -10 } } },
	},
}
```

## Aterrissar (uma vez, tocar no contato real: Humanoid.StateChanged → Landed)
```lua
local CLIP: Clip = {
	name = "R6_Land", loop = false, priority = "Action",
	keys = {
		{ t = 0.00, ease = { "CubicV2", "Out" }, joints = { torso = {}, head = {}, rightArm = { rz = 40 }, leftArm = { rz = -40 }, rightLeg = {}, leftLeg = {} } },
		{ t = 0.07, ease = { "CubicV2", "InOut" }, marker = { name = "land" }, joints = { torso = { rx = -22, y = -0.45 }, head = { rx = -8 }, rightArm = { rx = 25, rz = 30 }, leftArm = { rx = 25, rz = -30 }, rightLeg = { rx = 62, y = 0.2 }, leftLeg = { rx = -18, y = 0.2 } } },
		{ t = 0.40, joints = { torso = {}, head = {}, rightArm = {}, leftArm = {}, rightLeg = {}, leftLeg = {} } },
	},
}
```

## Soco direito (uma vez, parado)
```lua
local CLIP: Clip = {
	name = "R6_Punch_Right", loop = false, priority = "Action2",
	keys = {
		{ t = 0.00, ease = { "CubicV2", "Out" }, joints = { torso = {}, head = {}, rightArm = {}, leftArm = {}, rightLeg = {}, leftLeg = {} } },
		{ t = 0.16, ease = { "CubicV2", "In" }, joints = { torso = { ry = -30 }, head = { ry = 28 }, rightArm = { rx = -35, rz = 20 }, leftArm = { rx = 60, rz = 10 }, rightLeg = { ry = 30 }, leftLeg = { ry = 30 } } },
		{ t = 0.23, ease = { "CubicV2", "Out" }, marker = { name = "hit" }, joints = { torso = { ry = 32, rx = -10 }, head = { ry = -30, rx = 8 }, rightArm = { rx = 100, rz = -8 }, leftArm = { rx = -25, rz = -15 }, rightLeg = { ry = -32, rx = 10 }, leftLeg = { ry = -32, rx = 10 } } },
		{ t = 0.34, ease = { "CubicV2", "InOut" }, joints = { torso = { ry = 28, rx = -8 }, head = { ry = -26, rx = 6 }, rightArm = { rx = 90, rz = -6 }, leftArm = { rx = -20, rz = -12 }, rightLeg = { ry = -28, rx = 8 }, leftLeg = { ry = -28, rx = 8 } } },
		{ t = 0.65, joints = { torso = {}, head = {}, rightArm = {}, leftArm = {}, rightLeg = {}, leftLeg = {} } },
	},
}
```
