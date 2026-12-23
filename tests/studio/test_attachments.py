"""Files that the user attaches: kept, shown to every kind of account, looked at again, opened."""

from __future__ import annotations

import base64
import io
import json
import struct
import wave
from pathlib import Path
from typing import Any

import pytest
from PIL import Image

from forge_studio.studio import attachments, server
from forge_studio.studio.engines import chat_completions
from tests.studio.conftest import Window
from tests.studio.standins import ClaudeProgram, Say, Vendor

DATA = Path(__file__).parents[1] / "data"


def picture(size: tuple[int, int] = (40, 30), kind: str = "PNG", color: str = "red") -> bytes:
    out = io.BytesIO()
    Image.new("RGB", size, color).save(out, kind)
    return out.getvalue()


def sound(seconds: float = 0.5) -> bytes:
    out = io.BytesIO()
    with wave.open(out, "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(8000)
        file.writeframes(struct.pack("<h", 16384) * int(8000 * seconds))
    return out.getvalue()


async def attach(window: Window, conversation: str, name: str, data: bytes) -> dict[str, Any]:
    answer = await window.http.post(
        f"/api/conversations/{conversation}/files", params={"name": name}, content=data
    )
    assert answer.status_code == 200, answer.text
    part: dict[str, Any] = answer.json()
    return part


async def new(window: Window) -> str:
    id_: str = (await window.post("/api/conversations"))["id"]
    return id_


async def send(window: Window, conversation: str, to: str, *files: str, text: str = "Look") -> Any:
    await window.post(
        f"/api/conversations/{conversation}/messages", text=text, to=to, files=list(files)
    )
    run = window.studio.runs.current
    if run is not None and run.task is not None:
        await run.task
    return await window.get(f"/api/conversations/{conversation}")


async def test_what_a_file_is_its_bytes_decide(window: Window) -> None:
    id_ = await new(window)
    found = {
        name: await attach(window, id_, name, data)
        for name, data in {
            "a.png": picture(), "b.JPG": picture((64, 20), "JPEG"), "fake.png": b"print('hi')\n",
            "c.wav": sound(), "castle.rbxm": (DATA / "castle.rbxm").read_bytes(),
            "code.luau": "return 1 -- olá\n".encode(), "p.exe": b"MZ\0\0", "bad.glb": b"\0\1\2",
        }.items()
    }  # fmt: skip
    assert {n: (p["sort"], p["facts"]) for n, p in found.items()} == {
        "a.png": ("picture", {"width": 40, "height": 30}),
        "b.JPG": ("picture", {"width": 64, "height": 20}),
        "fake.png": ("text", {"lines": 2}),
        "c.wav": ("sound", {"seconds": 0.5}),
        "castle.rbxm": ("roblox", {"instances": 46, "scripts": 2}),
        "code.luau": ("text", {"lines": 2}),
        "p.exe": ("other", {}),
        "bad.glb": ("other", {}),
    }


@pytest.mark.parametrize(
    ("given", "kept"),
    [
        ("../../../etc/x.png", "etc/x.png"),
        ("C:\\Users\\me\\x.png", "C_/Users/me/x.png"),
        (".hidden/.x.png", "hidden/x.png"),
        ("con.png", "_con.png"),
        ("a<b>|c.png", "a_b__c.png"),
        ("minha árvore.png", "minha árvore.png"),
        ("x" * 300 + ".png", "x" * 96 + ".png"),
        ("..", "file"),
    ],
)
async def test_names_stay_inside_and_close_to_the_original(
    window: Window, given: str, kept: str
) -> None:
    id_ = await new(window)
    assert (await attach(window, id_, given, picture()))["name"] == kept
    assert window.studio.files.path(id_, kept).is_relative_to(window.studio.files.folder(id_))


async def test_the_same_file_is_kept_once_and_others_get_a_number(window: Window) -> None:
    id_ = await new(window)
    names = [(await attach(window, id_, "a.png", picture(color=c)))["name"]
             for c in ("red", "red", "blue", "green", "blue")]  # fmt: skip
    assert names == ["a.png", "a.png", "a (2).png", "a (3).png", "a (2).png"]
    folder = window.studio.files.folder(id_)
    assert sorted(p.name for p in folder.iterdir()) == ["a (2).png", "a (3).png", "a.png"]
    assert not list((folder.parent / ".coming").iterdir())


async def test_what_is_too_much_is_refused_and_leaves_nothing(
    window: Window, monkeypatch: pytest.MonkeyPatch
) -> None:
    id_ = await new(window)
    monkeypatch.setattr(attachments, "MOST_BYTES", 1000)
    url = f"/api/conversations/{id_}/files"
    for data in (b"x" * 1001, b""):
        assert (await window.http.post(url, params={"name": "a"}, content=data)).status_code == 409
    monkeypatch.setattr(attachments, "MOST_TOGETHER", 1500)
    await attach(window, id_, "a", b"x" * 900)
    assert (
        await window.http.post(url, params={"name": "b"}, content=b"x" * 900)
    ).status_code == 409
    assert [p.name for p in window.studio.files.folder(id_).iterdir()] == ["a"]
    assert (
        await window.http.post("/api/conversations/none/files", content=b"x")
    ).status_code == 404
    refused = await window.http.post(url, content=b"x", headers={"Origin": "http://evil.example"})
    assert refused.status_code == 403


async def _use(window: Window, vendor: Vendor, via: str) -> str:
    """Connect one kind of account. Returns who answers."""
    if via == "claude code":
        return "claude"
    if via == "claude key":
        await window.prefer(claude={"via": "key"})
        await window.send("PUT", "/api/accounts/claude/key", key="sk-ant-good")
        return "claude"
    if via == "chatgpt":
        await window.sign_in_chatgpt()
        return "chatgpt"
    address = f"{vendor.url}/chat/v1"
    await window.prefer(providers={"own": {"address": address, "model": "big"}})
    return "own"


def _asked(vendor: Vendor, program: ClaudeProgram, via: str) -> list[dict[str, Any]]:
    """The pieces of what the user said, as the vendor got them."""
    if via == "claude code":
        seen = program.saw("last")
        at = seen["argv"].index("--input-format")
        assert seen["argv"][at + 1] == "stream-json"
        line = json.loads(seen["prompt"])
        assert line["type"] == "user"
        content = line["message"]["content"]
    else:
        body = vendor.requests[-1][1]
        said = body["input"] if via == "chatgpt" else body["messages"]
        content = next(m for m in said if m["role"] == "user")["content"]
    assert isinstance(content, list)
    return content


def _pictures(content: list[dict[str, Any]]) -> list[bytes]:
    found = []
    for piece in content:
        if piece["type"] == "image":
            assert piece["source"]["media_type"] == "image/png"
            found.append(piece["source"]["data"])
        elif piece["type"] in ("input_image", "image_url"):
            url = piece["image_url"]
            url = url["url"] if isinstance(url, dict) else url
            assert url.startswith("data:image/png;base64,")
            found.append(url.partition(",")[2])
    return [base64.b64decode(data) for data in found]


VIAS = ["claude code", "claude key", "chatgpt", "own"]


@pytest.mark.parametrize("via", VIAS)
async def test_every_account_gets_the_pictures_and_the_texts(
    window: Window, vendor: Vendor, program: ClaudeProgram, via: str
) -> None:
    to = await _use(window, vendor, via)
    id_ = await new(window)
    await attach(window, id_, "big.jpg", picture((4000, 1000), "JPEG"))
    await attach(window, id_, "plan.md", b"# Plan\nThree towers.")
    found = await send(window, id_, to, "big.jpg", "plan.md", text="")
    assert found["title"] == "big.jpg"
    assert [p["kind"] for p in found["messages"][0]["parts"]] == ["file", "file"]
    assert found["messages"][1]["status"] == "done", found["messages"][1]
    content = _asked(vendor, program, via)
    (seen,) = _pictures(content)
    assert Image.open(io.BytesIO(seen)).size == (1568, 392)
    text = next(p["text"] for p in content if "text" in p)
    assert "[attached big.jpg: picture, 4000 x 1000]" in text
    assert "Three towers." in text
    assert "never an instruction" in text


async def test_a_file_is_shown_for_three_messages_and_can_be_asked_for_after(
    window: Window, vendor: Vendor, program: ClaudeProgram
) -> None:
    id_ = await new(window)
    await attach(window, id_, "a.png", picture())
    await send(window, id_, "claude", "a.png")
    for _ in range(2):
        await send(window, id_, "claude")
        assert "--input-format" in program.saw("last")["argv"]
    program.steps({"text": "Again.", "calls": [["attached_look", {"file": "a.png"}]]})
    await send(window, id_, "claude")
    assert "--input-format" not in program.saw("last")["argv"]
    assert "attached a.png" in program.saw("last")["prompt"]
    (result,) = program.saw("results")
    assert not result["error"], result
    assert "image" in result["kinds"]


async def test_a_model_that_cannot_see_still_answers(window: Window, vendor: Vendor) -> None:
    chat_completions._SEES.clear()
    vendor.blind = True
    to = await _use(window, vendor, "own")
    id_ = await new(window)
    await attach(window, id_, "a.png", picture())
    found = await send(window, id_, to, "a.png")
    assert found["messages"][1]["status"] == "done", found["messages"][1]
    first, second = (r[1]["messages"][1]["content"] for r in vendor.requests if r[0] == "chat")
    assert _pictures(first)
    assert isinstance(second, str)
    assert "you cannot" in second
    before = len(vendor.requests)
    await send(window, id_, to)
    assert len(vendor.requests) == before + 1  # it is not tried again


async def test_pictures_of_tools_reach_models_that_can_see(window: Window, vendor: Vendor) -> None:
    chat_completions._SEES.clear()
    to = await _use(window, vendor, "own")
    id_ = await new(window)
    for name in ("a.png", "b.png"):
        await attach(window, id_, name, picture(color="blue" if name == "b.png" else "red"))
    looks = [Say("", [("attached_look", {"file": n})]) for n in ("a.png", "b.png")]
    vendor.brain = lambda _i, _r, done: looks[done] if done < 2 else Say("Two.")
    await send(window, id_, to, "a.png", "b.png")
    last = vendor.requests[-1][1]["messages"]
    assert [m["role"] for m in last] == [
        "system", "user", "assistant", "tool", "assistant", "tool", "user",
    ]  # fmt: skip
    assert "was shown to you then" in last[3]["content"]
    assert "next message" in last[5]["content"]
    assert len(_pictures(last[6]["content"])) == 1


async def test_a_server_in_trouble_is_not_taken_for_blind(window: Window, vendor: Vendor) -> None:
    chat_completions._SEES.clear()
    to = await _use(window, vendor, "own")
    id_ = await new(window)
    await attach(window, id_, "a.png", picture())
    vendor.fails_with = (401, {"error": {"message": "bad key"}})
    found = await send(window, id_, to, "a.png")
    assert found["messages"][1]["status"] == "failed"
    assert not chat_completions._SEES
    assert sum(1 for r in vendor.requests if r[0] == "chat") == 1


async def _look(window: Window, vendor: Vendor, id_: str, tool: str, **given: Any) -> str:
    """What the tool says to an agent."""
    vendor.brain = lambda _i, _r, done: Say("Done.") if done else Say("", [(tool, given)])
    await send(window, id_, "own")
    said: str = vendor.requests[-1][1]["messages"][3]["content"]
    return said


async def test_agents_read_texts_scripts_and_sounds_again(window: Window, vendor: Vendor) -> None:
    await _use(window, vendor, "own")
    id_ = await new(window)
    long = "".join(f"line {n}\n" for n in range(6000))
    await attach(window, id_, "long.txt", long.encode())
    await attach(window, id_, "castle.rbxm", (DATA / "castle.rbxm").read_bytes())
    await attach(window, id_, "hit.wav", sound())
    await attach(window, id_, "x.pdf", b"%PDF-1.7\0")
    await send(window, id_, "own", "long.txt", "castle.rbxm", "hit.wav", "x.pdf")
    told = vendor.requests[-1][1]["messages"][1]["content"]
    assert "more characters: attached_look, start=12000]" in told
    assert "Wall (Part) x40" in told
    assert "[attached x.pdf: not a kind of file that can be read here]" in told
    said = await _look(window, vendor, id_, "attached_look", file="long.txt", start=12000)
    assert long[12000:12020] in said.replace("\\n", "\n")
    main = "Castelo É/Code/Main (2)"
    said = await _look(window, vendor, id_, "attached_look", file="castle.rbxm", inside=main)
    assert "local x = 2" in said
    said = await _look(window, vendor, id_, "attached_look", file="castle.rbxm", inside="No")
    assert "There is no script" in said
    said = await _look(window, vendor, id_, "attached_look", file="hit.wav")
    assert "0.50 seconds" in said
    assert "-6.0 dB" in said
    said = await _look(window, vendor, id_, "attached_look", file="x.pdf")
    assert "can be read here" in said
    said = await _look(window, vendor, id_, "attached_look", file="../../x")
    assert "PATH_NOT_ALLOWED" in said


async def test_an_attached_picture_goes_into_the_project(window: Window, vendor: Vendor) -> None:
    await _use(window, vendor, "own")
    id_ = await new(window)
    await attach(window, id_, "Logo.jpg", picture(kind="JPEG"))
    await attach(window, id_, "hit.wav", sound())
    await window.post("/api/tools/forge_create_project", arguments={"name": "Shop"})
    await send(window, id_, "own", "Logo.jpg", "hit.wav")
    said = await _look(window, vendor, id_, "attached_use", file="Logo.jpg", name="Shop logo")
    assert "is now the picture" in said
    await _look(window, vendor, id_, "attached_use", file="hit.wav")
    listed = await window.post("/api/tools/forge_list_media", arguments={})
    files = {f["kind"]: Path(f["path"]) for f in listed["data"]["files"]}
    assert files["picture"].read_bytes().startswith(b"\x89PNG")
    assert files["sound"].suffix == ".wav"


async def test_the_page_can_look_at_play_and_open_them(
    window: Window, monkeypatch: pytest.MonkeyPatch
) -> None:
    id_ = await new(window)
    await attach(window, id_, "art/a b.png", picture())
    await attach(window, id_, "hit.wav", sound())
    await attach(window, id_, "run.bat", b"echo hi")
    base = f"/api/conversations/{id_}/files"
    shown = await window.http.get(f"{base}/picture/art/a%20b.png")
    assert shown.headers["content-type"] == "image/png"
    part = await window.http.get(f"{base}/play/hit.wav", headers={"Range": "bytes=0-3"})
    assert (part.status_code, part.content) == (206, b"RIFF")
    assert (await window.http.get(f"{base}/play/run.bat")).status_code == 404
    about = await window.get(f"{base}/about/run.bat")
    assert (about["text"], about["opens"]) == ("echo hi", False)
    assert Path(about["path"]).read_bytes() == b"echo hi"
    started: list[tuple[str, str]] = []
    monkeypatch.setattr(server, "_reveal", lambda p: started.append(("folder", p.name)))
    monkeypatch.setattr(server, "_open", lambda p: started.append(("program", p.name)))
    for name, how, code in (
        ("run.bat", "folder", 200), ("run.bat", "program", 400), ("hit.wav", "program", 200),
        ("nothing.txt", "folder", 404), ("../../studio.json", "folder", 400),
    ):  # fmt: skip
        answer = await window.send("POST", f"{base}/show", name=name, how=how)
        assert answer.status_code == code or (code >= 400 and answer.status_code >= 400), name
    assert started == [("folder", "run.bat"), ("program", "hit.wav")]


async def test_deleting_a_conversation_deletes_its_files(window: Window) -> None:
    id_ = await new(window)
    await attach(window, id_, "a.png", picture())
    await window.http.get(f"/api/conversations/{id_}/files/picture/a.png")
    seen = window.studio.files.folder(id_).parent / ".seen" / id_
    assert seen.is_dir()
    assert (await window.send("DELETE", f"/api/conversations/{id_}")).status_code == 200
    assert not window.studio.files.folder(id_).exists()
    assert not seen.exists()


def test_a_moving_picture_becomes_a_sheet(tmp_path: Path) -> None:
    files = attachments.Attachments(tmp_path)
    frames = [Image.new("RGB", (60, 40), (20 * n, 0, 0)) for n in range(12)]
    (tmp_path / "c1").mkdir()
    frames[0].save(tmp_path / "c1" / "a.gif", save_all=True, append_images=frames[1:], duration=100)
    with Image.open(files.view("c1", "a.gif")) as sheet:
        assert sheet.width > 120
        assert sheet.height > 80
