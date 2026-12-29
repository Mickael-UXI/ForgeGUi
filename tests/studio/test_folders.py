"""The vault, the code folder and the skills: by the page and by the agents."""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime
from pathlib import Path

import pytest

from forge_studio.errors import ForgeError
from forge_studio.studio.desk import code_tools, skill_tool, vault_tools
from forge_studio.studio.folders import Folder, places
from forge_studio.studio.skills import SHIPPED, SkillShelf
from forge_studio.studio.vault import Vault, known_vaults, tags_of
from tests.studio.conftest import Window
from tests.studio.standins import ClaudeProgram

SKILL = "---\nname: my-style\ndescription: How I like my props. Use for every prop.\n---\nRound edges.\n"


@pytest.fixture
def notes(tmp_path: Path) -> Path:
    root = tmp_path / "Notes"
    for name, text in {
        "Castle.md": "---\ntags: [build, stone]\n---\nSee [[Tower]] and [[Ideas/Gate|the gate]].\n",
        "Tower.md": "Tall. #build `#no [[Castle]]`\n",
        "Ideas/Gate.md": "Back to [[castle#Walls]] and [Tower](../Tower.md) and [[Nowhere]].\n",
        ".obsidian/daily-notes.json": '{"folder": "Days", "format": "YYYY-MM-DD"}',
    }.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return root


def test_the_graph_follows_the_links(notes: Path) -> None:
    graph = Vault(notes).graph()
    assert {n["path"]: n["tags"] for n in graph["notes"]} == {
        "Castle.md": ["build", "stone"], "Tower.md": ["build"], "Ideas/Gate.md": [],
    }  # fmt: skip
    assert graph["links"] == [
        ("Castle.md", "Ideas/Gate.md"), ("Castle.md", "Tower.md"), ("Ideas/Gate.md", "Castle.md"),
        ("Ideas/Gate.md", "Tower.md"),
    ]  # fmt: skip


def test_tags_in_every_form() -> None:
    assert tags_of("---\ntags:\n  - a\n  - b/c\n---\n#d not#e #12 #é") == ["a", "b/c", "d", "é"]


def test_a_renamed_note_keeps_its_links(notes: Path) -> None:
    vault = Vault(notes)
    assert vault.rename("Castle.md", "Old/Fort.md") == 1
    assert "[[Fort#Walls]]" in (notes / "Ideas/Gate.md").read_text()
    assert "[[Castle]]" in (notes / "Tower.md").read_text()  # in code: not a link
    assert vault.note("Old/Fort.md")["back"] == ["Ideas/Gate.md"]
    vault.rename("Tower.md", "Old/High tower.md")
    assert "[Tower](../Old/High%20tower.md)" in (notes / "Ideas/Gate.md").read_text()
    assert "[[High tower]]" in (notes / "Old/Fort.md").read_text()


def test_the_daily_note_and_the_bin(notes: Path) -> None:
    vault = Vault(notes)
    name = vault.today()
    assert name == f"Days/{datetime.now():%Y-%m-%d}.md"
    assert vault.today() == name
    vault.throw_away("Tower.md")
    assert (notes / ".trash/Tower.md").is_file()
    assert "Tower.md" not in vault.notes()


def test_the_vaults_that_obsidian_knows(
    notes: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    listed = tmp_path / "obsidian.json"
    gone = {"path": str(tmp_path / "gone"), "ts": 9}
    listed.write_text(json.dumps({"vaults": {"a": {"path": str(notes), "ts": 1}, "b": gone}}))
    monkeypatch.setattr("forge_studio.studio.vault.obsidian_file", lambda: listed)
    assert known_vaults() == [{"name": "Notes", "path": str(notes)}]
    listed.write_text("[]")
    assert known_vaults() == []


@pytest.mark.parametrize(
    "name",
    ["../x.txt", "/etc/passwd", "a/../../x", ".git/config", "", "a//b", "x:y", "nul\0", "a."],
)
def test_nothing_outside_the_folder(tmp_path: Path, name: str) -> None:
    (tmp_path / "in").mkdir()
    folder = Folder(tmp_path / "in", tmp_path / "bin")
    for work in (folder.read, folder.throw_away, lambda n: folder.write(n, "x", None)):
        with pytest.raises(ForgeError):
            work(name)


@pytest.mark.skipif(os.name != "posix", reason="links need rights on Windows")
def test_a_link_out_of_the_folder_leads_nowhere(tmp_path: Path) -> None:
    (tmp_path / "in").mkdir()
    (tmp_path / "secret.txt").write_text("no")
    (tmp_path / "in/link.txt").symlink_to(tmp_path / "secret.txt")
    folder = Folder(tmp_path / "in", tmp_path / "bin")
    assert folder.tree() == []
    with pytest.raises(ForgeError):
        folder.read("link.txt")


def test_a_file_that_changed_is_not_written_over(tmp_path: Path) -> None:
    root = tmp_path / "in"
    root.mkdir()
    (root / "a.lua").write_bytes(b"one\r\ntwo\r\n")
    folder = Folder(root, tmp_path / "bin")
    file = folder.read("a.lua")
    saved = folder.write("a.lua", "one\nthree\n", file.changed)
    assert (root / "a.lua").read_bytes() == b"one\r\nthree\r\n"  # line ends stay as they were
    os.utime(root / "a.lua", (1, 1))
    with pytest.raises(ForgeError) as caught:
        folder.write("a.lua", "x", saved.changed)
    assert caught.value.code == "FILE_CHANGED"
    with pytest.raises(ForgeError):
        folder.write("a.lua", "x", None)
    assert Path(folder.throw_away("a.lua")).read_bytes() == b"one\r\nthree\r\n"


@pytest.mark.skipif(sys.platform == "win32", reason="making links needs a right there")
def test_one_strange_entry_does_not_close_a_folder(tmp_path: Path) -> None:
    (tmp_path / "loop").symlink_to(tmp_path / "loop")
    (tmp_path / "src").mkdir()
    assert [f["name"] for f in places(tmp_path)["folders"]] == ["src"]
    assert [e["path"] for e in Folder(tmp_path, tmp_path / ".bin").tree()] == ["src"]


@pytest.mark.parametrize(
    ("name", "says"),
    [("", "needs a name"), ("src/", "needs a name"), ("../x.lua", "not inside the open folder")],
)
def test_a_name_that_does_not_work_is_explained(tmp_path: Path, name: str, says: str) -> None:
    with pytest.raises(ForgeError, match=says) as caught:
        Folder(tmp_path, tmp_path / ".bin").write(name, "", None)
    assert "FORGE_HOME" not in (caught.value.hint or "")


def test_a_text_of_an_old_program_says_what_to_do(tmp_path: Path) -> None:
    (tmp_path / "old.md").write_bytes("Dragão de ação".encode("cp1252"))
    (tmp_path / "wide.md").write_bytes("Dragão".encode("utf-16"))
    (tmp_path / "picture.md").write_bytes(b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR")
    folder = Folder(tmp_path, tmp_path / ".bin")
    for name in ("old.md", "wide.md"):
        with pytest.raises(ForgeError, match="not stored as UTF-8") as caught:
            folder.read(name)
        assert "Save as" in (caught.value.hint or "")
    with pytest.raises(ForgeError, match="not a text file"):
        folder.read("picture.md")


def test_not_the_whole_disk(tmp_path: Path) -> None:
    for root in (Path("/"), Path.home(), tmp_path / "gone", Path("relative")):
        with pytest.raises(ForgeError):
            Folder(root, tmp_path)


async def test_the_page_edits_the_vault(window: Window, notes: Path) -> None:
    assert (await window.get("/api/vault/graph"))["error"]["code"] == "NOT_FOUND"
    opened = await window.send("PUT", "/api/folders/vault", path=str(notes))
    assert opened.json()["vault"]["name"] == "Notes"
    note = await window.get("/api/vault/note?path=Castle.md")
    assert note["back"] == ["Ideas/Gate.md"]
    assert note["open"].startswith("obsidian://open?path=")
    file = "/api/folders/vault/file"
    saved = await window.send("PUT", file, path="Castle.md", text="New", seen=note["changed"])
    assert saved.json()["text"] == "New"
    again = await window.send("PUT", file, path="Castle.md", text="Old", seen=note["changed"])
    assert again.json()["error"]["code"] == "FILE_CHANGED"
    found = await window.get("/api/folders/vault/search?q=tall")
    assert found["found"] == [
        {"path": "Tower.md", "line": 1, "text": "Tall. #build `#no [[Castle]]`"}
    ]
    places = await window.get(f"/api/places?path={notes}")
    assert [f["name"] for f in places["folders"]] == ["Ideas"]
    wrong = await window.send("PUT", "/api/folders/vault", path=str(notes / "nowhere"))
    assert wrong.status_code == 404
    assert (await window.get("/api/state"))["folders"]["vault"]["name"] == "Notes"


async def test_agents_write_notes_and_ask_before_they_rewrite(
    window: Window, notes: Path, program: ClaudeProgram
) -> None:
    await window.send("PUT", "/api/folders/vault", path=str(notes))
    program.steps(
        {"calls": [
            ["vault_add_note", {"note": "Tower", "text": "Another tower"}],
            ["vault_append_note", {"note": "Tower.md", "text": "More."}],
            ["vault_read_note", {"note": "../secret.md"}],
        ]},
        {"text": "Done."},
    )  # fmt: skip
    found = await window.talk("Write it down", "claude")
    assert (notes / "Tower 2.md").read_text() == "Another tower"
    assert (notes / "Tower.md").read_text().endswith("\nMore.\n")
    states = [p["state"] for p in found["messages"][1]["parts"] if p["kind"] == "action"]
    assert states == ["done", "done", "failed"]
    names = set(program.saw("tools"))
    assert {"vault_rewrite_note", "skill_read"} <= names
    assert "code_edit_file" not in names  # no code folder is open
    rewrite = next(t for t in window.studio.toolbox.extra() if t.name == "vault_rewrite_note")
    assert rewrite.hints.destructive  # so the user is asked
    await window.prefer(vault={"agents": False})
    await window.talk("Again", "claude")
    assert "vault_add_note" not in program.saw("tools")


async def test_agents_edit_code(window: Window, tmp_path: Path) -> None:
    root = tmp_path / "game"
    root.mkdir()
    (root / "main.lua").write_text("local a = 1\nlocal b = 1\n")
    await window.send("PUT", "/api/folders/code", path=str(root))
    edit = next(t for t in window.studio.toolbox.extra() if t.name == "code_edit_file")
    params = edit.input_model.model_validate({"file": "main.lua", "old": "a = 1", "new": "a = 2"})
    output = await edit.handler(window.studio.app, params, None)  # type: ignore[arg-type]
    assert output.summary == "Changed main.lua."
    assert (root / "main.lua").read_text() == "local a = 2\nlocal b = 1\n"
    twice = edit.input_model.model_validate({"file": "main.lua", "old": "local", "new": "x"})
    with pytest.raises(ForgeError, match="2 times"):
        await edit.handler(window.studio.app, twice, None)  # type: ignore[arg-type]


async def test_a_long_file_can_be_read_to_its_end(tmp_path: Path) -> None:
    text = "a" * 40_000 + "b" * 40_000 + "the end"
    (tmp_path / "long.lua").write_text(text, encoding="utf-8")
    (tmp_path / "Long.md").write_text(text, encoding="utf-8")
    for tools, name, about in (
        (code_tools(Folder(tmp_path, tmp_path / ".bin")), "code_read_file", {"file": "long.lua"}),
        (vault_tools(Vault(tmp_path)), "vault_read_note", {"note": "Long.md"}),
    ):
        tool = next(t for t in tools if t.name == name)
        read, start = "", 0
        for _ in range(3):
            params = tool.input_model.model_validate({**about, "start": start})
            told = (await tool.handler(None, params, None)).data.text
            piece, mark, more = told.partition("\n[")
            read += piece
            start = int(more.rpartition("start=")[2].rstrip("]")) if mark else 0
        assert read == text
        assert start == 0


async def test_a_long_skill_can_be_read_to_its_end(tmp_path: Path) -> None:
    shelf = SkillShelf(tmp_path, lambda: [])
    shelf.save(SKILL + "x" * 45_000 + " the end")
    tool = skill_tool(shelf)
    params = tool.input_model.model_validate({"skill": "my-style"})
    first = (await tool.handler(None, params, None)).data.text
    more = {"skill": "my-style", "start": int(first.rpartition("start=")[2].rstrip("]"))}
    params = tool.input_model.model_validate(more)
    assert (await tool.handler(None, params, None)).data.text.endswith(" the end")


async def test_the_code_of_a_skill_is_copied_but_replaces_nothing(
    window: Window, tmp_path: Path
) -> None:
    root = tmp_path / "game"
    root.mkdir()
    await window.send("PUT", "/api/folders/code", path=str(root))
    copy = next(t for t in window.studio.toolbox.extra() if t.name == "skill_copy_files")

    async def run(**what: str) -> str:
        params = copy.input_model.model_validate({"skill": "roblox-gui-pro", **what})
        return (await copy.handler(window.studio.app, params, None)).summary  # type: ignore[arg-type]

    assert await run(files="assets/luau", into="src/ui") == "Copied 9 file(s) of roblox-gui-pro."
    kit = root / "src/ui/shared/Kit.luau"
    assert kit.read_text(encoding="utf-8").startswith("--!strict")
    assert (await run(files="assets/luau", into="src/ui")).startswith("Copied 0")
    kit.write_text("mine")
    with pytest.raises(ForgeError, match="another content"):
        await run(files="assets/luau/shared", into="src/ui/shared")
    assert kit.read_text() == "mine"
    with pytest.raises(ForgeError, match="nothing at"):
        await run(files="secrets")
    mega = {"skill": "forgegui-mega-studio", "files": "assets/fonts", "into": "fonts"}
    assert (await run(**mega)).startswith("Copied 10")
    assert (root / "fonts/bangers.ttf").read_bytes()[:4] == b"\0\1\0\0"
    assert (await run(**mega)).startswith("Copied 0")
    (root / "fonts/bangers.ttf").write_bytes(b"mine")
    with pytest.raises(ForgeError, match="another content"):
        await run(**mega)
    trailer = {"skill": "roblox-trailer-studio", "files": "assets/kit", "into": "trailer"}
    assert (await run(**trailer)).startswith("Copied ")
    source = SHIPPED / "roblox-trailer-studio/assets/kit"

    def content(folder: Path) -> dict[Path, bytes]:  # texts may get the line ends of the system
        files = [p for p in folder.rglob("*") if p.is_file()]
        return {p.relative_to(folder): p.read_bytes().replace(b"\r\n", b"\n") for p in files}

    assert content(root / "trailer") == content(source)
    with pytest.raises(ForgeError, match="not inside"):
        await run(files="assets/luau", into="../out")


async def test_skills_are_offered_read_and_turned_off(
    window: Window, program: ClaudeProgram
) -> None:
    assert (await window.send("PUT", "/api/skills", text=SKILL)).json() == {"name": "my-style"}
    program.steps({"calls": [["skill_read", {"skill": "my-style"}]]}, {"text": "Ok"})
    await window.talk("A barrel", "claude")
    assert "- my-style: How I like my props." in program.saw("last")["instructions"]
    assert "Round edges." in program.saw("results")[0]["text"]
    await window.prefer(skills_off=["my-style"])
    await window.talk("A barrel", "claude")
    assert "my-style" not in program.saw("last")["instructions"]
    assert program.saw("results")[0]["error"]
    assert (await window.send("DELETE", "/api/skills/my-style")).status_code == 200
    bad = await window.send("PUT", "/api/skills", text="no head")
    assert bad.status_code == 409
