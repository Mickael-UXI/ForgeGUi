"""Results that did not turn out as expected: another version, a comparison, and the way back.

A version is a run of its own that corrects an earlier one. When the user leaves a version, what
they see at that moment is kept: the scene, and every file that an agent changed since the first
version. So going back loses nothing, not even what the user changed by hand in between.
"""

from __future__ import annotations

import asyncio
import difflib
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal

from pydantic import BaseModel, Field

from forge_studio.errors import ForgeError, NotFound, StudioError
from forge_studio.gateway.files import read_private_json, write_private_json
from forge_studio.logging_setup import get_logger
from forge_studio.studio.conversations import (
    Conversation,
    FixReason,
    Message,
    TextPart,
    find_root,
)
from forge_studio.studio.folders import Folder

if TYPE_CHECKING:
    from forge_studio.context import AppContext
    from forge_studio.studio.runs import Runs, To
    from forge_studio.studio.stage import Stage

log = get_logger("studio.versions")
Which = Literal["vault", "code"]
MAX_DIFF_LINES = 600
MAX_WORDS = 20_000


class State(BaseModel):
    """What one version looked like when the user left it."""

    project: str | None = None  # the scene belongs to it; None: there was no scene
    model: bool = False  # a GLB for the comparison is there too
    files: dict[str, str | None] = Field(default_factory=dict)  # None: there was no such file


class Kept(BaseModel):
    first: dict[str, str | None] = Field(default_factory=dict)  # before an agent first touched it
    roots: dict[str, str] = Field(default_factory=dict)  # which folder the names belong to
    states: dict[str, State] = Field(default_factory=dict)


class Versions:
    def __init__(
        self,
        app: AppContext,
        stage: Stage,
        place: Path,
        runs: Runs,
        folder_of: Callable[[str], Folder | None],
    ) -> None:
        self._app, self._stage, self._runs = app, stage, runs
        self._place = place
        self._folder_of = folder_of
        self._live: Path | None = None  # the versions that agents work on in this moment
        self._kept: Kept | None = None
        self._busy = asyncio.Lock()

    # --- what is on the disk --------------------------------------------------------------

    def folder(self, conversation: str) -> Path:
        return self._place / conversation

    def _of(self, conversation: Conversation, root: str) -> Path:
        return self.folder(conversation.id) / root

    def _open(self, place: Path) -> Kept:
        if self._live != place or self._kept is None:
            place.mkdir(parents=True, exist_ok=True, mode=0o700)
            self._live = place
            self._kept = Kept.model_validate(read_private_json(place / "kept.json") or {})
        return self._kept

    def _save(self) -> None:
        if self._live is not None and self._kept is not None:
            write_private_json(self._live / "kept.json", self._kept.model_dump())

    def forget(self, conversation: str) -> None:
        """The user went on with what they have, or threw the conversation away."""
        place = self.folder(conversation)
        if self._live is not None and self._live.parent == place:
            self._live = self._kept = None
        if place.is_dir():
            shutil.rmtree(place, ignore_errors=True)

    def before_change(self, which: Which, folder: Folder, names: list[str]) -> None:
        """An agent is about to change these files."""
        if self._live is None or self._kept is None:
            return
        for name in names:
            key = f"{which}/{name}"
            if key not in self._kept.first:
                self._kept.first[key] = _text_of(folder, name)
                self._kept.roots[which] = str(folder.root)
        self._save()

    # --- keeping and bringing back --------------------------------------------------------

    async def _keep(self, place: Path, version: str) -> None:
        kept = self._open(place)
        state = State(files={key: self._read(key) for key in kept.first})
        project = self._app.projects.active
        if project is not None and self._app.backend.info().running:
            await self._app.backend.execute(
                "scene.save_blend", {"path": str(place / f"{version}.blend")}
            )
            state.project = project.slug
            await self._stage.refresh()
            if self._stage.state["has_model"]:
                shutil.copyfile(self._stage.path, place / f"{version}.glb")
                state.model = True
        kept.states[version] = state
        self._save()

    async def _bring_back(self, place: Path, version: str) -> None:
        kept = self._open(place)
        state = kept.states.get(version)
        if state is None:
            raise NotFound("This version was not kept.")
        for which, root in kept.roots.items():
            folder = self._folder_of(which)
            if folder is None or str(folder.root) != root:
                raise StudioError(
                    "This version belongs to a folder that is not open.", hint=f"Open {root}."
                )
        projects, blend = self._app.projects, place / f"{version}.blend"
        if state.project is not None and blend.is_file():
            if projects.active is None or projects.active.slug != state.project:
                await projects.open(state.project)
            await self._app.backend.execute("scene.open_blend", {"path": str(blend)})
            projects.mark_dirty()
            await projects.autosave(force=True)
            self._stage.changed()
        for key, before in kept.first.items():
            self._write(key, state.files.get(key, before))

    def _split(self, key: str) -> tuple[Folder | None, str]:
        which, _, name = key.partition("/")
        return self._folder_of(which), name

    def _read(self, key: str) -> str | None:
        folder, name = self._split(key)
        return _text_of(folder, name) if folder else None

    def _write(self, key: str, text: str | None) -> None:
        folder, name = self._split(key)
        if folder is None or self._read(key) == text:
            return
        there = folder.at(name).is_file()
        if text is not None:
            folder.write(name, text, folder.read(name).changed if there else None)
        elif there:
            folder.throw_away(name)

    # --- what the user does ---------------------------------------------------------------

    def _check(self, conversation: Conversation, message: str) -> str:
        """The root of a version that can still be worked on: only the newest result can."""
        heads = [m for m in conversation.messages if m.author == "you"]
        if all(m.id != message for m in heads):
            raise NotFound("There is no such message.")
        root = find_root(conversation, message)
        if root != find_root(conversation, heads[-1].id):
            raise StudioError("Only the newest result can be corrected.",
                              hint="Say in a new message what should change.")  # fmt: skip
        if conversation.goal is not None and conversation.goal.status not in ("met", "approved"):
            raise StudioError("This goal is not reached yet.",
                              hint="Go on with it, approve it or give it up first.")  # fmt: skip
        if self._runs.current is not None or self._busy.locked():
            raise StudioError("The agents are still working.", hint="Wait, or stop them first.")
        return root

    async def fix(
        self, conversation: Conversation, message: str, reason: FixReason, text: str, to: To
    ) -> Message:
        """Correct the version that is shown. The old one can be brought back."""
        text = text.strip()
        root = self._check(conversation, message)
        if reason == "other" and not text:
            raise StudioError("Say what is wrong first.")
        if len(text) > MAX_WORDS:
            raise StudioError(f"A message can have {MAX_WORDS:,} characters at most.")
        now = conversation.chosen.get(root, root)
        async with self._busy:
            run = await self._runs.begin(conversation, to, "talk")
            try:
                await self._keep(self._of(conversation, root), now)
            except BaseException:
                self._runs.current = None
                raise
        fix = Message(author="you", to=to, fix_of=now, reason=reason, parts=[TextPart(text=text)])
        conversation.messages.append(fix)
        conversation.chosen[root] = fix.id
        self._runs.save(conversation)
        self._runs.publish(run, fix)
        self._runs.tell_versions(conversation)
        self._runs.go(run, self._runs.talk(run))
        return fix

    async def use(self, conversation: Conversation, message: str) -> None:
        """Show another version: its words, its scene and its files."""
        root = self._check(conversation, message)
        now = conversation.chosen.get(root, root)
        if now == message:
            return
        place = self._of(conversation, root)
        async with self._busy:
            await self._keep(place, now)
            await self._bring_back(place, message)
        conversation.chosen[root] = message
        self._runs.save(conversation)
        self._runs.tell_versions(conversation)

    def model(self, conversation: Conversation, message: str) -> Path:
        root = find_root(conversation, message)
        if conversation.chosen.get(root, root) == message:
            return self._stage.path
        path = self._of(conversation, root) / f"{message}.glb"
        if not path.is_file():
            raise NotFound("There is no model yet.")
        return path

    def compare(self, conversation: Conversation, left: str, right: str) -> dict[str, Any]:
        """The scenes that can be shown, and what differs in the files."""
        root = self._check(conversation, left)
        if self._check(conversation, right) != root:
            raise NotFound("There is no such message.")
        place = self._of(conversation, root)
        kept, now = self._open(place), conversation.chosen.get(root, root)

        def file(version: str, key: str) -> str:
            if version == now:
                return self._read(key) or ""
            state = kept.states.get(version) or State()
            return state.files.get(key, kept.first[key]) or ""

        def has_model(version: str) -> bool:
            if version == now:
                return bool(self._stage.state["has_model"])
            return version in kept.states and kept.states[version].model

        files = []
        for key in sorted(kept.first):
            lines = list(difflib.unified_diff(
                file(left, key).splitlines(), file(right, key).splitlines(), lineterm="", n=2
            ))[2:]  # fmt: skip
            if lines:
                files.append({"path": key.partition("/")[2], "lines": lines[:MAX_DIFF_LINES],
                              "more": max(0, len(lines) - MAX_DIFF_LINES)})  # fmt: skip
        return {"left": has_model(left), "right": has_model(right), "files": files}


def _text_of(folder: Folder, name: str) -> str | None:
    try:
        return folder.read(name).text
    except ForgeError:  # not there, or not a text: then there is nothing to bring back
        return None
