# Installation on Windows

> **Not verified with a real Blender.** CI runs the tests that do not need Blender on Windows; no Windows machine with
> Blender was available. Windows-specific code
> exists (process-group creation for clean worker shutdown, `%APPDATA%` and `Program Files`
> discovery, UNC/device path rejection) and the path rules are unit-tested, but nothing was run on
> Windows. SIGTERM-style graceful shutdown is a POSIX behaviour; on Windows the worker relies on
> the server's connection dropping. Please report problems with the output of
> `forge-studio-mcp doctor`.

## Blender

- Install Blender 4.2 LTS or newer (the default location `C:\Program Files\Blender Foundation\Blender 4.x\blender.exe`
  is searched), or set `FORGE_BLENDER_PATH` to `blender.exe`.
- Or use the `bpy` module: `pip install -e ".[bpy]"` (wheels for CPython 3.11 and 3.13).

## Install (PowerShell)

```powershell
git clone https://github.com/Mickael-UXI/ForgeGUi.git
cd ForgeGUi
py -3.13 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e .
forge-studio-mcp doctor
python scripts\smoke_test.py
```

## Claude Desktop

`forge-studio-mcp install-config --write` edits `%APPDATA%\Claude\claude_desktop_config.json`
(backup first). Restart Claude Desktop afterwards.

If a path contains spaces, pass it with quotes: `--blender-path "C:\Program Files\Blender Foundation\Blender 4.2\blender.exe"`.
