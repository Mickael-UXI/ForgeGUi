from __future__ import annotations

from pathlib import Path

import pytest

from forge_studio.config import (
    ForgeSettings,
    deep_merge,
    env_to_dict,
    load_config,
    load_settings,
)
from forge_studio.errors import ConfigError


def _load(
    tmp_path: Path,
    *,
    project_toml: str | None = None,
    user_toml: str | None = None,
    env: dict[str, str] | None = None,
    cli: dict[str, object] | None = None,
):
    project = tmp_path / "project"
    project.mkdir(exist_ok=True)
    user = tmp_path / "user.toml"
    if project_toml is not None:
        (project / "forge.toml").write_text(project_toml)
    if user_toml is not None:
        user.write_text(user_toml)
    return load_config(project_dir=project, user_config=user, env=env or {}, cli=cli)


def test_defaults_are_safe(tmp_path: Path) -> None:
    settings = _load(tmp_path).settings
    assert settings.http.host == "127.0.0.1"
    assert settings.http.token is None
    assert settings.http.allow_remote is False
    assert settings.blender.mode == "auto"
    assert settings.worker.launch_prefix == []


def test_layer_precedence_defaults_project_user_env_cli(tmp_path: Path) -> None:
    result = _load(
        tmp_path,
        project_toml="[jobs]\nmax_concurrent = 2\n[limits]\nmax_objects = 10\n",
        user_toml="[jobs]\nmax_concurrent = 3\n[limits]\nmax_objects = 20\nmax_tris = 99\n",
        env={"FORGE_JOBS__MAX_CONCURRENT": "5", "FORGE_LIMITS__MAX_OBJECTS": "30"},
        cli={"limits": {"max_objects": 40}},
    )
    # user config overrides project config, env overrides both, cli overrides everything
    assert result.settings.jobs.max_concurrent == 5
    assert result.settings.limits.max_objects == 40
    assert result.settings.limits.max_tris == 99
    assert result.sources[0] == "defaults"
    assert result.sources[-1] == "command line"
    assert "environment (FORGE_*)" in result.sources


def test_env_aliases(tmp_path: Path) -> None:
    settings = _load(
        tmp_path,
        env={
            "FORGE_HOME": str(tmp_path / "h"),
            "FORGE_BLENDER_PATH": "/x/blender",
            "FORGE_BLENDER_MODE": "BPY",
            "FORGE_LOG_LEVEL": "debug",
            "FORGE_HTTP_PORT": "9001",
            "FORGE_HTTP_TOKEN": "abc",
            "FORGE_WORKER_LAUNCH_PREFIX": "xvfb-run -a",
            "FORGE_IMPORT_DIRS": f"/a{__import__('os').pathsep}/b",
        },
    ).settings
    assert settings.home == tmp_path / "h"
    assert settings.blender.path == Path("/x/blender")
    assert settings.blender.mode == "bpy"
    assert settings.logging.level == "DEBUG"
    assert settings.http.port == 9001
    assert settings.worker.launch_prefix == ["xvfb-run", "-a"]
    assert settings.import_dirs == [Path("/a"), Path("/b")]


def test_unrelated_env_vars_are_ignored() -> None:
    assert env_to_dict({"PATH": "/bin", "HOME": "/root", "FORGEX": "1"}) == {}


def test_invalid_value_raises_config_error_with_key_name(tmp_path: Path) -> None:
    with pytest.raises(ConfigError) as info:
        _load(tmp_path, env={"FORGE_HTTP_PORT": "99999"})
    assert "http.port" in info.value.message


def test_unknown_key_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(ConfigError):
        _load(tmp_path, project_toml="[blender]\nbogus = 1\n")


def test_invalid_toml_is_a_config_error(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="Invalid TOML"):
        _load(tmp_path, project_toml="[oops\n")


def test_redacted_hides_token(tmp_path: Path) -> None:
    settings = _load(tmp_path, env={"FORGE_HTTP_TOKEN": "super-secret-value"}).settings
    dump = str(settings.redacted())
    assert "super-secret-value" not in dump
    assert "redacted" in dump
    assert "super-secret-value" not in repr(settings)  # SecretStr never prints its value


def test_deep_merge_does_not_mutate_inputs() -> None:
    base = {"a": {"b": 1, "c": 2}, "d": 1}
    override = {"a": {"b": 9}}
    merged = deep_merge(base, override)
    assert merged == {"a": {"b": 9, "c": 2}, "d": 1}
    assert base == {"a": {"b": 1, "c": 2}, "d": 1}


def test_load_settings_returns_settings(tmp_path: Path) -> None:
    settings = load_settings(project_dir=tmp_path, user_config=tmp_path / "u.toml", env={})
    assert isinstance(settings, ForgeSettings)
