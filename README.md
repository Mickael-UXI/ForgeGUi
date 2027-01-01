# Forge Studio

A desktop app where AI agents build your game with you: 3D scenes, animated characters, sounds, music, interfaces, covers and
videos. Connect Claude, ChatGPT or another provider, say what you want, and watch it being built in a live 3D view.

![Forge Studio: a village in the 3D view, and beside it the conversation in which two agents built and reviewed it](docs/images/studio.jpg)

The same 88 tools are also an open-source [Model Context Protocol](https://modelcontextprotocol.io) server, so Claude Code,
Gemini CLI and other AI programs can use them without the app. The tools drive a real headless Blender and report what they
measured: triangle counts, quality findings, file hashes, a re-import check of every GLB, glTF, FBX, OBJ and STL.

> **Status: alpha.** The [support matrix](docs/SUPPORT_MATRIX.md) states what is verified and what is only implemented. The app
> was tested against stand-ins of the AI services, never with real accounts. The pictures show the real app and real results;
> the agents' replies in them were scripted.

[Em português](docs/pt/README.md) | [Install](#install) | [What you can make](#what-you-can-make) | [What is verified](#what-is-verified) |
[Use it from another AI program](#use-it-from-another-ai-program) | [Safety](#safety) | [Develop](#develop)

## What you can make

| | |
|---|---|
| ![A dancing character in the 3D studio](docs/images/animation.jpg) | ![An inventory screen in fantasy style](docs/images/screens.jpg) |
| **Characters and animation.** 30 looks for people, 12 animals, 36 ready-made clips with sword, greatsword and pistol, and your own keyframes. | **Game screens.** Ten templates in seven styles, checked for touch size, contrast and cut text. They come out as a Roblox module and a web page. |
| ![A game cover with a character cut out of the scene](docs/images/covers.jpg) | ![A portal effect](docs/images/effects.jpg) |
| **Covers and icons.** Your characters cut out by themselves, in six sizes, checked at the size of a list. | **Sprites and effects.** Pixel art, and 12 animated effects as sheets for particle systems. |
| ![A tune for an adventure](docs/images/music.jpg) | ![A map of linked notes](docs/images/notes.jpg) |
| **Sounds and music.** 65 sounds, 13 ambiences, and tunes in 15 moods with separate tracks and a MIDI file. | **Notes.** Your Obsidian vault as a map. The agents can read it and write in it, if you let them. |
| ![The agents at work in their workshop](docs/images/workshop.jpg) | ![The start of the app](docs/images/start.jpg) |
| **A team of agents.** One plans, one builds, one reviews. Watch them in the workshop. | **One message box.** Choose who answers, how they work and how hard they think. |

**Into Roblox.** Maps, scripts, screens and models go into the game that is open in Roblox Studio through a free plugin, and uploads to your
own account give you the ids ([how](docs/roblox.md)). Playable maps for six kinds of games, "slop" runs with studs among them, come with parts that scripts can find by name.

**Ready games.** **Start a game** in the 3D studio writes a whole Roblox game to build on: the map, progress that is saved, a shop,
boards of the best and screens for phones ([how](docs/starters.md)). There is a tycoon (factories, rebirth, money while away) and an obby
(stages, checkpoints, coins, trails).

Apps that are built for a community also have a [marketplace](docs/market.md), where people share what they made, and a panel for
moderators.

There are also whole maps (island, forest, village, mountains, canyon), 22 props, models of your own built from up to 200 shaped parts, videos with nine camera moves, a code editor,
and 55 skills that teach the agents how to do a job well, nine of them about making the whole game: plan, code, saving, shop, economy, enemies. The tools make all of it by rules on your
computer, not with an AI model; only **Draw with AI** in the covers area asks OpenAI for a picture, with your own API key.

## Install

You need Python 3.11 or newer and [Blender](https://www.blender.org/download/) 4.2 or newer, which is free.

```bash
git clone https://github.com/Mickael-UXI/ForgeGUi.git
cd ForgeGUi
python -m venv .venv && source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[studio]"
forge studio
```

Then open **Settings, Accounts** and connect one:

- **Claude**: your plan through the installed Claude Code, or an API key
- **ChatGPT**: your plan through "Sign in with ChatGPT", or an API key
- **21 other connections**: free plans such as Groq, Gemini and OpenRouter, services such as DeepSeek and OpenCode, models on your own computer with Ollama or
  LM Studio, or any server that speaks OpenAI's format

The app speaks English and Portuguese. [The guide of the app](docs/studio.md) explains accounts, teams, limits and what to do
when something does not connect. Notes for each system: [Windows](docs/installation/windows.md),
[macOS](docs/installation/macos.md), [Linux](docs/installation/linux.md). For an app of your own community, with a sign-in through
Discord: [the online part](docs/cloud.md).

On Windows you need none of this: the [releases](https://github.com/Mickael-UXI/ForgeGUi/releases/latest) have an installer and a
portable version ([how a release is made](docs/release.md)).

## What is verified

| | Status |
|---|---|
| Modelling, UV maps, materials, texture baking, 44 quality rules, snapshots and undo | Verified |
| Characters, clips, props and maps, also after a GLB re-import | Verified; not opened in Unity, Unreal or Roblox Studio |
| The ready tycoon: claiming, buying, saving, shop, rebirth and time away | Played in a stand-in for Roblox and built by Rojo; **not verified** in Roblox Studio |
| The ready obby: stages, checkpoints, coins, trails, skipping, boards and saving | Played in a stand-in for Roblox and built by Rojo; **not verified** in Roblox Studio |
| Sounds, music, sprites, effects, screens, covers and videos | Verified as files; how they look and sound is for you to judge |
| Export to GLB, glTF, FBX, OBJ, STL and .blend | Verified (STL needs Blender 4.2 or newer) |
| The app with Claude, ChatGPT and the other providers | Tested against stand-ins; **not verified** with real accounts |
| Sign-in with Discord, marketplace and moderation | Verified against a real database; **not verified** with a real Supabase project and Discord |
| Linux with Blender 4.0, 4.2, 4.5 and 5.0 | Verified (the Ubuntu package of 5.0 has no FBX) |
| Windows with Blender 4.5, the installer and the app's window | Verified on GitHub's machines |
| macOS | Everything without Blender is verified; with Blender **not verified** |
| LODs, export profiles for game engines, 3D models made by AI | Planned ([roadmap](docs/ROADMAP.md)) |

Each row has its tests in the [support matrix](docs/SUPPORT_MATRIX.md).

## Use it from another AI program

```bash
pip install -e .               # or ".[bpy]" with Python 3.11 or 3.13, to do without a Blender program
forge init                     # data folder, Blender, theme; shows the plan first
forge doctor                   # checks everything and starts a real worker
forge clients                  # which AI programs are installed here, and which are connected
forge connect claude-code      # or claude-desktop, gemini-cli, codex-cli, vscode
```

`forge connect` tests the server first, shows the difference, makes a backup and changes only its own entry. Claude Code and
Gemini CLI were tried with the real programs on Linux; the [other clients](docs/clients/README.md) are described one by one.

Then ask, for example: *"Create a red cube and a blue sphere next to it, render a preview, then export the scene as GLB."*
More prompts are in [`examples/`](examples/README.md).

| To | Read |
|---|---|
| Browse the 87 tools | `forge tools list`, `forge tools search "cut a hole"`, or the [reference](docs/tools/README.md) |
| Run a tool without an AI | [The `forge` command](docs/cli.md) |
| Connect over HTTP, with tokens, limits and an audit log | [The gateway](docs/gateway.md) |
| Use the tools with the OpenAI, Gemini or Anthropic API | [Tool definitions](docs/schemas.md) |
| Solve a problem | [Troubleshooting](docs/troubleshooting.md) |

## How it works

```mermaid
flowchart LR
    A[Forge Studio, the app] --> T[Tools: validated input, one kind of answer]
    C[Another AI program] -- MCP: stdio or local HTTP --> T
    T --> V[Services: scene, media, project, render, export]
    V --> J[(SQLite: projects, assets, jobs, audit)]
    V -- length-prefixed JSON-RPC, 127.0.0.1 + token --> W[Blender worker process]
    W --> B[bpy: a fixed set of commands]
    V --> F[(Project files: .blend, media, exports)]
```

The server never imports `bpy`. A separate Blender process (a real `blender --background` or a
Python with the `bpy` module) connects back to it and runs only a fixed set of registered commands,
so a Blender crash or a cancelled render cannot take the MCP session down. See
[`docs/architecture.md`](docs/architecture.md) and the [decision records](docs/decisions/).

## Safety

No tool runs shell commands, arbitrary Python or arbitrary `bpy` code. Every path is validated
against an allow-list (`..`, symlink escapes and UNC/device paths are rejected) and files are never
overwritten unless you pass `overwrite=true` (the default is a new `name_v002.ext`). HTTP binds to
`127.0.0.1` and refuses to listen on other interfaces without an explicit opt-in and a token.

The tools make no outbound network calls. The app talks to the accounts you connect, and asks GitHub
for newer versions unless you turn that off ([what leaves your computer](docs/studio.md#what-leaves-your-computer)).
Details and limits: [`docs/security.md`](docs/security.md), [`SECURITY.md`](SECURITY.md).

## Develop

```bash
pip install -e ".[dev,bpy]"
ruff check . && ruff format --check . && mypy      # lint + strict types
pytest -q                                          # unit, protocol, Blender and e2e tests
pytest -m "not blender"                            # no Blender needed
python scripts/gen_tool_docs.py --check            # generated docs are current
```

Blender-backed tests run once per launcher found on the machine (binary and/or `bpy`) and skip,
with a reason, when none exists. See [`CONTRIBUTING.md`](CONTRIBUTING.md) and
[`docs/writing-a-tool.md`](docs/writing-a-tool.md).

## License

MIT, see [`LICENSE`](LICENSE). Blender is GPL and is only driven through its public Python API in a
separate process. This project copies no code, assets or branding from any proprietary product.
