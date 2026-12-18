# Roadmap

Only items that do **not** exist yet. Anything implemented is in [SUPPORT_MATRIX](SUPPORT_MATRIX.md).
None of these appear in the MCP tool list until they work and are tested.

| Phase | Theme | Planned tools / features |
|---|---|---|
| 2 | Modeling, materials, QC | PBR materials and procedural textures, modifiers (bevel, mirror, array, boolean, subdivision), pivot/origin tools, UV unwrap, mesh QC report (non-manifold, flipped normals, degenerate faces, scale), safe fixes with dry-run |
| 3 | Game pipeline | Decimate and LOD chains, collision proxies, naming conventions, export profiles (Unity, Unreal, Godot, Roblox-style limits), atlas/baking where Blender allows, batch export |
| 4 | AI providers (optional, off by default) | Provider abstraction, cost estimate and explicit confirmation before any paid call, secrets only from env/keyring, strict import validation and a QC gate for everything generated. Always labelled `Engine: AI`, never mixed up with procedural output |
| 5 | Animation and environments | Rig/pose helpers, simple animation clips, procedural props and environment kits |
| 6 | Dashboard | Local read-only web view of projects, assets and jobs (loopback, token) |
| 7 | Release | Signed releases, PyPI publication, docs site, security review, `pip-audit` gate |

Also open, independent of phase:

- Run the CI matrix (written in `.github/workflows/`, never executed in development).
- Verify on macOS and Windows, and on official Blender 4.2-4.5 and 5.x binaries.
- Verify against real Claude Desktop and Claude Code clients.
- Prune finished entries from the in-memory job registry (`JobManager`), which currently grows for
  the life of a server process; persisted state is unaffected.
- Split `backends/headless.py` (about 490 lines) into launcher and supervisor modules.
