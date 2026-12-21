"""The splash wordmark. Shown only on a colour-capable, interactive terminal (see Capabilities)."""

from __future__ import annotations

from rich.text import Text

from forge_studio.cli.ui.theme import Theme, interpolate

_WORDMARK_UNICODE = (
    "███████╗ ██████╗ ██████╗  ██████╗ ███████╗",
    "██╔════╝██╔═══██╗██╔══██╗██╔════╝ ██╔════╝",
    "█████╗  ██║   ██║██████╔╝██║  ███╗█████╗  ",
    "██╔══╝  ██║   ██║██╔══██╗██║   ██║██╔══╝  ",
    "██║     ╚██████╔╝██║  ██║╚██████╔╝███████╗",
    "╚═╝      ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚══════╝",
)
_WORDMARK_ASCII = ("FORGE",)


def wordmark(theme: Theme, *, unicode: bool, width: int, tagline: str) -> Text:
    """The wordmark with a left-to-right gradient, falling back to a plain word when narrow."""
    lines = _WORDMARK_UNICODE if unicode else _WORDMARK_ASCII
    widest = max(len(line) for line in lines)
    if width < widest + 2:
        lines = _WORDMARK_ASCII
        widest = len(lines[0])
    colors = interpolate(theme.gradient, widest) if theme.gradient else []
    text = Text()
    for line in lines:
        for column, char in enumerate(line):
            style = colors[column] if colors and char != " " else "forge.accent"
            text.append(char, style=style if char != " " else None)
        text.append("\n")
    text.append(tagline, style="forge.muted")
    return text
