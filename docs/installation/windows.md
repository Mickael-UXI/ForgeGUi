# Installation on Windows

## The app, without Python

Windows 10 or 11, 64-bit.

1. Blender 4.2 or newer is needed and free. The app can install it for you, or get it from [blender.org](https://www.blender.org/download/).
2. Download `ForgeStudio-Setup-X.Y.Z.exe` from the [releases](https://github.com/Mickael-UXI/ForgeStudio/releases) and run it.
   It installs for your user only and needs no administrator rights.
3. Open **Forge Studio** from the Start menu and connect an account ([how](../studio.md#connect-your-accounts)).

The files are **not signed**, so Windows may show "Windows protected your PC". Compare the file with `SHA256SUMS.txt` from the
same release first (`Get-FileHash .\ForgeStudio-Setup-X.Y.Z.exe`), then choose **More info** and **Run anyway** if you want to
go on. If an antivirus program stops it, report it to that vendor as a false alarm and tell us in an issue.

There is also a zip with the same app for use without installing, and a single `forge-X.Y.Z-windows-x64.exe` with only the
[`forge` command](../cli.md). `forge connect` writes the program's own path into your AI client, so put it where it can stay.

The window uses Microsoft Edge WebView2, which Windows 11 and current Windows 10 already have. Without it the app opens in your
browser. Uninstalling removes the program and keeps your projects in `%LOCALAPPDATA%`.

## Blender

- Install Blender 4.2 LTS or newer (the default location `C:\Program Files\Blender Foundation\Blender 4.x\blender.exe`
  is searched), or set `FORGE_BLENDER_PATH` to `blender.exe`.
- Or use the `bpy` module: `pip install -e ".[bpy]"` (wheels for CPython 3.11 and 3.13).

## From source (PowerShell)

For those who have access to this private repository, in its folder:

```powershell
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
