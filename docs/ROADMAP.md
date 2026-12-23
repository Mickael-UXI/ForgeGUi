# Roadmap

Only items that do **not** exist yet. Anything implemented is in [SUPPORT_MATRIX](SUPPORT_MATRIX.md).
None of these appear in the MCP tool list until they work and are tested.

| Theme | Planned |
|---|---|
| Game pipeline | Chains of simpler models (LOD), collision shapes, export profiles for Unity, Unreal, Godot and Roblox with the limits of each, several objects in one atlas, export of many assets at once |
| 3D models made by AI | Through the user's own account, with the cost shown and confirmed before each call, strict checks of what comes back, and always labelled `Engine: AI`. Pictures work this way already ([Forge Studio](studio.md)) |
| Attached files | Reading what a PDF says; today the agents get its name and size only. Transcribing speech; sounds are only measured |
| Marketplace | Payments, if the owner of the project wants them. Today everything is free and the app moves no money ([marketplace](market.md)) |
| Release | A signed installer (without a certificate Windows warns about an unknown publisher), PyPI, a page for the documentation, an update that installs itself (today the app only says that there is one) |

The multi-AI hub extension has its own list ([findings](hub-phase0-findings.md), ADRs 0005-0007). The `forge` command, the
client adapters, the gateway and the tool profiles exist; still to come:

- guided steps for ChatGPT, which needs a public HTTPS address;
- batches of tool calls as a pipeline, and tools to look into the log;
- `forge_list_skills` and `forge_get_skill`, so that AIs outside the app can use its skills;
- a full-screen dashboard in the terminal.

Phase 2 (modeling, UV, materials, bake, QC) is implemented; what it deliberately leaves out:

- Modeling: displace and shrinkwrap modifiers, loop cut, bridge and freehand knife, object grouping
  and collection management tools, pivot presets beyond `forge_set_pivot`'s modes, the Manifold
  boolean solver of newer Blender versions (only `exact` and `fast` exist; the tested build is 4.0.2).
- Materials and textures: ORM channel packing, a `pack` option for
  `forge_set_texture_resolution`, remapping texture paths to relative ones on export, library
  entries for materials that use group or script nodes (refused by design: they can reach files or run code).
- Bake: a `height` map (Cycles has no height bake), and baking several objects into one atlas.
- UV checks: UDIM tiles are not understood by the overlap check, and overlap between pieces thinner
  than a pixel can be missed at the measuring resolution.
- QC: engine-specific profiles for Roblox, Unity and Unreal citing the engines' own documentation
  and user-defined TOML profiles; `forge_suggest_optimizations`; rules for skeletons and animations;
  naming-convention fixes (the naming rules only report).

Also open:

- Verify with a real Blender on macOS and Windows, and on official Blender 5.x binaries.
- Verify against the real Claude Desktop application, and Cursor and Windsurf against their vendors.
- Split `backends/headless.py` (about 520 lines) into launcher and supervisor modules.
