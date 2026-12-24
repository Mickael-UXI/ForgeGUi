"""Documentation that is generated from, or must equal, the code cannot drift."""

from __future__ import annotations

import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

from forge_studio.config import ForgeSettings, load_settings
from forge_studio.profiles import PROFILES, tools_in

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


def test_the_table_of_profiles_counts_right() -> None:
    """How many tools each profile shows and how large the list is, as a client gets it."""
    text = (ROOT / "docs/tool-profiles.md").read_text(encoding="utf-8")
    told = {
        n: (int(c), int(kb)) for n, c, kb in re.findall(r"\| `(\w+)` \| (\d+) \| (\d+) KB", text)
    }
    assert set(told) == set(PROFILES)
    for name, (count, size) in told.items():
        tools = tools_in(name)
        listed = [
            {"name": t.name, "description": t.description, "inputSchema": t.input_model.model_json_schema()}
            for t in tools
        ]  # fmt: skip
        assert count == len(tools), name
        assert size == pytest.approx(len(json.dumps(listed)) / 1024, rel=0.03, abs=1), name
