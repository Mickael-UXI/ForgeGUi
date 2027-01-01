"""Which tools a request brings: a few that always help, and those for what it is about."""

from __future__ import annotations

from itertools import combinations

import pytest

from forge_studio.catalog import all_tools
from forge_studio.studio.kits import ALWAYS, KITS, MOST_TOKENS, choose, tokens_of

NAMES = {tool.name for tool in all_tools()}


def names_for(*texts: str) -> set[str]:
    return {tool.name for tool in choose(texts)}


def test_every_tool_belongs_somewhere_and_exists() -> None:
    in_kits = {name for kit in KITS.values() for name in kit.tools}
    assert {*ALWAYS, *in_kits} == NAMES


def test_a_kit_is_one_kind_of_work() -> None:
    for kit in KITS.values():
        assert len(kit.tools) <= 11, kit.name
        assert len(kit.about) <= 110, kit.name  # an agent reads all of them in each request


@pytest.mark.parametrize(
    ("request_text", "tool"),
    [
        ("mandei criar um mapa slop para roube um dragao", "forge_create_game_map"),
        ("um speed run com zonas", "forge_create_game_map"),
        ("faz um slop de corrida infinita", "forge_create_game_map"),
        ("mapa de simulador de pets", "forge_create_game_map"),
        ("cria um jogo tycoon de fábrica de doces", "forge_create_game_starter"),
        ("faz um jogo pra mim", "forge_create_game_starter"),
        ("make me a game where you build a factory", "forge_create_game_starter"),
        ("faz um obby pra mim", "forge_create_game_starter"),
        ("quero um parkour com fases", "forge_create_game_starter"),
        ("quero um cenário bonito", "forge_create_map"),
        ("Quero um cenário de floresta com ilhas", "forge_create_terrain"),
        ("a low poly island for my game", "forge_create_terrain"),
        ("make an obby with ten stages", "forge_create_map"),
        ("faça um personagem ninja", "forge_create_character"),
        ("um NPC vendedor", "forge_create_character"),
        ("quero um pet DRAGÃO fofo", "forge_create_creature"),
        ("um monstro chefão", "forge_build_creature"),
        ("deixa ele correndo e atacando", "forge_animate_character"),
        ("animate the door", "forge_animate_object"),
        ("som de moeda caindo", "forge_create_sound"),
        ("uma música de batalha", "forge_compose_song"),
        ("tela de loja com botões", "forge_create_ui_screen"),
        ("uma thumbnail pro jogo", "forge_create_thumbnail"),
        ("um ícone do pet", "forge_create_thumbnail"),
        ("faça o trailer", "forge_render_video"),
        ("textura de madeira velha", "forge_create_procedural_material"),
        ("muda a cor para azul", "forge_create_pbr_material"),
        ("arredonda os cantos dele", "forge_bevel_edges"),
        ("reduz os triângulos dessa malha", "forge_cleanup_mesh"),
        ("abre o UV desse modelo", "forge_generate_uv"),
        ("está pronto para o Roblox?", "forge_validate_asset"),
        ("uma espada de fogo", "forge_create_3d_object"),
        ("volta para a versão de antes", "forge_restore_snapshot"),
    ],
)
def test_a_request_brings_the_tools_for_it(request_text: str, tool: str) -> None:
    assert tool in names_for(request_text)


def test_a_request_about_nothing_known_brings_modelling() -> None:
    assert {*ALWAYS, *KITS["modeling"].tools} == names_for("faz um negócio legal")
    assert names_for() == names_for("faz um negócio legal")


def test_the_newest_words_come_first_and_older_ones_help() -> None:
    assert "forge_create_map" in names_for("pode continuar", "um mapa com vulcão")
    chosen = names_for("agora o som", "um mapa com vulcão")
    assert {"forge_create_sound", "forge_create_map"} <= chosen
    everything = "mapa, personagem, monstro, animação, música, tela, ícone, trailer, textura, malha"
    assert "forge_create_sound" in names_for("agora o som", everything)


def test_words_inside_of_other_words_mean_nothing() -> None:
    plain = names_for("faz um negócio legal")
    for text in ("o competente", "uma mesa", "rapadura", "consomem", "petróleo"):  # pet, som, rap
        assert names_for(text) == plain, text


def test_no_request_brings_too_much() -> None:
    words = [f"{kit.words.split()[0].rstrip('*')}" for kit in KITS.values()]
    for some in [*combinations(words, 3), words]:
        chosen = choose([" ".join(some)])
        size = sum(tokens_of(tool) for tool in chosen)
        assert size <= MOST_TOKENS, (some, size)
        assert len(chosen) <= 42, some
