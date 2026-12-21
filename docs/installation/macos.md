# Installation on macOS

> **Not verified with a real Blender.** CI runs the tests that do not need Blender on macOS; no macOS machine with
> Blender was available. The steps follow the
> same code paths as Linux (path discovery for `/Applications/Blender.app` is implemented and
> unit-tested with a fake home directory, but nothing was run on a Mac). If something here is wrong,
> please open an issue with the output of `forge-studio-mcp doctor`.

## Blender

- Install Blender 4.2 LTS or newer from blender.org (the app goes to `/Applications/Blender.app`);
  Forge finds `Blender.app/Contents/MacOS/Blender` automatically, or set `FORGE_BLENDER_PATH`.
- Or use the `bpy` module: `pip install -e ".[bpy]"` (PyPI wheels exist for CPython 3.11 and 3.13).

## Install

```bash
git clone https://github.com/Mickael-UXI/ForgeGUi.git && cd ForgeGUi
python3 -m venv .venv && source .venv/bin/activate
pip install -e .
forge-studio-mcp doctor
python scripts/smoke_test.py
```

## Claude Desktop

`forge-studio-mcp install-config --write` edits
`~/Library/Application Support/Claude/claude_desktop_config.json` (backup first). Restart Claude
Desktop afterwards. macOS may ask to allow the app to run the Python/Blender executables.

Note: the worker is started with `--background`; on macOS Blender may still briefly show a Dock icon.
