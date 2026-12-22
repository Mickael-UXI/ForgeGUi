---
name: forge-game-music
description: Makes short looping background tunes with a mood, key and tempo. Use when someone asks for music, a soundtrack, a theme, a battle loop or a menu tune. Do not use for single effects, for songs with a voice, or to imitate a certain song or artist.
license: MIT
metadata:
  version: "1.0.0"
  area: sound
---

# Background tunes

The tunes are composed by rules from a mood and a seed and played by simple synthesisers. They loop. They suit prototypes and small games.

## Procedure

1. Ask for the place in the game: menu, village, fight, night. From that take mood and tempo.
2. `forge_create_music` with 8 bars. Offer two seeds.
3. Keep tunes of one game together: same key, or its neighbours, so that a change between places does not hurt.
4. Put loud and quiet apart: `drums: false` for menus and exploring.
5. Length: 8 bars at 100 beats are about 19 seconds. For places where players stay long take 16 bars.
6. Tell the person to listen once through the loop point.

## Starting points

| Place | Mood | Tempo | Drums |
|---|---|---|---|
| Menu | calm | 80 | No |
| Village | happy | 105 | Yes |
| Journey | adventure | 115 | Yes |
| Fight | battle | 145 | Yes |
| Cave, night | mystery | 75 | No |
| Farewell | sad | 65 | No |

Keys that lie close: C, G, F. Or D, A, G.

## A run that works

These calls run in this order in a new project. Change names and numbers, keep the order.

```json
[
  {"tool": "forge_create_music", "arguments": {"mood": "calm", "name": "menu", "key": "C", "tempo": 80, "bars": 4, "drums": false, "seed": 1}},
  {"tool": "forge_create_music", "arguments": {"mood": "battle", "name": "fight", "key": "G", "tempo": 150, "bars": 4, "seed": 2}},
  {"tool": "forge_list_media", "arguments": {"kind": "music"}}
]
```

## Done means

- The file exists; length, tempo and key are in the answer.
- All tunes of the set have related keys.
- You say that it is rule-made, and that you cannot hear it.

## Do not

- Do not imitate a named song, game or artist.
- Do not offer it as a finished album. Say prototype when it is one.
- Do not put a 4-bar loop where players stay ten minutes.

## Examples

**"Battle music."** `battle`, D, 150, 8 bars, seeds 1 and 2.

**"Music for the whole game."** Four tunes: calm, happy, adventure and battle in C, G, C and G.

**"It gets boring."** Same mood and key, 16 bars, another seed, and a second one without drums to change between them.

## Changes

- 1.0.0: first version.
