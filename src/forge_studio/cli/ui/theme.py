"""Theme system: TOML files that map semantic names to Rich styles.

Built-in themes live in ``forge_studio/cli/ui/themes/*.toml``. Users add their own in
``FORGE_HOME/themes/*.toml``; a user theme with the name of a built-in one wins. A theme never
runs code: it is data validated against :data:`REQUIRED_STYLES`.
"""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass, field
from importlib import resources
from pathlib import Path
from typing import Any

from rich.errors import StyleSyntaxError
from rich.style import Style

from forge_studio.errors import ConfigError

DEFAULT_THEME = "forge-dark"
REQUIRED_STYLES = ("accent", "ok", "warn", "error", "muted", "heading", "border", "key")
_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")
_NAME = re.compile(r"^[a-z0-9][a-z0-9-]{0,39}$")
MAX_THEME_BYTES = 16_384


@dataclass(frozen=True)
class Theme:
    name: str
    description: str
    background: str  # the terminal background this theme was designed (and contrast-checked) for
    styles: dict[str, str]
    gradient: tuple[str, ...]
    builtin: bool = True
    path: Path | None = None
    mono: bool = False
    notes: tuple[str, ...] = field(default_factory=tuple)

    def rich_styles(self) -> dict[str, str]:
        """Names Rich understands: ``forge.accent``, ``forge.ok``, ..."""
        return {f"forge.{key}": value for key, value in self.styles.items()}


def parse_theme(data: dict[str, Any], *, builtin: bool, path: Path | None = None) -> Theme:
    name = data.get("name")
    if not isinstance(name, str) or not _NAME.match(name):
        raise ConfigError(
            f"Theme name {name!r} is invalid.", hint="Use 1-40 lowercase letters, digits or '-'."
        )
    styles = data.get("styles")
    if not isinstance(styles, dict):
        raise ConfigError(f"Theme {name!r} needs a [styles] table.")
    missing = [key for key in REQUIRED_STYLES if key not in styles]
    if missing:
        raise ConfigError(f"Theme {name!r} is missing styles: {', '.join(missing)}.")
    for key, value in styles.items():
        if not isinstance(value, str) or not value or len(value) > 60:
            raise ConfigError(f"Theme {name!r}: style {key!r} must be a short string.")
        try:
            Style.parse(value)
        except StyleSyntaxError as exc:
            raise ConfigError(f"Theme {name!r}: style {key!r} is not valid ({exc}).") from exc
    background = data.get("background", "#000000")
    if not isinstance(background, str) or not _HEX.match(background):
        raise ConfigError(f"Theme {name!r}: background must look like #rrggbb.")
    raw_gradient = data.get("gradient", [])
    if not isinstance(raw_gradient, list) or not all(
        isinstance(c, str) and _HEX.match(c) for c in raw_gradient
    ):
        raise ConfigError(f"Theme {name!r}: gradient must be a list of #rrggbb colours.")
    return Theme(
        name=name,
        description=str(data.get("description", "")),
        background=background,
        styles={str(k): str(v) for k, v in styles.items()},
        gradient=tuple(raw_gradient),
        builtin=builtin,
        path=path,
        mono=bool(data.get("mono", False)),
        notes=tuple(str(n) for n in data.get("notes", [])),
    )


def _parse_text(text: str, *, builtin: bool, path: Path | None) -> Theme:
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(f"Theme file {path or '<builtin>'} is not valid TOML: {exc}") from exc
    return parse_theme(data, builtin=builtin, path=path)


def builtin_themes() -> dict[str, Theme]:
    found: dict[str, Theme] = {}
    folder = resources.files("forge_studio.cli.ui") / "themes"
    for entry in sorted(folder.iterdir(), key=lambda e: e.name):
        if entry.name.endswith(".toml"):
            theme = _parse_text(entry.read_text(encoding="utf-8"), builtin=True, path=None)
            found[theme.name] = theme
    return found


def user_themes(directory: Path | None) -> dict[str, Theme]:
    """Themes in ``directory``. A broken file is skipped with its problem recorded, never fatal."""
    found: dict[str, Theme] = {}
    if directory is None or not directory.is_dir():
        return found
    for file in sorted(directory.glob("*.toml")):
        try:
            if file.stat().st_size > MAX_THEME_BYTES:
                raise ConfigError(f"Theme file {file.name} is larger than {MAX_THEME_BYTES} bytes.")
            theme = _parse_text(file.read_text(encoding="utf-8"), builtin=False, path=file)
        except (ConfigError, OSError):
            continue
        found[theme.name] = theme
    return found


def invalid_user_themes(directory: Path | None) -> dict[str, str]:
    """File name -> problem, for ``forge theme list`` to explain why a file did not load."""
    problems: dict[str, str] = {}
    if directory is None or not directory.is_dir():
        return problems
    for file in sorted(directory.glob("*.toml")):
        try:
            if file.stat().st_size > MAX_THEME_BYTES:
                raise ConfigError(f"larger than {MAX_THEME_BYTES} bytes")
            _parse_text(file.read_text(encoding="utf-8"), builtin=False, path=file)
        except ConfigError as exc:
            problems[file.name] = exc.message
        except OSError as exc:
            problems[file.name] = str(exc)
    return problems


def all_themes(directory: Path | None) -> dict[str, Theme]:
    themes = builtin_themes()
    themes.update(user_themes(directory))
    return themes


def load_theme(name: str, directory: Path | None) -> Theme:
    """The named theme, or the default (never fails: a bad name must not break the CLI)."""
    themes = all_themes(directory)
    return themes.get(name) or themes[DEFAULT_THEME]


# --- contrast (WCAG 2.x) ------------------------------------------------------------------


def _channel(value: int) -> float:
    c = value / 255
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4


def relative_luminance(hex_color: str) -> float:
    r, g, b = (int(hex_color[i : i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * _channel(r) + 0.7152 * _channel(g) + 0.0722 * _channel(b)


def contrast_ratio(foreground: str, background: str) -> float:
    a, b = relative_luminance(foreground), relative_luminance(background)
    lighter, darker = max(a, b), min(a, b)
    return (lighter + 0.05) / (darker + 0.05)


def style_color(style: str) -> str | None:
    """The first ``#rrggbb`` colour inside a Rich style string, if any."""
    match = re.search(r"#[0-9a-fA-F]{6}", style)
    return match.group(0) if match else None


def interpolate(colors: tuple[str, ...], steps: int) -> list[str]:
    """``steps`` colours evenly spread along the gradient ``colors``."""
    if not colors:
        return []
    if steps <= 1 or len(colors) == 1:
        return [colors[0]] * max(steps, 1)
    rgb = [tuple(int(c[i : i + 2], 16) for i in (1, 3, 5)) for c in colors]
    out: list[str] = []
    for index in range(steps):
        position = index / (steps - 1) * (len(rgb) - 1)
        low = min(int(position), len(rgb) - 2)
        frac = position - low
        mixed = [round(rgb[low][c] + (rgb[low + 1][c] - rgb[low][c]) * frac) for c in range(3)]
        out.append("#{:02x}{:02x}{:02x}".format(*mixed))
    return out
