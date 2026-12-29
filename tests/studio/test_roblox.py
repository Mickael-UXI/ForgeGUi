"""The person's Roblox account and what is sent to it, against a local stand-in for Roblox."""

from __future__ import annotations

import json
from typing import Any

import httpx2
import pytest

from forge_studio.models.media import CreateSpriteInput
from forge_studio.studio.accounts.keys import PIECE_CHARS, ApiKey
from forge_studio.studio.uploads import UploadInput
from tests.studio.conftest import Window
from tests.studio.roblox_standin import KEY, Roblox
from tests.studio.standins import Say, Vendor
from tests.studio.test_working import actions, finished, start, wait_for


async def coin(window: Window, color: str = "#FFCC00", name: str = "Coin") -> str:
    params = CreateSpriteInput(name=name, palette={"y": color}, frames=[["yy", "yy"]], scale=4)
    file, _, _ = await window.studio.app.media.sprite(params)
    return f"sprite/{file.name}"


async def with_key(window: Window) -> None:
    answer = await window.send("PUT", "/api/roblox/key", key=KEY)
    assert answer.status_code == 200, answer.text


async def test_a_key_is_checked_before_it_is_kept(window: Window, roblox: Roblox) -> None:
    wrong = (await window.send("PUT", "/api/roblox/key", key="wrong")).json()["error"]
    assert wrong["message"] == "Roblox does not know this key."
    scopes = roblox.key["scopes"]
    roblox.key["scopes"] = [{"name": "universe", "operations": ["read"]}]
    weak = (await window.send("PUT", "/api/roblox/key", key=KEY)).json()["error"]
    assert "may not upload" in weak["message"]
    roblox.key["scopes"] = scopes
    assert (await window.get("/api/state"))["roblox"]["account"]["via"] is None

    await with_key(window)
    text = json.dumps(await window.get("/api/state"))
    account = json.loads(text)["roblox"]["account"]
    assert (account["via"], account["user"], account["groups"]) == ("key", 77, [4242])
    assert "kkkk" not in text  # nothing of the key reaches the page
    assert window.studio.roblox.key.read() == KEY  # kept in pieces, because Windows cuts at 1280

    await window.send("DELETE", "/api/roblox/key")
    assert window.studio.roblox.key.read() is None


@pytest.mark.parametrize("length", [5, PIECE_CHARS, PIECE_CHARS + 1, 3 * PIECE_CHARS])
def test_long_keys_are_kept_whole(length: int) -> None:
    key = ApiKey("ROBLOX_API_KEY", 5000)
    key.save("a" * 3500)
    key.save("b" * length)  # nothing of the longer one stays behind it
    assert ApiKey("ROBLOX_API_KEY", 5000).read() == "b" * length
    key.forget()
    assert ApiKey("ROBLOX_API_KEY", 5000).read() is None


async def test_a_picture_is_sent_once(window: Window, roblox: Roblox) -> None:
    what = await coin(window)
    refused = (await window.send("POST", "/api/roblox/uploads", what=[what])).json()["error"]
    assert refused["action"] == "connect"
    await with_key(window)
    first = (await window.post("/api/roblox/uploads", what=[what]))["uploads"][0]
    assert (first["uri"], first["state"], first["kind"]) == (
        "rbxassetid://9001",
        "approved",
        "Image",
    )
    sent = roblox.uploads[0]
    assert (sent["assetType"], sent["type"], sent["displayName"]) == ("Image", "image/png", "Coin")
    assert sent["creationContext"] == {"creator": {"userId": "77"}}

    again = (await window.post("/api/roblox/uploads", what=[what]))["uploads"][0]
    assert again["id"] == first["id"] and len(roblox.uploads) == 1
    await window.post(
        "/api/roblox/uploads", what=[what], group=4242
    )  # another owner, another asset
    assert roblox.uploads[1]["creationContext"] == {"creator": {"groupId": "4242"}}
    await window.post("/api/roblox/uploads", what=[what], again=True)
    assert len(roblox.uploads) == 3


async def test_the_check_of_roblox_is_followed(window: Window, roblox: Roblox) -> None:
    await with_key(window)
    roblox.looks, roblox.moderation = 50, "Reviewing"
    made = (await window.post("/api/roblox/uploads", what=[await coin(window)]))["uploads"][0]
    assert (made["state"], made["uri"]) == ("working", None)
    roblox.looks = 0
    now = (await window.post("/api/roblox/refresh"))["uploads"][0]
    assert (now["state"], now["uri"]) == ("reviewing", "rbxassetid://9001")
    roblox.moderation = "Rejected"
    assert (await window.post("/api/roblox/refresh"))["uploads"][0]["state"] == "rejected"
    assert "9001" not in (await window.http.get("/api/roblox/assets.luau")).text


async def test_refusals_are_told_in_words(window: Window, roblox: Roblox) -> None:
    await with_key(window)
    what = await coin(window)
    for status, body, words in (
        (401, {}, "Roblox refused the upload"),
        (403, {"message": "The caller does not have permission"}, "does not have permission"),
        (400, {"code": "INVALID_ARGUMENT", "message": "AssetName is moderated."}, "AssetName is moderated."),
        (429, {}, "takes no more uploads"),
        (500, {}, "a problem of its own"),
    ):  # fmt: skip
        roblox.answers = [(status, body)]
        error = (await window.send("POST", "/api/roblox/uploads", what=[what])).json()["error"]
        assert words in error["message"]
    roblox.refuses = {"code": 3, "message": "Asset name length is invalid."}
    error = (await window.send("POST", "/api/roblox/uploads", what=[what])).json()["error"]
    assert "Asset name length is invalid." in error["message"]
    assert (await window.get("/api/state"))["roblox"]["uploads"] == []


async def test_a_lost_answer_is_not_repeated(
    window: Window, roblox: Roblox, monkeypatch: pytest.MonkeyPatch
) -> None:
    await with_key(window)
    what = await coin(window)

    async def broken(*_: Any, **__: Any) -> Any:
        raise httpx2.ReadTimeout("gone")

    with monkeypatch.context() as patch:
        patch.setattr(httpx2.AsyncClient, "request", broken)
        with pytest.raises(Exception, match="while the file was on its way"):
            await window.studio.uploads.send(UploadInput(what=[what]))
    second = (await window.send("POST", "/api/roblox/uploads", what=[what])).json()["error"]
    assert "may be at Roblox already" in second["message"] and not roblox.uploads
    await window.post("/api/roblox/uploads", what=[what], again=True)
    assert len(roblox.uploads) == 1


async def test_several_files_and_a_module_with_their_ids(window: Window, roblox: Roblox) -> None:
    await with_key(window)
    two = [await coin(window), await coin(window, "#FF0000", 'Red "ruby"')]
    done = await window.post("/api/roblox/uploads", what=[*two, "sprite/None"])
    assert len(done["uploads"]) == 2 and "There is no such file." in done["notes"][0]
    text = (await window.http.get("/api/roblox/assets.luau")).text
    assert '["Coin"] = "rbxassetid://9001",' in text and "Sounds = {}" in text
    first = done["uploads"][0]["id"]
    await window.send("DELETE", f"/api/roblox/uploads/{first}")
    assert len((await window.get("/api/state"))["roblox"]["uploads"]) == 1


async def sign_in(window: Window) -> str:
    await window.post("/api/roblox/sign-in")
    async with httpx2.AsyncClient(follow_redirects=True) as browser:
        return (await browser.get(window.opened[-1])).text


async def test_signing_in_with_roblox(window: Window, roblox: Roblox) -> None:
    page = await sign_in(window)
    assert "Roblox is connected" in page
    account = (await window.get("/api/state"))["roblox"]["account"]
    assert (account["via"], account["name"], account["groups"]) == ("account", "builder77", [4242])
    assert f"localhost%3A{window.studio.bridge.port}" in window.opened[-1]  # as it is registered
    await window.post("/api/roblox/uploads", what=[await coin(window)])

    window.studio.roblox._record["expires_at"] = 0
    await window.post("/api/roblox/uploads", what=[await coin(window, "#00FF00", "Leaf")])
    assert roblox.refreshed == 1 and len(roblox.uploads) == 2
    await window.post("/api/roblox/sign-out")
    assert roblox.revoked and window.studio.roblox.via is None


async def test_a_full_disk_does_not_stop_an_upload(
    window: Window, roblox: Roblox, monkeypatch: pytest.MonkeyPatch
) -> None:
    await sign_in(window)
    window.studio.roblox._record["expires_at"] = 0

    def full(*_: Any) -> None:
        raise OSError(28, "No space left on device")

    monkeypatch.setattr("forge_studio.studio.accounts.roblox.write_private_json", full)
    assert (await window.studio.roblox.headers())["Authorization"]
    assert roblox.refreshed == 1


async def test_a_sign_in_that_does_not_end_well(window: Window, roblox: Roblox) -> None:
    roblox.denies = True
    assert "Roblox was not connected." in await sign_in(window)
    roblox.denies, roblox.scope = False, "openid profile"
    assert "may not upload to this account" in await sign_in(window)
    async with httpx2.AsyncClient() as browser:  # somebody else's link
        door = f"http://localhost:{window.studio.bridge.port}"
        answer = await browser.get(f"{door}/auth/roblox?code=x&state=y")
        assert "no longer valid" in answer.text
        assert (await browser.get(f"{door}/api/state")).status_code == 404
        evil = await browser.get(f"{door}/auth/roblox", headers={"Host": "evil.example"})
        assert evil.status_code == 403
    assert window.studio.roblox.via is None


async def test_an_agent_asks_before_it_uploads(window: Window, vendor: Vendor, roblox: Roblox) -> None:  # fmt: skip
    await window.sign_in_chatgpt()
    what = await coin(window)
    names = [t.name for t in window.studio._own_tools()]
    assert "roblox_upload" not in names  # not before Roblox is connected
    await with_key(window)

    steps = [Say("", [("roblox_upload", {"what": [what]})]), Say("Finished.")]
    vendor.brain = lambda _i, _r, done: steps[done]
    id_ = await start(window, "Upload the coin", "chatgpt")
    action = await wait_for(lambda: next(iter(window.studio.toolbox._waiting), None))
    waiting = actions((await window.get(f"/api/conversations/{id_}"))["messages"][1])[-1]
    assert (waiting["tool"], waiting["state"]) == ("roblox_upload", "waiting")
    assert roblox.uploads == []
    await window.post(f"/api/approvals/{action}", decision="allow")
    messages = await finished(window, id_)
    assert actions(messages[1])[-1]["state"] == "done" and len(roblox.uploads) == 1
