"""What happens when the computer itself makes trouble: a full disk, a file that is in use."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from PIL import Image

from forge_studio.studio import runs
from forge_studio.studio.attachments import Attachments
from forge_studio.studio.limits import back_at, windows_in
from forge_studio.studio.vault import Vault
from tests.studio.conftest import Window
from tests.studio.standins import Say, Vendor
from tests.studio.test_working import CUBE, NEW_PROJECT

WRITE = "forge_studio.studio.conversations.write_private_json"
OTHERS = [
    f"forge_studio.studio.{name}.write_private_json" for name in ("limits", "journey", "waiting")
]
FULL = OSError(28, "No space left on device")


def full(*_: Any) -> None:
    raise FULL


FILES = ("preferences", "usage", "journey", "uploads", "line", "chatgpt", "host", "roblox",
         "studio_plugin", "session", "person", "version")  # fmt: skip


@pytest.fixture(params=["", "{", "[]", "\0" * 200, '{"days": 3, "version": "x", "uploads": 1}'])
def damaged(forge_home: Path, request: pytest.FixtureRequest) -> Path:
    """The power went out while the app wrote its files."""
    folder = forge_home / "studio"
    folder.mkdir(parents=True)
    for name in FILES:
        (folder / f"{name}.json").write_text(request.param, encoding="utf-8")
    return folder


async def connected(window: Window, vendor: Vendor) -> str:
    vendor.brain = lambda _i, _r, _done: Say("The box is ready.")
    await window.prefer(chatgpt={"via": "key", "model": "gpt-9"})
    await window.send("PUT", "/api/accounts/chatgpt/key", key="sk-good")
    return str((await window.post("/api/conversations"))["id"])


async def test_a_message_that_cannot_be_saved_holds_nobody_up(
    window: Window, vendor: Vendor, monkeypatch: pytest.MonkeyPatch
) -> None:
    id_ = await connected(window, vendor)
    with monkeypatch.context() as broken:
        broken.setattr(WRITE, full)
        answer = await window.send(
            "POST", f"/api/conversations/{id_}/messages", text="A box", to="chatgpt"
        )
        assert answer.status_code == 409
        assert "could not be saved" in answer.json()["error"]["message"]
    assert (await window.get("/api/state"))["run"] is None
    found = await window.talk("A box", "chatgpt", id_)
    assert [m["author"] for m in found["messages"]] == ["you", "chatgpt"]


async def test_an_answer_that_cannot_be_saved_is_still_shown(
    window: Window, vendor: Vendor, monkeypatch: pytest.MonkeyPatch
) -> None:
    id_ = await connected(window, vendor)
    told: list[dict[str, Any]] = []
    publish = window.studio.hub.publish
    monkeypatch.setattr(window.studio.hub, "publish",
                        lambda kind, **more: (told.append({"kind": kind, **more}), publish(kind, **more)))  # fmt: skip
    write = window.studio.conversations.save

    def once(conversation: Any) -> None:
        write(conversation)
        for place in (WRITE, *OTHERS):
            monkeypatch.setattr(place, full)  # the disk is full from now on

    monkeypatch.setattr(window.studio.conversations, "save", once)
    found = await window.talk("A box", "chatgpt", id_)
    assert found["messages"][-1]["status"] == "done"
    shown = [e["message"] for e in told if e["kind"] == "message"]
    assert shown[-1]["status"] == "done"
    assert any(e["kind"] == "trouble" and "could not be saved" in e["message"] for e in told)
    assert (await window.get("/api/state"))["run"] is None


async def test_a_file_that_the_computer_refuses_is_named(
    window: Window, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "game"
    root.mkdir()
    await window.send("PUT", "/api/folders/code", path=str(root))

    def refuse(path: Path, *_: Any, **__: Any) -> None:
        raise PermissionError(13, "Permission denied", str(path))

    monkeypatch.setattr("forge_studio.studio.folders.atomic_write_bytes", refuse)
    answer = await window.send("PUT", "/api/folders/code/file", path="a.luau", text="x", seen=None)
    problem = answer.json()["error"]
    assert answer.status_code == 409
    assert problem["message"] == "The computer refused to read or write a file."
    assert "Permission denied" in problem["hint"]
    assert "a.luau" in problem["hint"]


@pytest.mark.blender
async def test_a_full_disk_takes_only_the_picture_of_an_answer(
    window: Window, vendor: Vendor, monkeypatch: pytest.MonkeyPatch
) -> None:
    await connected(window, vendor)
    make = [NEW_PROJECT, ("forge_create_3d_object", CUBE)]
    turns = iter([Say("", make), Say("", [("forge_render_preview", {})])])
    vendor.brain = lambda _i, _r, _done: next(turns, Say("That is what I see."))
    monkeypatch.setattr(window.studio.toolbox, "keep_image", full)
    found = await window.talk("Make a box and look at it", "chatgpt")
    answer = found["messages"][-1]
    assert answer["status"] == "done"
    assert [p["state"] for p in answer["parts"] if p["kind"] == "action"] == ["done"] * 3


def test_one_strange_note_does_not_stop_the_others(tmp_path: Path) -> None:
    (tmp_path / "Old.md").write_text("x", encoding="utf-8")
    (tmp_path / "A.md").write_bytes(b"caf\xe9 [[Old]]")  # not UTF-8: left as it is
    (tmp_path / "B.md").write_text("[[Old]]", encoding="utf-8")
    vault = Vault(tmp_path)
    assert vault.rename("Old.md", "New.md") == 1
    assert (tmp_path / "B.md").read_text(encoding="utf-8") == "[[New]]"
    assert (tmp_path / "A.md").read_bytes() == b"caf\xe9 [[Old]]"


@pytest.mark.parametrize("said", ["inf", "nan", "1e400", "-inf", "soon", ""])
def test_a_strange_number_in_a_header_is_no_limit(said: str) -> None:
    assert back_at({"retry-after": said}) is None
    windows = windows_in({
        "x-ratelimit-remaining-requests": "0", "x-ratelimit-limit-requests": "60",
        "x-ratelimit-reset-requests": said, "x-ratelimit-remaining-tokens": said,
        "x-ratelimit-limit-tokens": said,
    })  # fmt: skip
    assert [(w.name, w.resets_at) for w in windows] == [("requests", None)]


def test_a_reset_in_milliseconds_is_the_same_moment() -> None:
    form = {"x-ratelimit-remaining-requests": "0", "x-ratelimit-limit-requests": "60"}
    (window,) = windows_in({**form, "x-ratelimit-reset-requests": "1800000000000"})
    assert window.resets_at == 1_800_000_000


async def test_damaged_files_do_not_keep_the_app_from_opening(
    damaged: Path, window: Window, vendor: Vendor
) -> None:
    was = (damaged / "usage.json.damaged").read_bytes()
    assert was or (damaged / "usage.json.damaged").is_file()
    assert (await window.http.get("/api/state")).status_code == 200
    for path in ("/api/journey", "/api/roblox", "/api/infinity"):
        assert (await window.http.get(path)).status_code != 500, path
    id_ = await connected(window, vendor)
    found = await window.talk("A box", "chatgpt", id_)
    assert found["messages"][-1]["status"] == "done"
    await window.sign_in_chatgpt()


def test_the_view_of_a_picture_is_never_seen_half_written(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    files = Attachments(tmp_path)
    folder = files.folder("a1")
    folder.mkdir()
    Image.new("RGB", (40, 30), "red").save(folder / "red.png")
    target = files.view_path("a1", "red.png")
    save = Image.Image.save

    def broken(image: Image.Image, to: Any, *more: Any, **options: Any) -> None:
        save(image, to, *more, **options)
        assert not target.exists()  # somebody else would take it for finished
        raise FULL

    with monkeypatch.context() as patch:
        patch.setattr(Image.Image, "save", broken)
        with pytest.raises(OSError, match="No space"):
            files.view("a1", "red.png")
    assert files.view("a1", "red.png") == target
    with Image.open(target) as seen:
        assert seen.size == (40, 30)


@pytest.mark.parametrize("agent", ["chatgpt", "claude", "own"])
async def test_a_connection_that_breaks_in_an_answer_is_named(
    window: Window, vendor: Vendor, agent: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(runs, "AGAIN_AFTER_S", (0, 0))
    vendor.brain = lambda *_: Say("One two three four five six seven eight nine ten eleven.")
    await window.prefer(
        claude={"via": "key", "model": "claude-x"}, chatgpt={"via": "key", "model": "gpt-9"},
        providers={"own": {"address": f"{vendor.url}/chat/v1", "model": "big"}},
    )  # fmt: skip
    for vendor_, key in (("claude", "sk-ant-good-1"), ("chatgpt", "sk-good-1")):
        await window.send("PUT", f"/api/accounts/{vendor_}/key", key=key)
    vendor.hangs_up = 99
    answer = (await window.talk("A red box", agent))["messages"][-1]
    assert answer["status"] == "failed"
    assert answer["problem"]["code"] != "INTERNAL_ERROR", answer["problem"]
    assert "cannot be reached" in answer["problem"]["message"]
