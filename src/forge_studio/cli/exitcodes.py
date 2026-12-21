"""Exit codes of the ``forge`` command. The table is part of the public contract (docs/cli.md)."""

from __future__ import annotations

from enum import IntEnum


class Exit(IntEnum):
    OK = 0
    FAILED = 1  # the operation ran and failed
    USAGE = 2  # bad arguments or options (also what Click uses)
    UNAVAILABLE = 3  # something the command needs is missing (Blender, an optional extra)
    REFUSED = 4  # a confirmation or opt-in was required and not given
    NOT_FOUND = 5  # the named tool, client, theme or file does not exist
    INTERRUPTED = 130  # Ctrl-C


EXIT_TABLE: tuple[tuple[int, str, str], ...] = (
    (Exit.OK, "ok", "The command did what was asked."),
    (Exit.FAILED, "failed", "The operation ran and failed (see the error message)."),
    (Exit.USAGE, "usage", "Invalid arguments or options."),
    (Exit.UNAVAILABLE, "unavailable", "A required program or optional extra is missing."),
    (Exit.REFUSED, "refused", "A confirmation or opt-in flag was needed and was not given."),
    (Exit.NOT_FOUND, "not-found", "The named tool, client, theme or file does not exist."),
    (Exit.INTERRUPTED, "interrupted", "Stopped with Ctrl-C."),
)

# Stable error codes (``ForgeError.code``) mapped to the exit code a script should see.
_CODE_TO_EXIT: dict[str, Exit] = {
    "VALIDATION_ERROR": Exit.USAGE,
    "CONFIG_INVALID": Exit.USAGE,
    "BLENDER_NOT_FOUND": Exit.UNAVAILABLE,
    "WORKER_START_FAILED": Exit.UNAVAILABLE,
    "UNSUPPORTED_FEATURE": Exit.UNAVAILABLE,
    "TUNNEL_NOT_FOUND": Exit.UNAVAILABLE,
}


def exit_for_error_code(code: str) -> Exit:
    if code in _CODE_TO_EXIT:
        return _CODE_TO_EXIT[code]
    if code.endswith("_NOT_FOUND") or code == "NOT_FOUND":
        return Exit.NOT_FOUND
    return Exit.FAILED
