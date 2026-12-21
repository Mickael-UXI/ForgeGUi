"""Options and helpers shared by the command modules."""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated

import typer

from forge_studio.cli.exitcodes import Exit
from forge_studio.cli.runner import CliError
from forge_studio.cli.runtime import CliState

JsonOption = Annotated[
    bool, typer.Option("--json", help="Print one JSON document instead of text.")
]


class ToolProfile(StrEnum):
    core = "core"
    modeling = "modeling"
    game = "game"
    scene = "scene"
    full = "full"


YesOption = Annotated[bool, typer.Option("--yes", "-y", help="Do not ask for confirmation.")]
DryRunOption = Annotated[
    bool, typer.Option("--dry-run", help="Show what would change; write nothing.")
]


def require_consent(state: CliState, question: str, *, yes: bool, how: str) -> None:
    """Return when the user agreed (``--yes`` or an interactive yes), otherwise refuse.

    Never prompts when nobody can answer: a script gets exit code 4 and the flag to add.
    """
    if yes:
        return
    if not state.can_prompt:
        raise CliError(
            "CONFIRMATION_REQUIRED",
            f"{question} This needs a confirmation and none can be asked for here.",
            hint=how,
            exit_code=Exit.REFUSED,
        )
    if not typer.confirm(question, default=False, err=True):
        raise CliError("ABORTED", "Aborted; nothing was changed.", exit_code=Exit.REFUSED)
