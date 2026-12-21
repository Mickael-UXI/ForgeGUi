"""Per-invocation state of the ``forge`` command: output mode, terminal, theme, settings layers."""

from __future__ import annotations

import sys
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

from rich.console import Console
from rich.theme import Theme as RichTheme

from forge_studio.cli.ui.capabilities import Capabilities, detect
from forge_studio.cli.ui.icons import icon
from forge_studio.cli.ui.theme import DEFAULT_THEME, Theme, load_theme
from forge_studio.config import LoadedConfig, load_config
from forge_studio.errors import ConfigError


def make_console(caps: Capabilities, theme: Theme, *, stderr: bool = False) -> Console:
    """A Rich console that does exactly what ``caps`` says, whatever Rich would auto-detect."""
    color: Any = None if caps.color == "none" else caps.color
    return Console(
        theme=RichTheme(theme.rich_styles()),
        color_system=color,
        no_color=color is None,
        force_terminal=caps.stdout_tty or color is not None,
        width=caps.width,
        stderr=stderr,
        highlight=False,
        emoji=False,
        legacy_windows=False,
    )


@dataclass
class CliState:
    """Everything a command needs to render output. Built once per invocation."""

    json_mode: bool
    quiet: bool
    plain: bool
    no_input: bool
    caps: Capabilities
    theme: Theme
    console: Console
    err: Console
    overrides: dict[str, Any] = field(default_factory=dict)
    config_error: str | None = None
    show_banner: bool = True

    @property
    def can_prompt(self) -> bool:
        """A person can answer a question: a terminal on both ends, not CI, not ``--no-input``."""
        return self.caps.interactive and not self.no_input and not self.json_mode

    def icon(self, name: str) -> str:
        return icon(name, unicode=self.caps.unicode)

    def load_config(self) -> LoadedConfig:
        return load_config(cli=self.overrides)


def build_state(
    *,
    json_mode: bool = False,
    quiet: bool = False,
    plain: bool = False,
    no_input: bool = False,
    no_color: bool = False,
    theme_name: str | None = None,
    overrides: dict[str, Any] | None = None,
) -> CliState:
    overrides = overrides or {}
    settings, config_error = None, None
    try:
        settings = load_config(cli=overrides).settings
    except ConfigError as exc:  # a broken config must not stop `forge doctor` or `forge config`
        config_error = exc.message

    def adjust(caps: Capabilities) -> Capabilities:
        if settings is not None and settings.cli.unicode != "auto":
            caps = replace(caps, unicode=settings.cli.unicode == "always")
        if plain:  # plain mode: words instead of glyphs, no colour, no movement
            caps = replace(caps, unicode=False, color="none", reduced_motion=True)
        if no_color:
            caps = replace(caps, color="none")
        return caps

    out_caps, err_caps = adjust(detect()), adjust(detect(stdout=sys.stderr))
    theme = load_theme(
        theme_name or (settings.cli.theme if settings else DEFAULT_THEME),
        settings.resolved_home / "themes" if settings else None,
    )
    return CliState(
        json_mode=json_mode,
        quiet=quiet,
        plain=plain,
        no_input=no_input,
        caps=out_caps,
        theme=theme,
        console=make_console(out_caps, theme),
        err=make_console(err_caps, theme, stderr=True),
        overrides=overrides,
        config_error=config_error,
        show_banner=settings.cli.banner if settings else True,
    )


def settings_overrides(
    home: Path | None, blender_path: Path | None, log_level: str | None
) -> dict[str, Any]:
    """The settings layer that the global flags stand for."""
    overrides: dict[str, Any] = {}
    if home is not None:
        overrides["home"] = home
    if blender_path is not None:
        overrides["blender"] = {"path": blender_path}
    if log_level:
        overrides["logging"] = {"level": log_level.upper()}
    return overrides
