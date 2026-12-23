"""Cheap content checks on exported files.

Why: a zero-byte or wrong-format file must never be reported as a successful export. These are
sanity checks (the right container, not a full parse); the roundtrip re-import is the real test.
"""

from __future__ import annotations

import json
from pathlib import Path, PurePosixPath
from typing import Any
from urllib.parse import unquote

_GLB_MAGIC = b"glTF"
_FBX_BINARY = b"Kaydara FBX Binary"
_BLEND_MAGICS = (b"BLENDER", b"\x28\xb5\x2f\xfd", b"\x1f\x8b")  # raw, zstd-compressed, gzip


def check_model(path: Path, fmt: str) -> tuple[bool, str]:
    """For a file from outside: the right container, and a glTF that names nothing far away."""
    if fmt == "ply":
        with path.open("rb") as handle:
            return (True, "ok") if handle.read(3) == b"ply" else (False, "missing 'ply' header")
    good, why = check_magic(path, fmt)
    if not good or fmt not in ("glb", "gltf"):
        return good, why
    try:
        document = _document_of(path, fmt)
    except (OSError, ValueError, IndexError):
        return False, "its JSON cannot be read"
    parts = [p for k in ("buffers", "images") for p in document.get(k) or [] if isinstance(p, dict)]
    for uri in (str(p.get("uri") or "") for p in parts):
        beside = PurePosixPath(unquote(uri).replace("\\", "/"))
        if not uri.startswith("data:") and (
            ":" in uri or beside.is_absolute() or ".." in beside.parts
        ):
            return False, "it names a file that is not beside it"
    return True, "ok"


def _document_of(path: Path, fmt: str) -> dict[str, Any]:
    if fmt == "gltf":
        document = json.loads(path.read_text(encoding="utf-8"))
    else:
        with path.open("rb") as handle:
            head = handle.read(20)
            document = json.loads(handle.read(int.from_bytes(head[12:16], "little")))
    if not isinstance(document, dict):
        raise ValueError("not an object")
    return document


def check_magic(path: Path, fmt: str) -> tuple[bool, str]:
    """Return ``(ok, reason)`` for ``path`` claimed to be ``fmt``."""
    try:
        size = path.stat().st_size
        with path.open("rb") as handle:
            head = handle.read(512)
    except OSError as exc:
        return False, f"cannot read file: {exc}"
    if size == 0:
        return False, "file is empty"
    if fmt == "glb":
        return (
            (head.startswith(_GLB_MAGIC), "missing 'glTF' header")
            if not head.startswith(_GLB_MAGIC)
            else (True, "ok")
        )
    if fmt == "gltf":
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return False, "not valid JSON"
        return (
            ("asset" in doc, "JSON has no 'asset' member") if "asset" not in doc else (True, "ok")
        )
    if fmt == "fbx":
        if head.startswith(_FBX_BINARY) or head.lstrip().startswith(b"; FBX"):
            return True, "ok"
        return False, "missing FBX header"
    if fmt == "obj":
        text = head.decode("utf-8", "replace")
        has_geometry = any(line.startswith(("v ", "o ", "g ", "f ")) for line in text.splitlines())
        return (True, "ok") if has_geometry or size > 512 else (False, "no OBJ statements found")
    if fmt == "stl":
        if head.startswith(b"solid"):
            return True, "ok (ASCII STL)"
        if size >= 84:
            triangles = int.from_bytes(head[80:84], "little")
            if size == 84 + 50 * triangles:
                return True, "ok"
        return False, "binary STL size does not match its triangle count"
    if fmt == "blend":
        return (True, "ok") if head.startswith(_BLEND_MAGICS) else (False, "missing BLENDER header")
    return False, f"unknown format {fmt}"
