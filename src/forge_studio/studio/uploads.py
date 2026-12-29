"""What was sent to Roblox: pictures, sounds and models, each once, with the ids that came back.

An upload stays in the person's Roblox account, so the same file is not sent to the same place a
second time. The list is kept on this computer and belongs to no project: an id works everywhere.
"""

from __future__ import annotations

import asyncio
import hashlib
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal

from pydantic import BaseModel, Field

from forge_studio.errors import ForgeError, NotFound, ValidationFailed
from forge_studio.gateway.files import write_private_json
from forge_studio.ids import new_ulid
from forge_studio.logging_setup import get_logger
from forge_studio.models.common import ToolInput
from forge_studio.models.exporting import ExportAssetInput
from forge_studio.projects.store import now_iso
from forge_studio.roblox import open_cloud
from forge_studio.roblox.luau import quoted
from forge_studio.roblox.open_cloud import AssetKind, Creator, LostAnswer, OpenCloud, State
from forge_studio.studio.accounts.roblox import RobloxAccount
from forge_studio.studio.kept import read_kept

if TYPE_CHECKING:
    from forge_studio.context import AppContext

log = get_logger("studio.uploads")

SCENE = "scene"
MADE_WITH = "Made with Forge Studio."
MOST_KEPT = 5000
SENDABLE = ("picture", "ui", "sprite", "vfx", "sound", "music")


class Upload(BaseModel):
    id: str
    name: str
    kind: AssetKind
    source: str = Field(description="Where it came from: 'scene' or a file such as 'sound/Hit'.")
    asset: int | None = None
    state: State | Literal["lost"] = "working"
    creator: str
    at: str
    sha: str
    operation: str = ""

    @property
    def uri(self) -> str | None:
        return f"rbxassetid://{self.asset}" if self.asset else None


class _File(BaseModel):
    uploads: list[Upload] = Field(default_factory=list)


class UploadInput(ToolInput):
    what: list[str] = Field(
        min_length=1, max_length=20,
        description="'scene' for the 3D scene as one model, or files of the project as kind/name: 'picture/Cover', "
        "'ui/Shop', 'sprite/Coin', 'vfx/Fire', 'sound/Hit', 'music/Theme'.",
    )  # fmt: skip
    objects: list[str] | None = Field(None, max_length=1000, description="Only these objects of the scene.")  # fmt: skip
    name: str | None = Field(None, min_length=1, max_length=50, description="Name of the model at Roblox. Files keep their own.")  # fmt: skip
    about: str = Field("", max_length=1000, description="Description at Roblox. Others may read it.")  # fmt: skip
    group: int | None = Field(None, gt=0, description="Id of the group that it belongs to, instead of the person.")  # fmt: skip
    again: bool = Field(False, description="Send it once more, although it was sent before. This makes a second asset.")  # fmt: skip


class Uploads:
    def __init__(
        self,
        app: AppContext,
        account: RobloxAccount,
        cloud: OpenCloud,
        file: Path,
        tell: Callable[[], None],
    ) -> None:
        self._app = app
        self._account = account
        self._cloud = cloud
        self._file = file
        self._list = read_kept(file, _File).uploads
        self._tell = tell
        self._one = asyncio.Lock()  # one after the other: Roblox counts the requests

    def _keep(self) -> None:
        del self._list[:-MOST_KEPT]
        try:
            write_private_json(self._file, _File(uploads=self._list).model_dump(mode="json"))
        except OSError as exc:  # what is at Roblox stays there; the next upload writes the list
            log.warning("the list of uploads cannot be saved: %s", exc)
        self._tell()

    def all(self) -> list[Upload]:
        return list(reversed(self._list))

    def get(self, id_: str) -> Upload:
        found = next((u for u in self._list if u.id == id_), None)
        if found is None:
            raise NotFound("This upload is not in the list any more.")
        return found

    def forget(self, id_: str) -> None:
        """Only from the list. What is at Roblox stays there."""
        self._list.remove(self.get(id_))
        self._keep()

    async def send(
        self, wanted: UploadInput, step: Callable[[int, str], None] = lambda *_: None
    ) -> tuple[list[Upload], list[str]]:
        """Everything that was asked for, and what went wrong with single files."""
        creator = self._account.creator(wanted.group)
        await self._account.headers()  # a missing key is known before anything is exported
        done: list[Upload] = []
        notes: list[str] = []
        async with self._one:
            for number, what in enumerate(dict.fromkeys(wanted.what)):
                step(number, what)
                try:
                    path, name, warnings = await self._path(what, wanted)
                    notes += warnings
                    done.append(await self._send_one(path, name, what, wanted, creator))
                except ForgeError as exc:
                    if len(wanted.what) == 1 or exc.code in ("ACCOUNT_ERROR", "BUSY"):
                        if done:  # the ones before are at Roblox, whatever happened to this one
                            notes.append(f"{what}: {exc.message} {exc.hint or ''}".strip())
                            break
                        raise
                    notes.append(f"{what}: {exc.message}")
        if not done:
            raise ValidationFailed("Nothing was sent.", hint=" ".join(notes))
        return done, notes

    async def _path(self, what: str, wanted: UploadInput) -> tuple[Path, str, list[str]]:
        if what == SCENE:
            params = ExportAssetInput(objects=wanted.objects, name=wanted.name)
            data, _, _, warnings = await self._app.exports.export(params, None)
            if not data.files:
                raise ValidationFailed("The scene was not exported.", hint="Try again.")
            path = self._app.home / data.files[0].path
            return path, wanted.name or (data.asset.name if data.asset else "Model"), warnings
        kind, _, name = what.partition("/")
        if kind not in SENDABLE or not name:
            raise ValidationFailed(f"'{what}' cannot be sent to Roblox.",
                                   hint=f"Use 'scene' or one of: {', '.join(SENDABLE)}/name.")  # fmt: skip
        return self._app.media.find(kind, name), name, []

    async def _send_one(
        self, path: Path, name: str, source: str, wanted: UploadInput, creator: Creator
    ) -> Upload:
        kind, _, data = await asyncio.to_thread(open_cloud.checked, path)
        sha = hashlib.sha256(data).hexdigest()
        before = [u for u in self._list if u.sha == sha and u.creator == str(creator)]
        known = next((u for u in reversed(before) if u.state != "rejected"), None)
        if known is not None and not wanted.again:
            if known.state == "lost":
                raise ValidationFailed(
                    f"'{name}' may be at Roblox already: the answer to its upload got lost.",
                    hint="Look under Creations in Roblox's Creator Hub. If it is not there, send it once more on purpose.",
                )  # fmt: skip
            return await self.refresh(known)
        mine = Upload(id=new_ulid(), name=name, kind=kind, source=source, sha=sha,
                      creator=str(creator), at=now_iso())  # fmt: skip
        try:
            sent = await self._cloud.send(path, name, wanted.about or MADE_WITH, creator)
        except LostAnswer:
            mine.state = "lost"
            self._list.append(mine)
            self._keep()
            raise
        mine.asset, mine.state, mine.operation = sent.asset_id, sent.state, sent.operation
        self._list.append(mine)
        self._keep()
        return mine

    async def refresh(self, upload: Upload) -> Upload:
        """Ask Roblox what became of it."""
        before = (upload.asset, upload.state)
        if upload.state == "working":
            try:
                sent = await self._cloud.look(upload.operation)
            except ValidationFailed:
                upload.state = "rejected"
            else:
                upload.asset, upload.state = sent.asset_id, sent.state
        elif upload.state == "reviewing" and upload.asset:
            upload.state = await self._cloud.state_of(upload.asset) or upload.state
        if before != (upload.asset, upload.state):
            self._keep()
        return upload

    async def refresh_all(self) -> None:
        for upload in [u for u in self._list if u.state in ("working", "reviewing")][-30:]:
            await self.refresh(upload)

    def as_module(self) -> str:
        """The ids as a ModuleScript, the newest of each name."""
        tables: dict[str, dict[str, int]] = {"Images": {}, "Sounds": {}, "Models": {}}
        place = {"Image": "Images", "Audio": "Sounds", "Model": "Models"}
        for upload in self._list:
            if upload.asset and upload.state != "rejected":
                tables[place[upload.kind]][upload.name] = upload.asset
        lines = [
            "--!strict",
            "-- Ids of what was uploaded with Forge Studio. Made anew each time; do not edit it.",
            "",
            "local Assets = {",
        ]
        for title, entries in tables.items():
            lines.append(
                f"\t{title} = {{" if entries else f"\t{title} = {{}} :: {{ [string]: string }},"
            )
            if entries:
                lines += [
                    f'\t\t[{quoted(n)}] = "rbxassetid://{i}",' for n, i in sorted(entries.items())
                ]
                lines.append("\t} :: { [string]: string },")
        return "\n".join([*lines, "}", "", "return Assets", ""])


def shown(upload: Upload) -> dict[str, Any]:
    """For the page and for agents, without the parts that only this program needs."""
    return {**upload.model_dump(exclude={"sha", "operation"}), "uri": upload.uri}
