# Tool profiles

Forge has 89 tools. Many AI clients read the whole list on every message and choose worse from a long one, so a
**profile** decides which tools a client is shown. Nothing is lost: hidden tools can still be found and run.

| Profile | Tools shown | Size of the list | For |
|---|---|---|---|
| `core` | 25 | 43 KB | create, place, colour, check and export simple objects |
| `scene` | 54 | 110 KB | core plus materials, props, block props, terrain, maps, ready games, characters and arranging many objects |
| `modeling` | 43 | 94 KB | core plus mesh editing, modifiers, booleans, UVs and snapshots |
| `game` | 78 | 226 KB | modeling plus textures, baking, characters, creatures, animation, sound, 2D, interfaces, covers and videos |
| `full` | 88 | 241 KB | everything (`forge_call_tool` is left out because nothing is hidden) |

The size is the JSON of names, descriptions and input schemas, measured on 2026-12-31. How many tokens that is
depends on the model. Output schemas, which some clients also send, add about twice as much again.

Agents in Forge Studio need no profile: the app chooses about 25 tools for each request, and they open more themselves
([how](studio.md#how-they-work)).

## Choosing one

```bash
forge connect claude-desktop --profile game
```

- `forge connect` writes `core` for a new connection. Later runs keep the profile the entry already has. An entry from
  before profiles existed has none and keeps showing every tool.
- `forge serve --profile NAME`, `FORGE_TOOL_PROFILE` and `[tools] profile` in `forge.toml` do the same for a server you
  start yourself. There the default is `full`.

## Reaching a hidden tool

An AI that sees only `core` works like this:

1. `forge_recommend_pipeline` turns a goal into an ordered list of tools, or `forge_search_tools` finds one by words.
2. `forge_explain_tool` returns the arguments the tool takes.
3. `forge_call_tool` runs it with exactly the checks a direct call has.

## The trade-off

- A short list costs less context and is easier to choose from, but a hidden tool takes two extra calls.
- Through `forge_call_tool` a client cannot see that the tool behind it deletes something. Tools marked destructive
  therefore also need `confirm=true` there, and `forge_call_tool` itself is marked destructive, so a client that asks before
  destructive tools will ask for every use of it.
- If your client copes well with long lists, or asks too often, use `--profile full`.

A profile is about convenience. It is **not** a permission: a client with a short list can still reach every tool.
There is no `character` profile yet, because there are no rigging tools.
