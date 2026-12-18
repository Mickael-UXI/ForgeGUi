"""Documentation that is generated from, or must equal, the code cannot drift."""

from __future__ import annotations

import subprocess
import sys
import tomllib
from pathlib import Path

from forge_studio.config import ForgeSettings, load_settings

ROOT = Path(__file__).resolve().parents[2]


def test_example_toml_is_exactly_the_built_in_defaults(tmp_path: Path) -> None:
    documented = ForgeSettings.model_validate(
        tomllib.loads((ROOT / "forge.example.toml").read_text(encoding="utf-8"))
    )
    real = load_settings(project_dir=tmp_path, user_config=tmp_path / "none.toml", env={}, cli={})
    assert documented.model_dump(mode="json") == real.model_dump(mode="json")


def test_env_example_mentions_every_documented_alias() -> None:
    from forge_studio.config import ENV_ALIASES

    text = (ROOT / ".env.example").read_text(encoding="utf-8")
    missing = [name for name in ENV_ALIASES if name not in text]
    assert not missing, f".env.example does not mention {missing}"


def test_generated_tool_docs_are_current() -> None:
    proc = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "gen_tool_docs.py"), "--check"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
