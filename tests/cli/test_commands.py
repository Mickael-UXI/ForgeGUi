"""The ``forge`` commands, run through the real entry point (no Blender needed)."""

from __future__ import annotations

import json
import re
import tomllib
from pathlib import Path

import pytest
from syrupy.assertion import SnapshotAssertion

from forge_studio import __version__
from forge_studio.cli.commands.tools import find_tool, parse_arguments
from forge_studio.cli.exitcodes import EXIT_TABLE, Exit
from forge_studio.cli.runner import CliError
from forge_studio.cli.tomlio import dumps
from forge_studio.tools.registry import discover_tools

from .conftest import Forge

ENVELOPE = {"schema", "ok", "command", "data", "warnings", "error"}
ANSI = re.compile(r"\x1b\[")

READ_ONLY = [
    (),
    ("version",),
    ("version", "--verbose"),
    ("doctor", "--no-worker"),
    ("init", "--dry-run"),
    ("config", "list"),
    ("config", "get", "http.port"),
    ("config", "path"),
    ("tools", "list"),
    ("tools", "search", "bevel"),
    ("tools", "show", "forge_bevel_edges"),
    ("theme", "list"),
    ("theme", "preview", "mono"),
    ("completion", "show", "bash"),
    ("call", "forge_list_projects"),
]


@pytest.mark.parametrize("args", READ_ONLY, ids=lambda a: " ".join(a) or "(none)")
def test_json_is_one_document_with_the_stable_envelope(forge: Forge, args: tuple[str, ...]) -> None:
    result = forge("--json", *args)
    document = result.json  # the whole of stdout parses
    assert set(document) == ENVELOPE
    assert document["schema"] == 1
    assert document["ok"] is (result.code == 0)
    assert document["data"] is not None
    if args:
        assert forge(*args, "--json").json["command"] == document["command"]


@pytest.mark.parametrize("args", READ_ONLY, ids=lambda a: " ".join(a) or "(none)")
def test_piped_output_has_no_colour_codes(forge: Forge, args: tuple[str, ...]) -> None:
    result = forge(*args)
    assert result.out.strip()
    assert not ANSI.search(result.out + result.err)


def test_quiet_prints_nothing_on_success(forge: Forge) -> None:
    result = forge("--quiet", "tools", "list")
    assert (result.code, result.out, result.err) == (0, "", "")


def test_plain_has_no_boxes(forge: Forge) -> None:
    out = forge("--plain", "tools", "list").out
    assert "forge_undo" in out
    assert not re.search(r"[|+─│╭]", out)


def test_force_color_is_honoured_and_no_color_wins(
    forge: Forge, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FORCE_COLOR", "1")
    assert ANSI.search(forge("tools", "list").out)
    assert not ANSI.search(forge("--no-color", "tools", "list").out)
    monkeypatch.setenv("NO_COLOR", "1")
    assert not ANSI.search(forge("tools", "list").out)


@pytest.mark.parametrize("args", [("--version",), ("-V",), ("--quiet", "--version")])
def test_version_flag(forge: Forge, args: tuple[str, ...]) -> None:
    result = forge(*args)
    assert (result.code, result.out.strip()) == (0, f"forge {__version__}")


# --- errors ------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("args", "code", "error"),
    [
        (("doctr",), Exit.USAGE, "USAGE"),
        (("tools", "list", "--bogus"), Exit.USAGE, "USAGE"),
        (("tools", "show", "forge_bevel"), Exit.NOT_FOUND, "TOOL_NOT_FOUND"),
        (("tools", "list", "-c", "nope"), Exit.NOT_FOUND, "CATEGORY_NOT_FOUND"),
        (("theme", "set", "nope"), Exit.NOT_FOUND, "THEME_NOT_FOUND"),
        (("config", "get", "nope.nope"), Exit.NOT_FOUND, "UNKNOWN_KEY"),
        (("config", "set", "nope.nope", "1"), Exit.NOT_FOUND, "UNKNOWN_KEY"),
        (("config", "set", "http.port", "99999999"), Exit.USAGE, "INVALID_VALUE"),
        (("config", "set", "http.token", "abc"), Exit.REFUSED, "SECRET_REFUSED"),
        (("config", "edit"), Exit.REFUSED, "NOT_INTERACTIVE"),
        (("init",), Exit.REFUSED, "CONFIRMATION_REQUIRED"),
        (("call", "forge_delete_object"), Exit.REFUSED, "CONFIRMATION_REQUIRED"),
        (("call", "forge_open_project"), Exit.USAGE, "INVALID_ARGUMENTS"),
        (("call", "forge_open_project", "-a", "project=x"), Exit.NOT_FOUND, "PROJECT_NOT_FOUND"),
        (("call", "undo", "--args-json", "[1]", "-y"), Exit.USAGE, "INVALID_ARGUMENTS"),
    ],
)
def test_errors_have_a_code_a_hint_and_an_exit_code(
    forge: Forge, monkeypatch: pytest.MonkeyPatch, args: tuple[str, ...], code: Exit, error: str
) -> None:
    monkeypatch.setenv("EDITOR", "true")
    human = forge(*args)
    assert human.code == code
    assert human.out == "", "errors belong on stderr"
    assert error in human.err and "next:" in human.err
    machine = forge(*args, "--json") if args != ("config", "edit") else forge("--json", *args)
    assert machine.code == code
    assert machine.json["ok"] is False
    assert machine.json["error"]["code"] == error
    assert machine.json["error"]["hint"]


def test_typos_get_a_suggestion(forge: Forge) -> None:
    assert "'doctor'" in forge("doctr").err
    assert "forge_bevel_edges" in forge("tools", "show", "bevel_edge").err


def test_error_text_is_never_parsed_as_markup(forge: Forge) -> None:
    assert "[bold]x[/bold]" in forge("tools", "show", "[bold]x[/bold]").err
    assert "[/nope]" in forge("tools", "search", "[/nope]").out


def test_a_broken_config_is_reported_and_can_be_inspected(forge: Forge, cli_env: Path) -> None:
    file = cli_env / "config" / "forge.toml"
    file.parent.mkdir()
    file.write_text("[http]\nport = 'x'\n")
    assert "configuration is invalid" in forge().err
    assert forge("config", "path").code == 0
    assert forge("doctor", "--no-worker").code == Exit.USAGE
    file.write_text("not toml")
    assert forge("config", "set", "http.port", "9000").code == Exit.USAGE
    assert file.read_text() == "not toml", "an unreadable file is never overwritten"


# --- config, theme, init, doctor ----------------------------------------------------------


def test_config_set_validates_backs_up_and_is_idempotent(forge: Forge, cli_env: Path) -> None:
    file = cli_env / "config" / "forge.toml"
    assert forge("config", "set", "http.port", "9001").code == 0
    assert forge("config", "set", "cli.banner", "false").code == 0
    assert tomllib.loads(file.read_text()) == {"http": {"port": 9001}, "cli": {"banner": False}}
    assert len(list(file.parent.glob("*.bak-*"))) == 1
    again = forge("config", "set", "http.port", "9001", "--json").json
    assert (again["data"]["changed"], again["data"]["backup"]) == (False, None)
    before = file.read_text()
    assert forge("config", "set", "http.port", "0").code == Exit.USAGE
    assert file.read_text() == before
    assert forge("config", "get", "http.port").out.strip() == "9001"
    assert forge("config", "unset", "http.port").code == 0
    assert forge("config", "get", "http.port").out.strip() == "8765"


def test_config_list_hides_the_token(forge: Forge, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FORGE_HTTP_TOKEN", "very-secret-value")
    for args in (("config", "list"), ("config", "list", "--json"), ("config", "get", "http.token")):
        result = forge(*args)
        assert "very-secret-value" not in result.out + result.err
        assert "redacted" in result.out


def test_init_shows_a_plan_then_applies_it_once(forge: Forge, cli_env: Path) -> None:
    file, home = cli_env / "config" / "forge.toml", cli_env / "home"
    plan = forge("init", "--dry-run", "--theme", "mono", "--json").json["data"]
    assert plan["applied"] is False and len(plan["plan"]) == 2
    assert not file.exists() and not home.exists()

    assert forge("init", "--yes", "--theme", "mono").code == 0
    assert home.is_dir()
    assert tomllib.loads(file.read_text()) == {"cli": {"theme": "mono"}}

    again = forge("init", "--yes", "--json").json["data"]
    assert again["plan"] == [] and list(file.parent.glob("*.bak-*")) == []


def test_init_saves_the_global_flags(forge: Forge, cli_env: Path) -> None:
    other = cli_env / "other-home"
    assert forge("--home", str(other), "init", "--yes").code == 0
    saved = tomllib.loads((cli_env / "config" / "forge.toml").read_text())
    assert saved["home"] == str(other)


def test_doctor_fix_repairs_only_stale_settings(forge: Forge, cli_env: Path) -> None:
    file = cli_env / "config" / "forge.toml"
    file.parent.mkdir()
    file.write_text(
        '[blender]\npath = "/gone/blender"\n[cli]\ntheme = "gone"\n[http]\nport = 9002\n'
    )
    before = forge("doctor", "--no-worker", "--json")
    assert {c["name"]: c["status"] for c in before.json["data"]["checks"]}["theme"] == "warn"
    fixed = forge("doctor", "--no-worker", "--fix", "--json").json["data"]
    assert len(fixed["fixed"]) == 2
    assert tomllib.loads(file.read_text()) == {
        "blender": {},
        "cli": {"theme": "forge-dark"},
        "http": {"port": 9002},
    }
    assert forge("doctor", "--no-worker", "--fix", "--json").json["data"]["fixed"] == []


def test_theme_set_is_used_by_the_next_run(forge: Forge) -> None:
    assert forge("theme", "set", "high-contrast").code == 0
    themes = forge("theme", "list", "--json").json["data"]["themes"]
    assert [t["name"] for t in themes if t["active"]] == ["high-contrast"]


@pytest.mark.parametrize("shell", ["bash", "zsh", "fish", "powershell"])
def test_completion_install_writes_only_inside_forge_home(
    forge: Forge, cli_env: Path, shell: str
) -> None:
    data = forge("completion", "install", shell, "--json").json["data"]
    file = Path(data["path"])
    assert file.is_relative_to(cli_env / "home")
    assert "_FORGE_COMPLETE" in file.read_text()
    assert str(file) in data["activation_line"]


# --- tools and call -----------------------------------------------------------------------


def test_tools_list_matches_the_registry(forge: Forge) -> None:
    data = forge("tools", "list", "--json").json["data"]
    assert [t["name"] for t in data["tools"]] == [t.name for t in discover_tools()]
    risks = {t["name"]: t["risk"] for t in data["tools"]}
    assert risks["forge_inspect_mesh"] == "read"
    assert risks["forge_delete_object"] == "destructive"
    assert risks["forge_create_project"] == "write"


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("cut a hole", "forge_boolean_operation"),
        ("rounded edges", "forge_bevel_edges"),
        ("export glb", "forge_export_asset"),
        ("bake normal map", "forge_bake_textures"),
        ("undo", "forge_undo"),
        ("validate quality", "forge_validate_asset"),
    ],
)
def test_search_finds_the_obvious_tool(forge: Forge, query: str, expected: str) -> None:
    matches = forge("tools", "search", *query.split(), "--json").json["data"]["matches"]
    assert expected in [m["name"] for m in matches[:3]]


def test_parse_arguments_merges_json_and_pairs(tmp_path: Path) -> None:
    file = tmp_path / "args.json"
    file.write_text('{"a": 1, "b": 2}')
    pairs = ["b=007", 'names=["x"]', "text=a=b"]
    assert parse_arguments(f"@{file}", pairs) == {
        "a": 1, "b": "007", "names": ["x"], "text": "a=b",
    }  # fmt: skip
    for bad in (["novalue"], ["=x"], ["a=[1"]):
        with pytest.raises(CliError):
            parse_arguments(None, bad)
    with pytest.raises(CliError):
        parse_arguments("@/does/not/exist.json", [])


def test_call_returns_the_tool_envelope(forge: Forge) -> None:
    listed = forge("call", "forge_list_projects", "--json")
    assert listed.code == 0
    assert listed.json["data"]["ok"] is True
    assert listed.json["data"]["data"]["projects"] == []
    assert forge("call", "save_project", "-a", "bogus=1", "--yes").code == Exit.USAGE


@pytest.mark.blender
def test_call_keeps_the_error_code_of_the_tool(forge: Forge, launcher: str) -> None:
    created = forge("call", "create_project", "-a", "name=Chest", "--json")
    assert created.code == 0
    assert created.json["data"]["ok"] is True
    listed = forge("call", "forge_list_projects", "--json").json["data"]["data"]
    assert [p["name"] for p in listed["projects"]] == ["Chest"]
    duplicate = forge("call", "create_project", "-a", "name=Chest", "--json")
    assert duplicate.code == Exit.FAILED
    assert duplicate.json["error"]["code"] == "PROJECT_EXISTS"


# --- contracts ----------------------------------------------------------------------------


def test_exit_code_table_is_documented(request: pytest.FixtureRequest) -> None:
    docs = (request.config.rootpath / "docs" / "cli.md").read_text(encoding="utf-8")
    assert {row[0] for row in EXIT_TABLE} == set(Exit)
    for code, name, meaning in EXIT_TABLE:
        assert f"| {int(code)} | `{name}` | {meaning} |" in docs


def test_every_command_is_documented(request: pytest.FixtureRequest) -> None:
    import typer

    from forge_studio.cli.app import build_app

    docs = (request.config.rootpath / "docs" / "cli.md").read_text(encoding="utf-8")
    root = typer.main.get_command(build_app())
    for name, sub in root.commands.items():  # type: ignore[attr-defined]
        for path in [f"{name} {c}" for c in getattr(sub, "commands", {})] or [name]:
            assert f"`forge {path}" in docs, f"docs/cli.md does not mention `forge {path}`"


@pytest.mark.parametrize(
    "args",
    [
        ("tools", "list", "-c", "modeling"),
        ("tools", "show", "forge_bevel_edges"),
        ("theme", "list"),
    ],
    ids=" ".join,
)
def test_text_layout_snapshot(
    forge: Forge, snapshot: SnapshotAssertion, args: tuple[str, ...]
) -> None:
    assert "\n".join(line.rstrip() for line in forge(*args).out.splitlines()) == snapshot


def test_documented_calls_have_valid_arguments(request: pytest.FixtureRequest) -> None:
    docs = (request.config.rootpath / "docs" / "cli.md").read_text(encoding="utf-8")
    examples = re.findall(r"forge call (\w+) ((?:-a \S+ ?)+)", docs)
    assert len(examples) >= 2
    for tool, flags in examples:
        pairs = [part.rstrip("`") for part in flags.split() if part != "-a"]
        find_tool(tool).input_model.model_validate(parse_arguments(None, pairs))


def test_toml_writer_round_trips() -> None:
    data = {
        "home": 'C:\\Users\\"x"',
        "import_dirs": ["/a", "/b"],
        "http": {"port": 1, "allow_remote": False},
        "odd key": {"deep": {"ratio": 0.5}},
        "empty": {},
    }
    assert tomllib.loads(dumps(data)) == data
    assert json.loads(json.dumps(data)) == data


@pytest.mark.parametrize("term", ["linux", "xterm-256color"])
@pytest.mark.parametrize("width", [60, 80, 100, 160])
def test_tool_tables_fit_the_terminal_with_whole_names(
    forge: Forge, monkeypatch: pytest.MonkeyPatch, width: int, term: str
) -> None:
    monkeypatch.setenv("TERM", term)
    monkeypatch.setenv("COLUMNS", str(width))
    lines = forge("tools", "list").out.splitlines()
    assert max(map(len, lines)) <= width
    assert "forge_create_procedural_material" in "\n".join(lines)
    assert any("What it does" in line for line in lines)
    assert {line.rstrip()[-1] for line in lines[1:] if line.strip()} <= set("|+│┤╮╯"), (
        "cropped border"
    )
