"""What the app wrote down for itself, read again at the next start."""

from __future__ import annotations

from pathlib import Path
from typing import TypeVar

from pydantic import BaseModel, ValidationError

from forge_studio.errors import GatewayError
from forge_studio.gateway.files import read_private_json
from forge_studio.logging_setup import get_logger

log = get_logger("studio.kept")
ModelT = TypeVar("ModelT", bound=BaseModel)


def read_kept(path: Path, model: type[ModelT]) -> ModelT:
    """The content, or a fresh one. The power can go out while a file is written, and that must
    not keep the app from opening: a damaged file is set aside, where it can still be repaired.
    A file that the system refuses to read is no such file; writing over it would lose it."""
    try:
        return model.model_validate(read_private_json(path) or {})
    except GatewayError as exc:
        if isinstance(exc.__cause__, OSError):
            raise
        log.warning("%s Starting afresh.", exc.message)
    except ValidationError as exc:
        log.warning("%s is damaged, starting afresh: %s", path, exc)
    aside = path.with_name(f"{path.name}.damaged")
    try:
        path.replace(aside)
    except OSError as exc:
        log.warning("%s cannot be set aside: %s", path, exc)
    return model()
