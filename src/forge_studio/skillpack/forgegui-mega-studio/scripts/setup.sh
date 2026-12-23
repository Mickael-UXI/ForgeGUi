#!/usr/bin/env bash
# Prepares a Linux workspace: Blender as a Python module, and Lune to run Luau outside Studio.
#   bash scripts/setup.sh [folder for the lune program]      then: export PATH="<folder>:$PATH"
set -euo pipefail
BIN="${1:-$HOME/.local/bin}"
VERSION=0.10.4
mkdir -p "$BIN"
python3 -c "import bpy, numpy, PIL" 2>/dev/null || pip install --break-system-packages -q bpy numpy pillow \
  || { echo "bpy did not install: each bpy release fits one Python version, see https://pypi.org/project/bpy/"; exit 1; }
if ! command -v lune >/dev/null && [ ! -x "$BIN/lune" ]; then
  case "$(uname -m)" in aarch64|arm64) CPU=aarch64 ;; *) CPU=x86_64 ;; esac
  TMP="$(mktemp -d)"
  curl -fsSL -o "$TMP/lune.zip" "https://github.com/lune-org/lune/releases/download/v$VERSION/lune-$VERSION-linux-$CPU.zip"
  python3 -I -m zipfile -e "$TMP/lune.zip" "$TMP"
  install -m 755 "$TMP/lune" "$BIN/lune"
  rm -r "$TMP"
fi
export PATH="$BIN:$PATH"
python3 -c "import bpy; print('blender', bpy.app.version_string)"
lune --version
