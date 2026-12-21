"""Terminal capability rules, themes, icons and the banner (pure functions)."""

from __future__ import annotations

import io
from pathlib import Path

import pytest

from forge_studio.cli.ui.banner import wordmark
from forge_studio.cli.ui.capabilities import detect
from forge_studio.cli.ui.icons import icon
from forge_studio.cli.ui.theme import (
    REQUIRED_STYLES,
    all_themes,
    builtin_themes,
    contrast_ratio,
    interpolate,
    invalid_user_themes,
    load_theme,
    style_color,
)


class Stream(io.StringIO):
    def __init__(self, tty: bool, encoding: str = "utf-8") -> None:
        super().__init__()
        self._tty, self._encoding = tty, encoding

    def isatty(self) -> bool:
        return self._tty

    @property
    def encoding(self) -> str:  # type: ignore[override]
        return self._encoding


def caps(
    env: dict[str, str], *, tty: bool = True, encoding: str = "utf-8", platform: str = "linux"
):  # type: ignore[no-untyped-def]
    stream = Stream(tty, encoding)
    return detect(env=env, stdout=stream, stdin=stream, platform=platform)


@pytest.mark.parametrize(
    ("env", "tty", "expected"),
    [
        ({"TERM": "xterm", "COLORTERM": "truecolor"}, True, "truecolor"),
        ({"TERM": "xterm-256color"}, True, "256"),
        ({"TERM": "xterm"}, True, "standard"),
        ({"TERM": "dumb", "COLORTERM": "truecolor"}, True, "none"),
        ({"TERM": "xterm-256color", "NO_COLOR": "1"}, True, "none"),
        ({"TERM": "xterm-256color", "NO_COLOR": ""}, True, "256"),
        ({"TERM": "xterm-256color", "NO_COLOR": "1", "FORCE_COLOR": "1"}, True, "none"),
        ({"TERM": "xterm-256color"}, False, "none"),
        ({"TERM": "xterm-256color", "FORCE_COLOR": "1"}, False, "256"),
        ({"TERM": "xterm-256color", "FORCE_COLOR": "0"}, False, "none"),
    ],
)
def test_color_depth(env: dict[str, str], tty: bool, expected: str) -> None:
    assert caps(env, tty=tty).color == expected


def test_unicode_needs_a_utf8_stream_and_a_capable_terminal() -> None:
    assert caps({"TERM": "xterm"}).unicode
    assert not caps({"TERM": "xterm"}, encoding="cp1252").unicode
    assert not caps({"TERM": "linux"}).unicode
    assert not caps({}, platform="win32").unicode, "legacy conhost"
    assert caps({"WT_SESSION": "x"}, platform="win32").unicode
    assert caps({"TERM": "linux", "FORGE_UNICODE": "always"}).unicode


def test_ci_and_pipes_are_never_interactive() -> None:
    assert caps({"TERM": "xterm"}).interactive
    assert not caps({"TERM": "xterm", "CI": "true"}).interactive
    assert not caps({"TERM": "xterm"}, tty=False).interactive
    assert not caps({"TERM": "xterm", "NO_COLOR": "1"}).decorations


def test_every_builtin_theme_is_complete_and_readable() -> None:
    themes = builtin_themes()
    assert set(themes) == {"forge-dark", "forge-light", "high-contrast", "mono", "colorblind-safe"}
    for theme in themes.values():
        assert set(REQUIRED_STYLES) <= set(theme.styles)
        for name, style in theme.styles.items():
            color = style_color(style)
            if theme.mono:
                assert color is None, "mono must not contain any colour"
                continue
            assert color, f"{theme.name}.{name} has no colour"
            needed = 7.0 if theme.name == "high-contrast" else 3.0 if name == "border" else 4.5
            ratio = contrast_ratio(color, theme.background)
            assert ratio >= needed, f"{theme.name}.{name}: {ratio:.2f} < {needed}"


def test_contrast_ratio_matches_the_wcag_extremes() -> None:
    assert contrast_ratio("#ffffff", "#000000") == pytest.approx(21.0)
    assert contrast_ratio("#777777", "#777777") == pytest.approx(1.0)


def test_user_themes_load_and_broken_ones_are_explained(tmp_path: Path) -> None:
    styles = "\n".join(f'{name} = "#ffffff"' for name in REQUIRED_STYLES)
    (tmp_path / "mine.toml").write_text(f'name = "mine"\n[styles]\n{styles}\n')
    (tmp_path / "broken.toml").write_text('name = "broken"\n[styles]\nok = "green"\n')
    (tmp_path / "syntax.toml").write_text("name = ")
    themes = all_themes(tmp_path)
    assert "mine" in themes and not themes["mine"].builtin
    assert "broken" not in themes
    problems = invalid_user_themes(tmp_path)
    assert set(problems) == {"broken.toml", "syntax.toml"}
    assert "missing styles" in problems["broken.toml"]
    assert load_theme("does-not-exist", tmp_path).name == "forge-dark"


def test_a_theme_with_an_invalid_rich_style_is_rejected(tmp_path: Path) -> None:
    styles = "\n".join(f'{name} = "not a colour at all"' for name in REQUIRED_STYLES)
    (tmp_path / "bad.toml").write_text(f'name = "bad"\n[styles]\n{styles}\n')
    assert "bad" not in all_themes(tmp_path)
    assert "bad.toml" in invalid_user_themes(tmp_path)


def test_gradient_keeps_its_end_points() -> None:
    colors = interpolate(("#000000", "#ff0000"), 5)
    assert (colors[0], colors[2], colors[-1]) == ("#000000", "#800000", "#ff0000")
    assert interpolate(("#123456",), 3) == ["#123456"] * 3
    assert interpolate((), 3) == []


def test_banner_degrades_with_the_terminal() -> None:
    theme = builtin_themes()["forge-dark"]
    assert "█" in wordmark(theme, unicode=True, width=100, tagline="t").plain
    assert wordmark(theme, unicode=False, width=100, tagline="t").plain == "FORGE\nt"
    assert wordmark(theme, unicode=True, width=30, tagline="t").plain == "FORGE\nt"


def test_ascii_icons_are_words() -> None:
    assert [icon(n, unicode=False) for n in ("ok", "warn", "fail")] == ["OK", "WARN", "FAIL"]
    assert all(icon(n, unicode=False).isascii() for n in ("ok", "arrow", "bullet", "ellipsis"))
