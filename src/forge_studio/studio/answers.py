"""What every route of the Studio's server shares: reading what the page sends, and answering it."""

from __future__ import annotations

import errno
from collections.abc import Awaitable, Callable
from typing import Any, TypeVar

from pydantic import BaseModel, ConfigDict, ValidationError
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from forge_studio.errors import ForgeError, NotFound, StudioError
from forge_studio.logging_setup import get_logger

log = get_logger("studio.server")

NOT_LIKE_THIS = "The app sent something it should not."
DISK = {errno.ENOSPC, errno.EROFS, errno.EIO}
INTERNAL = {"code": "INTERNAL_ERROR", "hint": "The log has the details.",
            "message": "Something went wrong inside Forge Studio.", "action": None}  # fmt: skip


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


Handler = Callable[[Request], Awaitable[Any]]
Register = Callable[..., Callable[[Handler], Handler]]
BodyT = TypeVar("BodyT", bound=BaseModel)


async def read(request: Request, model: type[BodyT]) -> BodyT:
    try:
        return model.model_validate(await request.json())
    except (ValueError, ValidationError) as exc:
        raise StudioError(NOT_LIKE_THIS, code="BAD_REQUEST") from exc


async def read_bytes(request: Request, most: int) -> bytes:
    data = bytearray()
    async for piece in request.stream():
        data += piece
        if len(data) > most:
            raise StudioError(f"This file is too large. At most {most // 2**20} MB.")
    return bytes(data)


def answering(handler: Handler) -> Handler:
    """Turn results and known errors into JSON. Unknown errors stay in the log."""

    async def answer(request: Request) -> Response:
        try:
            result = await handler(request)
        except ForgeError as exc:
            problem = {"code": exc.code, "message": exc.message, "hint": exc.hint,
                       "action": getattr(exc, "action", None)}  # fmt: skip
            status = 404 if isinstance(exc, NotFound) else 409
            return JSONResponse({"error": problem}, status_code=status)
        except OSError as exc:
            log.exception("%s failed", request.url.path)
            if exc.filename is None and exc.errno not in DISK:
                return JSONResponse({"error": INTERNAL}, status_code=500)
            where = f" ({exc.filename})" if exc.filename else ""
            problem = {"code": "FILE_REFUSED", "action": None,
                       "message": "The computer refused to read or write a file.",
                       "hint": f"The computer says: {exc.strerror or exc}{where}"}  # fmt: skip
            return JSONResponse({"error": problem}, status_code=409)
        except Exception:
            log.exception("%s failed", request.url.path)
            return JSONResponse({"error": INTERNAL}, status_code=500)
        return result if isinstance(result, Response) else JSONResponse(result or {})

    return answer
