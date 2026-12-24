"""Layered configuration.

Precedence (later overrides earlier): built-in defaults -> ``forge.toml`` in the project
directory -> user config dir (``platformdirs``) -> ``FORGE_*`` environment variables -> CLI flags.

Why a hand-rolled merge instead of pydantic-settings: the order of layers is part of our
public contract and must be unit-testable with plain dicts, without touching the real
environment or filesystem.
"""

from __future__ import annotations

import os
import shlex
import tomllib
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

import platformdirs
from pydantic import BaseModel, ConfigDict, Field, SecretStr, ValidationError

from forge_studio.errors import ConfigError

APP_NAME = "forge-studio-mcp"
CONFIG_FILENAME = "forge.toml"

# Blender versions the maintainers test against. Anything older only gets a warning.
MIN_TESTED_BLENDER = (4, 2)


class _Section(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)


class BlenderSettings(_Section):
    mode: Literal["auto", "binary", "bpy"] = Field(
        "auto",
        description="auto: a Blender executable if found, else the bpy module. "
        "binary / bpy force one launcher (useful when both are installed).",
    )
    path: Path | None = Field(None, description="Path to the Blender executable.")
    bpy_python: Path | None = Field(
        None,
        description="Python interpreter that has the `bpy` module installed. Used instead of a "
        "Blender executable when set and no Blender path is configured.",
    )


class WorkerSettings(_Section):
    startup_timeout_s: float = Field(60.0, gt=0, le=600)
    command_timeout_s: float = Field(300.0, gt=0, le=7200)
    shutdown_grace_s: float = Field(5.0, ge=0, le=60)
    max_frame_mb: int = Field(64, ge=1, le=1024, description="Largest RPC frame accepted.")
    autosave: bool = Field(True, description="Autosave the scene after mutating commands.")
    autosave_min_interval_s: float = Field(2.0, ge=0, le=3600)
    launch_prefix: list[str] = Field(
        default_factory=list,
        description='Operator-defined argv prefix, e.g. ["xvfb-run", "-a"] for OpenGL renders '
        "on a headless Linux box. Never taken from MCP clients.",
    )
    cancel_grace_s: float = Field(3.0, ge=0, le=60)


class LimitsSettings(_Section):
    max_objects: int = Field(2000, ge=1)
    max_tris: int = Field(5_000_000, ge=1)
    max_primitive_segments: int = Field(512, ge=3)
    max_text_chars: int = Field(200, ge=1)
    max_texture_px: int = Field(8192, ge=16)
    max_render_px: int = Field(4096, ge=16)
    max_render_samples: int = Field(4096, ge=1)
    max_file_mb: int = Field(512, ge=1)
    tmp_cap_mb: int = Field(2048, ge=1)


class JobsSettings(_Section):
    max_concurrent: int = Field(4, ge=1, le=64)
    default_timeout_s: float = Field(600.0, gt=0)


class ProjectsSettings(_Section):
    backup_retention: int = Field(10, ge=1, le=1000)
    tmp_ttl_s: int = Field(86_400, ge=60)
    auto_snapshot_retention: int = Field(
        10, ge=1, le=1000, description="Automatic pre-edit snapshots kept per project."
    )
    max_snapshots: int = Field(
        50, ge=1, le=10_000, description="Named (manual) snapshots allowed per project."
    )


ProfileName = Literal["core", "modeling", "game", "scene", "full"]


class ToolsSettings(_Section):
    profile: ProfileName = Field(
        "full",
        description="Which tools clients are shown (see docs/tool-profiles.md). Hidden tools stay "
        "reachable through forge_search_tools and forge_call_tool.",
    )


class HttpSettings(_Section):
    host: str = "127.0.0.1"
    port: int = Field(8765, ge=1, le=65535)
    token: SecretStr | None = None
    allow_remote: bool = Field(
        False, description="Permit binding to a non-loopback address (requires a token)."
    )


class StudioSettings(_Section):
    """The desktop app (``forge studio``). It listens on this computer only."""

    port: int = Field(0, ge=0, le=65535, description="0 picks a free port at every start.")
    profile: ProfileName | None = Field(
        None,
        description="Give the agents the tools of this profile whatever they are asked. Empty: "
        "those that fit the request, and they open others themselves.",
    )
    max_steps: int | None = Field(
        None,
        ge=1,
        le=500,
        description="Tool calls one agent may make per turn. Empty: as many as the work needs, "
        "unless it goes in circles.",
    )
    max_tokens_per_run: int = Field(
        2_000_000, ge=1_000, description="A run stops when its agents have used this many tokens."
    )
    claude_path: Path | None = Field(
        None, description="The claude program, when it is not found by itself."
    )
    cloud_url: str = Field(
        "",
        description="Address of the Supabase project for sign-in and the marketplace, e.g. "
        "https://xxxx.supabase.co. Empty leaves sign-in off and the app open.",
    )
    cloud_key: str = Field(
        "",
        description="The project's publishable (anon) key. It is meant to be public; never the "
        "secret or service_role key.",
    )
    roblox_client: str = Field(
        "",
        pattern=r"^\d*$",
        description="Public client id of your OAuth app at Roblox, for signing in there. Empty "
        "leaves the way with an API key of one's own.",
    )


class GatewaySettings(_Section):
    """The remote gateway (``forge gateway start``). It always needs a token, even on loopback."""

    host: str = "127.0.0.1"
    port: int = Field(8766, ge=1, le=65535)
    profile: ProfileName = Field("core", description="Which tools remote clients are shown.")
    requests_per_minute: int = Field(120, ge=1, le=100_000, description="Average for one client.")
    burst: int = Field(40, ge=1, le=10_000, description="Requests one client may send at once.")
    max_body_mb: int = Field(4, ge=1, le=64)
    allowed_origins: list[str] = Field(
        default_factory=list,
        description="Values of the Origin header that are accepted, for example https://example.com. "
        "Requests with any other origin are refused. Web pages still cannot read the answers.",
    )
    oauth_redirect_hosts: list[str] = Field(
        default_factory=lambda: ["chatgpt.com"],
        description="Sites an OAuth login may send the user back to. This computer always may.",
    )
    audit_max_mb: int = Field(5, ge=1, le=1024, description="Size of one audit file; 4 are kept.")


class LoggingSettings(_Section):
    level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    json_logs: bool = True
    to_file: bool = True
    file_max_bytes: int = Field(5_000_000, ge=10_000)
    file_backups: int = Field(3, ge=0, le=100)


class CliSettings(_Section):
    """Look and feel of the ``forge`` command. The MCP server ignores this section."""

    theme: str = Field("forge-dark", description="Theme name (built-in or FORGE_HOME/themes).")
    banner: bool = Field(True, description="Show the banner when `forge` runs with no arguments.")
    unicode: Literal["auto", "always", "never"] = Field(
        "auto", description="Use Unicode symbols; 'auto' detects the terminal's ability."
    )


class ForgeSettings(_Section):
    """Resolved configuration. Immutable by convention after :func:`load_settings`."""

    home: Path | None = Field(None, description="FORGE_HOME: root for projects, db and logs.")
    import_dirs: list[Path] = Field(default_factory=list)
    export_dirs: list[Path] = Field(default_factory=list)
    blender: BlenderSettings = Field(default_factory=BlenderSettings)
    worker: WorkerSettings = Field(default_factory=WorkerSettings)
    limits: LimitsSettings = Field(default_factory=LimitsSettings)
    jobs: JobsSettings = Field(default_factory=JobsSettings)
    projects: ProjectsSettings = Field(default_factory=ProjectsSettings)
    tools: ToolsSettings = Field(default_factory=ToolsSettings)
    http: HttpSettings = Field(default_factory=HttpSettings)
    gateway: GatewaySettings = Field(default_factory=GatewaySettings)
    studio: StudioSettings = Field(default_factory=StudioSettings)
    logging: LoggingSettings = Field(default_factory=LoggingSettings)
    cli: CliSettings = Field(default_factory=CliSettings)

    @property
    def resolved_home(self) -> Path:
        """The FORGE_HOME directory (never inside the repository by default)."""
        base = self.home if self.home is not None else Path(platformdirs.user_data_dir(APP_NAME))
        return base.expanduser().resolve()

    def redacted(self) -> dict[str, Any]:
        """Settings as plain JSON-safe data with secrets masked (for `doctor` and logs)."""
        data = self.model_dump(mode="json")
        http = data.get("http", {})
        if http.get("token"):
            http["token"] = "***redacted***"  # noqa: S105 - placeholder, not a secret
        data["resolved_home"] = str(self.resolved_home)
        return data


# --- environment mapping ------------------------------------------------------------------


def _split_paths(value: str) -> list[str]:
    return [p for p in value.split(os.pathsep) if p]


def _split_argv(value: str) -> list[str]:
    return shlex.split(value)


@dataclass(frozen=True)
class _EnvAlias:
    path: tuple[str, ...]
    parse: Callable[[str], Any] | None = None


# Friendly names documented in docs/env-vars.md. Generic FORGE_<SECTION>__<KEY> also works.
ENV_ALIASES: dict[str, _EnvAlias] = {
    "FORGE_HOME": _EnvAlias(("home",)),
    "FORGE_BLENDER_PATH": _EnvAlias(("blender", "path")),
    "FORGE_BLENDER_MODE": _EnvAlias(("blender", "mode"), str.lower),
    "FORGE_BPY_PYTHON": _EnvAlias(("blender", "bpy_python")),
    "FORGE_IMPORT_DIRS": _EnvAlias(("import_dirs",), _split_paths),
    "FORGE_EXPORT_DIRS": _EnvAlias(("export_dirs",), _split_paths),
    "FORGE_TOOL_PROFILE": _EnvAlias(("tools", "profile"), str.lower),
    "FORGE_LOG_LEVEL": _EnvAlias(("logging", "level"), str.upper),
    "FORGE_HTTP_HOST": _EnvAlias(("http", "host")),
    "FORGE_HTTP_PORT": _EnvAlias(("http", "port")),
    "FORGE_HTTP_TOKEN": _EnvAlias(("http", "token")),
    "FORGE_WORKER_LAUNCH_PREFIX": _EnvAlias(("worker", "launch_prefix"), _split_argv),
}

_LIST_VALUED = {
    ("worker", "launch_prefix"),
    ("import_dirs",),
    ("export_dirs",),
    ("gateway", "allowed_origins"),
    ("gateway", "oauth_redirect_hosts"),
}


def _set_path(target: dict[str, Any], path: tuple[str, ...], value: Any) -> None:
    node = target
    for key in path[:-1]:
        child = node.setdefault(key, {})
        if not isinstance(child, dict):
            raise ConfigError(f"Config key {'.'.join(path)!r} conflicts with a scalar value.")
        node = child
    node[path[-1]] = value


def env_to_dict(env: Mapping[str, str]) -> dict[str, Any]:
    """Translate ``FORGE_*`` variables into a nested settings dict."""
    result: dict[str, Any] = {}
    for name, raw in env.items():
        if not name.startswith("FORGE_") or raw == "":
            continue
        alias = ENV_ALIASES.get(name)
        if alias is not None:
            value: Any = alias.parse(raw) if alias.parse else raw
            _set_path(result, alias.path, value)
            continue
        parts = tuple(p.lower() for p in name[len("FORGE_") :].split("__"))
        if len(parts) >= 2 and all(parts):
            value = _split_argv(raw) if parts in _LIST_VALUED else raw
            _set_path(result, parts, value)
    return result


def deep_merge(base: dict[str, Any], override: Mapping[str, Any]) -> dict[str, Any]:
    """Return ``base`` updated recursively with ``override`` (neither input is mutated)."""
    merged = dict(base)
    for key, value in override.items():
        if isinstance(value, Mapping) and isinstance(merged.get(key), dict):
            merged[key] = deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def _read_toml(path: Path) -> dict[str, Any]:
    try:
        with path.open("rb") as handle:
            return tomllib.load(handle)
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(f"Invalid TOML in {path}: {exc}") from exc
    except OSError as exc:
        raise ConfigError(f"Cannot read config file {path}: {exc}") from exc


def user_config_path() -> Path:
    """Location of the per-user config file (platform specific)."""
    return Path(platformdirs.user_config_dir(APP_NAME)) / CONFIG_FILENAME


@dataclass
class LoadedConfig:
    """Settings plus provenance (which files contributed), for ``doctor``."""

    settings: ForgeSettings
    sources: list[str] = field(default_factory=list)


def load_config(
    *,
    project_dir: Path | None = None,
    user_config: Path | None = None,
    env: Mapping[str, str] | None = None,
    cli: Mapping[str, Any] | None = None,
) -> LoadedConfig:
    """Resolve configuration from every layer. Raises :class:`ConfigError` when invalid."""
    sources: list[str] = ["defaults"]
    merged: dict[str, Any] = {}

    project_file = (project_dir or Path.cwd()) / CONFIG_FILENAME
    if project_file.is_file():
        merged = deep_merge(merged, _read_toml(project_file))
        sources.append(str(project_file))

    user_file = user_config if user_config is not None else user_config_path()
    if user_file.is_file():
        merged = deep_merge(merged, _read_toml(user_file))
        sources.append(str(user_file))

    env_layer = env_to_dict(os.environ if env is None else env)
    if env_layer:
        merged = deep_merge(merged, env_layer)
        sources.append("environment (FORGE_*)")

    if cli:
        merged = deep_merge(merged, cli)
        sources.append("command line")

    try:
        settings = ForgeSettings.model_validate(merged)
    except ValidationError as exc:
        problems = "; ".join(
            f"{'.'.join(str(p) for p in err['loc'])}: {err['msg']}" for err in exc.errors()
        )
        raise ConfigError(
            f"Invalid configuration: {problems}", details={"sources": sources}
        ) from exc
    return LoadedConfig(settings=settings, sources=sources)


def load_settings(**kwargs: Any) -> ForgeSettings:
    """Convenience wrapper returning only the settings object."""
    return load_config(**kwargs).settings
