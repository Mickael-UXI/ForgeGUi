"""The addresses of the area Roblox: the account and the uploads."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Literal

from pydantic import Field
from starlette.requests import Request
from starlette.responses import Response

from forge_studio.studio.accounts.roblox import KEY_PAGE, MOST_KEY_CHARS
from forge_studio.studio.answers import Body, Register, read
from forge_studio.studio.uploads import SCENE, UploadInput, shown

if TYPE_CHECKING:
    from forge_studio.studio.app import Studio

CREATIONS = "https://create.roblox.com/dashboard/creations"


class RobloxKeyBody(Body):
    key: str = Field(min_length=1, max_length=MOST_KEY_CHARS)


class PageBody(Body):
    page: Literal["keys", "creations"]


class IntoGameBody(Body):
    what: Literal["scene", "map", "upload", "screen", "folder", "ids"]
    name: str | None = Field(None, min_length=1, max_length=200)
    objects: list[str] | None = Field(None, max_length=1000)
    group: int | None = Field(None, gt=0)


def add_roblox(route: Register, studio: Studio) -> None:
    @route("/api/roblox/refresh", "POST")
    async def refresh(_: Request) -> dict[str, Any]:
        """What became of the uploads that Roblox was still looking at."""
        if studio.roblox.via:
            await studio.uploads.refresh_all()
        return studio.roblox_state()

    @route("/api/roblox/key", "PUT")
    async def use_key(request: Request) -> None:
        await studio.roblox.use_key((await read(request, RobloxKeyBody)).key)
        studio.tell_roblox()

    @route("/api/roblox/key", "DELETE")
    async def forget_key(_: Request) -> None:
        studio.roblox.forget_key()
        studio.tell_roblox()

    @route("/api/roblox/check", "POST")
    async def check(_: Request) -> None:
        await studio.roblox.check()
        studio.tell_roblox()

    @route("/api/roblox/sign-in", "POST")
    async def sign_in(_: Request) -> dict[str, Any]:
        return await studio.sign_in_roblox()

    @route("/api/roblox/sign-out", "POST")
    async def sign_out(_: Request) -> None:
        await studio.roblox.sign_out()
        studio.tell_roblox()

    @route("/api/roblox/uploads", "POST")
    async def upload(request: Request) -> dict[str, Any]:
        wanted = await read(request, UploadInput)

        def step(number: int, what: str) -> None:
            part = number / len(wanted.what)
            studio.hub.publish("progress", tool="roblox_upload", part=round(part, 3), words=what)

        done, notes = await studio.uploads.send(wanted, step)
        return {"uploads": [shown(u) for u in done], "notes": notes}

    @route("/api/roblox/uploads/{id}", "DELETE")
    async def forget(request: Request) -> None:
        studio.uploads.forget(request.path_params["id"])

    @route("/api/roblox/assets.luau")
    async def assets(_: Request) -> Response:
        return Response(studio.uploads.as_module(), media_type="text/plain; charset=utf-8",
                        headers={"Cache-Control": "no-store"})  # fmt: skip

    # --- Roblox Studio ---

    @route("/api/roblox/plugin", "POST")
    async def install(_: Request) -> dict[str, Any]:
        return {"path": str(await studio.link.install())}

    @route("/api/roblox/plugin", "DELETE")
    async def uninstall(_: Request) -> None:
        studio.link.uninstall()

    @route("/api/roblox/windows/{id}", "PUT")
    async def choose(request: Request) -> None:
        studio.link.choose(request.path_params["id"])

    @route("/api/roblox/game", "POST")
    async def into_game(request: Request) -> dict[str, Any]:
        """Something of the app goes into the game that is open in Roblox Studio."""
        body = await read(request, IntoGameBody)

        def step(_: int, what: str) -> None:
            studio.hub.publish("progress", tool="roblox_upload", part=0.5, words=what)

        match body.what:
            case "scene":
                wanted = UploadInput(
                    what=[SCENE], objects=body.objects, name=body.name, group=body.group
                )
                return await studio.game.model(wanted, step)
            case "map":
                return await studio.game.map(body.name or "")
            case "upload":
                return await studio.game.upload(studio.uploads.get(body.name or ""))
            case "screen":
                return await studio.game.screen(body.name or "")
            case "folder":
                return await studio.game.folder()
            case "ids":
                return await studio.game.ids()

    @route("/api/roblox/open", "POST")
    async def open_page(request: Request) -> dict[str, Any]:
        """Roblox's own pages, in the system browser. Only these two."""
        which = (await read(request, PageBody)).page
        address = {"keys": KEY_PAGE, "creations": CREATIONS}[which]
        return {"opened": bool(studio.open_page(address)), "address": address}
