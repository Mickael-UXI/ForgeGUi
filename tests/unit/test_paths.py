from __future__ import annotations

import os
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from forge_studio.errors import FileExists, PathNotAllowed
from forge_studio.security.paths import (
    PathPolicy,
    atomic_write_bytes,
    atomic_write_json,
    atomic_write_text,
    sanitize_filename,
    sha256_file,
    slugify,
    versioned_path,
)


@pytest.fixture
def policy(tmp_path: Path) -> PathPolicy:
    root = tmp_path / "root"
    root.mkdir()
    return PathPolicy([root])


def test_accepts_path_inside_root(policy: PathPolicy, tmp_path: Path) -> None:
    target = tmp_path / "root" / "a" / "b.glb"
    assert policy.resolve(target) == target.resolve()


@pytest.mark.parametrize(
    "raw",
    [
        "../etc/passwd",
        "a/../../b",
        "a\\..\\b",
        "\\\\server\\share\\x.glb",
        "//server/share/x.glb",
        "\\\\?\\C:\\x",
        "\\\\.\\PhysicalDrive0",
        "~/x",
        "",
        "   ",
        "a\x00b",
        "/tmp/x:stream",
        "x" * 5000,
    ],
)
def test_rejects_dangerous_syntax(policy: PathPolicy, raw: str) -> None:
    with pytest.raises(PathNotAllowed):
        policy.resolve(raw, base=policy.roots[0])


def test_rejects_absolute_path_outside_roots(policy: PathPolicy, tmp_path: Path) -> None:
    with pytest.raises(PathNotAllowed) as info:
        policy.resolve(tmp_path / "outside" / "passwd")
    assert "allowed_roots" in info.value.details


def test_rejects_relative_path_without_base(policy: PathPolicy) -> None:
    with pytest.raises(PathNotAllowed):
        policy.resolve("model.glb")


def test_relative_path_is_anchored_to_base(policy: PathPolicy) -> None:
    base = policy.roots[0]
    assert policy.resolve("sub/m.glb", base=base) == (base / "sub" / "m.glb").resolve()


@pytest.mark.skipif(os.name == "nt", reason="symlink creation needs privileges on Windows")
def test_symlink_escape_is_rejected(policy: PathPolicy, tmp_path: Path) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    (policy.roots[0] / "link").symlink_to(outside, target_is_directory=True)
    with pytest.raises(PathNotAllowed):
        policy.resolve(policy.roots[0] / "link" / "x.glb")


def test_within_narrows_to_project_directory(policy: PathPolicy) -> None:
    root = policy.roots[0]
    (root / "p1").mkdir()
    (root / "p2").mkdir()
    policy.resolve(root / "p1" / "a", within=root / "p1")
    with pytest.raises(PathNotAllowed):
        policy.resolve(root / "p2" / "a", within=root / "p1")


def test_must_exist(policy: PathPolicy) -> None:
    with pytest.raises(PathNotAllowed):
        policy.resolve(policy.roots[0] / "missing.glb", must_exist=True)


@settings(max_examples=200, deadline=None)
@given(st.text(max_size=80))
def test_resolve_never_escapes_roots(raw: str) -> None:
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        policy = PathPolicy([root])
        try:
            resolved = policy.resolve(raw, base=root)
        except PathNotAllowed:
            return
        assert resolved == root or resolved.is_relative_to(root)


@settings(max_examples=300, deadline=None)
@given(st.text(max_size=200))
def test_sanitize_filename_is_always_safe(name: str) -> None:
    clean = sanitize_filename(name)
    assert clean
    assert not any(c in clean for c in '/\\:*?"<>|\x00')
    # `..` is only dangerous as a whole path component; "a..b" is an ordinary file name.
    assert clean not in {".", ".."}
    assert Path(clean).name == clean  # never a path with separators or parents
    assert not clean.startswith((".", "-"))
    assert len(clean) <= 101  # max_len plus a possible '_' prefix for reserved names


@pytest.mark.parametrize("name", ["CON", "con.txt", "NUL", "COM1", "lpt3.glb"])
def test_sanitize_filename_avoids_windows_reserved_names(name: str) -> None:
    assert sanitize_filename(name).split(".")[0].lower() not in {"con", "nul", "com1", "lpt3"}


def test_slugify() -> None:
    assert slugify("Sci-Fi Props!! 2") == "sci-fi-props-2"
    assert slugify("###") == "project"
    assert slugify("Poção de Ação") == "pocao-de-acao"


def test_accents_go_but_their_letters_stay() -> None:
    assert sanitize_filename("Órbita da raposa") == "Orbita_da_raposa"
    assert sanitize_filename("Coração é ñandú") == "Coracao_e_nandu"


def test_versioned_path_never_overwrites(tmp_path: Path) -> None:
    first = tmp_path / "car.glb"
    assert versioned_path(first) == first
    first.write_bytes(b"1")
    second = versioned_path(first)
    assert second.name == "car_v002.glb"
    second.write_bytes(b"2")
    assert versioned_path(first).name == "car_v003.glb"
    assert versioned_path(second).name == "car_v003.glb"  # continues from an existing suffix


def test_atomic_write_refuses_to_overwrite_by_default(tmp_path: Path) -> None:
    target = tmp_path / "x.txt"
    atomic_write_text(target, "one")
    with pytest.raises(FileExists):
        atomic_write_text(target, "two")
    assert target.read_text() == "one"
    atomic_write_text(target, "two", overwrite=True)
    assert target.read_text() == "two"


def test_atomic_write_leaves_no_temp_files_and_creates_parents(tmp_path: Path) -> None:
    target = tmp_path / "deep" / "er" / "x.bin"
    atomic_write_bytes(target, b"abc")
    atomic_write_json(tmp_path / "j.json", {"b": 1, "a": 2})
    assert target.read_bytes() == b"abc"
    assert not list(tmp_path.rglob("*.tmp"))
    assert (tmp_path / "j.json").read_text().index('"a"') < (tmp_path / "j.json").read_text().index(
        '"b"'
    )


def test_atomic_write_failure_cleans_up(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(*_a: object, **_k: object) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(os, "replace", boom)
    with pytest.raises(OSError, match="disk full"):
        atomic_write_text(tmp_path / "x.txt", "data")
    assert list(tmp_path.iterdir()) == []


def test_sha256_file(tmp_path: Path) -> None:
    f = tmp_path / "a"
    f.write_bytes(b"abc")
    assert sha256_file(f) == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
