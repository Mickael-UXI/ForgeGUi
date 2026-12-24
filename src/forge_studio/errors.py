"""Structured error hierarchy with stable, documented error codes.

Why: tools must fail loudly and helpfully. Every error carries a stable ``code`` (safe for
clients to branch on), a human ``message``, an actionable ``hint`` and optional ``details``.
Stack traces never reach the client; they are logged server-side under a correlation id.
"""

from __future__ import annotations

from typing import Any, ClassVar


class ForgeError(Exception):
    """Base class for every error that is meant to be shown to an MCP client."""

    code: str = "FORGE_ERROR"
    default_hint: ClassVar[str | None] = None

    def __init__(
        self,
        message: str,
        *,
        hint: str | None = None,
        details: dict[str, Any] | None = None,
        code: str | None = None,
    ) -> None:
        super().__init__(message)
        if code is not None:  # lets a stored job failure be re-raised with its original code
            self.code = code
        self.message = message
        self.hint = hint if hint is not None else self.default_hint
        self.details: dict[str, Any] = details or {}

    def to_payload(self, correlation_id: str | None = None) -> dict[str, Any]:
        """Serialise to the structured error payload returned to clients."""
        return {
            "code": self.code,
            "message": self.message,
            "hint": self.hint,
            "details": self.details,
            "correlation_id": correlation_id,
        }


class ConfigError(ForgeError):
    code = "CONFIG_INVALID"
    default_hint = "Run `forge-studio-mcp doctor` to see the resolved configuration."


class ClientConfigError(ForgeError):
    """An AI client's configuration could not be read or changed. The file is left as it was."""

    code = "CLIENT_CONFIG_ERROR"


class ValidationFailed(ForgeError):
    code = "VALIDATION_ERROR"


class LimitExceeded(ForgeError):
    code = "LIMIT_EXCEEDED"
    default_hint = "Lower the requested value or raise the limit in forge.toml ([limits])."


class PathNotAllowed(ForgeError):
    code = "PATH_NOT_ALLOWED"
    default_hint = "Use a path inside FORGE_HOME or a configured import/export directory."


class FileExists(ForgeError):
    code = "FILE_EXISTS"
    default_hint = "Pass overwrite=true to replace it, or choose another name."


class NotFound(ForgeError):
    code = "NOT_FOUND"


class ObjectNotFound(NotFound):
    code = "OBJECT_NOT_FOUND"
    default_hint = "Call forge_inspect_scene to list the objects that exist right now."


class ProjectNotFound(NotFound):
    code = "PROJECT_NOT_FOUND"
    default_hint = "Call forge_list_projects to see the available projects."


class AssetNotFound(NotFound):
    code = "ASSET_NOT_FOUND"
    default_hint = "Call forge_list_assets to see the registered assets."


class MaterialNotFound(NotFound):
    code = "MATERIAL_NOT_FOUND"
    default_hint = "Call forge_inspect_material with all_materials=true to list the materials."


class MaterialExists(ForgeError):
    code = "MATERIAL_EXISTS"
    default_hint = "Pass overwrite=true to rebuild it, or choose another material name."


class TextureNotFound(NotFound):
    code = "TEXTURE_NOT_FOUND"
    default_hint = (
        "Check the file path. Textures must be inside FORGE_HOME or a configured import directory."
    )


class UvMissing(ForgeError):
    code = "UV_MISSING"
    default_hint = "Create UVs first with forge_generate_uv, then try again."


class QcReportNotFound(NotFound):
    code = "QC_REPORT_NOT_FOUND"
    default_hint = "Create one with forge_validate_asset (it is stored unless dry_run is set)."


class SnapshotNotFound(NotFound):
    code = "SNAPSHOT_NOT_FOUND"
    default_hint = "List snapshots with forge_list_snapshots."


class LibraryEntryNotFound(NotFound):
    code = "LIBRARY_ENTRY_NOT_FOUND"
    default_hint = "List the stored materials with forge_material_library_list."


class LibraryEntryInvalid(ForgeError):
    code = "LIBRARY_ENTRY_INVALID"
    default_hint = (
        "The library entry is damaged or was edited by hand. Restore it from a backup or "
        "re-save the material with forge_material_library_save (overwrite=true)."
    )


class ToolNotFound(NotFound):
    code = "TOOL_NOT_FOUND"
    default_hint = "Call forge_search_tools to find a tool by what it does."


class ConfirmationRequired(ForgeError):
    """A tool that can overwrite or delete something was called without an explicit yes."""

    code = "CONFIRMATION_REQUIRED"


class GatewayError(ForgeError):
    """The remote gateway cannot do what was asked."""

    code = "GATEWAY_ERROR"


class TunnelNotFound(NotFound):
    code = "TUNNEL_NOT_FOUND"


class GatewayClientNotFound(NotFound):
    code = "GATEWAY_CLIENT_NOT_FOUND"


class GatewayClientExists(ForgeError):
    code = "GATEWAY_CLIENT_EXISTS"


class StudioError(ForgeError):
    """The Studio app cannot do what was asked."""

    code = "STUDIO_ERROR"


class AccountError(StudioError):
    """An AI account is not connected, was refused or reached a limit.

    ``action`` tells the app which button helps: "connect", "manage_usage" or None.
    ``back_at`` is when a limit ends, in seconds since 1970, if the service said so.
    """

    code = "ACCOUNT_ERROR"

    def __init__(
        self,
        message: str,
        *,
        action: str | None = None,
        back_at: float | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(message, **kwargs)
        self.action = action
        self.back_at = back_at


class JobNotFound(NotFound):
    code = "JOB_NOT_FOUND"
    default_hint = "Call forge_list_jobs to see recent jobs."


class ProjectExists(ForgeError):
    code = "PROJECT_EXISTS"
    default_hint = "Choose another name or open the existing project with forge_open_project."


class NoActiveProject(ForgeError):
    code = "NO_ACTIVE_PROJECT"
    default_hint = "Call forge_create_project or forge_open_project first."


class BlenderNotFound(ForgeError):
    code = "BLENDER_NOT_FOUND"
    default_hint = (
        "Install Blender (https://www.blender.org/download/) and set FORGE_BLENDER_PATH to the "
        "executable, or install the bpy extra: pip install 'forge-studio-mcp[bpy]'."
    )


class WorkerStartFailed(ForgeError):
    code = "WORKER_START_FAILED"
    default_hint = "Run `forge-studio-mcp doctor`; check the log file for the worker's stderr."


class WorkerCrashed(ForgeError):
    code = "WORKER_CRASHED"
    default_hint = (
        "The Blender worker exited unexpectedly and was restarted from the last autosave. "
        "Retry the call; if it keeps happening, reduce scene size or check the logs."
    )


class WorkerTimeout(ForgeError):
    code = "WORKER_TIMEOUT"
    default_hint = "Raise [worker].command_timeout_s or simplify the request."


class UnknownCommand(ForgeError):
    code = "UNKNOWN_COMMAND"


class CommandFailed(ForgeError):
    """A command ran inside Blender and reported an error."""

    code = "COMMAND_FAILED"


class JobCancelled(ForgeError):
    code = "JOB_CANCELLED"


class JobTimedOut(ForgeError):
    code = "JOB_TIMED_OUT"
    default_hint = "Raise [jobs].default_timeout_s or pass a larger timeout_s."


class UnsupportedFormat(ForgeError):
    code = "UNSUPPORTED_FORMAT"


class UnsupportedFeature(ForgeError):
    code = "UNSUPPORTED_FEATURE"
    default_hint = "See docs/SUPPORT_MATRIX.md for what this Blender build and server support."


class RoundtripFailed(ForgeError):
    code = "ROUNDTRIP_FAILED"
    default_hint = (
        "The exported file did not re-import with matching geometry; inspect the details."
    )


class InternalError(ForgeError):
    """Wraps unexpected exceptions so clients never see tracebacks."""

    code = "INTERNAL_ERROR"
    default_hint = "This is a bug. Report it with the correlation_id and the log excerpt."


def all_error_codes() -> dict[str, str]:
    """Return ``{code: class name}`` for every public ForgeError (used by docs and tests)."""
    result: dict[str, str] = {}
    stack: list[type[ForgeError]] = [ForgeError]
    while stack:
        cls = stack.pop()
        result[cls.code] = cls.__name__
        stack.extend(cls.__subclasses__())
    return dict(sorted(result.items()))
