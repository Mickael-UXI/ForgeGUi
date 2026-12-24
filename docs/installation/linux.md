# Installation on Linux

**Verified:** everything on this page was run on Debian/Ubuntu-family Linux (Python 3.11, 3.12 and
3.13; Blender 4.0.2 from the distribution and `bpy` 5.3.1 from PyPI).

## 1. Get Blender (pick one)

**A. The `bpy` Python module (no Blender install; best for servers and CI).** PyPI publishes `bpy`
wheels only for CPython 3.11 and 3.13 at the time of writing.

```bash
python3.13 -m venv .venv && source .venv/bin/activate
pip install -e ".[bpy]"
```

**B. A Blender executable.** Blender 4.2 LTS or newer is the tested target.

```bash
sudo apt install blender python3-numpy     # Debian/Ubuntu; the distribution build may be older than 4.2
# or download an official build from blender.org and point Forge at it:
export FORGE_BLENDER_PATH=/opt/blender/blender
```

Distribution builds need `python3-numpy` for the glTF and FBX exporters; without it those exports
fail inside Blender. Blender older than 4.2 works but cannot export STL (the tool returns
`UNSUPPORTED_FORMAT`).

## 2. Install and check

There is no download for Linux yet. With access to this private repository, in its folder:

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e .
forge-studio-mcp doctor
python scripts/smoke_test.py
```

`doctor` exits 1 and says what to fix when something is wrong.

## 3. Headless rendering

Cycles (CPU) previews, the default, need no display. Workbench/Eevee previews need OpenGL; on a
machine without a display use a virtual one:

```bash
sudo apt install xvfb
export FORGE_WORKER_LAUNCH_PREFIX="xvfb-run -a"
```

Software OpenGL makes Eevee very slow; prefer Cycles there.

## 4. Connect a client

See [mcp-connection.md](../mcp-connection.md). Claude Desktop has no official Linux build; its
config path on community builds is `~/.config/Claude/claude_desktop_config.json`.
