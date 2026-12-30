"""Signing in with Discord: the app, the real database and the real Edge Function."""

from __future__ import annotations

import asyncio
import time
from pathlib import Path
from typing import Any

import httpx2
import pytest

from forge_studio import __version__
from forge_studio.errors import ConfigError
from forge_studio.studio import cloud, support
from forge_studio.studio.cloud import DAY_S, Place, place_of
from tests.cloud.conftest import PNG, come_back, sign_in
from tests.cloud.platform import PUBLIC, ROLE, SECRET, Platform
from tests.protocol.test_transports import free_port
from tests.studio.conftest import Window


async def test_nothing_works_before_the_sign_in(locked: Window) -> None:
    state = await locked.get("/api/state")
    assert set(state) == {"cloud", "preferences", "seq"}
    assert state["cloud"]["required"] and not state["cloud"]["inside"]
    for method, path in (("POST", "/api/conversations"), ("GET", "/api/journey"),
                         ("POST", "/api/tools/forge_create_project"),
                         ("PATCH", "/api/preferences")):  # fmt: skip
        answer = await locked.send(method, path)
        assert answer.status_code == 403, path
        assert answer.json()["error"]["code"] == "SIGN_IN_FIRST"
    assert (await locked.http.get("/api/report")).status_code == 200


async def test_signing_in_opens_the_app_and_joins_the_server(
    locked: Window, platform: Platform
) -> None:
    platform.picture = PNG
    platform.told = {
        "full_name": "Mika",
        "avatar_url": "https://cdn.discordapp.com/avatars/1/a.png",
    }
    found = await sign_in(locked)
    assert found["inside"] and found["problem"] is None
    assert (found["person"]["name"], found["person"]["role"]) == ("Mika", "member")
    assert found["server"] == {"joined": True, "already": False}
    assert platform.members == {platform.discord_id: {ROLE}}
    assert "guilds.join" in platform.scopes
    assert (await locked.http.get("/api/cloud/avatar")).content == PNG
    assert (await locked.send("POST", "/api/conversations")).status_code == 200


async def test_no_token_leaves_the_program(locked: Window, platform: Platform) -> None:
    person = (await sign_in(locked))["person"]["id"]
    renew = next(iter(platform.refresh))
    folder = locked.studio.app.home / "studio"
    kept = b"".join(p.read_bytes() for p in folder.rglob("*") if p.is_file())
    page = (await locked.http.get("/api/state")).text + (await locked.http.get("/api/report")).text
    for secret in (renew, locked.studio.cloud._access, f"discord-{person}"):
        assert secret.encode() not in kept and secret not in page
    assert "somebody@example.com" not in page


async def test_the_browsers_page_speaks_the_users_language(locked: Window) -> None:
    await locked.post("/api/cloud/sign-in")
    page = await come_back(locked, **{"Accept-Language": "pt-BR,pt;q=0.9"})
    assert "Você entrou" in page and 'lang="pt-BR"' in page


async def test_a_cancelled_sign_in_can_be_started_again(locked: Window, platform: Platform) -> None:
    platform.denies = True
    await locked.post("/api/cloud/sign-in")
    assert "The sign-in was cancelled." in await come_back(locked)
    found = (await locked.get("/api/state"))["cloud"]
    assert found["problem"]["code"] == "cancelled" and not found["inside"] and not found["waiting"]
    platform.denies = False
    assert (await sign_in(locked))["inside"]


async def test_a_return_works_once_and_only_for_the_running_attempt(locked: Window) -> None:
    await locked.post("/api/cloud/sign-in")
    old = locked.opened[-1]
    await locked.post("/api/cloud/sign-in")
    async with httpx2.AsyncClient(follow_redirects=True) as browser:
        assert "no longer valid" in (await browser.get(old)).text
        assert (await locked.get("/api/state"))["cloud"]["waiting"]  # the new one still counts
        back = (await browser.get(locked.opened[-1])).url
        assert "no longer valid" in (await browser.get(back)).text
    assert (await locked.get("/api/state"))["cloud"]["inside"]
    await locked.post("/api/cloud/sign-out")
    await locked.post("/api/cloud/sign-in")
    await locked.post("/api/cloud/cancel")
    assert "no longer valid" in await come_back(locked)


async def test_without_a_connection_no_browser_opens(locked: Window) -> None:
    object.__setattr__(locked.studio.cloud.place, "url", f"http://127.0.0.1:{free_port()}")
    answer = await locked.send("POST", "/api/cloud/sign-in")
    assert answer.status_code == 409 and answer.json()["error"]["code"] == "NO_CONNECTION"
    assert locked.opened == []
    assert (await locked.get("/api/state"))["cloud"]["problem"]["code"] == "failed"


async def test_discord_switched_off_is_said(locked: Window, platform: Platform) -> None:
    platform.switched_on = False
    answer = await locked.send("POST", "/api/cloud/sign-in")
    assert "not switched on" in answer.json()["error"]["message"] and locked.opened == []


async def test_five_days_without_internet(locked: Window, monkeypatch: pytest.MonkeyPatch) -> None:
    await sign_in(locked)
    one, now = locked.studio.cloud, time.time()
    right = one.place.url
    object.__setattr__(one.place, "url", f"http://127.0.0.1:{free_port()}")
    monkeypatch.setattr(cloud.time, "time", lambda: now + 3 * DAY_S)
    found = await locked.post("/api/cloud/retry")
    assert found["inside"] and found["offline"] and found["days_left"] == 2
    monkeypatch.setattr(cloud.time, "time", lambda: now + 5 * DAY_S + 1)
    assert (await locked.send("POST", "/api/conversations")).status_code == 403
    found = await locked.post("/api/cloud/retry")
    assert not found["inside"] and found["problem"]["code"] == "too_long"
    monkeypatch.setattr(cloud.time, "time", lambda: now - 2 * DAY_S)  # turning back the clock
    assert not one.inside
    monkeypatch.setattr(cloud.time, "time", lambda: now)
    object.__setattr__(one.place, "url", right)
    assert (await locked.post("/api/cloud/retry"))["inside"]


async def test_the_sign_in_renews_itself_and_can_end(locked: Window, platform: Platform) -> None:
    await sign_in(locked)
    one = locked.studio.cloud
    before = set(platform.refresh)
    one._access_ends = 0
    assert (await locked.post("/api/cloud/retry"))["inside"]
    assert set(platform.refresh).isdisjoint(before)  # the new one is kept, the old one is used up
    one._access_ends = 0
    platform.refresh.clear()  # ended elsewhere
    found = await locked.post("/api/cloud/retry")
    assert not found["inside"] and found["problem"]["code"] == "ended" and found["person"] is None


async def test_a_renewed_sign_in_survives_a_full_disk(
    locked: Window, monkeypatch: pytest.MonkeyPatch
) -> None:
    await sign_in(locked)
    one = locked.studio.cloud

    def full(*_: Any) -> None:
        raise OSError(28, "No space left on device")

    monkeypatch.setattr("forge_studio.studio.cloud.write_private_json", full)
    monkeypatch.setattr("keyring.set_password", full)
    for _ in range(2):  # the old one works once, so the second time needs the new one
        one._access_ends = 0
        assert (await locked.post("/api/cloud/retry"))["inside"]


async def test_a_ban_locks_the_app(locked: Window, platform: Platform) -> None:
    person = (await sign_in(locked))["person"]["id"]
    platform.db.sql("update public.standing set banned_until = 'infinity', ban_reason = 'Spam' "
                    f"where id = '{person}'")  # fmt: skip
    found = await locked.post("/api/cloud/retry")
    assert not found["inside"]
    assert (found["problem"]["code"], found["problem"]["hint"]) == ("banned", "Spam")
    assert (await locked.send("POST", "/api/conversations")).status_code == 403


async def test_signing_out_forgets_everything(locked: Window, platform: Platform) -> None:
    await sign_in(locked)
    await locked.post("/api/cloud/sign-out")
    assert platform.refresh == {}
    folder = locked.studio.app.home / "studio"
    assert not list(folder.glob("person*")) and not (folder / "session.json").exists()
    assert (await locked.get("/api/state"))["cloud"]["person"] is None


async def test_the_app_opens_when_the_discord_server_refuses(
    locked: Window, platform: Platform
) -> None:
    platform.discord_says = (403, 50013)
    found = await sign_in(locked)
    assert found["inside"] and not found["server"]["joined"] and "bot" in found["server"]["hint"]


def test_only_a_publishable_key_and_a_safe_address(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for url, key in (("http://example.com", PUBLIC), ("https://example.com", ""),
                     ("https://example.com", "sb_secret_" + "a" * 20)):  # fmt: skip
        with pytest.raises(ConfigError):
            place_of(url, key)
    assert SECRET != PUBLIC
    monkeypatch.setattr(cloud, "BUILT_IN", tmp_path / "online.json")
    assert place_of("", "") == Place("", "")
    cloud.BUILT_IN.write_text('{"url": "https://a.supabase.co/", "key": "sb_publishable_x"}')
    assert place_of("", "") == Place("https://a.supabase.co", "sb_publishable_x")


async def test_an_old_version_asks_for_the_update(
    locked: Window, platform: Platform, monkeypatch: pytest.MonkeyPatch
) -> None:
    one, settle = locked.studio.cloud, "update app_limits set oldest_version = '{}'"
    platform.db.sql(settle.format("99.1"))
    answer = await locked.send("POST", "/api/cloud/sign-in")
    assert answer.json()["error"]["code"] == "UPDATE_FIRST" and locked.opened == []
    found = (await locked.get("/api/state"))["cloud"]
    assert found["problem"]["code"] == "outdated"
    assert found["update"] == {"yours": __version__, "needs": "99.1", "page": support.NEWEST}

    # Whoever is at work finishes; the next start is another one, also without internet.
    platform.db.sql(settle.format(""))
    assert (await sign_in(locked))["inside"]
    platform.db.sql(settle.format("99.1"))
    found = await locked.post("/api/cloud/retry")
    assert found["inside"] and found["update"]["needs"] == "99.1" and not found["problem"]
    assert "conversations" in await locked.get("/api/state")
    object.__setattr__(one.place, "url", f"http://127.0.0.1:{free_port()}")
    again = cloud.Cloud(one._person_file.parent, one.place, lambda: None)
    assert again.person and not again.inside
    await again.confirm()
    assert again.state()["problem"]["code"] == "outdated"

    # The same version again, and rubbish in the table is no reason to lock anybody out.
    again._oldest = __version__
    assert again.inside
    again._oldest = "99.1"
    one._oldest = "rubbish"
    assert one.inside and not one.outdated


async def test_a_service_without_the_newest_tables_locks_nobody_out(
    locked: Window, platform: Platform
) -> None:
    platform.db.sql("alter function public.oldest_version() rename to away")
    platform.db.sql("notify pgrst, 'reload schema'")
    try:
        assert (await sign_in(locked))["inside"]
    finally:
        platform.db.sql("alter function public.away() rename to oldest_version")
        platform.db.sql("notify pgrst, 'reload schema'")


async def test_signing_out_while_the_account_is_looked_at_stays_signed_out(
    locked: Window, monkeypatch: pytest.MonkeyPatch
) -> None:
    await sign_in(locked)
    here = locked.studio.cloud
    ask, asked, go = here._ask, asyncio.Event(), asyncio.Event()

    async def slow(method: str, path: str, **more: Any) -> dict[str, Any]:
        found = await ask(method, path, **more)
        if "profiles" in path:
            asked.set()
            await go.wait()
        return found

    monkeypatch.setattr(here, "_ask", slow)
    looking = asyncio.create_task(here.confirm())
    await asked.wait()
    await locked.post("/api/cloud/sign-out")
    go.set()
    await looking
    assert here.person is None
    assert not here._person_file.exists()


async def test_a_full_disk_does_not_end_the_look_at_the_account(
    locked: Window, platform: Platform, monkeypatch: pytest.MonkeyPatch
) -> None:
    await sign_in(locked)

    def full(*_: Any) -> None:
        raise OSError(28, "No space left on device")

    monkeypatch.setattr("forge_studio.studio.cloud.write_private_json", full)
    platform.db.sql(
        "update public.standing set banned_until = 'infinity', ban_reason = 'x' where true"
    )
    await locked.studio.cloud.confirm()
    assert not locked.studio.cloud.inside
