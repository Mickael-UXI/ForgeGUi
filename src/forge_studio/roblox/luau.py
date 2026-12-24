"""Values as Luau source."""

from __future__ import annotations


def quoted(text: str) -> str:
    """A text as a Luau string. Whatever is in it, it neither ends the string nor becomes code."""
    out = []
    for char in text:
        if char in '"\\':
            out.append("\\" + char)
        elif ord(char) < 32 or ord(char) == 127:
            out.append(f"\\{ord(char):03d}")
        else:
            out.append(char)
    return '"' + "".join(out) + '"'
