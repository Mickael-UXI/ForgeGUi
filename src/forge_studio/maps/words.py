"""What the signs of a map say."""

from __future__ import annotations

WORDS = {
    "en": {
        "shop": "SHOP", "sell": "SELL", "rebirth": "REBIRTH", "richest": "RICHEST", "rarest": "RAREST",
        "steal": "STEAL THEM ALL", "simulator": "PET WORLDS", "zone": "ZONE", "egg": "EGG",
        "tycoon": "MEGA TYCOON", "factory": "FACTORY",
        "obby": "SKY TOWER", "goal": "FINISH", "fastest": "FASTEST", "wins": "MOST WINS",
        "arena": "BATTLE ARENA", "red": "RED", "blue": "BLUE", "fighters": "BEST FIGHTERS",
        "dragon": "DRAGON LAND", "meadow": "MEADOW", "jungle": "JUNGLE", "candy": "CANDY LAND",
        "snow": "ICE LAND", "desert": "DESERT", "haunted": "HAUNTED WOOD", "neon": "NEON CITY",
        "lane": "SPEED RUN", "blossom": "BLOSSOM", "jade": "JADE", "canyon": "CANYON",
    },
    "pt": {
        "shop": "LOJA", "sell": "VENDER", "rebirth": "RENASCER", "richest": "MAIS RICOS", "rarest": "MAIS RAROS",
        "steal": "ROUBE TODOS", "simulator": "MUNDO DOS PETS", "zone": "ZONA", "egg": "OVO",
        "tycoon": "MEGA TYCOON", "factory": "FÁBRICA",
        "obby": "TORRE DO CÉU", "goal": "CHEGADA", "fastest": "MAIS RÁPIDOS", "wins": "MAIS VITÓRIAS",
        "arena": "ARENA DE BATALHA", "red": "VERMELHO", "blue": "AZUL", "fighters": "OS MAIS FORTES",
        "dragon": "DRAGÕES", "meadow": "CAMPINA", "jungle": "SELVA", "candy": "TERRA DOS DOCES",
        "snow": "TERRA DO GELO", "desert": "DESERTO", "haunted": "BOSQUE SOMBRIO", "neon": "CIDADE NEON",
        "lane": "CORRIDA", "blossom": "FLORADA", "jade": "JADE", "canyon": "CÂNION",
    },
}  # fmt: skip


def words(language: str) -> dict[str, str]:
    return WORDS.get(language, WORDS["en"])
