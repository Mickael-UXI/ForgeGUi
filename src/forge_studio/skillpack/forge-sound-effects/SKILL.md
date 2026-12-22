---
name: forge-sound-effects
description: "Makes short sound effects for games and apps from numbers: coins, jumps, hits, lasers, doors, rain. Use when someone asks for a sound, SFX, a click, a pickup noise, or says that a sound is too sharp, too long or too dull. Do not use for music, for voices, or for recordings of real things."
license: MIT
metadata:
  version: "1.0.0"
  area: sound
---

# Sound effects

Every sound here is computed: a wave, an envelope and a few filters. It suits games with a clear, slightly retro sound. It does not make voices or orchestras.

## Procedure

1. Say what the sound has to tell the player: gained, lost, hit, pressed. That decides the direction: up is good, down is bad.
2. Start from the nearest preset with `forge_create_sound`. Try three seeds before you touch settings.
3. Change one or two settings at a time and say what you changed. The table has the usual ones.
4. Make a family: same preset and settings, seeds 1 to 3. A footstep that repeats exactly is noticed at once.
5. Keep the names clear: `coin_1`, `coin_2`.
6. The answer gives length and loudest point. A peak near 1 may be too loud next to the music; lower `volume`.

## What to change

| It should be | Change |
|---|---|
| Softer | `lowpass` 2000, `attack` 0.02 |
| Brighter | `wave: square`, `highpass` 300 |
| Heavier | `pitch` halved, `drive` 0.4 |
| Shorter | `release` halved |
| Older, 8-bit | `crush` 6 |
| Larger room | `echo` 0.4, `echo_time` 0.12 |
| Rising | `slide` 12 |
| Falling | `slide` -12 |

| Event | Length in seconds |
|---|---|
| Click | 0.03 to 0.08 |
| Coin, pickup | 0.2 to 0.4 |
| Hit | 0.1 to 0.25 |
| Explosion | 0.8 to 1.5 |
| Win | 0.8 to 1.5 |

## A run that works

These calls run in this order in a new project. Change names and numbers, keep the order.

```json
[
  {"tool": "forge_create_sound", "arguments": {"preset": "coin", "name": "coin_1", "seed": 1}},
  {"tool": "forge_create_sound", "arguments": {"preset": "coin", "name": "coin_2", "seed": 2}},
  {"tool": "forge_create_sound", "arguments": {"preset": "footstep", "name": "step_grass", "settings": {"lowpass": 1200, "volume": 0.5}}},
  {"tool": "forge_list_media", "arguments": {"kind": "sound"}}
]
```

## Done means

- The file exists; name, length and loudest point come from the tool's answer.
- Sounds that repeat often come in at least three versions.
- You say that you cannot hear them: the person's ear decides.

## Do not

- Do not claim that a sound is good. You see numbers, you do not hear.
- Do not make interface sounds longer than a tenth of a second.
- Do not promise a real recording, a voice or a certain film's sound.

## Examples

**"A coin sound."** `coin`, seeds 1 to 3. Offer one with `echo` 0.2 as another choice.

**"Footsteps on grass."** `footstep`, `lowpass` 1200, `volume` 0.5, four seeds.

**"It hurts my ears."** Lower `lowpass` to 3000 and `volume` to 0.6, keep the rest, give it the same name with `_soft`.

## Changes

- 1.0.0: first version.
