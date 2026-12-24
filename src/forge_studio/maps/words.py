"""What the signs of a map say."""

from __future__ import annotations

WORDS = {
    "en": {"shop": "SHOP", "sell": "SELL", "rebirth": "REBIRTH", "richest": "RICHEST", "rarest": "RAREST",
           "steal": "STEAL THEM ALL"},
    "pt": {"shop": "LOJA", "sell": "VENDER", "rebirth": "RENASCER", "richest": "MAIS RICOS", "rarest": "MAIS RAROS",
           "steal": "ROUBE TODOS"},
}  # fmt: skip


def words(language: str) -> dict[str, str]:
    return WORDS.get(language, WORDS["en"])
