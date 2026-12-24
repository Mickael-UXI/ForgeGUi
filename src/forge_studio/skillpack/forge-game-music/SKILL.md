---
name: forge-game-music
description: Makes short looping background tunes with a mood, key and tempo. Use when someone asks for music, a soundtrack, a theme, a battle loop or a menu tune. Do not use for single effects, for songs with a voice, or to imitate a certain song or artist.
license: Part of Forge Studio, see its LICENSE
metadata:
  version: "1.1.0"
  area: sound
---

# Background tunes

There are two ways. `forge_create_music` composes by rules from a mood, a style and a seed. `forge_compose_song` plays exactly the notes that you
write. Take the second when the game needs a theme of its own that people hum.

## Procedure

1. Ask for the place in the game: menu, village, fight, night. From that take mood and tempo.
2. `forge_create_music` with 8 or 16 bars. `style` sets the instruments: `forro`, `orchestral`, `lofi`, `chiptune` and more. Offer two seeds.
3. Keep tunes of one game together: same key, or its neighbours, so that a change between places does not hurt.
4. Put loud and quiet apart: `drums: false` for menus and exploring.
5. For music that follows the game set `stems: true`: calm plays chords and melody, danger fades bass and drums in.
6. A theme of its own: `forge_compose_song`. Write four bars of melody first, sing them in your head, then bass, chords and drums. Repeat the
   melody with a small change instead of writing a new one.
7. Length: 8 bars at 100 beats are about 19 seconds. For places where players stay long take 16 bars.
8. Tell the person to listen once through the loop point.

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
  {"tool": "forge_compose_song", "arguments": {"name": "theme", "tempo": 96, "tracks": [{"name": "melody", "instrument": "flute"}, {"name": "bass", "instrument": "bass"}], "sections": [{"name": "a", "bars": 2, "parts": {"melody": "G4:1 C5 D5 E5 | G5:2 E5:2", "bass": "C2:2 G2 | C2:4"}}]}},
  {"tool": "forge_list_media", "arguments": {"kind": "music"}}
]
```

## Done means

- The file exists; length, tempo and key are in the answer.
- All tunes of the set have related keys.
- You say how it was made, by rules or from your notes, and that you cannot hear it.

## Do not

- Do not imitate a named song, game or artist.
- Do not offer it as a finished album. Say prototype when it is one.
- Do not put a 4-bar loop where players stay ten minutes.

## Examples

**"Battle music."** `battle`, D, 150, 8 bars, seeds 1 and 2.

**"The boss has two phases."** `boss` with `stems`: phase one without drums, phase two with all of them.

**"Music for the whole game."** Four tunes: calm, happy, adventure and battle in C, G, C and G.

**"It gets boring."** Same mood and key, 16 bars, another seed, and a second one without drums to change between them.

## Changes

- 1.1.0: styles, longer forms, stems for changing music, and songs written note by note.
- 1.0.0: first version.
