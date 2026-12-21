"""Looking a project up by the reference a person or an AI is likely to type."""

from __future__ import annotations

from pathlib import Path

import pytest

from forge_studio.config import ForgeSettings
from forge_studio.context import AppContext
from forge_studio.errors import ForgeError


async def test_a_project_is_found_by_id_slug_or_name(tmp_path: Path) -> None:
    app = AppContext(ForgeSettings(home=tmp_path / "home"))
    try:
        project = app.projects_manager.create("Magic Chest")
        for ref in (project.id, "magic-chest", "Magic Chest", "magic chest"):
            assert app.projects_manager.get(ref).id == project.id
        app.projects_manager.create("Project")
        for ref in ("", "  ", "???", "Magic", "../magic-chest/.."):
            with pytest.raises(ForgeError, match="No project"):
                app.projects_manager.get(ref)
    finally:
        await app.aclose()
