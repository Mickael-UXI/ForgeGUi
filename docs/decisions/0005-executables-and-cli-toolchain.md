# ADR 0005: `forge` CLI stack and executable toolchain

- Status: accepted (hub Phase 0, 2026-12-18)
- Deciders: project maintainers

## Context

The hub extension adds a local `forge` command and downloadable executables. The existing
`forge-studio-mcp` command (argparse, `forge_studio/cli.py`) must keep working. The executable must
run without Python, and `blender_runtime/` runs inside Blender's own interpreter, not the frozen one.

## Decisions

1. **CLI: Typer + Rich**, with Textual for the full-screen dashboard in a later phase. `typer` and
   `rich` become core dependencies (both are small and pure Python). Textual, FastAPI and the agent
   providers stay optional extras. The heavy imports are lazy so `forge --version` does not load them.
2. **Two entry points, one core.** `forge` (alias `forgegui`) is the new Typer app. `forge-studio-mcp`
   keeps its argparse behaviour; its code moves to `forge_studio/cli/legacy.py` and
   `forge_studio.cli:main` still resolves, so existing client configs keep working.
3. **Executables: PyInstaller is primary.** It supports all three operating systems from one spec,
   collects data files explicitly (skill pack, themes, JSON schemas, migrations, `blender_runtime/`),
   and has a hook system for packages that use dynamic imports. **No UPX** (it triggers antivirus
   false positives). Nuitka is documented as the alternative and is **not** evaluated in this work:
   it needs a C compiler per platform and a build far slower than the time available; the choice is
   revisited if PyInstaller output proves too slow to start or is flagged too often.
4. **Two build shapes**: `onedir` (fast start, used for the zip and the installers) and `onefile`
   (single portable file, slower first start because it unpacks itself). Measured numbers are
   reported in `docs/release.md`, never estimated.
5. **The frozen app uses the `blender_binary` launcher only.** The `bpy` wheel is several hundred
   megabytes and is tied to one Python minor version, so it is never bundled. Blender itself is not
   bundled either (licence, size); `forge init` finds it or prints instructions.
6. **`forge connect` writes the running executable's own absolute path** when frozen
   (`sys.frozen`), and `sys.executable -m forge_studio` otherwise.
7. **Signing is optional CI**: Authenticode, Developer ID with notarization and GPG steps run only
   when repository secrets exist. Unsigned releases say so in their notes.

## Consequences

- Anyone who `pip install`s the project gets `forge` too; there is one code path.
- The frozen build cannot offer the in-process `bpy` launcher, which is documented.
- Linux is the only platform on which a frozen build can be exercised in this environment.
