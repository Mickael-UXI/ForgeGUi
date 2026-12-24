"""Whether a message only greets, thanks or nods, in Portuguese, English and a little Spanish.

Nobody plans, asks for details or builds because of an "oi": it gets a plain answer, whatever mode
is chosen. What a list of words cannot tell, such as a question that is no wish, is up to the
model. So this only says yes when it is sure of every word.
"""

from __future__ import annotations

import re
import unicodedata

MOST_WORDS = 10
_TWICE = re.compile(r"(\w)\1+")
_WORD = re.compile(r"[^\W_]+")
_LAUGH = re.compile(r"kk+|(?:[hj][aeiu]){2,}h?|(?:rs){2,}|(?:hue){2,}|lo+l|lmao")
# Said about something that is finished, and what the thanks are for.
_ABOUT_RESULT = re.compile(
    r"\b(?:(?:ficou|esta|ta|it s|its|looks|is) (?:(?:muito|mt|mto|bem|so|very|really) )*"
    r"(?:top|show|otim[oa]|lind[oa]|bonit[oa]|perfeit[oa]|incrivel|demais|massa|legal|bom|boa|"
    r"great|nice|good|cool|awesome|perfect|amazing|beautiful)"
    r"|pela ajuda|por tudo|for (?:the|your|all) (?:help|work)|for everything)\b"
)
_HELLO = re.compile(
    r"\b(?:bom dia|boa (?:tarde|noite|madrugada)|e (?:ai|ae)|buen(?:os|as) (?:dias|tardes|noches)"
    r"|good (?:morning|afternoon|evening|night|bye)|what s up|see (?:you|ya))\b"
)


def _plain(words: str) -> str:
    """Without accents and capitals, and with no letter twice: "Oiii" and "oi" are the same."""
    apart = unicodedata.normalize("NFKD", words.casefold())
    return _TWICE.sub(r"\1", "".join(c for c in apart if not unicodedata.combining(c)))


def _set(words: str) -> frozenset[str]:
    return frozenset(map(_plain, words.split()))


_MEETS = _set(
    "oi oie ola opa eai eae iae iai alo fala coe hello hi hey heya yo hiya howdy sup hola"
)
_THANKS = _set(
    "obrigado obrigada obrigadao obrigadinho obg obgd brigado brigada brigadao valeu vlw vlww tmj "
    "agradecido agradecida thanks thank thx ty tysm gracias "
    "tchau tchauzinho falou flw fui adeus bye goodbye cya adios"
)
_WELL = _set("beleza blz bele suave tranquilo certo")  # "oi, beleza?" asks how one is
# They can be a yes to something that an agent asked, so later in a conversation they count as one.
_NODS = _set(
    "ok okay okey k certo sim s nao n beleza blz bele show top massa legal perfeito perfeita otimo "
    "otima bom boa isso isto pode claro entendi entendido saquei uau wow nossa caramba teste testando "
    "test testing yes yeah yep no nope sure fine nice cool great perfect awesome amazing right salve"
)
_BESIDE = _set(
    "a o e as os tudo td bem com voce voces vc vcs ce cs tu como vai vao esta estao ta tao aqui ai "
    "hoje mano mn mna mana manin cara irmao irma amigo amiga amigos parceiro parca chefe gente pessoal "
    "galera turma time todos todo mundo ia ias bot robo claude chatgpt gpt gemini forge muito muita mt "
    "mto demais mesmo de novo por ate logo mais amanha depois ja "
    "you u your are r is it s how going doing today there everyone all guys team man bro dude friend "
    "my a an the so very much many lot again too and to and for now later tomorrow"
)


def small_talk(text: str, *, first: bool) -> bool:
    """``first``: no agent has said anything yet, so there is nothing that a nod could agree to."""
    if not text.strip() or len(text.split()) > MOST_WORDS:
        return False
    apart = unicodedata.normalize("NFKD", text.casefold())
    bare = " ".join(_WORD.findall("".join(c for c in apart if not unicodedata.combining(c))))
    if not bare:  # signs and pictures only
        return first
    bare = _HELLO.sub("oi", _ABOUT_RESULT.sub("", bare))
    meets = greets = nods = False
    for word in bare.split():
        plain = _TWICE.sub(r"\1", word)
        if plain in _MEETS:
            meets = greets = True
        elif _LAUGH.fullmatch(word) or plain in _THANKS:
            greets = True
        elif meets and plain in _WELL:
            continue
        elif plain in _NODS:
            nods = True
        elif plain not in _BESIDE:
            return False
    return first or (greets and not nods)
