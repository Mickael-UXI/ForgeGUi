# Roadmap

Only items that do **not** exist yet. Anything implemented is in [SUPPORT_MATRIX](SUPPORT_MATRIX.md).
None of these appear in the MCP tool list until they work and are tested.

| Phase | Theme | Planned tools / features |
|---|---|---|
| 3 | Game pipeline | Decimate and LOD chains, collision proxies, naming conventions, export profiles (Unity, Unreal, Godot, Roblox-style limits), atlas/baking where Blender allows, batch export |
| 4 | AI providers (optional, off by default) | Provider abstraction, cost estimate and explicit confirmation before any paid call, secrets only from env/keyring, strict import validation and a QC gate for everything generated. Always labelled `Engine: AI`, never mixed up with procedural output |
| 5 | Animation and environments | Rig/pose helpers, simple animation clips, procedural props and environment kits |
| 6 | Dashboard | Local read-only web view of projects, assets and jobs (loopback, token) |
| 7 | Release | Signed releases, PyPI publication, docs site, security review, `pip-audit` gate |

The multi-AI hub extension is built in its own phases ([findings](hub-phase0-findings.md), ADRs 0005-0007).
The `forge` command and the client adapters exist; still to come, in this order:

| Hub phase | Planned |
|---|---|
| 3 | Remote gateway with revocable tokens, ChatGPT steps, `forge connect --profile`, tool profiles, schema and OpenAPI export, discovery tools |
| 4 | Pipelines, import, texture conversion, scene helpers, engine bundles, observability tools |
| 5 | Skill pack with validator, exporters and evaluations |
| 6 | Full-screen terminal dashboard, optional agent loop |
| 7 | Executables, installers, checksums, updater |
| 8 | Hardening and full documentation |

Not planned until client requirements can be read from official documents: OAuth for the gateway (ADR 0007).

Phase 2 (modeling, UV, materials, bake, QC) is implemented; what it deliberately leaves out:

- Modeling: displace and shrinkwrap modifiers, loop cut, bridge and freehand knife, object grouping
  and collection management tools, pivot presets beyond `forge_set_pivot`'s modes, the Manifold
  boolean solver of newer Blender versions (only `exact` and `fast` exist; the tested build is 4.0.2).
- Materials and textures: ORM channel packing (Phase 3), a `pack` option for
  `forge_set_texture_resolution`, remapping texture paths to relative ones on export, library
  entries for materials that use group or script nodes (refused by design: they can reach files or run code).
- Bake: a `height` map (Cycles has no height bake), and baking several objects into one atlas.
- UV checks: UDIM tiles are not understood by the overlap check, and overlap between pieces thinner
  than a pixel can be missed at the measuring resolution.
- QC: engine-specific profiles for Roblox, Unity and Unreal citing the engines' own documentation
  and user-defined TOML profiles (Phase 3); `forge_suggest_optimizations` (Phase 3); rig and
  animation rules (Phase 5); naming-convention fixes (the naming rules only report).

Also open, independent of phase:

- Run the CI matrix (written in `.github/workflows/`, never executed in development).
- Verify on macOS and Windows, and on official Blender 4.2-4.5 and 5.x binaries.
- Verify against the real Claude Desktop application, and Cursor and Windsurf against their vendors.
- Split `backends/headless.py` (about 490 lines) into launcher and supervisor modules.
