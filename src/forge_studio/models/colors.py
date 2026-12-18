"""Colour parsing: hex strings and a small set of basic names, always sRGB 0..1."""

from __future__ import annotations

import re

from forge_studio.errors import ValidationFailed

NAMED_COLORS: dict[str, str] = {
    "red": "#E02020", "green": "#2EA043", "blue": "#2563EB", "yellow": "#F5C518",
    "orange": "#F28C28", "purple": "#8B5CF6", "pink": "#EC6FA9", "white": "#F2F2F2",
    "black": "#111111", "gray": "#808080", "grey": "#808080", "brown": "#7B4A2B",
    "cyan": "#22C7D6", "magenta": "#D63AA5", "gold": "#D4AF37", "silver": "#C0C0C0",
    "teal": "#14867B", "navy": "#1E2A5A", "lime": "#8BD21F", "beige": "#D9C7A0",
}  # fmt: skip
_HEX = re.compile(r"^#?([0-9a-fA-F]{6})([0-9a-fA-F]{2})?$")


def parse_color(value: str) -> list[float]:
    """Return ``[r, g, b, a]`` in sRGB (0..1) for ``'#RRGGBB[AA]'`` or a basic colour name."""
    text = value.strip().lower()
    text = NAMED_COLORS.get(text, text)
    match = _HEX.match(text)
    if not match:
        raise ValidationFailed(
            f"Unrecognised colour '{value}'.",
            hint="Use '#RRGGBB' / '#RRGGBBAA' or one of: " + ", ".join(sorted(NAMED_COLORS)) + ".",
            details={"value": value},
        )
    rgb = match.group(1)
    alpha = match.group(2) or "ff"
    channels = [int(rgb[i : i + 2], 16) / 255 for i in (0, 2, 4)] + [int(alpha, 16) / 255]
    return [round(c, 6) for c in channels]
