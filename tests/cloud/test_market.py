"""The marketplace and the staff's panel: the app, the real database, the real Edge Function."""

from __future__ import annotations

import io
import zipfile
from pathlib import Path
from typing import Any

import pytest
from PIL import Image

from forge_studio.errors import AccountError, NotFound
from forge_studio.studio import support
from forge_studio.studio.market import FILES, PREVIEWS, Draft
from tests.cloud.conftest import PNG, sign_in
from tests.cloud.platform import SUPABASE, Database, Platform, Refused
from tests.studio.conftest import Window

GLB = b"glTF" + (2).to_bytes(4, "little") + b"\0" * 60
DRAFT = {"kind": "model", "title": "Fox statue", "summary": "A fox of stone", "tags": ["fox"],
         "license": "CC-BY-4.0", "description": "Stands **well**."}  # fmt: skip


def picture(size: tuple[int, int] = (900, 600), kind: str = "JPEG", **more: Any) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", size, (200, 90, 40)).save(out, kind, **more)
    return out.getvalue()


def packed(**files: str) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as pack:
        for name, words in files.items():
            pack.writestr(name.replace("__", "."), words)
    return out.getvalue()


async def upload(window: Window, item: str, name: str, data: bytes, role: str = "file") -> Any:
    return await window.http.post(
        f"/api/market/{item}/files", params={"name": name, "role": role}, content=data
    )


async def refused(window: Window, method: str, path: str, says: str, /, **body: Any) -> None:
    answer = await window.send(method, path, **body)
    assert answer.status_code in (404, 409), answer.text
    assert says in answer.json()["error"]["message"], answer.text


def offered(
    platform: Platform, owner: str, title: str = "Old lamp", kind: str = "model",
    files: dict[str, bytes] | None = None, content: str = "words", license: str = "MIT",
) -> str:  # fmt: skip
    """Something public of somebody else, without the app."""
    db, words = platform.db, [v.replace("'", "''") for v in (kind, title, license, content)]
    values = ", ".join(f"'{word}'" for word in words)
    its = db.as_person(
        owner, f"insert into items (kind, title, license, content) values ({values}) returning id"
    )
    for name, data in (files or {}).items():
        path = db.as_person(owner, "insert into item_files (item, name, size) values "
                            f"('{its}', '{name}', {len(data)}) returning path")  # fmt: skip
        db.sql(f"insert into storage.objects (bucket_id, name) values ('market', '{path}')")
        platform.files[path] = (data, "application/octet-stream")
    proof = db.sql(f"select begin_publication('{its}', '{owner}')")
    assert db.sql(f"select finish_publication('{its}', '{proof}', true)") == "public"
    return its


def promote(db: Database, person: str, role: str) -> None:
    db.sql(f"update standing set role = '{role}' where id = '{person}'")


async def test_an_offer_from_the_draft_to_a_download(locked: Window, platform: Platform) -> None:
    await sign_in(locked)
    its = (await locked.post("/api/market", **DRAFT))["id"]
    exif = Image.Exif()
    exif[0x010E] = "taken at home"
    added = await upload(locked, its, "C:\\me\\my fox.JPEG", picture(exif=exif), "preview")
    assert added.json()["name"] == "my fox.webp"
    assert (await upload(locked, its, "fox.glb", GLB)).status_code == 200
    (stored,) = [data for path, (data, _) in platform.files.items() if path.endswith("webp")]
    assert b"taken at home" not in stored and len(Image.open(io.BytesIO(stored)).getexif()) == 0

    assert (await locked.get("/api/market"))["items"] == []  # nobody sees a draft
    (mine,) = (await locked.get("/api/market?which=mine"))["items"]
    assert (mine["status"], mine["mine"]) == ("draft", True)
    assert await locked.post(f"/api/market/{its}/publish") == {"status": "public", "problems": []}
    (card,) = (await locked.get("/api/market"))["items"]
    assert (card["title"], card["by"]["name"], card["tags"]) == ("Fox statue", "Mika", ["fox"])
    assert "name the author" in card["says"]

    shown = card["shown"][0]["id"]
    for path, longest in ((f"picture/{shown}", 560), (f"picture/{shown}?large", 900)):
        answer = await locked.http.get(f"/api/market/{its}/{path}")
        assert answer.headers["content-type"] == "image/webp"
        assert max(Image.open(io.BytesIO(answer.content)).size) == longest

    taken = await locked.post(f"/api/market/{its}/take")
    folder = Path(taken["folder"])
    assert folder.parent == locked.studio.app.home / "downloads"
    assert sorted(p.name for p in folder.iterdir()) == ["ABOUT.txt", "fox.glb"]
    assert (folder / "fox.glb").read_bytes() == GLB
    about = (folder / "ABOUT.txt").read_text("utf-8")
    assert "By Mika" in about and "CC-BY-4.0" in about
    assert (await locked.get(f"/api/market/{its}"))["downloads"] == 0  # one's own does not count


async def test_what_cannot_be_offered_is_said_in_words(locked: Window, platform: Platform) -> None:
    await sign_in(locked)
    key = "sk-" + "proj-abcdefghijklmnopqrstuv"
    await refused(locked, "POST", "/api/market", "looks like a key", **{**DRAFT, "summary": key})
    await refused(locked, "POST", "/api/market", "should not", **{**DRAFT, "title": "x"})
    its = (await locked.post("/api/market", **DRAFT))["id"]
    for name, data, says in (("run.exe", b"MZ", "does not belong here"), ("a.glb", b"", "empty"),
                             ("noname", b"x", "empty")):  # fmt: skip
        answer = await upload(locked, its, name, data)
        assert says in answer.json()["error"]["message"], answer.text
    fake = await upload(locked, its, "a.png", b"<svg onload=alert(1)>", "preview")
    assert "not a picture" in fake.json()["error"]["message"]
    assert (await locked.get(f"/api/market/{its}"))["files"] == []

    await upload(locked, its, "tools.zip", packed(readme__md="hi", setup__exe="MZ"))
    said = await locked.post(f"/api/market/{its}/publish")
    assert said["status"] == "draft" and "holds a program: setup.exe" in said["problems"][0]
    (mine,) = (await locked.get("/api/market?which=mine"))["items"]
    assert "holds a program" in mine["note"]  # and it is still there later


async def test_a_failed_upload_leaves_no_file_behind(
    locked: Window, platform: Platform, monkeypatch: pytest.MonkeyPatch
) -> None:
    await sign_in(locked)
    its = (await locked.post("/api/market", **DRAFT))["id"]
    monkeypatch.setattr("forge_studio.studio.market.TYPES", {"glb": "application/x-unknown"})
    assert (await upload(locked, its, "fox.glb", GLB)).status_code == 409
    assert (await locked.get(f"/api/market/{its}"))["files"] == [] and platform.files == {}


async def test_what_is_public_stays_what_was_checked(locked: Window, platform: Platform) -> None:
    await sign_in(locked)
    its = (await locked.post("/api/market", **DRAFT))["id"]
    file = (await upload(locked, its, "fox.glb", GLB)).json()["id"]
    await locked.post(f"/api/market/{its}/publish")
    await refused(locked, "DELETE", f"/api/market/{its}/files/{file}", "your own draft")
    assert len(platform.files) == 1
    assert "your own draft" in (await upload(locked, its, "b.glb", GLB)).json()["error"]["message"]
    await locked.post(f"/api/market/{its}/withdraw")
    assert (await locked.get("/api/market"))["items"] == []
    assert (await locked.send("DELETE", f"/api/market/{its}/files/{file}")).status_code == 200
    assert platform.files == {}
    # New words do the same by themselves.
    await upload(locked, its, "fox.glb", GLB)
    await locked.post(f"/api/market/{its}/publish")
    changed = {**DRAFT, "title": "Stone fox"}
    assert (await locked.send("PUT", f"/api/market/{its}", **changed)).status_code == 200
    (mine,) = (await locked.get("/api/market?which=mine"))["items"]
    assert (mine["title"], mine["status"]) == ("Stone fox", "draft")
    assert (await locked.send("DELETE", f"/api/market/{its}")).status_code == 200
    assert platform.files == {} and (await locked.get("/api/market?which=mine"))["items"] == []


async def test_a_strangers_names_stay_inside_the_folder(locked: Window, platform: Platform) -> None:
    other = platform.db.person("Other")
    its = offered(
        platform, other, "..\\..\\evil/../x", files={"con.obj": b"v 0 0 0", "a.obj": b"1"}
    )
    platform.db.sql("update item_files set name = 'A.obj' where name = 'a.obj'")
    await sign_in(locked)
    taken = await locked.post(f"/api/market/{its}/take")
    folder = Path(taken["folder"])
    assert folder.parent == locked.studio.app.home / "downloads"
    names = sorted(p.name for p in folder.iterdir())
    assert "_con.obj" in names and "ABOUT.txt" in names and "A.obj" in names
    assert all(p.is_file() for p in folder.iterdir())
    await locked.post(f"/api/market/{its}/take")  # once more: the same folder
    assert sorted(p.name for p in folder.iterdir()) == names
    assert (await locked.get(f"/api/market/{its}"))["downloads"] == 1  # once for a day


async def test_a_file_of_another_size_is_not_kept(locked: Window, platform: Platform) -> None:
    its = offered(platform, platform.db.person("Other"), files={"lamp.glb": GLB})
    ((path, (_, kind)),) = platform.files.items()
    await sign_in(locked)
    for data in (GLB + b"more", GLB[:-1]):
        platform.files[path] = (data, kind)
        await refused(locked, "POST", f"/api/market/{its}/take", "not what it should be")
    assert not list((locked.studio.app.home / "downloads").rglob("*.glb"))


async def test_looking_for_something(locked: Window, platform: Platform) -> None:
    one, two = platform.db.person("One"), platform.db.person("Two")
    lamp = offered(platform, one, "Old street lamp")
    fox = offered(platform, two, "Fox prompt", "prompt")
    await sign_in(locked)

    async def titles(query: str) -> list[str]:
        return [i["title"] for i in (await locked.get(f"/api/market?{query}"))["items"]]

    assert await titles("") == ["Fox prompt", "Old street lamp"]  # the newest first
    assert await titles("words=stre%20LAM") == ["Old street lamp"]
    assert await titles("words=%26%7C!(%3A*%20'%3B--") == ["Fox prompt", "Old street lamp"]
    assert await titles("words=nothing") == []
    assert await titles("kind=prompt") == await titles(f"by={two}") == ["Fox prompt"]
    assert (await locked.http.get("/api/market?kind=prompt)")).status_code == 409
    await locked.send("PUT", f"/api/market/{lamp}/likes", on=True)
    await locked.send("PUT", f"/api/market/{lamp}/likes", on=True)  # a second click is no problem
    assert await titles("order=loved") == ["Old street lamp", "Fox prompt"]
    assert await titles("which=kept") == []
    await locked.send("PUT", f"/api/market/{fox}/favourites", on=True)
    assert await titles("which=kept") == ["Fox prompt"]
    found = await locked.get(f"/api/market/{lamp}")
    assert (found["liked"], found["likes"], found["kept"]) == (True, 1, False)
    await locked.send("PUT", f"/api/market/{lamp}/likes", on=False)
    assert (await locked.get(f"/api/market/{lamp}"))["likes"] == 0


async def test_many_items_come_in_pages(locked: Window, platform: Platform) -> None:
    db, one = platform.db, platform.db.person("One")
    db.sql(
        "alter table items disable trigger not_too_many; insert into items (owner, kind, title, "
        f"license, status, published_at) select '{one}', 'prompt', 'Number ' || n, 'MIT', 'public', "
        "now() from generate_series(1, 30) n; alter table items enable trigger not_too_many"
    )
    await sign_in(locked)
    first = await locked.get("/api/market")
    second = await locked.get("/api/market?skip=24")
    assert (len(first["items"]), first["more"]) == (24, True)
    assert (len(second["items"]), second["more"]) == (6, False)
    assert len({i["id"] for i in first["items"] + second["items"]}) == 30


async def test_comments_and_reports(locked: Window, platform: Platform) -> None:
    db = platform.db
    one = db.person("One", avatar_url="https://cdn.discordapp.com/avatars/1/a.png")
    platform.picture = PNG
    its = offered(platform, one)
    db.as_person(one, f"insert into comments (item, body) values ('{its}', 'Thanks for looking')")
    me = (await sign_in(locked))["person"]["id"]
    await locked.post(f"/api/market/{its}/comments", body="Very good")
    mine, theirs = (await locked.get(f"/api/market/{its}"))["comments"]
    assert (mine["body"], mine["mine"], theirs["mine"]) == ("Very good", True, False)
    face = await locked.http.get(f"/api/market/people/{one}/face")
    assert (face.content, face.headers["content-type"]) == (PNG, "image/png")
    assert (await locked.http.get(f"/api/market/people/{me}/face")).status_code == 404
    assert (await locked.send("DELETE", f"/api/market/comments/{mine['id']}")).status_code == 200

    report = f"/api/market/{its}/reports"
    await locked.post(report, reason="stolen", details="It is mine")
    await refused(locked, "POST", report, "did this already", reason="spam")
    await locked.post(report, reason="offensive", comment=theirs["id"])
    # Somebody who is muted can look and take, but not speak.
    db.sql(f"update standing set muted_until = 'infinity' where id = '{me}'")
    await refused(locked, "POST", f"/api/market/{its}/comments", "not allowed", body="Hello")
    await locked.post("/api/cloud/retry")
    await refused(locked, "POST", f"/api/market/{its}/comments", "You are muted", body="Hello")
    await refused(locked, "POST", "/api/market", "You are muted", **DRAFT)
    await locked.post(f"/api/market/{its}/take")


async def test_a_skill_goes_to_the_shelf(locked: Window, platform: Platform) -> None:
    one = platform.db.person("One")
    text = "---\nname: {}\ndescription: Use it for doors.\n---\n\n# Doors\n\n1. Open it.\n"
    plain = offered(platform, one, "Doors", "skill", content=text.format("my-doors"))
    pack = packed(SKILL__md=text.format("my-gates"), more__md="More")
    zipped = offered(platform, one, "Gates", "skill", files={"gates.zip": pack})
    lamp = offered(platform, one)
    await sign_in(locked)
    assert (await locked.post(f"/api/market/{plain}/skill"))["name"] == "my-doors"
    assert (await locked.post(f"/api/market/{zipped}/skill"))["name"] == "my-gates"
    await refused(locked, "POST", f"/api/market/{lamp}/skill", "not a skill")
    shelf = {s["name"]: s for s in (await locked.get("/api/skills"))["skills"]}
    assert shelf["my-doors"]["own"] and shelf["my-gates"]["files"] == ["more.md"]


async def test_the_panel_is_for_staff(locked: Window, platform: Platform) -> None:
    db = platform.db
    bad, other = db.person("Bad one"), db.person("Other")
    lamp, scam = offered(platform, other), offered(platform, bad, "Free coins")
    db.as_person(bad, f"insert into comments (item, body) values ('{lamp}', 'buy my coins')")
    note = db.sql("select id from comments")
    me = (await sign_in(locked))["person"]["id"]
    for path in ("", "/people", "/reports", "/log", "/items/waiting"):
        answer = await locked.http.get(f"/api/staff{path}")
        assert "Only moderators" in answer.text or not any(answer.json().values()), path
    judge = {"person": bad, "what": "ban", "reason": "Fraud", "days": 7}
    await refused(locked, "POST", "/api/staff/judge", "Only moderators", **judge)

    promote(db, me, "moderator")
    for who in (other, me):
        db.as_person(who, f"insert into reports (item, reason) values ('{scam}', 'spam')")
    db.as_person(other, f"insert into reports (item, comment, reason) values ('{lamp}', '{note}', 'spam')")  # fmt: skip
    assert await locked.get("/api/staff") == {"reports": 2, "waiting": 0, "people": 3, "items": 2}
    first, second = (await locked.get("/api/staff/reports"))["reports"]
    assert (first["item"]["title"], first["comment"], len(first["reports"])) == (
        "Free coins",
        None,
        2,
    )
    assert (second["comment"]["body"], second["by"]["name"]) == ("buy my coins", "Bad one")
    await locked.post(f"/api/staff/items/{scam}", decision="hide", reason="Fraud")
    await locked.post(f"/api/staff/comments/{note}", hide=True, reason="Spam")
    assert (await locked.get("/api/staff/reports"))["reports"] == []
    assert [i["title"] for i in (await locked.get("/api/staff/items/hidden"))["items"]] == ["Free coins"]  # fmt: skip
    assert db.as_person(other, f"select count(*) from comments where item = '{lamp}'") == "0"

    await locked.post("/api/staff/judge", **judge)
    (found,) = (await locked.get("/api/staff/people?only=true"))["people"]
    assert found["name"] == "Bad one" and found["ban"]["reason"] == "Fraud" and not found["mute"]
    await locked.post("/api/staff/judge", person=bad, what="ban", days=0)
    await locked.post("/api/staff/judge", person=bad, what="mute", reason="Spam")
    (found,) = (await locked.get("/api/staff/people?words=bad"))["people"]
    assert found["ban"] is None and found["mute"] == {"until": None, "reason": "Spam"}
    mine = {"person": me, "what": "ban"}
    await refused(locked, "POST", "/api/staff/judge", "to yourself", **mine)
    lines = (await locked.get("/api/staff/log"))["lines"]
    assert [x["action"] for x in lines] == ["mute", "unban", "ban", "hide comment", "hide"]
    assert (lines[2]["actor"], lines[2]["subject"], lines[4]["item"]) == ("Mika", "Bad one", scam)

    # Roles and limits are for administrators.
    role = f"/api/staff/people/{other}/role"
    await refused(locked, "PUT", role, "Only admins", role="moderator")
    limits = await locked.get("/api/market/limits")
    await refused(locked, "PUT", "/api/staff/limits", "", **{**limits, "item_files": 3})
    promote(db, me, "admin")
    assert (await locked.send("PUT", role, role="moderator")).status_code == 200
    changed = await locked.send("PUT", "/api/staff/limits", **{**limits, "item_files": 3})
    assert changed.status_code == 200
    assert (await locked.get("/api/market/limits"))["item_files"] == 3


async def test_an_administrator_lets_somebody_use_forge_infinity(
    locked: Window, platform: Platform
) -> None:
    db = platform.db
    me = (await sign_in(locked))["person"]["id"]
    boss, lia = db.person("Boss"), db.person("Lia")
    promote(db, boss, "admin")

    async def allowed() -> bool:
        await locked.post("/api/cloud/retry")
        found: bool = (await locked.get("/api/state"))["infinity"]["allowed"]
        return found

    assert not await allowed()
    at = f"/api/staff/people/{lia}/infinity"
    await refused(locked, "PUT", at, "Only admins", allowed=True)
    db.as_person(boss, f"select give_infinity('{me}', true)")
    assert await allowed()
    db.as_person(boss, f"select give_infinity('{me}', false)")
    assert not await allowed()

    promote(db, me, "moderator")
    assert not await allowed()
    await refused(locked, "PUT", at, "Only admins", allowed=True)
    promote(db, me, "admin")  # an administrator needs nobody's leave
    assert await allowed()
    assert (await locked.send("PUT", at, allowed=True)).status_code == 200
    (found,) = (await locked.get("/api/staff/people?words=lia"))["people"]
    assert found["infinity"] is True
    assert (await locked.send("PUT", at, allowed="perhaps")).status_code == 409
    lines = (await locked.get("/api/staff/log"))["lines"]
    assert [(x["action"], x["subject"]) for x in lines] == [
        ("give infinity", "Lia"), ("take infinity", "Mika"), ("give infinity", "Mika"),
    ]  # fmt: skip


async def test_only_administrators_end_old_versions(
    locked: Window, platform: Platform, monkeypatch: pytest.MonkeyPatch
) -> None:
    db, published = platform.db, {"version": "0.1.0", "page": support.PAGES}

    async def newest() -> dict[str, str] | None:
        return published or None

    monkeypatch.setattr("forge_studio.studio.market.newest_version", newest)
    monkeypatch.setattr("forge_studio.studio.market.__version__", "0.3.0")
    me = (await sign_in(locked))["person"]["id"]
    at = "/api/staff/version"
    promote(db, me, "moderator")
    assert await locked.get(at) == {"oldest": "", "newest": "0.1.0"}
    await refused(locked, "PUT", at, "Only admins", version="0.1.0")
    promote(db, me, "admin")
    # A plain change of the limits, past the function that writes the log, is refused.
    with pytest.raises(Refused, match="permission denied"):
        db.as_person(me, "update app_limits set oldest_version = '0.1.0'")

    await refused(locked, "PUT", at, "lock yourself out", version="0.4.0")
    await refused(locked, "PUT", at, "not published yet", version="0.2.0")
    for wrong in ("newest", "1", "1.2.3.4.5", "0.1.0; x"):
        assert (await locked.send("PUT", at, version=wrong)).status_code >= 400
    assert (await locked.send("PUT", at, version=" 0.1.0 ")).status_code == 200
    assert (await locked.get(at))["oldest"] == "0.1.0"
    (line,) = (await locked.get("/api/staff/log"))["lines"]
    assert (line["action"], line["actor"], line["reason"]) == ("require version", "Mika", "0.1.0")

    published.clear()  # nothing to update to
    await refused(locked, "PUT", at, "nobody could update", version="0.1.0")
    assert (await locked.send("PUT", at, version="")).status_code == 200
    assert (await locked.get(at))["oldest"] == ""


async def test_an_offer_of_an_api_waits_for_staff(locked: Window, platform: Platform) -> None:
    me = (await sign_in(locked))["person"]["id"]
    offer = {**DRAFT, "kind": "api", "title": "Free models", "link": "https://example.com/x"}
    await refused(locked, "POST", "/api/market", "cannot be used", **{**offer, "link": None})
    its = (await locked.post("/api/market", **offer))["id"]
    assert (await locked.post(f"/api/market/{its}/publish"))["status"] == "waiting"
    promote(platform.db, me, "moderator")
    (waiting,) = (await locked.get("/api/staff/items/waiting"))["items"]
    assert waiting["link"] == "https://example.com/x"
    await locked.post(f"/api/staff/items/{its}", decision="publish")
    assert len((await locked.get("/api/market"))["items"]) == 1


async def test_the_service_that_is_not_complete(locked: Window, platform: Platform) -> None:
    await sign_in(locked)
    with pytest.raises(AccountError, match="not set up completely"):
        await locked.studio.cloud.ask("POST", "/rest/v1/rpc/not_there", body={})
    for address in (None, "https://example.com/a.png", "https://cdn.discordapp.com/../a?b"):
        assert await locked.studio.cloud.picture_of(address) is None
    with pytest.raises(NotFound):
        await locked.studio.cloud.download("/storage/v1/object/authenticated/market/x", 10)


def test_the_app_and_the_database_know_the_same_files(db: Database) -> None:
    sql = (SUPABASE / "migrations/20261222090100_market.sql").read_text("utf-8")
    assert "private.fits" in sql
    turned = {"jpeg": "jpg", "skill": "zip"}  # what the app makes of them before it sends them
    every = {e for ends in FILES.values() for e in ends} | set(PREVIEWS) | {"exe", "html", "svg"}
    for kind in Draft.model_fields["kind"].annotation.__args__:  # type: ignore[union-attr]
        for role, ends in (("file", FILES[kind]), ("preview", PREVIEWS)):
            for end in every - set(turned):
                fits = db.sql(f"select private.fits('{kind}', '{role}', 'a.{end}')") == "t"
                assert fits == (end in ends), (kind, role, end)
