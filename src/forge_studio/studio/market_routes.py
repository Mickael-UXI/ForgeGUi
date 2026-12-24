"""The addresses of the marketplace and of the staff's panel."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Literal, TypeVar

from pydantic import Field, ValidationError
from starlette.requests import Request
from starlette.responses import FileResponse, Response

from forge_studio.errors import StudioError
from forge_studio.studio.answers import Body, Register, read, read_bytes
from forge_studio.studio.market import (
    FILES,
    LICENCE_SAYS,
    MOST_FILE_BYTES,
    PREVIEWS,
    Draft,
    Id,
    Judgement,
    Kind,
    Limits,
    OldestVersion,
    Order,
    Report,
    Tag,
    Which,
)

if TYPE_CHECKING:
    from forge_studio.studio.app import Studio

QueryT = TypeVar("QueryT", bound=Body)
A_DAY = {"Cache-Control": "private, max-age=86400"}  # a file never changes under its id


class BrowseQuery(Body):
    kind: Kind | None = None
    words: str = Field("", max_length=200)
    tag: Tag | None = None
    order: Order = "new"
    which: Which = "all"
    by: Id | None = None
    skip: int = Field(0, ge=0, le=10_000)


class FileQuery(Body):
    name: str = Field(min_length=1, max_length=300)
    role: Literal["file", "preview"]
    position: int = Field(0, ge=0, le=99)


class PeopleQuery(Body):
    words: str = Field("", max_length=100)
    only: bool = False
    skip: int = Field(0, ge=0, le=1_000_000)


class PageQuery(Body):
    skip: int = Field(0, ge=0, le=1_000_000)


class MarkBody(Body):
    on: bool


class CommentBody(Body):
    body: str = Field(min_length=1, max_length=1000)


class RoleBody(Body):
    role: Literal["member", "moderator", "admin"]


class InfinityBody(Body):
    allowed: bool


class DecideBody(Body):
    decision: Literal["publish", "hide", "return", "keep"]
    reason: str = Field("", max_length=500)


class DecideCommentBody(Body):
    hide: bool
    reason: str = Field("", max_length=500)


def _asked(request: Request, model: type[QueryT]) -> QueryT:
    try:
        return model.model_validate(dict(request.query_params))
    except ValidationError as exc:
        raise StudioError("The app sent something it should not.", code="BAD_REQUEST") from exc


def _id(request: Request, name: str = "item") -> str:
    return str(request.path_params[name])


def add_market(route: Register, studio: Studio) -> None:
    market = studio.market

    @route("/api/market")
    async def browse(request: Request) -> dict[str, Any]:
        asked = _asked(request, BrowseQuery)
        return await market.browse(
            kind=asked.kind, words=asked.words, tag=asked.tag or "", order=asked.order,
            which=asked.which, by=asked.by or "", skip=asked.skip,
        )  # fmt: skip

    @route("/api/market", "POST")
    async def create(request: Request) -> dict[str, Any]:
        return {"id": await market.create(await read(request, Draft))}

    @route("/api/market/choices")
    async def choices(_: Request) -> dict[str, Any]:
        return {"licences": LICENCE_SAYS, "files": FILES, "previews": PREVIEWS}

    @route("/api/market/limits")
    async def limits(_: Request) -> dict[str, Any]:
        return await studio.staff.limits()

    @route("/api/market/people/{person:uuid}/face")
    async def face(request: Request) -> Response:
        data, kind = await market.face(_id(request, "person"))
        return Response(data, media_type=kind, headers=A_DAY)

    @route("/api/market/comments/{comment:uuid}", "DELETE")
    async def uncomment(request: Request) -> None:
        await market.uncomment(_id(request, "comment"))

    @route("/api/market/{item:uuid}")
    async def one(request: Request) -> dict[str, Any]:
        return await market.one(_id(request))

    @route("/api/market/{item:uuid}", "PUT")
    async def change(request: Request) -> None:
        await market.change(_id(request), await read(request, Draft))

    @route("/api/market/{item:uuid}", "DELETE")
    async def delete(request: Request) -> None:
        await market.delete(_id(request))

    @route("/api/market/{item:uuid}/withdraw", "POST")
    async def withdraw(request: Request) -> None:
        await market.withdraw(_id(request))

    @route("/api/market/{item:uuid}/publish", "POST")
    async def publish(request: Request) -> dict[str, Any]:
        return await market.publish(_id(request))

    @route("/api/market/{item:uuid}/files", "POST")
    async def add_file(request: Request) -> dict[str, Any]:
        asked = _asked(request, FileQuery)
        data = await read_bytes(request, MOST_FILE_BYTES)
        return await market.add_file(_id(request), asked.name, asked.role, data, asked.position)

    @route("/api/market/{item:uuid}/files/{file:uuid}", "DELETE")
    async def drop_file(request: Request) -> None:
        await market.drop_file(_id(request), _id(request, "file"))

    @route("/api/market/{item:uuid}/picture/{file:uuid}")
    async def picture(request: Request) -> Response:
        path = await market.picture(
            _id(request), _id(request, "file"), large="large" in request.query_params
        )
        return FileResponse(path, media_type="image/webp", headers=A_DAY)

    @route("/api/market/{item:uuid}/play/{file:uuid}")
    async def play(request: Request) -> Response:
        path, kind = await market.played(_id(request), _id(request, "file"))
        return FileResponse(path, media_type=kind, headers=A_DAY)

    @route("/api/market/{item:uuid}/take", "POST")
    async def take(request: Request) -> dict[str, Any]:
        return await market.take(_id(request))

    @route("/api/market/{item:uuid}/skill", "POST")
    async def add_skill(request: Request) -> dict[str, Any]:
        text, pack = await market.skill_of(_id(request))
        skill = studio.skills.install(pack) if pack else studio.skills.save(text or "")
        return {"name": skill.name}

    @route("/api/market/{item:uuid}/likes", "PUT")
    async def like(request: Request) -> None:
        await market.mark(_id(request), "likes", (await read(request, MarkBody)).on)

    @route("/api/market/{item:uuid}/favourites", "PUT")
    async def keep(request: Request) -> None:
        await market.mark(_id(request), "favourites", (await read(request, MarkBody)).on)

    @route("/api/market/{item:uuid}/comments", "POST")
    async def comment(request: Request) -> None:
        await market.comment(_id(request), (await read(request, CommentBody)).body)

    @route("/api/market/{item:uuid}/reports", "POST")
    async def report(request: Request) -> None:
        await market.report(_id(request), await read(request, Report))

    _add_staff(route, studio)


def _add_staff(route: Register, studio: Studio) -> None:
    """The database checks who asks; a page that shows too much still changes nothing."""
    staff = studio.staff

    @route("/api/staff")
    async def numbers(_: Request) -> dict[str, Any]:
        return await staff.numbers()

    @route("/api/staff/people")
    async def people(request: Request) -> dict[str, Any]:
        asked = _asked(request, PeopleQuery)
        return await staff.people(asked.words, asked.only, asked.skip)

    @route("/api/staff/judge", "POST")
    async def judge(request: Request) -> None:
        await staff.judge(await read(request, Judgement))

    @route("/api/staff/people/{person:uuid}/role", "PUT")
    async def role(request: Request) -> None:
        await staff.set_role(_id(request, "person"), (await read(request, RoleBody)).role)

    @route("/api/staff/people/{person:uuid}/infinity", "PUT")
    async def give_infinity(request: Request) -> None:
        body = await read(request, InfinityBody)
        await staff.give_infinity(_id(request, "person"), body.allowed)

    @route("/api/staff/reports")
    async def reports(_: Request) -> dict[str, Any]:
        return {"reports": await staff.reports()}

    @route("/api/staff/items/waiting")
    async def waiting(_: Request) -> dict[str, Any]:
        return {"items": await staff.items("waiting")}

    @route("/api/staff/items/hidden")
    async def hidden(_: Request) -> dict[str, Any]:
        return {"items": await staff.items("hidden")}

    @route("/api/staff/items/{item:uuid}", "POST")
    async def decide(request: Request) -> None:
        body = await read(request, DecideBody)
        await staff.decide(_id(request), body.decision, body.reason)

    @route("/api/staff/comments/{comment:uuid}", "POST")
    async def decide_comment(request: Request) -> None:
        body = await read(request, DecideCommentBody)
        await staff.decide_comment(_id(request, "comment"), body.hide, body.reason)

    @route("/api/staff/log")
    async def lines(request: Request) -> dict[str, Any]:
        return await staff.log(_asked(request, PageQuery).skip)

    @route("/api/staff/limits", "PUT")
    async def set_limits(request: Request) -> None:
        await staff.set_limits(await read(request, Limits))

    @route("/api/staff/version")
    async def versions(_: Request) -> dict[str, Any]:
        return await staff.versions()

    @route("/api/staff/version", "PUT")
    async def require_version(request: Request) -> None:
        await staff.require_version((await read(request, OldestVersion)).version)
