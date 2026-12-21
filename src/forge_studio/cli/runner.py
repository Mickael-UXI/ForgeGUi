"""Command plumbing: the result type, error rendering and the stable ``--json`` envelope.

Every ``forge`` command returns an :class:`Outcome`. In ``--json`` mode the *only* thing written to
stdout is one JSON document, so scripts never have to scrape text:

    {"schema": 1, "ok": true, "command": "doctor", "data": {...}, "warnings": [], "error": null}

On failure ``ok`` is false, ``data`` may still hold partial results and ``error`` carries ``code``,
``message``, ``hint`` and ``details``. Human errors, warnings and logs go to stderr.
"""

from __future__ import annotations

import functools
import json
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

import typer
from rich.text import Text

from forge_studio.cli.exitcodes import Exit, exit_for_error_code
from forge_studio.errors import ForgeError
from forge_studio.security.secrets import redact

if TYPE_CHECKING:
    from forge_studio.cli.runtime import CliState

JSON_SCHEMA_VERSION = 1


class CliError(Exception):
    """A problem the user can fix: what happened, and what to run next."""

    def __init__(
        self,
        code: str,
        message: str,
        *,
        hint: str | None = None,
        exit_code: int = Exit.FAILED,
        details: dict[str, Any] | None = None,
        data: Any = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.hint = hint
        self.exit_code = exit_code
        self.details = details or {}
        self.data = data


@dataclass
class Outcome:
    data: Any = None
    human: Callable[[CliState], None] | None = None
    exit_code: int = Exit.OK
    warnings: list[str] = field(default_factory=list)
    error: CliError | None = None
    keep_secrets: bool = False  # only for commands whose purpose is to show a new token once


def json_document(command: str, outcome: Outcome) -> dict[str, Any]:
    error = outcome.error
    return {
        "schema": JSON_SCHEMA_VERSION,
        "ok": error is None and outcome.exit_code == Exit.OK,
        "command": command,
        "data": outcome.data,
        "warnings": outcome.warnings,
        "error": None
        if error is None
        else {
            "code": error.code,
            "message": error.message,
            "hint": error.hint,
            "details": error.details,
        },
    }


def write_json(document: dict[str, Any], *, keep_secrets: bool = False) -> None:
    """Machine output: no colour, no wrapping, ASCII-safe (any code page), secrets redacted."""
    shown = document if keep_secrets else redact(document)
    sys.stdout.write(json.dumps(shown, indent=2, ensure_ascii=True, default=str) + "\n")
    sys.stdout.flush()


def render_error(state: CliState, error: CliError) -> None:
    line = Text(f"{state.icon('fail')} error [{error.code}] ", style="forge.error")
    line.append(error.message, style="default")
    state.err.print(line, soft_wrap=True)
    if error.hint:
        hint = Text("  next: ", style="forge.muted")
        hint.append(error.hint, style="default")
        state.err.print(hint, soft_wrap=True)


def emit(state: CliState, command_name: str, outcome: Outcome) -> int:
    if state.json_mode:
        write_json(json_document(command_name, outcome), keep_secrets=outcome.keep_secrets)
        return int(outcome.exit_code)
    if outcome.human is not None and not state.quiet:
        outcome.human(state)
    for warning in outcome.warnings:
        line = Text(f"{state.icon('warn')} ", style="forge.warn")
        line.append(warning, style="default")
        state.err.print(line, soft_wrap=True)
    if outcome.error is not None:
        render_error(state, outcome.error)
    return int(outcome.exit_code)


def error_outcome(error: CliError) -> Outcome:
    return Outcome(data=error.data, error=error, exit_code=error.exit_code)


def from_forge_error(exc: ForgeError) -> CliError:
    return CliError(
        exc.code,
        exc.message,
        hint=exc.hint,
        exit_code=exit_for_error_code(exc.code),
        details=dict(exc.details or {}),
    )


def command(name: str) -> Callable[[Callable[..., Outcome]], Callable[..., None]]:
    """Wrap a Typer command body: honour ``--json``, map errors, set the exit code.

    The body takes ``ctx: typer.Context`` and usually ``json_out: JsonOption``.
    """

    def decorator(body: Callable[..., Outcome]) -> Callable[..., None]:
        @functools.wraps(body)
        def wrapper(*args: Any, **kwargs: Any) -> None:
            state: CliState = kwargs["ctx"].obj
            if kwargs.get("json_out"):
                state.json_mode = True
            try:
                outcome = body(*args, **kwargs)
            except CliError as exc:
                outcome = error_outcome(exc)
            except ForgeError as exc:
                outcome = error_outcome(from_forge_error(exc))
            except KeyboardInterrupt:
                stopped = CliError("INTERRUPTED", "Interrupted.", exit_code=Exit.INTERRUPTED)
                outcome = error_outcome(stopped)
            raise typer.Exit(emit(state, name, outcome))

        return wrapper

    return decorator
