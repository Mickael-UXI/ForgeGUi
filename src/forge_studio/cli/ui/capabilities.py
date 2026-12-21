"""What the terminal can do: colour depth, Unicode, width, interactivity.

Pure functions of an environment mapping and two stream properties, so every rule is unit-testable
without a real terminal. The rules follow the conventions at no-color.org and force-color.org.
"""

from __future__ import annotations

import os
import shutil
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal, TextIO

ColorDepth = Literal["none", "standard", "256", "truecolor"]
DEFAULT_WIDTH = 100
MIN_WIDTH = 40
CI_VARIABLES = ("CI", "GITHUB_ACTIONS", "GITLAB_CI", "BUILDKITE", "TF_BUILD", "JENKINS_URL")


@dataclass(frozen=True)
class Capabilities:
    stdout_tty: bool
    stdin_tty: bool
    color: ColorDepth
    unicode: bool
    width: int
    ci: bool
    reduced_motion: bool

    @property
    def interactive(self) -> bool:
        """True only when a person can answer a prompt and watch an animation."""
        return self.stdout_tty and self.stdin_tty and not self.ci

    @property
    def decorations(self) -> bool:
        """Banner, gradients and spinners: only on a colour-capable, interactive terminal."""
        return self.interactive and self.color != "none"


def _truthy(value: str | None) -> bool:
    return value is not None and value.strip().lower() not in {"", "0", "false", "no", "off"}


def _color_depth(env: Mapping[str, str], stdout_tty: bool) -> ColorDepth:
    if env.get("NO_COLOR", "") != "":  # no-color.org: any non-empty value disables colour
        return "none"
    term = env.get("TERM", "")
    forced = _truthy(env.get("FORCE_COLOR"))
    if term == "dumb" and not forced:
        return "none"
    if not stdout_tty and not forced:
        return "none"
    colorterm = env.get("COLORTERM", "").lower()
    if colorterm in {"truecolor", "24bit"} or env.get("WT_SESSION"):
        return "truecolor"
    if "256color" in term or env.get("TERM_PROGRAM") in {"iTerm.app", "Apple_Terminal"}:
        return "256"
    return "standard"


def _unicode_ok(env: Mapping[str, str], encoding: str | None, platform: str) -> bool:
    setting = env.get("FORGE_UNICODE", "").lower()
    if setting in {"1", "always", "true"}:
        return True
    if setting in {"0", "never", "false"}:
        return False
    if "utf" not in (encoding or "").lower():
        return False
    if env.get("TERM") == "linux":  # the Linux virtual console lacks many glyphs
        return False
    if platform.startswith("win"):
        # Legacy conhost renders boxes and tick marks badly; Windows Terminal and VS Code are fine.
        return bool(env.get("WT_SESSION") or env.get("TERM_PROGRAM") or env.get("ANSICON"))
    return True


def detect(
    env: Mapping[str, str] | None = None,
    stdout: TextIO | None = None,
    stdin: TextIO | None = None,
    platform: str | None = None,
) -> Capabilities:
    env = os.environ if env is None else env
    out = stdout if stdout is not None else sys.stdout
    inp = stdin if stdin is not None else sys.stdin
    stdout_tty = _isatty(out)
    stdin_tty = _isatty(inp)
    width = _width(env, out, stdout_tty)
    return Capabilities(
        stdout_tty=stdout_tty,
        stdin_tty=stdin_tty,
        color=_color_depth(env, stdout_tty),
        unicode=_unicode_ok(env, getattr(out, "encoding", None), platform or sys.platform),
        width=width,
        ci=any(_truthy(env.get(name)) for name in CI_VARIABLES),
        reduced_motion=_truthy(env.get("FORGE_REDUCED_MOTION")) or _truthy(env.get("NO_MOTION")),
    )


def _isatty(stream: TextIO) -> bool:
    try:
        return bool(stream.isatty())
    except (AttributeError, ValueError):  # closed or exotic stream
        return False


def _width(env: Mapping[str, str], out: TextIO, tty: bool) -> int:
    raw = env.get("COLUMNS", "")
    if raw.isdigit() and int(raw) >= MIN_WIDTH:
        return int(raw)
    if tty:
        return max(MIN_WIDTH, shutil.get_terminal_size((DEFAULT_WIDTH, 24)).columns)
    return DEFAULT_WIDTH
