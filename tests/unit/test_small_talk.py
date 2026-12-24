"""Which messages only greet, thank or nod. For those nobody plans, asks or builds."""

from __future__ import annotations

import pytest

from forge_studio.studio.small_talk import small_talk

ALWAYS = """
oi
Oi!
oiiii
OLÁ
oi, tudo bem?
Oi Claude, tudo bem com você?
e aí mano
eae mn blz?
oi, suave?
opa
fala aí irmão
bom dia
Boa noite, pessoal!
hello there
Hey, how are you?
good morning
obrigado!
muito obrigada 😊
vlw mano
valeu, ficou top
thanks a lot
kkkkkkk
hahaha
rsrs
tchau, até amanhã
gracias
""".strip().splitlines()
ONLY_FIRST = ["ok", "sim", "beleza", "Show!", "yes", "👍", "teste", "tudo bem?", "?", "salve"]
NEVER = """
cria uma espada
oi, cria um mapa para mim
oi quero um dragão
obrigado, agora faz a porta
kkk ficou feio
ok, pode construir
opa, pode sim, mas menor
boa ideia, faz isso
mapa
help
noite
o que você sabe fazer?
bom dia, o meu mapa sumiu
oi 3
hi-hat
thanks, now paint it red
""".strip().splitlines()


@pytest.mark.parametrize("words", ALWAYS)
def test_a_greeting_and_a_thank_you_are_small_talk(words: str) -> None:
    assert small_talk(words, first=False) and small_talk(words, first=True)


@pytest.mark.parametrize("words", ONLY_FIRST)
def test_a_nod_can_be_a_yes_to_what_an_agent_asked(words: str) -> None:
    assert small_talk(words, first=True)
    assert not small_talk(words, first=False)


@pytest.mark.parametrize("words", [*NEVER, "", "   ", "oi " * 60])
def test_a_wish_is_never_small_talk(words: str) -> None:
    assert not small_talk(words, first=True) and not small_talk(words, first=False)
