# Changelog

Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versioning: [SemVer](https://semver.org/);
while the version is 0.x the tool contract may still change (breaking changes are listed here).

## [Unreleased]

### Changed
- **Nothing comes out boxy any more.** Creatures, parts, ready props and animals are rounded and soft, the ground of a world no longer
  looks like a checkerboard, and a person's arms and legs are one piece each. A voxel or brick look is made only when you ask for it
  (`look`), and every agent is told so. Animals have toy proportions, and in animations the head, hands and tail follow a moment after
  the body.
- Skill `forge-smooth-forms`: round forms and a clear outline for every model.
- **Long work no longer stops at 40 tool calls.** Agents go on until they are done, also in a fresh request when a conversation became too
  long for the model. One that goes in circles is told so and then stopped. A limit of your own still counts, and **Go on** continues after it.
- **Agents see about 25 tools instead of all of them,** chosen by what the request is about, and open more when they need them. Before,
  the agents of the app never saw the tools for maps, creatures, animation and sound. What a model reads again counts a tenth.
- The Windows files bring the licence texts of the libraries that they are made of.

- **The app moves.** A hammer falls on the anvil when it opens, your message leaves the box, the agents hammer, think and hop beside
  their answers, new words glow and cool down, tabs and areas slide to their place, medals turn, and what an agent makes or moves in the
  3D view grows or goes there before your eyes. Turn it off with Movement in the settings; nothing moves in Low-power mode, or when your
  system asks for less movement.

### Fixed
- **Stopping the server could lose unsaved work, and could hang.** Ctrl+C, a stop signal or a client that went away cut the
  cleanup short: what was made after the last save was gone, and with newer versions of the libraries underneath the process never
  ended. A cancelled render or other long job could also go on in the background. The server finishes its cleanup now before it ends.
- Dragging a service in ForgeInfinity was lost when a resting one came back during the drag. The list waits until you let go.
- **Work that was not saved came back incomplete.** After another project was opened, after the app was closed, or after Blender crashed,
  a project showed its last saved file, and once even an older one. It opens with everything that was made in it now, and says that the
  newest work is not saved yet.
- "Fix this" after a new start of the app forgot the scene of the version before. It is there again when you go back.
- The two 3D views of **Compare** showed only a strip, and cut off what was higher than the other result.
- On a busy computer the words of an answer could arrive without glowing.
- A greeting such as "oi" started questions, criteria or a plan. It gets one short answer now, and "Ask first" counts for one wish instead of
  staying on.
- Settings, Limits did not open: its chart was never loaded.
- Moving a knob in the areas for sounds, sprites, screens and covers asked for one trial after the other, and the whole app waited for all of
  them, up to ten seconds. Only the newest one counts now.
- When a conversation could not be saved, for example because the disk is full, the agents counted as working for ever. The app says so now,
  the text stays in the box, and an answer is shown even when it could not be saved.
- What you wrote while a message was still on its way (with a large file, for example) was thrown away, and Enter did nothing.
- Two quick clicks opened an area twice.
- **Settings got lost.** Each change sent all settings back as the page knew them, so of two quick changes, such as two limits one after the
  other, only the last one stayed. Only what is new is sent now.
- **Clicks got lost.** When news of the agents or the accounts drew the page anew between pressing a button and letting go, nothing
  happened, for example at the side bar while the app was starting. The button that stands there under the same name gets the click now.
- **Work goes on when the connection breaks off** in the middle of an answer, or when the service is overloaded for a moment. Before, the
  whole request failed. Text that a service sent twice is shown once, and several tool calls at the same time no longer get mixed up
  with services that number them all alike (Gemini).
- One damaged file in the app's folder, for example after a power cut, kept the whole app from opening. It is set aside now.
- A full disk no longer ends the sign-in with Discord, ChatGPT or Roblox, takes only the picture of an answer and not the answer, and
  says so when a file is refused.
- Signing out while the account was being checked signed you in again, and a renewal in the background could bring the ChatGPT account
  back that you had just left.
- Claude Code that was refused once and then got through counted as failed.
- Agents could read only the first 40,000 characters of a file, note, skill or script. They read on now.
- Renaming a note stopped halfway when another file of the vault could not be read.
- One broken link in a folder made the whole folder look empty, or kept it from being chosen.
- **New file in here** marked the folder together with the name, so that the file landed beside the folder as soon as you typed. Only the
  name is marked now. Backslashes in a name work too, and a name that does not work says why.
- A note or script of an old program, not stored as UTF-8, says how to open it here.
- Menus and the model's reasoning could stand outside of the window, and in a small window the side bar could not be opened.

### Added
- **Ready games.** `forge_create_game_starter`, and **Start a game** in the 3D studio, write a whole Roblox game: the map, progress that is
  saved, a shop, boards of the best and screens for phones, as a Rojo project and a place file that opens with a double click. There is a
  tycoon (factories, rebirth, money earned while away) and an obby (ten stages, checkpoints, coins, trails, skipping a stage)
  ([how](docs/starters.md)). The prompt improver offers it when a tycoon or an obby is asked for. Both were played in a
  stand-in for Roblox, not yet in Studio.
- **Requests in line.** Write on while the agents work: what you send waits above the message box and begins when they are done, also for
  another conversation. Take one out with a click. When you stop the agents, when one fails or when the app was closed, the line waits
  for your **Go on**, because the next request often builds on the one before.
- **Duel.** Two to four AIs do the same request, each alone and from the same start. Compare the results side by side in 3D and say who
  wins; the conversation goes on with that one. The score is in Journey, with two new medals.
- **The area Roblox.** A free plugin of our own puts maps, scripts, screens and models into the game that is open in Roblox Studio, and
  models, pictures and sounds go to your Roblox account with a key of your own or a sign-in ([how](docs/roblox.md)).
- **Whole maps for Roblox games in one call.** `forge_create_game_map` plans a map for "steal a ..." games (a belt between bases with pedestals),
  simulators (a square and terraces, each of them another land behind a gate), tycoons (a plot for each player with droppers, upgraders and
  a pad for everything one buys), obbies (up to twelve stages over the sky, each with another kind of obstacle, where every jump can be
  done and none can be left out) and arenas (two castles, three lanes with cover and zones to capture, the same for both teams, a crowd that
  watches, and a lobby behind glass). Eleven themes, each with its own ground, plants, gates and landmark. Every way is wide enough and leads
  somewhere, no place is bare, and parts carry names, tags and attributes for scripts. It comes as a scene, as a model and as a place that
  Roblox Studio opens, and the Roblox page puts it into the game that is open. The 3D studio offers them by hand too, under Create.
- **Slop maps.** A sixth kind of game, a run (`lane`): one long way through a land after another (meadow, blossom, desert, jade, canyon,
  neon) with a checkered floor, cliffs with grass hanging over, flags, striped posts, stepped mountains and a lobby with shops, all of
  studded blocks. `studs` gives the other kinds the same look. Roblox gets plastic parts with studs, and pictures in the app show them.
  Three new themes: blossom, jade and canyon. Skills `forge-slop-lane-maps` and `forge-slop-stud-maps`, and the 3D studio offers the run
  under Create.
- The prompt improver knows kinds of Roblox games: what "steal a ...", simulator, tycoon, obby, arena, RPG, tower defense, horror, town,
  racing, speed run and farm games live from, what the app builds in one step, and what is worth asking. It no longer invents huge maps.
- Skill `forge-game-maps`: from the wish to the map with creatures standing in their places.
- Creatures and characters can be turned when they are made (`rotation_deg`), so that they look at the way in front of them.
- **ForgeInfinity.** An area where the services that you connected take turns: when one reaches its limit or does not answer, the next one
  goes on with the same work, and the conversation shows who took over. You choose the order. It uses one account of your own for each
  service, never several accounts of the same one, and services that cost money by use are off until you switch them on. It is open to
  everybody.
- **Four more services:** OpenCode Zen, OpenCode Go, Z.ai and Hugging Face. Where a service has no list of models, you can write the
  model's name.
- **Ask first,** a fourth way of working: the agent asks a few questions with ready answers, shows a plan and builds after your yes. The
  new skill `forge-ask-first` holds how it does that. An agent can also ask in the other ways of working, except in Persistent.
- **A better prompt improver.** It writes a longer prompt in parts (goal, what one sees, style, behaviour, technical, order, and when it is
  right), asks what only you can know, and goes on until you like it: edit the text, answer, ask for more detail, or say what should change.

## [0.1.0] - 2026-12-23

The first version.

### The app
- `forge studio`: the live 3D scene beside a conversation with Claude, ChatGPT, both, or a team in which one plans, one builds and one
  reviews. Claude plans work through the installed Claude Code, ChatGPT plans through "Sign in with ChatGPT", and both also with API keys
  from the system's password store. Other providers and local models can be connected, free ones too. English and Portuguese.
- Risky edits wait for permission, steps and tokens are limited, and what the agents do can be undone.
- Files in a conversation: choose, drop or paste pictures, videos, sounds, texts, 3D and Roblox files or a whole folder. The agents see
  the pictures and moments of a video, read texts and the scripts inside Roblox files, and take files into the project. A click shows a
  file, its folder, or opens it with its own program ([what is read](docs/studio.md#give-them-files)).
- A meter for how hard the model thinks, a planner with a team that checks its own work, and a mode that goes on until your conditions
  are met. A bad result can be fixed in place, compared and taken back.
- A workshop in pixel art where the agents are seen at work, a code editor, your Obsidian vault as a map, and a journey with a streak and
  goals.
- When a connection fails, the accounts page shows step by step what is in the way. A failed turn can be tried again or given to
  another account. An error report to copy holds no messages, keys, e-mail addresses or names.
- When Blender is missing, the app offers to install it: downloaded from blender.org, compared with the published checksum, and kept in
  Forge's own folder, on 64-bit Windows and Linux.
- Five themes and one of your own colours, a low-power mode for slow computers, and a tour of the app.
- Windows files that need no Python: an installer without administrator rights, a portable folder and a single `forge.exe`. Each one is
  tried on a Windows machine before a release is drafted. They are not signed.

### Making things
- **Models.** Eleven basic shapes, modifiers, booleans, bevels and edits of single faces; `forge_build_model` makes a finished model in one
  call from up to 200 parts and names parts that hang loose, flicker or have raw edges. `forge_import_model` brings in GLB, glTF, FBX,
  OBJ, STL, PLY and `.blend` files.
- **People and animals.** 30 ready looks with faces, hair, clothes and gear that can be mixed, and 12 animals.
- **Creatures and pets.** 17 ready ones with a skeleton and their own motions, or your own from described pieces: in studded blocks, with
  large flat faces, or smooth.
- **Movements.** Ready clips, 27 more for katana, greatsword, pistol, spells and poses, your own keyframes, and a skeleton for a mesh that
  has none. `forge_export_roblox_clips` writes them for R15 characters, with a Luau kit.
- **Worlds.** 22 props, terrain, whole maps (island, forest, village, mountains, canyon), and 107 studded trees, houses and floors for maps
  of six landscapes.
- **Surfaces.** UV maps, PBR and procedural materials, a library shared by all projects, and baking.
- **Sound.** 65 sounds, 13 ambiences, and music in 15 moods and 13 styles with separate tracks and a MIDI file.
- **Interfaces.** Kits of buttons, windows and 50 icons in seven styles, and whole screens from ten templates as a Roblox module and a web
  page. A check measures touch sizes, contrast, cut text and the safe area.
- **Pictures and videos.** Thumbnails, icons and banners; pixel sprites and 12 effect sheets; shots with nine camera moves and nine kinds of
  light, and films with captions, music and sounds. With an OpenAI API key it can also draw pictures with AI, and asks before each one.
- **Checking and export.** 44 rules in five profiles with safe repairs, and GLB, glTF, FBX, OBJ, STL and `.blend` files that are opened
  again to check them.

### Skills
- 50 skills teach the agents how to do a job well. Yours can be added, and an agent can copy the ready code of a skill into the open
  folder, piece by piece as you allow it. It never replaces a file.
- Nine of them make a whole game: plan, reference pictures, and for Roblox scripts, safe remotes, saving, shop, economy, performance and
  enemies, with Luau modules, a small game to start from, and a script that plays an economy for ten hours. The modules are tested in a
  simulation outside of Roblox (`tests/luau`), not in Roblox Studio.
- Larger ones for Roblox: "mega studio" (creatures, maps of blocks, effects, scenes and themed screens), "trailers" (a kit that draws a
  cinematic trailer with sound from one file of settings; it needs Node and FFmpeg), interfaces, models, combat animation and effects.

### Communities
- Sign-in with Discord for apps that are built with a Supabase project ([how](docs/cloud.md)): the app opens only after it, joins the
  Discord server with a role, and works for five days without internet.
- [Marketplace](docs/market.md): offer and take models, sounds, effects, code, skills, prompts, notes, MCP servers and services, with
  licences, comments and reports. The server looks into every file before it is published and refuses keys, programs and files that are
  not what their name says.
- Moderation in the app: reports, waiting and hidden offers, muting and banning with a reason and a length, roles, limits, and a list of
  what was decided.
- Administrators can end old versions of the app: from its next start an older one shows only a page that asks for the update. Every
  version works until somebody decides otherwise ([how, and what it cannot do](docs/market.md#old-versions)).

### For other AIs and for programs
- An MCP server with 87 tools over stdio and local streamable HTTP. `forge connect` adds it to Claude Desktop, Claude Code, Gemini CLI,
  Codex CLI, VS Code, Cursor or Windsurf: it is tested first, the difference is shown, a backup is made, and only Forge's entry changes.
- Tool profiles (`core`, `modeling`, `game`, `scene`, `full`) for models that choose badly from a long list, and tools that find, explain
  and run the hidden ones.
- `forge gateway`: MCP and REST over HTTP for clients that need a URL, on this computer unless you say otherwise, with revocable tokens,
  an OAuth 2.1 login, limits and an audit log.
- `forge schema export`: the tools as function definitions for OpenAI, Gemini, Anthropic and compatible local servers, as OpenAPI 3.1 and
  as plain JSON Schema.
- The `forge` command: `init`, `doctor --fix`, `config`, `tools`, `call`, `serve`, `theme`, `completion`, with a stable `--json` form and
  documented exit codes.
- Blender runs without a window in a process of its own, takes only fixed commands over a channel with a token, and comes back from an
  autosave after a crash. Paths are kept inside the allowed folders, files are never overwritten, and secrets are left out of logs.

### Known limitations
- With Blender, verified on Linux (4.0, 4.2, 4.5, 5.0 and `bpy` 5.3) and, on Windows, with Blender 4.5 by the check of each release. On
  macOS only the parts that do not need Blender are tested. See the [support matrix](docs/SUPPORT_MATRIX.md).
- Nothing was opened in Roblox Studio, Unity or Unreal yet.
- The profiles of the quality check are starting points, not limits of an engine.
- Low-poly and stylised work only; everything is made by rules, not by an AI model for 3D.
- What is planned stands in the [roadmap](docs/ROADMAP.md).
