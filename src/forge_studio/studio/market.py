"""The marketplace: what people share, under which licence, and what staff decides about it.

The rules live in the database (supabase/migrations) and hold without this app. Here is only the
way there and back. Everything that comes from there was written by somebody unknown: names become
safe before they reach the disk, pictures are drawn anew, and nothing is ever run or unpacked.
"""

from __future__ import annotations

import asyncio
import contextlib
import io
import re
import threading
import time
from collections import OrderedDict
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Annotated, Any, Literal
from urllib.parse import quote, urlencode

from PIL import Image as Picture
from PIL import ImageOps
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from forge_studio import __version__
from forge_studio.errors import NotFound, StudioError
from forge_studio.logging_setup import get_logger
from forge_studio.security.paths import atomic_write_bytes
from forge_studio.studio.attachments import MOST_PIXELS, tidy
from forge_studio.studio.cloud import Cloud
from forge_studio.studio.support import is_older, newest_version

log = get_logger("studio.market")

Kind = Literal["model", "audio", "vfx", "code", "skill", "prompt", "vault", "mcp", "api"]
License = Literal["CC0-1.0", "CC-BY-4.0", "CC-BY-SA-4.0", "CC-BY-NC-4.0", "MIT", "Apache-2.0",
                  "GPL-3.0", "all-rights-reserved"]  # fmt: skip
Order = Literal["new", "loved", "taken"]
Which = Literal["all", "kept", "mine"]
Reason = Literal["stolen", "harmful", "key", "offensive", "spam", "other"]
Tag = Annotated[str, StringConstraints(pattern=r"^[a-z0-9][a-z0-9-]{0,23}$")]
Id = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")]  # fmt: skip

ON_A_PAGE = 24
PEOPLE_ON_A_PAGE = 50  # as the database gives them
LINES_ON_A_PAGE = 50
MOST_COMMENTS = 200
MOST_REPORTS = 300
MOST_FILE_BYTES = 50 * 2**20  # the bucket takes no more, whatever the limits say
MOST_KEPT_FACES = 200
MOST_CACHE_BYTES = 300 * 2**20
CHECK_S = 150  # the function looks into every file, one after the other
SMALL, LARGE = 560, 1600  # the longest side of a picture in the list, and on its page
SPRITE_PIXELS = 256 * 256  # up to this size a picture is kept exactly
FORMATS = ("PNG", "JPEG", "WEBP", "GIF")
TYPES = {
    "wav": "audio/wav", "mp3": "audio/mpeg", "ogg": "audio/ogg", "flac": "audio/flac",
    "png": "image/png", "jpg": "image/jpeg", "webp": "image/webp", "gif": "image/gif",
    "mp4": "video/mp4", "webm": "video/webm", "glb": "model/gltf-binary",
    "gltf": "model/gltf+json", "zip": "application/zip", "json": "application/json",
    "fbx": "application/octet-stream", "obj": "application/octet-stream",
    "stl": "application/octet-stream",
}  # fmt: skip
PLAYED = {k: v for k, v in TYPES.items() if v.startswith(("audio/", "video/"))}
ORDERS = {"new": "published_at.desc.nullslast", "loved": "likes.desc", "taken": "downloads.desc"}
TEXT_ENDS = {"skill": "md", "prompt": "md", "vault": "md", "mcp": "json", "code": "txt"}
CARD = (
    "id,kind,title,summary,tags,license,status,note,likes,downloads,published_at,updated_at,owner,"
    "by:profiles!items_owner_fkey(id,name,avatar_url),liked:likes(at),kept:favourites(at),"
    "files:item_files(id,role,name,size,position)"
)
# The same endings that private.fits() of the database lets in.
PREVIEWS = ["png", "jpg", "jpeg", "webp", "gif", "mp4", "webm"]
FILES: dict[Kind, list[str]] = {
    "model": ["glb", "gltf", "fbx", "obj", "stl", "zip"],
    "audio": ["wav", "mp3", "ogg", "flac"],
    "vfx": ["png", "webp", "gif", "mp4", "webm", "json", "zip"],
    "code": ["lua", "luau", "py", "js", "ts", "cs", "gd", "glsl", "txt", "md", "json", "zip"],
    "skill": ["md", "skill", "zip"],
    "prompt": ["md", "txt"],
    "vault": ["md", "zip"],
    "mcp": ["json", "md", "zip"],
    "api": [],
}
LICENCE_SAYS = {
    "CC0-1.0": "Use it for anything, also without naming the author.",
    "CC-BY-4.0": "Use it for anything, also to earn money, if you name the author.",
    "CC-BY-SA-4.0": "Use it if you name the author and share what you make of it the same way.",
    "CC-BY-NC-4.0": "Use it if you name the author, but not to earn money.",
    "MIT": "Use it for anything, and keep the text of the licence with it.",
    "Apache-2.0": "Use it for anything, keep the licence with it and say what you changed.",
    "GPL-3.0": "Use it, and give out what you make of it with its source, the same way.",
    "all-rights-reserved": "Only look at it, unless the author allows you more.",
}


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Draft(_Strict):
    """What its owner writes about an item."""

    kind: Kind
    title: str = Field(min_length=3, max_length=80)
    summary: str = Field("", max_length=200)
    description: str = Field("", max_length=8000)
    tags: list[Tag] = Field([], max_length=8)
    license: License
    content: str = Field("", max_length=60_000)
    link: (
        Annotated[str, StringConstraints(pattern=r'^https://[a-z0-9.-]+\.[a-z]{2,}(/[^\s<>"]*)?$')]
        | None
    ) = Field(None, max_length=400)


class Report(_Strict):
    reason: Reason
    details: str = Field("", max_length=500)
    comment: Id | None = None


class Judgement(_Strict):
    person: Id
    what: Literal["ban", "mute"]
    reason: str = Field("", max_length=500)
    days: int | None = Field(None, ge=0, le=3650)  # None: until somebody ends it. 0: it ends now


class Limits(_Strict):
    """The same numbers that the database allows."""

    day_tokens: int = Field(ge=0)
    day_tokens_all: int = Field(ge=0)
    answer_tokens: int = Field(ge=256, le=64_000)
    minute_requests: int = Field(ge=1, le=120)
    file_bytes: int = Field(ge=1, le=52_428_800)
    item_files: int = Field(ge=1, le=40)
    person_bytes: int = Field(ge=0)
    reports_to_hide: int = Field(ge=1, le=50)


class OldestVersion(_Strict):
    version: Annotated[
        str, StringConstraints(strip_whitespace=True, pattern=r"^(\d{1,4}(\.\d{1,4}){1,3})?$")
    ]


def _query(table: str, **filters: str | int) -> str:
    return f"/rest/v1/{table}?{urlencode(filters, quote_via=quote, safe='*.,:!()')}"


def _asked_for(words: str) -> str | None:
    """The beginnings of words, all of them wanted, as the database searches."""
    found = re.findall(r"\w+", words.lower())[:8]
    return "fts(simple)." + "&".join(f"{word}:*" for word in found) if found else None


def _plain(name: str) -> str:
    """A name without folders in it that every system can hold."""
    return tidy(re.sub(r"[/\\]", "-", name))


class Market:
    def __init__(self, cloud: Cloud, seen: Path, downloads: Path) -> None:
        self._cloud = cloud
        self._seen = seen  # pictures and sounds that were looked at
        self._downloads = downloads
        self._faces: OrderedDict[str, str] = OrderedDict()  # person -> the address of the avatar
        self._looking: dict[str, asyncio.Lock] = {}
        self._tidying = threading.Lock()

    @property
    def _me(self) -> str:
        if self._cloud.person is None:
            raise StudioError("Sign in with Discord first.", code="SIGN_IN_FIRST")
        return str(self._cloud.person["id"])

    def _speak(self) -> None:
        """Said here, before something was uploaded for nothing. The database refuses it as well."""
        if (self._cloud.state()["person"] or {}).get("muted"):
            raise StudioError("You are muted in the marketplace.",
                              hint="You can still look at everything and download it.")  # fmt: skip

    async def _rows(self, table: str, **filters: str | int) -> list[dict[str, Any]]:
        said = await self._cloud.ask("GET", _query(table, **filters))
        rows = said.get("rows")
        return [r for r in rows if isinstance(r, dict)] if isinstance(rows, list) else []

    # --- looking around -------------------------------------------------------------------------

    async def browse(self, *, kind: Kind | None = None, words: str = "", tag: str = "",
                     order: Order = "new", which: Which = "all", by: str = "",
                     skip: int = 0) -> dict[str, Any]:  # fmt: skip
        """One page of cards."""
        filters: dict[str, str | int] = {"select": CARD, "limit": ON_A_PAGE + 1, "offset": skip}
        filters["order"] = f"{'updated_at.desc' if which == 'mine' else ORDERS[order]},id"
        if which == "mine":
            filters["owner"] = f"eq.{self._me}"
        else:  # staff sees everything in the database, but here it looks like for everybody
            filters["status"] = "eq.public"
            if by:
                filters["owner"] = f"eq.{by}"
        if which == "kept":
            filters["select"] = CARD.replace("kept:favourites(at)", "kept:favourites!inner(at)")
        if kind:
            filters["kind"] = f"eq.{kind}"
        if tag:
            filters["tags"] = f"cs.{{{tag}}}"
        if asked := _asked_for(words):
            filters["search"] = asked
        rows = await self._rows("items", **filters)
        return {"items": [self._card(r) for r in rows[:ON_A_PAGE]], "more": len(rows) > ON_A_PAGE}

    def _person(self, row: Any) -> dict[str, Any]:
        """Somebody's name, and whether there is a picture of them."""
        if not isinstance(row, dict):
            return {"id": None, "name": "", "face": False}
        if row.get("avatar_url"):
            self._faces[str(row["id"])] = str(row["avatar_url"])
            self._faces.move_to_end(str(row["id"]))
            while len(self._faces) > MOST_KEPT_FACES:
                self._faces.popitem(last=False)
        return {"id": row.get("id"), "name": str(row.get("name") or "")[:40],
                "face": bool(row.get("avatar_url"))}  # fmt: skip

    def _card(self, row: dict[str, Any]) -> dict[str, Any]:
        files = sorted(row.get("files") or [], key=lambda f: (f["position"], f["name"]))
        parts = [{**f, "end": str(f["name"]).rpartition(".")[2].lower()} for f in files]
        return {
            **{k: row.get(k) for k in ("id", "kind", "title", "summary", "tags", "license", "status",
                                       "note", "likes", "downloads", "published_at", "updated_at")},
            "says": LICENCE_SAYS.get(str(row.get("license")), ""),
            "by": self._person(row.get("by")), "mine": row.get("owner") == self._me,
            "liked": bool(row.get("liked")), "kept": bool(row.get("kept")),
            "shown": [f for f in parts if f["role"] == "preview"],
            "files": [f for f in parts if f["role"] == "file"],
        }  # fmt: skip

    async def one(self, item: str) -> dict[str, Any]:
        rows = await self._rows(
            "items", select=f"{CARD},description,content,link", id=f"eq.{item}", limit=1
        )
        if not rows:
            raise NotFound("This item is not there any more.")
        said = await self._rows(
            "comments", item=f"eq.{item}", order="created_at.desc", limit=MOST_COMMENTS,
            select="id,body,hidden,created_at,author,by:profiles!comments_author_fkey(id,name,avatar_url)",
        )  # fmt: skip
        return {
            **self._card(rows[0]),
            **{k: rows[0].get(k) for k in ("description", "content", "link")},
            "comments": [
                {**{k: c.get(k) for k in ("id", "body", "hidden", "created_at")},
                 "by": self._person(c.get("by")), "mine": c.get("author") == self._me}
                for c in said
            ],
        }  # fmt: skip

    async def face(self, person: str) -> tuple[bytes, str]:
        found = await self._cloud.picture_of(self._faces.get(person))
        if found is None:
            raise NotFound("There is no picture.")
        return found

    async def _file(self, item: str, file: str) -> dict[str, Any]:
        rows = await self._rows("item_files", id=f"eq.{file}", item=f"eq.{item}", limit=1,
                                select="id,name,role,size,path")  # fmt: skip
        if not rows:
            raise NotFound("This file is not there any more.")
        return rows[0]

    async def _bytes(self, file: dict[str, Any]) -> bytes:
        size = int(file["size"])
        data = await self._cloud.download(
            f"/storage/v1/object/authenticated/market/{quote(str(file['path']))}",
            min(size, MOST_FILE_BYTES),
        )
        if len(data) != size:
            raise NotFound("This file is not what it should be.")
        return data

    async def picture(self, item: str, file: str, *, large: bool = False) -> Path:
        """A picture of an item, drawn anew: no byte of the uploaded file reaches the page."""
        path = self._seen / f"{file}-{LARGE if large else SMALL}.webp"
        async with self._looking.setdefault(path.name, asyncio.Lock()):
            if not path.is_file():
                data = await self._bytes(await self._file(item, file))
                await asyncio.to_thread(self._keep, path, _drawn(data, LARGE if large else SMALL))
        self._looking.pop(path.name, None)
        return path

    async def played(self, item: str, file: str) -> tuple[Path, str]:
        """A sound or a film, to listen or watch before a download."""
        about = await self._file(item, file)
        end = str(about["name"]).rpartition(".")[2].lower()
        if end not in PLAYED:
            raise NotFound("This is neither a video nor a sound.")
        path = self._seen / f"{file}.{end}"
        if not path.is_file():
            await asyncio.to_thread(self._keep, path, await self._bytes(about))
        return path, PLAYED[end]

    def _keep(self, path: Path, data: bytes) -> None:
        """What was looked at stays for the next time, until it is too much."""
        self._seen.mkdir(parents=True, exist_ok=True)
        with self._tidying:  # several are looked at together, each in a thread of its own
            atomic_write_bytes(path, data, overwrite=True)
            kept = [(p, p.stat()) for p in self._seen.iterdir() if p.is_file() and p != path]
            room = MOST_CACHE_BYTES - len(data)
            for old, about in sorted(kept, key=lambda one: one[1].st_mtime, reverse=True):
                room -= about.st_size
                if room < 0:
                    with contextlib.suppress(OSError):  # it is being played: Windows holds it
                        old.unlink()

    # --- taking something ---------------------------------------------------------------------------

    async def take(self, item: str) -> dict[str, Any]:
        """Its files and its text into a folder of their own. Nothing of it is opened."""
        found = await self.one(item)
        folder = self._downloads / f"{_plain(found['title'])} ({item[:8]})"
        paths = {f["id"]: f for f in await self._rows("item_files", item=f"eq.{item}",
                                                      select="id,name,role,size,path")}  # fmt: skip
        names: list[str] = []
        folder.mkdir(parents=True, exist_ok=True)
        for file in found["files"]:
            name = _free(_plain(str(file["name"])), names)
            data = await self._bytes(paths[file["id"]])
            await asyncio.to_thread((folder / name).write_bytes, data)
        if found["content"].strip():
            name = "SKILL" if found["kind"] == "skill" else _plain(found["title"])
            name = _free(f"{name}.{TEXT_ENDS.get(found['kind'], 'txt')}", names)
            await asyncio.to_thread((folder / name).write_text, found["content"], "utf-8")
        about = [
            found["title"], f"By {found['by']['name']} in the marketplace of Forge Studio", "",
            f"Licence: {found['license']}. {found['says']}",
            *([f"Address: {found['link']}"] if found["link"] else []),
            f"Taken on {time.strftime('%Y-%m-%d')}", "", found["description"] or found["summary"],
        ]  # fmt: skip
        words = "\n".join(about).rstrip() + "\n"
        await asyncio.to_thread((folder / _free("ABOUT.txt", names)).write_text, words, "utf-8")
        if found["status"] == "public" and not found["mine"]:
            await self._cloud.ask("POST", "/rest/v1/rpc/count_download", body={"which": item})
        return {"folder": str(folder), "files": names}

    async def skill_of(self, item: str) -> tuple[str | None, bytes | None]:
        """The text of a skill, or its package."""
        found = await self.one(item)
        if found["kind"] != "skill":
            raise StudioError("This is not a skill.")
        pack = next((f for f in found["files"] if f["end"] == "zip"), None)
        text = next((f for f in found["files"] if f["end"] == "md"), None)
        data = await self._bytes(await self._file(item, f["id"])) if (f := pack or text) else b""
        if found["status"] == "public" and not found["mine"]:
            await self._cloud.ask("POST", "/rest/v1/rpc/count_download", body={"which": item})
        if pack:
            return None, data
        return (data.decode("utf-8", "replace") if text else found["content"]), None

    # --- saying something -----------------------------------------------------------------------------

    async def mark(self, item: str, table: Literal["likes", "favourites"], on: bool) -> None:
        if on:
            try:
                await self._cloud.ask("POST", f"/rest/v1/{table}", body={"item": item})
            except StudioError as exc:
                if exc.message != "You did this already.":
                    raise
        else:
            await self._cloud.ask(
                "DELETE", _query(table, item=f"eq.{item}", person=f"eq.{self._me}")
            )

    async def comment(self, item: str, body: str) -> None:
        self._speak()
        await self._cloud.ask("POST", "/rest/v1/comments", body={"item": item, "body": body})

    async def uncomment(self, comment: str) -> None:
        await self._cloud.ask("DELETE", _query("comments", id=f"eq.{comment}"))

    async def report(self, item: str, report: Report) -> None:
        body = {"item": item, **report.model_dump(exclude_none=True)}
        await self._cloud.ask("POST", "/rest/v1/reports", body=body)

    # --- offering something ---------------------------------------------------------------------------

    async def create(self, draft: Draft) -> str:
        self._speak()
        made = await self._cloud.ask("POST", _query("items", select="id"),
                                     body=draft.model_dump(), back=True)  # fmt: skip
        return str(made["rows"][0]["id"])

    async def change(self, item: str, draft: Draft) -> None:
        self._speak()
        made = await self._cloud.ask(
            "PATCH", _query("items", id=f"eq.{item}", select="id"), body=draft.model_dump(),
            back=True,
        )  # fmt: skip
        if not made.get("rows"):
            raise StudioError("This item cannot be changed like this.")

    async def withdraw(self, item: str) -> None:
        await self._cloud.ask("POST", "/rest/v1/rpc/withdraw_item", body={"which": item})

    async def add_file(
        self, item: str, name: str, role: Literal["file", "preview"], data: bytes, position: int
    ) -> dict[str, Any]:
        self._speak()
        name = tidy(name.replace("\\", "/").rpartition("/")[2])
        stem, _, end = name.rpartition(".")
        end = {"jpeg": "jpg", "skill": "zip"}.get(end.lower(), end.lower())
        if role == "preview" and end in ("png", "jpg", "webp"):
            data, end = await asyncio.to_thread(_drawn, data, LARGE), "webp"
        if not stem or not data:
            raise StudioError("This file is empty.")
        made = await self._cloud.ask(
            "POST", _query("item_files", select="id,name,size,role,path"), back=True,
            body={"item": item, "role": role, "name": f"{stem[:90]}.{end}", "size": len(data),
                  "position": position},
        )  # fmt: skip
        row = made["rows"][0]
        try:
            await self._cloud.upload(f"/storage/v1/object/market/{quote(row['path'])}", data,
                                     TYPES.get(end, "text/plain"))  # fmt: skip
        except StudioError:
            await self._cloud.ask("DELETE", _query("item_files", id=f"eq.{row['id']}"))
            raise
        return {**{k: row[k] for k in ("id", "name", "size", "role")}, "end": end}

    async def drop_file(self, item: str, file: str) -> None:
        found = await self._file(item, file)
        if not await self._rows("items", select="id", id=f"eq.{item}", owner=f"eq.{self._me}",
                                status="eq.draft"):  # fmt: skip
            raise StudioError("Files can only be added to your own draft.")
        # The storage first: it asks the list of files who may touch one.
        await self._cloud.ask("DELETE", "/storage/v1/object/market",
                              body={"prefixes": [found["path"]]})  # fmt: skip
        await self._cloud.ask("DELETE", _query("item_files", id=f"eq.{file}"))

    async def publish(self, item: str) -> dict[str, Any]:
        self._speak()
        said = await self._cloud.ask("POST", "/functions/v1/forge/publish", body={"item": item},
                                     wait=CHECK_S)  # fmt: skip
        problems = [str(p)[:300] for p in said.get("problems") or []]
        return {"status": str(said.get("status")), "problems": problems}

    async def delete(self, item: str) -> None:
        paths = [f["path"] for f in await self._rows("item_files", item=f"eq.{item}", select="path",
                                                     owner=f"eq.{self._me}")]  # fmt: skip
        if paths:  # first: without the item nobody would know that they are there
            await self._cloud.ask("DELETE", "/storage/v1/object/market", body={"prefixes": paths})
        await self._cloud.ask("DELETE", _query("items", id=f"eq.{item}", owner=f"eq.{self._me}"))


class Staff:
    """What moderators and administrators do. The database checks each time who asks."""

    def __init__(self, cloud: Cloud, market: Market) -> None:
        self._cloud, self._market = cloud, market

    async def numbers(self) -> dict[str, Any]:
        found: dict[str, Any] = await self._cloud.ask("POST", "/rest/v1/rpc/staff_numbers", body={})
        return found

    async def people(self, words: str = "", only: bool = False, skip: int = 0) -> dict[str, Any]:
        said = await self._cloud.ask("POST", "/rest/v1/rpc/people", body={
            "words": words, "only_sanctioned": only, "skip": skip,
        })  # fmt: skip
        rows = said.get("rows") or []
        now = datetime.now(UTC)
        return {"people": [
            {**self._market._person(r), "role": r["role"], "since": r["created_at"],
             "ban": _lasting(r["banned_until"], r["ban_reason"], now),
             "mute": _lasting(r["muted_until"], r["mute_reason"], now)}
            for r in rows
        ], "more": len(rows) == PEOPLE_ON_A_PAGE}  # fmt: skip

    async def judge(self, about: Judgement) -> None:
        ends = {None: "infinity", 0: "-infinity"}
        until = datetime.now(UTC) + timedelta(days=about.days or 0)
        await self._cloud.ask("POST", f"/rest/v1/rpc/{about.what}", body={
            "person": about.person, "reason": about.reason,
            "until": ends.get(about.days, until.isoformat()),
        })  # fmt: skip

    async def set_role(self, person: str, role: str) -> None:
        await self._cloud.ask(
            "POST", "/rest/v1/rpc/set_role", body={"person": person, "new_role": role}
        )

    async def reports(self) -> list[dict[str, Any]]:
        """The open reports, those about the same thing together."""
        rows = await self._market._rows(
            "reports", open="is.true", order="created_at", limit=MOST_REPORTS,
            select="id,reason,details,created_at,comment,who:profiles!reports_reporter_fkey(id,name),"
                   "about:items!reports_item_fkey(id,kind,title,status,by:profiles!items_owner_fkey"
                   "(id,name,avatar_url)),said:comments!reports_comment_fkey(id,body,hidden,"
                   "by:profiles!comments_author_fkey(id,name,avatar_url))",
        )  # fmt: skip
        found: dict[str, dict[str, Any]] = {}
        for row in rows:
            item, said = row.get("about"), row.get("said")
            if not isinstance(item, dict):
                continue
            one = found.setdefault(str((said or item)["id"]), {
                "item": {k: item[k] for k in ("id", "kind", "title", "status")},
                "comment": said and {k: said[k] for k in ("id", "body", "hidden")},
                "by": self._market._person((said or item).get("by")), "reports": [],
            })  # fmt: skip
            one["reports"].append({
                **{k: row[k] for k in ("reason", "details", "created_at")},
                "who": self._market._person(row.get("who")),
            })  # fmt: skip
        return sorted(found.values(), key=lambda one: -len(one["reports"]))

    async def items(self, status: Literal["waiting", "hidden"]) -> list[dict[str, Any]]:
        rows = await self._market._rows("items", select=f"{CARD},link", status=f"eq.{status}",
                                        order="updated_at.desc", limit=100)  # fmt: skip
        return [{**self._market._card(r), "link": r.get("link")} for r in rows]

    async def decide(self, item: str, decision: str, reason: str) -> None:
        await self._cloud.ask("POST", "/rest/v1/rpc/review_item", body={
            "which": item, "decision": decision, "reason": reason,
        })  # fmt: skip

    async def decide_comment(self, comment: str, hide: bool, reason: str) -> None:
        await self._cloud.ask("POST", "/rest/v1/rpc/review_comment", body={
            "which": comment, "hide": hide, "reason": reason,
        })  # fmt: skip

    async def log(self, skip: int = 0) -> dict[str, Any]:
        rows = await self._market._rows(
            "moderation_log", order="id.desc", limit=LINES_ON_A_PAGE + 1, offset=skip,
            select="id,at,action,reason,until,about,actor:profiles!moderation_log_actor_fkey(id,name),"
                   "subject:profiles!moderation_log_subject_fkey(id,name)",
        )  # fmt: skip
        lines = [{**{k: r[k] for k in ("id", "at", "action", "reason", "until")},
                  "actor": self._market._person(r.get("actor"))["name"],
                  "subject": self._market._person(r.get("subject"))["name"],
                  "item": (r.get("about") or {}).get("item")} for r in rows[:LINES_ON_A_PAGE]]  # fmt: skip
        return {"lines": lines, "more": len(rows) > len(lines)}

    async def limits(self) -> dict[str, Any]:
        rows = await self._market._rows("app_limits", select=",".join(Limits.model_fields))
        if not rows:
            raise NotFound("The limits are missing.")
        return rows[0]

    async def set_limits(self, limits: Limits) -> None:
        made = await self._cloud.ask("PATCH", _query("app_limits", one="is.true", select="day_tokens"),
                                     body=limits.model_dump(), back=True)  # fmt: skip
        if not made.get("rows"):
            raise StudioError("Only admins can do this.")

    async def versions(self) -> dict[str, str | None]:
        """The oldest version that still works ("" is every one), and the ones to choose from."""
        said = await self._cloud.ask("GET", "/rest/v1/rpc/oldest_version")
        newest = await newest_version()
        return {
            "oldest": str(said.get("rows") or ""),
            "newest": newest["version"] if newest else None,
        }

    async def require_version(self, version: str) -> None:
        """Older versions stop working. Never the own one, and never when nobody could update."""
        if is_older(__version__, version):
            raise StudioError(
                "This is newer than your own version, so you would lock yourself out.",
                hint="Update your own Forge Studio first.",
            )
        if version:
            newest = await newest_version()
            if newest is None:
                raise StudioError(
                    "GitHub names no published version, so nobody could update.",
                    hint="Publish the new version first, or try again in a few minutes.",
                )
            if is_older(newest["version"], version):
                raise StudioError(
                    "This version is not published yet, so nobody could update.",
                    hint="Publish it on GitHub first.",
                )
        await self._cloud.ask("POST", "/rest/v1/rpc/require_version", body={"version": version})


def _lasting(until: Any, reason: Any, now: datetime) -> dict[str, Any] | None:
    """A ban or a mute that holds now."""
    if until in (None, "-infinity"):
        return None
    if until != "infinity" and datetime.fromisoformat(str(until)) <= now:
        return None
    return {"until": None if until == "infinity" else until, "reason": reason}


def _drawn(data: bytes, longest: int) -> bytes:
    """A picture as new pixels: without places, names of cameras and other hidden things in it."""
    try:
        with Picture.open(io.BytesIO(data), formats=FORMATS) as image:
            if image.width * image.height > MOST_PIXELS:
                raise StudioError("This picture is too large.")
            kind = "RGBA" if image.has_transparency_data else "RGB"
            small = ImageOps.exif_transpose(image).convert(kind)
    except (OSError, ValueError, SyntaxError, Picture.DecompressionBombError) as exc:
        raise StudioError("This is not a picture that can be shown.") from exc
    small.thumbnail((longest, longest), Picture.Resampling.LANCZOS)
    out = io.BytesIO()
    few = small.width * small.height <= SPRITE_PIXELS  # pixel art would become blurred
    small.save(out, "WEBP", quality=86, method=4, lossless=few)
    return out.getvalue()


def _free(name: str, taken: list[str]) -> str:
    """The name, or one beside it, and from now on it is taken. Case does not count on Windows."""
    stem, dot, end = name.rpartition(".")
    number, free = 2, name
    while free.lower() in (t.lower() for t in taken):
        free, number = f"{stem} ({number}){dot}{end}", number + 1
    taken.append(free)
    return free
