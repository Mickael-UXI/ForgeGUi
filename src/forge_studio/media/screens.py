"""Ready screens for games: a good start that a person or an agent changes part by part."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

Parts = list[dict[str, Any]]


class _Maker:
    def __init__(self, portuguese: bool, wide: bool) -> None:
        self.parts: Parts = []
        self.portuguese = portuguese
        self.wide = wide  # wider than high

    def say(self, english: str, portuguese: str) -> str:
        return portuguese if self.portuguese else english

    def add(self, kind: str, id: str, inside: str | None = None, **more: Any) -> str:
        self.parts.append(
            {"kind": kind, "id": id, **({"inside": inside} if inside else {}), **more}
        )
        return id

    def window(self, title: str, width: float, height: float | str = "fit", **more: Any) -> str:
        self.add(
            "window",
            "window",
            text=title,
            width=width if self.wide else "fill",
            height=height,
            **more,
        )
        return "window"


def _main_menu(m: _Maker) -> None:
    m.add(
        "column",
        "menu",
        place="left" if m.wide else "bottom",
        width=290 if m.wide else "fill",
        gap=12,
        align="stretch",
    )
    m.add("title", "name", "menu", text=m.say("Pet Legends", "Pets Lendários"), size=46)
    m.add(
        "text",
        "season",
        "menu",
        text=m.say("Season 3: the haunted river", "Temporada 3: o rio assombrado"),
    )
    m.add("space", "air", "menu", height=6)
    m.add("button", "play", "menu", text=m.say("Play", "Jogar"), icon="play", height=62, size=24)
    m.add(
        "button",
        "collection",
        "menu",
        text=m.say("Collection", "Coleção"),
        icon="paw",
        color="secondary",
        height=52,
    )
    m.add(
        "button",
        "shop",
        "menu",
        text=m.say("Shop", "Loja"),
        icon="cart",
        color="secondary",
        height=52,
        badge="1",
    )
    m.add("row", "corner", place="top_right")
    m.add("button", "settings", "corner", icon="settings", color="secondary", width=48, height=52)
    m.add(
        "button", "news", "corner", icon="bell", color="secondary", width=48, height=52, badge="3"
    )


def _hud(m: _Maker) -> None:
    m.add("column", "health", place="top_left", gap=8)
    m.add("row", "life_row", "health", gap=6)
    m.add("icon", "life_icon", "life_row", icon="heart", color="danger", size=28)
    m.add("bar", "life", "life_row", value=0.72, color="danger", text="72 / 100", width=170)
    m.add("row", "energy_row", "health", gap=6)
    m.add("icon", "energy_icon", "energy_row", icon="bolt", color="accent", size=28)
    m.add("bar", "energy", "energy_row", value=0.45, color="accent", width=130, height=22)
    m.add("card", "money", place="top" if m.wide else "top_right", padding=8)
    m.add("row", "money_row", "money", gap=8)
    m.add("icon", "coin", "money_row", icon="coin", size=28, color="primary")
    m.add("text", "coins", "money_row", text="12.480", size=20)
    m.add("column", "side", place="right", y=-34 if m.wide else -60, gap=10)
    m.add("button", "bag", "side", icon="bag", color="secondary", width=52, height=56, badge="2")
    m.add("button", "map", "side", icon="map", color="secondary", width=52, height=56)
    m.add("card", "goal", place="left", y=-20 if m.wide else -120, width=190, padding=10)
    m.add(
        "text",
        "goal_name",
        "goal",
        text=m.say("Hatch 3 river eggs", "Choque 3 ovos do rio"),
        size=15,
        width="fill",
    )
    m.add("bar", "goal_bar", "goal", value=0.66, text="2 / 3", width="fill", height=22)
    m.add("row", "hotbar", place="bottom", gap=8)
    for i, (icon, count) in enumerate(
        (("sword", ""), ("potion", "5"), ("egg", "1"), ("shield", ""))
    ):
        m.add(
            "slot",
            f"hot_{i + 1}",
            "hotbar",
            icon=icon,
            text=count,
            width=58,
            state="selected" if i == 0 else "normal",
        )


def _inventory(m: _Maker) -> None:
    m.window(m.say("Inventory", "Inventário"), 640, "fit" if m.wide else 720)
    if m.wide:
        m.add("row", "body", "window", width="fill", gap=16, align="stretch")
    else:
        m.add("column", "body", "window", width="fill", height="fill", gap=14, align="stretch")
    m.add("column", "left", "body", width="fill", gap=10, align="stretch")
    m.add(
        "tabs",
        "tabs",
        "left",
        items=[m.say("Pets", "Pets"), m.say("Eggs", "Ovos"), m.say("Items", "Itens")],
        value=0,
    )
    m.add("grid", "slots", "left", columns=5, gap=8)
    icons = ("paw", "paw", "leaf", "fire", "paw", "skull", "paw", "egg", "", "")
    for i, icon in enumerate(icons if m.wide else (*icons, *[""] * 5)):
        m.add(
            "slot",
            f"slot_{i + 1}",
            "slots",
            **({"icon": icon} if icon else {}),
            text=m.say("Lv ", "Nv ") + str(3 + i * 2) if icon else "",
            state="selected" if i == 2 else "normal",
        )
    m.add("card", "detail", "body", width=190 if m.wide else "fill", align="center", gap=8)
    m.add("picture", "portrait", "detail", icon="leaf", width=84, height=76)
    m.add("title", "pet", "detail", text="Curupira", size=20)
    m.add(
        "text",
        "makes",
        "detail",
        text=m.say("Makes 40 coins a second", "Rende 40 moedas por segundo"),
        size=14,
        width="fill",
        align="center",
    )
    m.add("button", "equip", "detail", text=m.say("Equip", "Equipar"), width="fill", height=48)


def _shop(m: _Maker) -> None:
    m.window(m.say("Shop", "Loja"), 660)
    m.add("row", "wares", "window", width="fill", gap=12, align="stretch") if m.wide else m.add(
        "grid", "wares", "window", width="fill", columns=2, gap=12
    )
    wares = (
        ("egg", m.say("Forest egg", "Ovo da mata"), "100", "primary"),
        ("egg", m.say("River egg", "Ovo do rio"), "2.500", "accent"),
        ("potion", m.say("Luck, 30 min", "Sorte, 30 min"), "800", "good"),
        ("gift", m.say("Daily gift", "Presente do dia"), m.say("Free", "Grátis"), "danger"),
    )
    for i, (icon, name, price, color) in enumerate(wares, 1):
        m.add(
            "card",
            f"ware_{i}",
            "wares",
            width="fill",
            align="center",
            gap=8,
            badge=m.say("new", "novo") if i == 2 else "",
        )
        m.add("icon", f"ware_{i}_icon", f"ware_{i}", icon=icon, size=64, color=color)
        m.add(
            "text", f"ware_{i}_name", f"ware_{i}", text=name, size=15, width="fill", align="center"
        )
        m.add(
            "button",
            f"buy_{i}",
            f"ware_{i}",
            text=price,
            width="fill",
            height=48,
            color="good" if i < 4 else "primary",
            **({"icon": "coin"} if i < 4 else {}),
        )
    m.add("row", "purse", "window", width="fill", justify="between")
    m.add(
        "text",
        "purse_note",
        "purse",
        text=m.say(
            "Prices are in coins you earn by playing", "Os preços são em moedas ganhas jogando"
        ),
        size=14,
    )
    m.add("row", "purse_right", "purse", gap=6)
    m.add("icon", "purse_icon", "purse_right", icon="coin", size=24, color="primary")
    m.add("text", "purse_coins", "purse_right", text="12.480", size=18)


def _settings(m: _Maker) -> None:
    m.window(m.say("Settings", "Configurações"), 460)
    rows = (
        ("music", m.say("Music", "Música"), "music", 1), ("sound", m.say("Sounds", "Sons"), "sound_on", 1),
        ("shake", m.say("Camera shake", "Tremor da câmera"), "camera", 0), ("alerts", m.say("Event alerts", "Avisos de eventos"), "bell", 1),
    )  # fmt: skip
    for key, name, icon, on in rows:
        m.add("row", f"{key}_row", "window", width="fill", justify="between", height=46)
        m.add("row", f"{key}_left", f"{key}_row", gap=8)
        m.add("icon", f"{key}_icon", f"{key}_left", icon=icon, size=26)
        m.add("text", f"{key}_name", f"{key}_left", text=name, size=17)
        m.add("toggle", key, f"{key}_row", value=on)
    m.add("button", "done", "window", text=m.say("Done", "Pronto"), width="fill")


def _quests(m: _Maker) -> None:
    m.window(m.say("Quests", "Missões"), 600)
    quests = (
        (m.say("Hatch 5 eggs", "Choque 5 ovos"), 1.0, "5 / 5", "egg"),
        (m.say("Win 3 races", "Vença 3 corridas"), 0.66, "2 / 3", "trophy"),
        (m.say("Trade with a friend", "Troque com um amigo"), 0.0, "0 / 1", "friends"),
    )  # fmt: skip
    for i, (name, part, count, icon) in enumerate(quests, 1):
        m.add("card", f"quest_{i}", "window", width="fill", padding=10)
        m.add("row", f"quest_{i}_row", f"quest_{i}", width="fill", gap=12)
        m.add("icon", f"quest_{i}_icon", f"quest_{i}_row", icon=icon, size=34)
        m.add("column", f"quest_{i}_text", f"quest_{i}_row", width="fill", gap=5, align="stretch")
        m.add("text", f"quest_{i}_name", f"quest_{i}_text", text=name, size=17)
        m.add("bar", f"quest_{i}_bar", f"quest_{i}_text", value=part, text=count, height=20)
        m.add(
            "button",
            f"claim_{i}",
            f"quest_{i}_row",
            text=m.say("Claim", "Pegar"),
            width=116,
            height=48,
            color="good" if part >= 1 else "secondary",
            state="normal" if part >= 1 else "disabled",
        )


def _leaderboard(m: _Maker) -> None:
    m.window(m.say("Best of the week", "Melhores da semana"), 520)
    people = (
        ("Bia", "98.200", "primary"),
        ("Rafa", "91.450", ""),
        ("Duda", "88.010", ""),
        (m.say("You", "Você"), "42.300", "accent"),
    )
    for i, (name, points, color) in enumerate(people, 1):
        m.add(
            "card",
            f"place_{i}",
            "window",
            width="fill",
            padding=8,
            state="selected" if i == 4 else "normal",
        )
        m.add("row", f"place_{i}_row", f"place_{i}", width="fill", gap=12, justify="between")
        m.add("row", f"place_{i}_who", f"place_{i}_row", gap=12)
        m.add(
            "title",
            f"place_{i}_number",
            f"place_{i}_who",
            text=str(i if i < 4 else 128),
            size=20,
            width=46,
        )
        m.add(
            "icon",
            f"place_{i}_icon",
            f"place_{i}_who",
            icon="crown" if i == 1 else "person",
            size=26,
            **({"color": color} if color else {}),
        )
        m.add("text", f"place_{i}_name", f"place_{i}_who", text=name, size=18)
        m.add("text", f"place_{i}_points", f"place_{i}_row", text=points, size=18)


def _reward(m: _Maker) -> None:
    m.window(m.say("You got a new pet!", "Você ganhou um pet!"), 430)
    m.add("column", "middle", "window", width="fill", align="center", gap=10)
    m.add("picture", "prize", "middle", icon="paw", width=130, height=96 if m.wide else 130)
    m.add("title", "prize_name", "middle", text=m.say("Golden Saci", "Saci Dourado"), size=28)
    m.add("row", "facts", "middle", gap=8)
    m.add("badge", "rarity", "facts", text=m.say("Legendary", "Lendário"), color="accent")
    m.add(
        "text",
        "rate",
        "facts",
        text=m.say("+200 coins a second", "+200 moedas por segundo"),
        size=16,
    )
    m.add("row", "choices", "middle", gap=12, width="fill")
    m.add(
        "button",
        "again",
        "choices",
        text=m.say("Hatch again", "Mais um ovo") if m.wide else m.say("Again", "Mais um"),
        color="secondary",
        width="fill",
    )
    m.add("button", "equip", "choices", text=m.say("Equip", "Equipar"), width="fill")


def _dialog(m: _Maker) -> None:
    m.add("card", "speech", place="bottom", width=640 if m.wide else "fill", padding=16)
    m.add("row", "speech_row", "speech", width="fill", gap=14, align="start") if m.wide else m.add(
        "column", "speech_row", "speech", width="fill", gap=14
    )
    m.add("picture", "face", "speech_row", icon="person", width=92, height=92)
    m.add("column", "words", "speech_row", width="fill", gap=8, align="stretch")
    m.add("title", "speaker", "words", text=m.say("Old fisherman", "Velho pescador"), size=20)
    m.add("text", "line", "words", text=m.say("The river sings at night. If you hear it, do not answer. Will you help me find my boat?", "O rio canta de noite. Se ouvir, não responda. Você me ajuda a achar o meu barco?"), size=17, width="fill")  # fmt: skip
    m.add("row", "answers", "words", gap=10, width=380 if m.wide else "fill")
    m.add("button", "yes", "answers", text=m.say("I will help", "Eu ajudo"), width="fill")
    m.add(
        "button",
        "no",
        "answers",
        text=m.say("Not now", "Agora não"),
        color="secondary",
        width="fill",
    )


def _loading(m: _Maker) -> None:
    m.add("column", "middle", place="center", align="center", gap=10)
    m.add("icon", "mark", "middle", icon="paw", size=84, color="primary")
    m.add(
        "title",
        "name",
        "middle",
        text=m.say("Pet Legends", "Pets Lendários"),
        size=42 if m.wide else 38,
    )
    m.add("column", "low", place="bottom", align="center", gap=10, width=600 if m.wide else "fill")
    m.add(
        "text",
        "tip",
        "low",
        text=m.say(
            "Tip: pets of the same region work better together",
            "Dica: pets da mesma região rendem mais juntos",
        ),
        size=16,
        width="fill",
        align="center",
    )
    m.add("bar", "progress", "low", value=0.64, text="64%", width=340, height=26)


TEMPLATES: dict[str, Callable[[_Maker], None]] = {
    "main_menu": _main_menu, "hud": _hud, "inventory": _inventory, "shop": _shop, "settings": _settings,
    "quests": _quests, "leaderboard": _leaderboard, "reward": _reward, "dialog": _dialog, "loading": _loading,
}  # fmt: skip


def template(name: str, *, portuguese: bool, wide: bool) -> Parts:
    maker = _Maker(portuguese, wide)
    TEMPLATES[name](maker)
    return maker.parts
