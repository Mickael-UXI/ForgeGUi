"""Ready-made roles for characters, and the colours of the animals.

A role only fills in what the request leaves open, so every part of it can be changed.
"""

from __future__ import annotations

from typing import Any

COLORS = {
    "skin": "#D99A73", "top": "#3366B2", "bottom": "#33384D", "shoes": "#592E1A", "hair": "#381F12",
    "eyes": "#3B5B8C", "accent": "#C8372D", "metal": "#9AA3AF", "horns": "#D9CBA3",
}  # fmt: skip


def _role(colors: dict[str, str], **parts: Any) -> dict[str, Any]:
    return {**parts, "colors": colors}


ROLES: dict[str, dict[str, Any]] = {
    "hero": _role(
        {"top": "#2F6FD0", "bottom": "#2B3044", "accent": "#D8342B", "hair": "#4A2A16"},
        eyes="anime", brows="flat", hair="spiky", outfit="tunic", boots=True, back="cape", right_hand="sword", emblem=True),
    "knight": _role(
        {"top": "#3A4152", "bottom": "#2C313E", "accent": "#B3202C", "metal": "#B9C1CC"},
        eyes="round", headwear="knight", outfit="armor", boots=True, right_hand="sword", left_hand="shield"),
    "wizard": _role(
        {"top": "#4B2E83", "bottom": "#2E1F54", "accent": "#7C5CFF", "metal": "#E2B53C", "hair": "#D9D6CF"},
        eyes="round", brows="thick", beard="long", nose="big", hair="long", headwear="wizard", outfit="robe", right_hand="staff"),
    "archer": _role(
        {"top": "#3F7A3A", "bottom": "#5A4630", "accent": "#C79A3B", "hair": "#C98A3A"},
        eyes="anime", ears="elf", hair="ponytail", headwear="hood", outfit="tunic", boots=True, back="cape", right_hand="dagger"),
    "pirate": _role(
        {"top": "#E8E2D2", "bottom": "#2A2E45", "accent": "#A3262A", "hair": "#2A1810"},
        eyes="round", brows="thick", beard="full", marks=["scar"], headwear="pirate", outfit="jacket", boots=True, right_hand="sword"),
    "ninja": _role(
        {"top": "#1B1E2B", "bottom": "#1B1E2B", "accent": "#C62E3A", "hair": "#15161F", "shoes": "#101119"},
        eyes="anime", brows="angry", mouth="none", nose="none", hair="spiky", headwear="headband", outfit="jumpsuit", right_hand="katana"),
    "viking": _role(
        {"top": "#6B4A2F", "bottom": "#4A3A2C", "accent": "#8C3B1F", "hair": "#C4672A"},
        eyes="round", brows="thick", beard="long", hair="braids", nose="big", headwear="viking", outfit="tunic", boots=True, back="cape", right_hand="axe", left_hand="shield", build=0.9),
    "villager": _role(
        {"top": "#B9834A", "bottom": "#5B4632", "accent": "#7A8C3C"}, hair="curly", nose="big", marks=["blush"], outfit="tunic"),
    "farmer": _role(
        {"top": "#C8452E", "bottom": "#3F5F96", "accent": "#C8452E", "hair": "#B5702B"},
        marks=["freckles", "blush"], headwear="straw", outfit="overalls", boots=True, right_hand="pickaxe"),
    "miner": _role(
        {"top": "#C9862B", "bottom": "#3B4660", "accent": "#C9862B"},
        eyes="round", beard="full", headwear="hard_hat", outfit="overalls", boots=True, right_hand="pickaxe", left_hand="lantern"),
    "chef": _role(
        {"top": "#F1EEE8", "bottom": "#3A3F4F", "accent": "#C8372D"},
        eyes="happy", beard="moustache", nose="big", marks=["blush"], headwear="chef", outfit="suit", build=0.85),
    "princess": _role(
        {"top": "#E58AB6", "bottom": "#E58AB6", "accent": "#F6D9E6", "hair": "#E2B04A", "eyes": "#4E8FBF", "shoes": "#D36A9C"},
        eyes="anime", hair="long", marks=["blush"], headwear="crown", outfit="dress", build=0.3),
    "king": _role(
        {"top": "#8B1E2D", "bottom": "#5B1320", "accent": "#C9A23A", "hair": "#8E8A85"},
        eyes="round", brows="thick", beard="full", headwear="crown", outfit="robe", back="cape", right_hand="staff", build=0.75),
    "astronaut": _role(
        {"top": "#E9ECF1", "bottom": "#E9ECF1", "accent": "#2E7BE8", "metal": "#5B6472", "shoes": "#5B6472"},
        headwear="helmet", outfit="jumpsuit", back="jetpack", boots=True, hair="none"),
    "robot": _role(
        {"skin": "#A9B2BF", "top": "#5E6B7D", "bottom": "#444E5E", "shoes": "#2F3743", "eyes": "#35E0FF", "accent": "#35E0FF", "metal": "#8892A1"},
        style="blocky", eyes="visor", nose="none", mouth="none", hair="none", ears="none", headwear="headphones", outfit="armor", boots=True),
    "office_worker": _role(
        {"top": "#2C3550", "bottom": "#2C3550", "accent": "#B4232E", "shoes": "#17181F"}, brows="flat", outfit="suit", left_hand="book"),
    "student": _role(
        {"top": "#E9B44C", "bottom": "#35507A", "accent": "#C8472F", "shoes": "#EDEDED"},
        eyes="round", hair="bob", marks=["blush"], outfit="hoodie", back="backpack", build=0.3, head_scale=1.5),
    "gamer": _role(
        {"top": "#7A3FF2", "bottom": "#20232F", "accent": "#26E0A3", "shoes": "#EDEDED"},
        eyes="sleepy", hair="curly", headwear="headphones", outfit="hoodie"),
    "zombie": _role(
        {"skin": "#7FA35A", "top": "#6B5A4A", "bottom": "#3C4152", "hair": "#2A2D22", "eyes": "#F2D64B"},
        eyes="round", brows="worried", mouth="open", marks=["stitches", "scar"], outfit="jacket"),
    "vampire": _role(
        {"skin": "#E6D8DC", "top": "#1C1A22", "bottom": "#1C1A22", "accent": "#A3122A", "hair": "#17131C", "eyes": "#D01F33"},
        eyes="round", brows="angry", mouth="fangs", ears="elf", hair="short", outfit="suit", back="cape"),
    "witch": _role(
        {"skin": "#9CBF6B", "top": "#3A2A55", "bottom": "#2B2040", "accent": "#8F4FD0", "hair": "#D9652B", "eyes": "#F0C93A"},
        eyes="round", nose="big", mouth="grin", hair="long", headwear="witch", outfit="dress", right_hand="wand"),
    "demon": _role(
        {"skin": "#B9302C", "top": "#2A1F26", "bottom": "#2A1F26", "accent": "#5B1220", "hair": "#1A1216", "eyes": "#FFD23F", "horns": "#2C2228"},
        eyes="glow", brows="angry", mouth="fangs", ears="elf", horns="curved", hair="none", outfit="bare", back="bat_wings", tail="devil", build=0.9),
    "angel": _role(
        {"top": "#F4F1E8", "bottom": "#F4F1E8", "accent": "#E8C25A", "hair": "#E9CD7A", "eyes": "#5AA0D8", "shoes": "#D9B45A"},
        eyes="anime", hair="curly", headwear="halo", outfit="robe", back="feather_wings"),
    "elf": _role(
        {"skin": "#F0C9A4", "top": "#5C9A6B", "bottom": "#6B5236", "accent": "#D8B24A", "hair": "#E8D9A0", "eyes": "#4FA36B"},
        eyes="anime", ears="elf", hair="long", outfit="tunic", boots=True, right_hand="spear", build=0.25),
    "orc": _role(
        {"skin": "#6E9A45", "top": "#5A4630", "bottom": "#4A3825", "hair": "#1E1A17", "eyes": "#D9402B"},
        eyes="round", brows="angry", mouth="fangs", ears="elf", nose="big", hair="mohawk", outfit="bare", boots=True, marks=["war_paint"], right_hand="hammer", build=1.0, head_scale=1.1),
    "alien": _role(
        {"skin": "#79D06B", "top": "#C9CED8", "bottom": "#C9CED8", "accent": "#7A3FF2", "eyes": "#101018"},
        eyes="glow", nose="none", mouth="line", hair="none", ears="none", outfit="jumpsuit", head_scale=1.9, build=0.1),
    "cat_person": _role(
        {"skin": "#F2B66B", "top": "#3E7C8A", "bottom": "#33384D", "hair": "#E08A2E", "accent": "#FBE6C6", "eyes": "#4FB06A"},
        eyes="round", nose="snout", ears="pointy", hair="none", outfit="hoodie", tail="cat"),
    "fox_person": _role(
        {"skin": "#E07B2E", "top": "#2F5D50", "bottom": "#4A3A2C", "hair": "#E07B2E", "accent": "#FBEFDF", "eyes": "#D9A326"},
        eyes="round", nose="snout", ears="pointy", hair="none", outfit="tunic", boots=True, tail="fox"),
    "bunny_person": _role(
        {"skin": "#F3E7DE", "top": "#E88BA8", "bottom": "#6C7FB5", "hair": "#F3E7DE", "accent": "#FFFFFF", "eyes": "#8A4B6B"},
        eyes="anime", nose="snout", ears="long", hair="none", outfit="overalls", tail="bunny", head_scale=1.6),
    "lizard_person": _role(
        {"skin": "#4FA06A", "top": "#7A5A34", "bottom": "#5B4632", "hair": "#4FA06A", "accent": "#CFE08A", "eyes": "#F2B52B"},
        eyes="round", nose="snout", ears="none", hair="none", outfit="tunic", tail="lizard", right_hand="spear"),
}  # fmt: skip


def _coat(skin: str, top: str, bottom: str, shoes: str, hair: str, eyes: str | None = None) -> dict[str, str]:  # fmt: skip
    coat = {"skin": skin, "top": top, "bottom": bottom, "shoes": shoes, "hair": hair}
    return {**coat, "eyes": eyes} if eyes else coat


# skin is the muzzle and the belly, top the fur, bottom the lower legs and ears, shoes the paws, hair the mane.
COATS: dict[str, dict[str, str]] = {
    "dog": _coat("#E6CCA6", "#BF6629", "#733314", "#331F14", "#E6D9B3"),
    "cat": _coat("#F4E6D4", "#8D8F98", "#6A6C76", "#F4E6D4", "#6A6C76", "#8FCB4F"),
    "fox": _coat("#F8EBDD", "#D9662B", "#3A2620", "#2A1B17", "#D9662B", "#D9A326"),
    "wolf": _coat("#D9DCE2", "#6D7480", "#4B515C", "#33373F", "#4B515C", "#E8B93A"),
    "bear": _coat("#B98A5E", "#6B432A", "#53331F", "#3A2416", "#53331F"),
    "lion": _coat("#F2DDB4", "#D9A04E", "#C08A3E", "#B07C36", "#7A3F1D", "#B5762A"),
    "horse": _coat("#4A2F22", "#8A5230", "#5A3520", "#2A1C16", "#2B1A14"),
    "cow": _coat("#E8B7A6", "#F1EDE6", "#33292A", "#2B2323", "#33292A"),
    "pig": _coat("#F0A6A0", "#F2B5AC", "#E5948C", "#8A5A55", "#E5948C"),
    "rabbit": _coat("#FFFFFF", "#CDB9A3", "#B7A089", "#F4ECE2", "#B7A089"),
    "deer": _coat("#F0DFC6", "#A8683A", "#8A5430", "#2C1D16", "#8A5430"),
    "dragon": _coat("#E8D08A", "#3E8E57", "#24613F", "#1D4A33", "#24613F", "#F2B52B"),
}  # fmt: skip
ANIMAL_HORNS = {"cow": "small", "deer": "antlers", "dragon": "curved"}
ANIMAL_HORN_COLORS = {"cow": "#E9DFC8", "deer": "#8A6A48", "dragon": "#EFE3BF"}
