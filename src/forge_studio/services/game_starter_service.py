"""Ready games, written into the open project."""

from __future__ import annotations

import asyncio
from pathlib import Path

from forge_studio import starters
from forge_studio.models.common import Artifact
from forge_studio.models.starters import CreateGameStarterInput, GameStarterData
from forge_studio.security.paths import sha256_file
from forge_studio.services.project_service import ProjectService


class GameStarterService:
    def __init__(self, projects: ProjectService) -> None:
        self._projects = projects

    async def create(self, params: CreateGameStarterInput) -> tuple[GameStarterData, Artifact]:
        """A new folder in exports/games of the project. Nothing that is there is replaced."""
        starter = await asyncio.to_thread(
            starters.build,
            params.game,
            theme=params.theme,
            title=params.title,
            language=params.language,
            seed=params.seed,
        )
        project, _ = await self._projects.ensure_folder()
        root = self._projects.manager.directory(project)
        parent = self._projects.policy.resolve(root / "exports" / "games", within=root)
        folder = await asyncio.to_thread(starters.write, starter, parent)
        place = folder / starter.place
        data = GameStarterData(
            name=starter.name, folder=str(folder), place_file=str(place), files=len(starter.files)
        )
        return data, _artifact(place)


def _artifact(place: Path) -> Artifact:
    return Artifact(
        path=str(place), kind="rbxlx", size_bytes=place.stat().st_size, sha256=sha256_file(place)
    )
