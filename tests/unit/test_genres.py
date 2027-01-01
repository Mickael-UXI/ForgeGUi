"""What the prompt improver is told about kinds of games."""

from __future__ import annotations

import pytest

from forge_studio.maps import GAMES, THEMES
from forge_studio.studio.genres import GENRES, facts_for
from forge_studio.studio.kits import plain


@pytest.mark.parametrize(("wish", "kind"), [
    ("mandei criar um mapa slop para roube um dragão", "steal"), ("Steal a Brainrot map", "steal"),
    ("um SIMULADOR de pets", "simulator"), ("tycoon de pizza", "tycoon"),
    ("um jogo de fábrica de doces", "tycoon"), ("obby de lava com 12 fases", "obby"),
    ("mapa de batalha para dois times", "arena"), ("a pvp arena", "arena"),
    ("um jogo de speed run no roblox", "lane"), ("+1 speed map para roblox", "lane"),
    ("mapa de escape do dragão no roblox", "lane"), ("mapa de corrida pro meu jogo", "lane"),
])  # fmt: skip
def test_the_map_builder_is_named_with_the_kind_that_fits(wish: str, kind: str) -> None:
    facts = facts_for(wish)
    assert f"kind `{kind}`" in facts
    assert not [other for other in GAMES if other != kind and f"kind `{other}`" in facts]
    assert all(theme in facts for theme in THEMES)


@pytest.mark.parametrize(("wish", "has"), [
    ("rpg de folclore", "village"), ("jogo de tower defense", "path"),
    ("mapa de terror no roblox", "hide"), ("roleplay de cidade", "houses"),
    ("jogo de corrida de kart", "track"), ("um jogo tipo Grow a Garden", "beds"),
])  # fmt: skip
def test_games_that_no_builder_makes_have_facts_too(wish: str, has: str) -> None:
    assert has in facts_for(wish)


@pytest.mark.parametrize("wish", [
    "uma cadeira de pinho", "a tower with a red roof", "um dragão que cospe fogo", "a garden gnome",
    "uma fazenda com moinho", "um homem que rouba um carro", "som de corrida de cavalo", "a scary mask",
])  # fmt: skip
def test_what_is_no_game_gets_no_facts(wish: str) -> None:
    assert facts_for(wish) == ""


@pytest.mark.parametrize("wish", [
    "jogo de corrida de kart", "jogo de corrida de carro no roblox", "mapa de terror para fugir do monstro",
    "um escape room no roblox",
])  # fmt: skip
def test_a_run_of_lands_is_not_offered_for_other_games(wish: str) -> None:
    assert "kind `lane`" not in facts_for(wish)


def test_a_wish_for_a_slop_map_hears_about_the_studs() -> None:
    assert "`studs` true" in facts_for("mapa slop para roube um dragão")


def test_a_game_of_no_known_kind_is_asked_about() -> None:
    facts = facts_for("um mapa bem legal pro meu jogo do roblox")
    assert all(f"`{kind}`" in facts for kind in GAMES)
    assert "first question" in facts


def test_the_facts_stay_short() -> None:
    """They are read with every try, and a wish that names everything gets the closest two."""
    everything = "jogo " + " ".join(genre.words.replace("_", " ") for genre in GENRES)
    assert len(facts_for(everything).split()) < 650
    for genre in GENRES:
        assert genre.words == plain(genre.words), "without accents and capitals"
        assert "Ask" in genre.facts


@pytest.mark.parametrize(
    ("wish", "ready"),
    [
        ("faz um obby difícil pro meu jogo", True),
        ("quero um tycoon de fábrica de doces", True),
        ("um simulador de picaretas no roblox", False),
        ("um mapa de arena pra dois times no roblox", False),
    ],
)
def test_the_whole_game_is_offered_where_the_app_writes_one(wish: str, ready: bool) -> None:
    assert ("forge_create_game_starter" in facts_for(wish)) is ready
