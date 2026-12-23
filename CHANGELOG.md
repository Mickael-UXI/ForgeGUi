# Changelog

Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versioning: [SemVer](https://semver.org/);
while the version is 0.x the tool contract may still change (breaking changes are listed here).

## [Unreleased]

### Added
- [Marketplace](docs/market.md) for apps with a sign-in: offer and take models, sounds, effects, code, skills, prompts, notes, MCP servers
  and services, with pictures, licences, likes, comments and reports. The server looks into every file before it is published and refuses
  keys, programs and files that are not what their name says.
- Moderation in the app: reports, waiting and hidden offers, muting and banning with a reason and a length, roles, limits, and a list of
  what was decided. If you already set up the online part, run `supabase db push` and `supabase functions deploy forge` again.
- [A guide in Portuguese](docs/pt/README.md).
- Files in a conversation: choose, drop or paste pictures, videos, sounds, texts, 3D and Roblox files or a whole folder. The agents see
  the pictures and moments of a video, read texts and the scripts inside Roblox files, and take files into the project. A click shows
  a file, its folder, or opens it with its own program ([what is read](docs/studio.md#give-them-files)).
- `forge_import_model` brings GLB, glTF, FBX, OBJ, STL, PLY and `.blend` files into the scene, with a height in metres if you want one.
- A skill for files that the user gives: "Attached files".
- Nine skills for making a whole game: plan, reference pictures, and for Roblox scripts, safe remotes, saving, shop, economy, performance
  and enemies. They bring Luau modules that a project can copy, a small game to start from, a script that plays an economy for ten hours,
  one that counts what makes a place slow, and one that turns an imported model into an enemy. All of it is tested in a simulation
  outside of Roblox (`tests/luau`), not in Roblox Studio.
- Models from other providers see the previews too, when they take pictures.
- Sign-in with Discord for apps that are built with a Supabase project ([how](docs/cloud.md)): the app opens only after it,
  shows name and picture, joins the Discord server with a role, and works for five days without internet.
- The accounts page shows each connection step by step and, when it fails, what is in the way: the proxy or address in use,
  which variable or file sets it, a firewall, the internet, a certificate. "Try again" looks once more, and a button asks for
  a one-word test answer. A setting that is in the way can be ignored inside the app alone.
- A turn that failed can be tried again in the conversation, or be given to another connected account by a click.
- An error report to copy, without messages, keys, e-mail addresses or your name, and a notice of newer versions (it asks
  GitHub at each start; Settings, Help and updates turns it off).
- A tour of the app at the first start. It can be skipped and seen again (Settings, Help and updates).
- When Blender is missing, the app offers to install it: it is downloaded from blender.org, compared with the published
  checksum and unpacked into Forge's own folder, on 64-bit Windows and Linux.
- The bar at the left shows the names of the areas when the window has room, and can be folded. The workshops, skills and
  settings have small moving scenes; the characters on the message box walk about and hop while you write.
- A low-power mode for slow computers: no glow, no shadows and fewer pixels in 3D, and nothing moves.
- `forge_build_model`: a finished model in one call from up to 200 parts (box, ball, turned, tube, plate with a thin edge), with
  bevels, mirrored and repeated parts, and findings about parts that hang loose, flicker or have raw edges.
- 27 movements for people with katana, greatsword and pistol, spells and poses, in `forge_animate_character`. The weapon moves
  from the sheath into the hand and back. `forge_export_roblox_clips` writes them for R15 characters in Roblox, with a Luau kit.
- People from 30 ready looks (knight, ninja, pirate, robot and more) with faces, hair, clothes and gear that can be mixed, and
  12 animals with their own shape.
- `forge_create_creature`: 14 ready creatures, guardians and pets with a skeleton, colours and their own motions;
  `forge_build_creature`: your own from described pieces, in blocks or smooth; `forge_create_block_prop`: 83 trees, houses, floors
  and other things of studded blocks for a whole map of six landscapes.
- Two more skills: "Roblox: mega studio" and "Creatures and blocks".
- The quality check no longer uses gigabytes of memory on meshes that repeat one tile over every face.
- Four large skills for Roblox: interfaces, models, combat animation and effects, with ready Luau code, previews and references.
  Four more skills: models from parts, game screens, covers and trailers, and dividing work between several agents.
- An agent can copy the ready code of a skill into the open folder, piece by piece as you allow it. It never replaces a file.

### Changed
- Twelve of the shipped skills teach the newer tools: music in styles and with separate tracks, sounds in rooms, a free camera with
  nine kinds of light, faces and gear, clips for fights.
- The Windows installer is one light page: what is installed, the folder, a shortcut and the terminal command. It installs for
  the current user; `/ALLUSERS` installs for everyone.

### Fixed
- Windows: deleting a conversation also deletes its files when one of them is still open in that moment. They stayed on the disk before.
- A look at a connection that ends after you chose another one says nothing about the new one any more.
- The skills page: names in Portuguese, the missing picture on "Add a file", and long lists of files folded away.
- The packaged app left out the Python scripts that come with skills.
- On screens with a scale other than 100% the 3D view was cut off: only a corner of the scene was seen.
- A broken connection of Claude Code is told in a moment instead of after minutes of silent attempts, and as its cause instead
  of "ECONNREFUSED".
- Warnings no longer cover the message box, stay long enough to be read, and can be closed.
- Films with clips of another frame rate failed or crashed Blender 4.2, 4.5 and 5.0.
- `forge serve` sometimes did not stop when it was told to while Blender was starting.
- Closing the app while it looked for Claude Code could leave one of its two questions to that program running.

## [0.1.0] - 2026-12-22

### Added
- `forge studio`, a desktop app: the live 3D scene beside a conversation with Claude, ChatGPT, both, or a team in which one
  plans, one builds and one reviews. Claude plans work through the installed Claude Code, ChatGPT plans through "Sign in with
  ChatGPT", and both also with API keys from the system's password store. Risky edits wait for permission; steps and tokens
  are limited. English and Portuguese. New `[studio]` extra and configuration section.
- Windows files that need no Python: an installer without administrator rights, a portable folder and a single `forge.exe`.
  Each one is tried on a Windows machine before a release is drafted. They are not signed.
- Characters and animation: people and animals with a skeleton, nine ready-made clips, your own keyframes, a skeleton for a
  mesh that has none, ready-made movements for objects; skeletons and clips are exported to GLB, glTF and FBX.
- Worlds: 22 props, terrain, scattering over a surface, and whole maps (island, forest, village, mountains, canyon).
- Sound without Blender: 65 sounds in eight groups with layers, rooms and takes that differ a little, 13 places to hear in the
  background, music in 15 moods and 13 styles with stems and a MIDI file, and songs written note by note.
- Interfaces: kits of buttons, windows and 50 icons in seven styles with 9-slice borders, and whole screens from ten
  templates. A check measures touch sizes, gaps, contrast, cut text and the safe area. Screens come out as a Roblox module
  and as a web page. In the desktop app every part is changed by clicking on it.
- Pixel-art sprites and 12 effect sheets.
- Covers: thumbnails, game icons and banners from eight templates and six sizes, with renders cut out by themselves. A check
  measures the size and contrast of the words, covered faces and cut edges at the size of a list.
- Videos: shots of the scene with nine camera moves, and films from shots, pictures and titles with captions, music and
  sounds. A check finds captions that are too short to read. Everything is drawn on the processor, so large ones take time.
- In the desktop app, areas for both: drag the parts of a cover, look through the camera, put a trailer together. With an
  OpenAI API key it can also draw pictures with AI, and asks before each one.
- Renders have eight looks (studio, hero, day, sunset, night, horror, neon, scene).
- Files keep the letters of names with accents ("Órbita" becomes "Orbita").
- MCP server (official SDK `mcp>=2.3,<3`) over stdio and local streamable HTTP with optional bearer
  token, DNS-rebinding protection and a refusal to bind non-loopback addresses without opt-in.
- 18 tools: server info, Blender check, project management, asset registry, primitive creation
  (11 types), transform, delete (dry run + backup), scene/asset inspection, render preview,
  export (GLB, glTF, FBX, OBJ, STL, .blend) with re-import verification, job status/list/cancel.
- Headless Blender worker supervisor with two launchers (`blender` binary, `bpy` module), a
  loopback token-authenticated RPC channel, 13 fixed commands, crash recovery from autosave.
- SQLite persistence (WAL, forward-only migrations): projects, assets, exports, jobs, audit log.
- Security: path policy (traversal, symlink, UNC/device rejection, allowed roots), atomic writes,
  versioned file names, secret redaction, configurable limits.
- CLI: `serve`, `doctor`, `install-config` (timestamped backup), `export-config`, `version`.
- `scripts/smoke_test.py`, `scripts/gen_tool_docs.py`, generated `docs/tools/`.
- Documentation, ADRs, support matrix, roadmap, CI workflows.

- Phase 2, 34 more tools (52 in total), all procedural:
  - Undo: `forge_snapshot`, `forge_list_snapshots`, `forge_restore_snapshot`, `forge_undo`; edits that
    rewrite geometry take an automatic snapshot first.
  - Modeling: modifiers (bevel, subdivision, mirror, array, solidify, weld, decimate, triangulate, remesh),
    booleans, bevel, subdivide, face-level mesh edits, cleanup, shading, pivots, apply transforms,
    duplicate, join, separate.
  - UV: generate (smart project, seam unwrap, box, cylinder, sphere), measure, manage maps.
  - Materials: PBR and procedural materials, apply, texture assignment, inspection, resizing, previews,
    a material library shared by all projects.
  - Baking: diffuse, normal, AO, roughness, metallic, emission and curvature maps (Cycles, CPU).
  - Quality control: `forge_inspect_mesh`, `forge_validate_asset` (44 rules, five profiles, safe
    auto-fix), `forge_qc_report` (JSON and Markdown), `forge_validate_scale`; exports record the QC
    report that matches them.
- SQLite migration 2: stored QC reports.

- `forge gateway`: MCP and REST over HTTP for clients that need a URL. Loopback by default; `--expose` with a
  tunnel program, a proxy address or a network address. Revocable tokens stored as digests, Host and Origin
  checks, rate and size limits, an audit log, and a warning in `forge doctor` while it is exposed. `--oauth`
  adds an OAuth 2.1 login for clients that accept no fixed token, approved with a one-time code.

- The `forge` command (alias `forgegui`): status, `init`, `doctor --fix`, `version`, `config`, `tools`,
  `call`, `serve`, `theme` and `completion`, with a stable `--json` envelope, documented exit codes,
  five contrast-checked themes and plain/no-colour/ASCII fallbacks. `forge-studio-mcp` is unchanged.
- `forge connect`, `forge disconnect` and `forge clients`: add Forge to Claude Desktop, Claude Code, Gemini CLI,
  Codex CLI, VS Code, Cursor or Windsurf. The server is tested first, the difference is shown, a backup is made, and
  only Forge's entry changes. More clients can be added by plugins.
- Backups of other programs' files now keep the original's permissions, and symlinked files stay symlinks.
- `forge_open_project` also accepts the project's display name, not only its id or slug.
- Tool profiles (`core`, `modeling`, `game`, `scene`, `full`): `forge connect --profile`, `forge serve --profile`,
  `FORGE_TOOL_PROFILE`. New connections show `core`; everything else keeps showing all tools.
- 6 discovery tools (58 in total): `forge_describe_capabilities`, `forge_search_tools`, `forge_explain_tool`,
  `forge_recommend_pipeline`, `forge_get_workspace_state` and `forge_call_tool`, which runs a tool the profile hides.
- `forge schema export`: the tools as function definitions for OpenAI, Gemini, Anthropic and OpenAI-compatible local
  servers, as OpenAPI 3.1 and as plain JSON Schema.
- New dependencies: `typer`, `rich`, `tomlkit`. New `[cli]` configuration section.

### Known limitations
- With Blender, verified on Linux only (4.0.2, 4.2.0, 4.5.0, Ubuntu's 5.0.1 and `bpy` 5.3.1). On macOS and Windows only
  the parts that do not need Blender are tested. See `docs/SUPPORT_MATRIX.md`.
- Procedural generation only; no AI providers yet.
- QC profiles are heuristic starting points, not engine limits; engine-specific profiles are Phase 3.
- What Phase 2 leaves out is listed in `docs/ROADMAP.md`.

### Fixed
- Five tools (`forge_open_project`, `forge_get_asset`, `forge_inspect_asset`, `forge_get_job_status`,
  `forge_cancel_job`) had no usable example in the reference and in `forge tools show`.
- Exporting to a format whose Blender add-on is missing or incomplete (Ubuntu's Blender 5.0.1 package ships
  FBX without its options) is refused with `UNSUPPORTED_FORMAT` instead of a Python `TypeError`.
- `forge connect codex-cli` keeps CRLF line endings; it used to mix them with LF.
- A server program that cannot be started is named in the error on Windows too.
