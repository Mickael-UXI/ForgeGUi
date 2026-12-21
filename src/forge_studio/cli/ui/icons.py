"""Status symbols with ASCII fallbacks, so meaning never depends on a glyph or a colour."""

from __future__ import annotations

# name -> (unicode, ascii). The ASCII form is a word, readable on any terminal and by screen readers.
_ICONS: dict[str, tuple[str, str]] = {
    "ok": ("✔", "OK"),
    "fail": ("✘", "FAIL"),
    "warn": ("⚠", "WARN"),
    "info": ("●", "*"),
    "skip": ("○", "-"),
    "arrow": ("→", "->"),
    "bullet": ("•", "-"),
    "ellipsis": ("…", "..."),
}


def icon(name: str, *, unicode: bool) -> str:
    glyph, fallback = _ICONS[name]
    return glyph if unicode else fallback


def status_icon(status: str, *, unicode: bool) -> str:
    """Map a check status (``ok``/``warn``/``fail``/anything else) to its symbol."""
    return icon(status if status in {"ok", "warn", "fail"} else "info", unicode=unicode)
