"""Command registry with a light parameter schema.

Why: the runtime must only ever execute *registered, named* functions. There is no ``exec`` or
``eval`` of client strings anywhere. Parameters are validated here a second time (the server
validates with Pydantic first) so the runtime is safe and testable on its own.
"""

from __future__ import annotations

import hashlib
import math
import os
import time
from typing import Any, Callable

from blender_runtime import fsguard
from blender_runtime.protocol import (
    ERR_CANCELLED,
    ERR_COMMAND_FAILED,
    ERR_FORBIDDEN_PATH,
    ERR_INVALID_PARAMS,
    ERR_NOT_FOUND,
    ERR_UNKNOWN_COMMAND,
)


class CommandError(Exception):
    """A failure that is reported to the caller with a stable code."""

    rpc_code = ERR_COMMAND_FAILED
    forge_code = "COMMAND_FAILED"

    def __init__(self, message: str, data: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.data = data or {}


class InvalidParams(CommandError):
    rpc_code = ERR_INVALID_PARAMS
    forge_code = "VALIDATION_ERROR"


class UnknownCommand(CommandError):
    rpc_code = ERR_UNKNOWN_COMMAND
    forge_code = "UNKNOWN_COMMAND"


class Cancelled(CommandError):
    rpc_code = ERR_CANCELLED
    forge_code = "JOB_CANCELLED"


class ForbiddenPath(CommandError):
    rpc_code = ERR_FORBIDDEN_PATH
    forge_code = "PATH_NOT_ALLOWED"


class UnsupportedFormat(CommandError):
    forge_code = "UNSUPPORTED_FORMAT"


class LimitExceeded(CommandError):
    forge_code = "LIMIT_EXCEEDED"


class UnsupportedFeature(CommandError):
    forge_code = "UNSUPPORTED_FEATURE"


class NotFound(CommandError):
    rpc_code = ERR_NOT_FOUND
    forge_code = "OBJECT_NOT_FOUND"


class MaterialNotFound(NotFound):
    forge_code = "MATERIAL_NOT_FOUND"


class MaterialExists(CommandError):
    forge_code = "MATERIAL_EXISTS"


class TextureNotFound(NotFound):
    forge_code = "TEXTURE_NOT_FOUND"


class MissingUV(CommandError):
    forge_code = "UV_MISSING"


# --- parameter schema ---------------------------------------------------------------------

_MISSING = object()


class Field:
    """One parameter: type check, optional range/choices, default."""

    def __init__(
        self,
        kind: str,
        *,
        required: bool = False,
        default: Any = None,
        minimum: float | None = None,
        maximum: float | None = None,
        choices: tuple[str, ...] | None = None,
        length: int | None = None,
        item: "Field | None" = None,
        max_items: int = 10_000,
        max_len: int = 4096,
    ) -> None:
        self.kind = kind
        self.required = required
        self.default = default
        self.minimum = minimum
        self.maximum = maximum
        self.choices = choices
        self.length = length
        self.item = item
        self.max_items = max_items
        self.max_len = max_len

    def check(self, name: str, value: Any) -> Any:
        k = self.kind
        if k == "str":
            if not isinstance(value, str):
                raise InvalidParams("%s must be a string" % name)
            if len(value) > self.max_len:
                raise InvalidParams("%s is longer than %d characters" % (name, self.max_len))
            if self.choices is not None and value not in self.choices:
                raise InvalidParams(
                    "%s must be one of %s" % (name, ", ".join(self.choices)),
                    {"choices": list(self.choices)},
                )
            return value
        if k == "bool":
            if not isinstance(value, bool):
                raise InvalidParams("%s must be a boolean" % name)
            return value
        if k in ("int", "num"):
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise InvalidParams("%s must be a number" % name)
            if k == "int" and int(value) != value:
                raise InvalidParams("%s must be an integer" % name)
            number = int(value) if k == "int" else float(value)
            if not math.isfinite(number):
                raise InvalidParams("%s must be finite" % name)
            if self.minimum is not None and number < self.minimum:
                raise InvalidParams("%s must be >= %s" % (name, self.minimum))
            if self.maximum is not None and number > self.maximum:
                raise InvalidParams("%s must be <= %s" % (name, self.maximum))
            return number
        if k == "list":
            if not isinstance(value, (list, tuple)):
                raise InvalidParams("%s must be a list" % name)
            if self.length is not None and len(value) != self.length:
                raise InvalidParams("%s must have exactly %d items" % (name, self.length))
            if len(value) > self.max_items:
                raise InvalidParams("%s has more than %d items" % (name, self.max_items))
            if self.item is None:
                return list(value)
            return [self.item.check("%s[%d]" % (name, i), v) for i, v in enumerate(value)]
        if k == "dict":
            if not isinstance(value, dict):
                raise InvalidParams("%s must be an object" % name)
            return value
        if k == "any":
            return value
        raise AssertionError("unknown field kind %s" % k)


class S:
    """Field constructors, so command declarations read like a schema."""

    @staticmethod
    def str(**kw: Any) -> Field:
        return Field("str", **kw)

    @staticmethod
    def int(**kw: Any) -> Field:
        return Field("int", **kw)

    @staticmethod
    def num(**kw: Any) -> Field:
        return Field("num", **kw)

    @staticmethod
    def bool(**kw: Any) -> Field:
        return Field("bool", **kw)

    @staticmethod
    def vec(length: int, **kw: Any) -> Field:
        return Field("list", length=length, item=Field("num"), **kw)

    @staticmethod
    def list_of(item: Field, **kw: Any) -> Field:
        return Field("list", item=item, **kw)

    @staticmethod
    def dict(**kw: Any) -> Field:
        return Field("dict", **kw)

    @staticmethod
    def any(**kw: Any) -> Field:
        return Field("any", **kw)


def validate_params(schema: dict[str, Field], params: Any) -> dict[str, Any]:
    if not isinstance(params, dict):
        raise InvalidParams("params must be an object")
    unknown = sorted(set(params) - set(schema))
    if unknown:
        raise InvalidParams("unknown parameter(s): %s" % ", ".join(unknown), {"unknown": unknown})
    cleaned: dict[str, Any] = {}
    for name, field in schema.items():
        value = params.get(name, _MISSING)
        if value is _MISSING or value is None:
            if field.required:
                raise InvalidParams("missing required parameter: %s" % name)
            cleaned[name] = field.default
        else:
            cleaned[name] = field.check(name, value)
    return cleaned


# --- command context and registry ---------------------------------------------------------


class CommandContext:
    """Passed to every command: progress, cooperative cancellation, warnings, artifacts."""

    def __init__(
        self,
        progress_cb: Callable[[float, str], None] | None = None,
        cancel_check: Callable[[], bool] | None = None,
    ) -> None:
        self._progress_cb = progress_cb
        self._cancel_check = cancel_check
        self.warnings: list[str] = []
        self.artifacts: list[dict[str, Any]] = []
        self.metrics: dict[str, Any] = {}

    def progress(self, fraction: float, stage: str) -> None:
        if self._progress_cb is not None:
            self._progress_cb(max(0.0, min(1.0, fraction)), stage)

    def check_cancelled(self) -> None:
        if self._cancel_check is not None and self._cancel_check():
            raise Cancelled("command cancelled by caller")

    def warn(self, message: str) -> None:
        self.warnings.append(message)

    def add_artifact(self, path: str, kind: str) -> dict[str, Any]:
        digest = hashlib.sha256()
        with open(path, "rb") as handle:
            for block in iter(lambda: handle.read(1 << 20), b""):
                digest.update(block)
        artifact = {
            "path": path,
            "kind": kind,
            "size_bytes": os.path.getsize(path),
            "sha256": digest.hexdigest(),
        }
        self.artifacts.append(artifact)
        return artifact


class CommandSpec:
    def __init__(
        self,
        name: str,
        func: Callable[[CommandContext, dict[str, Any]], dict[str, Any]],
        schema: dict[str, Field],
        version: int,
        mutating: bool,
    ) -> None:
        self.name = name
        self.func = func
        self.schema = schema
        self.version = version
        self.mutating = mutating


_REGISTRY: dict[str, CommandSpec] = {}


def command(
    name: str,
    schema: dict[str, Field] | None = None,
    *,
    version: int = 1,
    mutating: bool = False,
) -> Callable[[Callable[..., dict[str, Any]]], Callable[..., dict[str, Any]]]:
    """Register ``func(ctx, params) -> data`` under ``name`` (e.g. ``modeling.create_primitive``)."""

    def decorator(func: Callable[..., dict[str, Any]]) -> Callable[..., dict[str, Any]]:
        if name in _REGISTRY:
            raise RuntimeError("duplicate command registration: %s" % name)
        _REGISTRY[name] = CommandSpec(name, func, schema or {}, version, mutating)
        return func

    return decorator


def list_commands() -> list[dict[str, Any]]:
    return [
        {"name": s.name, "version": s.version, "mutating": s.mutating}
        for s in sorted(_REGISTRY.values(), key=lambda s: s.name)
    ]


def get_spec(name: str) -> CommandSpec | None:
    return _REGISTRY.get(name)


def check_path(path: str) -> str:
    """Validate a path against the filesystem guard, mapping failures to ``ForbiddenPath``."""
    try:
        return fsguard.check(path)
    except PermissionError as exc:
        raise ForbiddenPath(str(exc), {"path": path}) from exc


def dispatch(
    name: str, params: Any, ctx: CommandContext, expected_version: int | None = None
) -> dict[str, Any]:
    """Run a registered command and wrap its data with warnings, metrics and artifacts."""
    spec = _REGISTRY.get(name)
    if spec is None:
        raise UnknownCommand("unknown command: %s" % name, {"command": name})
    if expected_version is not None and expected_version != spec.version:
        raise InvalidParams(
            "command %s is version %d but the caller expects %d"
            % (name, spec.version, expected_version)
        )
    cleaned = validate_params(spec.schema, params)
    started = time.perf_counter()
    data = spec.func(ctx, cleaned)
    ctx.metrics["elapsed_ms"] = round((time.perf_counter() - started) * 1000.0, 2)
    return {
        "ok": True,
        "command": name,
        "command_version": spec.version,
        "data": data,
        "warnings": ctx.warnings,
        "metrics": ctx.metrics,
        "artifacts": ctx.artifacts,
    }
