"""Every shipped skill has a run of real calls. Each is made here, in order, in a new project."""

from __future__ import annotations

from pathlib import Path

import pytest

from forge_studio.context import AppContext
from tests.helpers import call, run_of, skip_if_the_addon_is_incomplete

pytestmark = pytest.mark.blender
PACK = Path(__file__).parents[2] / "src/forge_studio/skillpack"
RUNS = [p for p in sorted(PACK.glob("*/SKILL.md")) if run_of(p)]


@pytest.mark.parametrize("path", RUNS, ids=lambda p: p.parent.name)
async def test_the_run_of_a_skill_works(app: AppContext, path: Path) -> None:
    made = ""
    for number, step in enumerate(run_of(path), 1):
        given = {
            k: made if v == "<path of the file above>" else v for k, v in step["arguments"].items()
        }
        result = await call(app, step["tool"], **given)
        made = next((a.path for a in result.artifacts if a.kind.startswith("export_")), made)
        skip_if_the_addon_is_incomplete(result)
        assert result.ok, f"step {number}, {step['tool']}: {result.summary}"
