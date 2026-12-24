"""What agents can do with Roblox. Only in the Studio: it is the person's own account.

An upload cannot be taken back from here, and others can see it, so an agent asks every time.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from forge_studio.context import AppContext
from forge_studio.models.common import ToolOutput
from forge_studio.studio.uploads import UploadInput, Uploads, shown
from forge_studio.tools.registry import ToolCallContext, ToolDefinition, ToolHints


class Sent(BaseModel):
    uploads: list[dict[str, Any]] = Field(
        description="Each with its uri, such as rbxassetid://123, and its state: 'reviewing' works "
        "for its owner while Roblox still looks at it, 'rejected' does not work."
    )


def upload_tool(uploads: Uploads) -> ToolDefinition:
    async def handler(_: AppContext, params: UploadInput, ctx: ToolCallContext) -> ToolOutput[Sent]:  # fmt: skip
        done, notes = await uploads.send(params)
        ids = ", ".join(f"{u.name}: {u.uri or u.state}" for u in done)
        return ToolOutput(
            summary=f"At Roblox now: {ids}", data=Sent(uploads=[shown(u) for u in done]),
            warnings=notes,
        )  # fmt: skip

    return ToolDefinition(
        name="roblox_upload", title="Upload to Roblox", group="studio",
        description="Uploads the 3D scene, pictures and sounds of the project to the user's Roblox account and gives back "
        "their asset ids for scripts. The user is asked every time, because an upload stays in the account and is checked by "
        "Roblox's moderation. Upload only what is finished and what the user wants in the game; look at it first with a "
        "preview. The same file is never sent twice.",
        input_model=UploadInput, data_model=Sent, handler=handler,
        hints=ToolHints(open_world=True),
    )  # fmt: skip
