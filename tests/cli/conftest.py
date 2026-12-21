"""Every CLI test runs against its own home and config directory, never the developer's."""

from __future__ import annotations

import json
import os
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

from forge_studio.cli.entry import run


@dataclass
class Result:
    code: int
    out: str
    err: str

    @property
    def json(self) -> Any:
        return json.loads(self.out)


Forge = Callable[..., Result]


@pytest.fixture
def cli_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    for name in list(os.environ):
        if name.startswith("FORGE_") or name in {
            "NO_COLOR",
            "FORCE_COLOR",
            "CI",
            "EDITOR",
            "VISUAL",
        }:
            monkeypatch.delenv(name)
    monkeypatch.setenv("COLUMNS", "100")
    monkeypatch.setenv("FORGE_HOME", str(tmp_path / "home"))
    config = tmp_path / "config" / "forge.toml"
    monkeypatch.setattr("forge_studio.config.user_config_path", lambda: config)
    monkeypatch.setattr("forge_studio.cli.userconfig.user_config_path", lambda: config)
    monkeypatch.chdir(tmp_path)  # so a forge.toml in the repository is never picked up
    return tmp_path


@pytest.fixture
def forge(cli_env: Path, capsys: pytest.CaptureFixture[str]) -> Forge:
    def call(*args: str) -> Result:
        capsys.readouterr()
        code = run(list(args))
        captured = capsys.readouterr()
        return Result(code, captured.out, captured.err)

    return call
