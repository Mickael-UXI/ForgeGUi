"""Whole game sounds: several voices on top of each other, in a room, in as many takes as wanted.

What makes an effect sound finished is mostly this: something short and bright at the start, a
body in the middle, something low for the weight, and a tail.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np

from forge_studio.media import audio
from forge_studio.media.audio import RATE, Samples
from forge_studio.media.synth import Recipe, varied, voice


@dataclass(frozen=True)
class Layer:
    recipe: Recipe
    at: float = 0.0  # seconds after the start
    volume: float = 1.0
    pan: float = 0.0


@dataclass(frozen=True)
class Sound:
    layers: tuple[Layer, ...]
    group: str
    space: str = "dry"
    amount: float = 0.0
    volume: float = 0.8

    @property
    def loop(self) -> bool:
        return self.layers[0].recipe.loop


# Buttons are heard a thousand times, explosions seldom: so the presets are not equally loud.
_LOUD = {"interface": 0.45, "movement": 0.6, "machine": 0.6}


def _one(group: str, space: str = "dry", amount: float = 0.0, **recipe: object) -> Sound:
    layer = Layer(Recipe(**recipe))  # type: ignore[arg-type]
    return Sound((layer,), group, space, amount, _LOUD.get(group, 0.8))


def _many(
    group: str, *layers: tuple[Recipe, float, float], space: str = "dry", amount: float = 0.0
) -> Sound:
    return Sound(
        tuple(Layer(r, at, volume) for r, at, volume in layers),
        group,
        space,
        amount,
        _LOUD.get(group, 0.8),
    )


R = Recipe
# Short pieces that many effects share.
_TICK = R("noise", 9000, attack=0.0005, hold=0.002, release=0.018, highpass=3000)
_THUMP = R("sine", 120, slide=-20, attack=0.001, hold=0.03, release=0.16)
_BOOM = R("sine", 82, slide=-17, attack=0.002, hold=0.10, release=0.75, drive=0.18)


def _debris(
    count: int, start: float, spread: float, *, pitch: float, volume: float, seed: int
) -> list[tuple[Recipe, float, float]]:
    rng = audio.generator(seed)
    return [
        (R("noise", float(pitch * rng.uniform(0.6, 1.7)), attack=0.001, hold=0.004,
           release=float(rng.uniform(0.02, 0.07)), highpass=600, lowpass=7000, seed=seed + k),
         start + float(spread * rng.random() ** 1.5), volume * float(rng.uniform(0.3, 1)))
        for k in range(count)
    ]  # fmt: skip


SOUNDS: dict[str, Sound] = {
    # --- buttons and messages ---
    "click": _many("interface", (R("triangle", 1400, slide=-8, attack=0.001, hold=0.008, release=0.03), 0, 1),
                   (_TICK, 0, 0.25)),
    "hover": _one("interface", wave="sine", pitch=1250, slide=2, attack=0.004, hold=0.008, release=0.045),
    "blip": _one("interface", wave="square", pitch=620, hold=0.035, release=0.05, duty=0.25, lowpass=7000),
    "confirm": _many("interface", (R("fm", 660, notes=((0.07, 7),), hold=0.10, release=0.24, fm_ratio=2, fm_depth=1.4), 0, 1),
                     (_TICK, 0, 0.2), space="room", amount=0.12),
    "cancel": _one("interface", wave="fm", pitch=520, notes=((0.07, -5),), hold=0.09, release=0.16, fm_ratio=1, fm_depth=1.6),
    "error": _many("interface", (R("square", 196, notes=((0.11, -1),), hold=0.20, release=0.08, lowpass=1900, duty=0.4), 0, 1),
                   (R("square", 207, notes=((0.11, -1),), hold=0.20, release=0.08, lowpass=1900, duty=0.4), 0, 0.7)),
    "notification": _many("interface", (R("fm", 1046, hold=0.05, release=0.55, fm_ratio=3.5, fm_depth=1.2), 0, 1),
                          (R("fm", 1568, hold=0.05, release=0.75, fm_ratio=3.5, fm_depth=1.0), 0.12, 0.9), space="studio", amount=0.22),
    "open_menu": _many("interface", (R("pink", 900, attack=0.05, hold=0.03, release=0.12, lowpass=900, lowpass_end=5200, highpass=300), 0, 0.6),
                       (R("sine", 440, slide=12, attack=0.02, hold=0.05, release=0.10), 0.02, 0.6)),
    "close_menu": _many("interface", (R("pink", 900, attack=0.02, hold=0.03, release=0.13, lowpass=5200, lowpass_end=700, highpass=300), 0, 0.6),
                        (R("sine", 760, slide=-12, attack=0.01, hold=0.04, release=0.10), 0, 0.6)),
    "tick": _many("interface", (R("metal", 1900, attack=0.0005, hold=0.004, release=0.06), 0, 0.8), (_TICK, 0, 0.6)),
    # --- rewards ---
    "coin": _many("reward", (R("square", 988, notes=((0.07, 5),), hold=0.10, release=0.26, punch=0.4, lowpass=9000), 0, 0.55),
                  (R("metal", 2637, hold=0.02, release=0.5), 0.07, 0.6)),
    "gem": _many("reward", *((R("fm", 1318 * 2 ** (s / 12), hold=0.02, release=0.6, fm_ratio=3, fm_depth=1), 0.055 * k, 1 - k * 0.12)
                             for k, s in enumerate((0, 4, 7, 12))), space="studio", amount=0.3),
    "powerup": _many("reward", (R("square", 330, notes=((0.08, 4), (0.16, 7), (0.24, 12), (0.32, 16)), hold=0.36, release=0.28,
                                  duty=0.3, vibrato=0.25, lowpass=7000), 0, 0.8),
                     (R("sawtooth", 165, slide=24, attack=0.05, hold=0.30, release=0.25, unison=5, detune=0.3, lowpass=700, lowpass_end=7000), 0, 0.5),
                     space="room", amount=0.15),
    "level_up": _many("reward", *((R("sawtooth", 523 * 2 ** (s / 12), hold=0.10 if k < 4 else 0.35, release=0.18 if k < 4 else 0.8, unison=3, detune=0.15,
                                     lowpass=5200, attack=0.004), 0.10 * k, 0.8) for k, s in enumerate((0, 4, 7, 12, 16))),
                      (R("metal", 2093, hold=0.05, release=1.4), 0.4, 0.45),
                      (R("pink", 4000, attack=0.35, hold=0.02, release=0.7, highpass=4500), 0.05, 0.25), space="hall", amount=0.28),
    "purchase": _many("reward", (R("metal", 1760, hold=0.01, release=0.5), 0, 0.7), (R("metal", 2349, hold=0.01, release=0.8), 0.09, 0.9),
                      (R("noise", 6000, hold=0.01, release=0.08, highpass=2500), 0, 0.35), space="room", amount=0.15),
    "chest_open": _many("reward", (R("sawtooth", 68, slide=8, attack=0.04, hold=0.32, release=0.12, vibrato=1.8, vibrato_speed=17, noise=0.3, lowpass=1300), 0, 0.55),
                        (_THUMP, 0.42, 0.8),
                        *((R("fm", 784 * 2 ** (s / 12), hold=0.03, release=0.9, fm_ratio=3.5, fm_depth=0.9), 0.5 + 0.07 * k, 0.55)
                          for k, s in enumerate((0, 5, 7, 12))), space="hall", amount=0.25),
    "win": _many("reward", *((R("sawtooth", 392 * 2 ** (s / 12), attack=0.012, hold=h, release=0.25, unison=4, detune=0.14, lowpass=3400), at, 0.8)
                             for at, h, s in ((0, 0.10, 0), (0.16, 0.10, 0), (0.32, 0.10, 0), (0.48, 0.55, 5), (0.48, 0.55, 9), (0.48, 0.55, 12), (1.1, 0.7, 7), (1.1, 0.7, 11), (1.1, 0.9, 14))),
                 (_BOOM, 0.48, 0.5), space="hall", amount=0.3),
    "lose": _many("reward", *((R("triangle", 392 * 2 ** (s / 12), attack=0.02, hold=0.18, release=0.35 + 0.3 * (k == 3), vibrato=0.25, lowpass=3000), 0.24 * k, 1)
                              for k, s in enumerate((0, -1, -3, -8))), space="hall", amount=0.3),
    # --- moving ---
    "jump": _many("movement", (R("square", 220, slide=15, hold=0.08, release=0.16, duty=0.35, lowpass=5000), 0, 0.8),
                  (R("pink", 1000, attack=0.02, hold=0.02, release=0.12, highpass=700, lowpass=5000), 0, 0.35)),
    "land": _many("movement", (_THUMP, 0, 1), (R("brown", 200, attack=0.001, hold=0.02, release=0.13, lowpass=1500), 0, 0.8)),
    "dash": _many("movement", (R("pink", 900, attack=0.03, hold=0.03, release=0.24, lowpass=6500, lowpass_end=700, highpass=350, resonance=0.4), 0, 1),
                  (R("sine", 300, slide=-14, attack=0.005, hold=0.03, release=0.14), 0, 0.35)),
    "whoosh": _one("movement", wave="pink", pitch=900, attack=0.14, hold=0.05, release=0.26, lowpass=800, lowpass_end=4200, highpass=260, resonance=0.35),
    "footstep": _many("movement", (R("sine", 95, slide=-8, attack=0.001, hold=0.012, release=0.06), 0, 0.8),
                      (R("brown", 200, attack=0.002, hold=0.014, release=0.08, lowpass=1500), 0, 1), (R("noise", 3000, attack=0.001, hold=0.004, release=0.03, lowpass=4200, highpass=900), 0.018, 0.22)),
    "footstep_grass": _many("movement", (R("pink", 3000, attack=0.012, hold=0.03, release=0.09, highpass=1800, lowpass=8500), 0, 0.9),
                            (R("pink", 3000, attack=0.008, hold=0.01, release=0.07, highpass=2400), 0.06, 0.5), (_THUMP, 0, 0.18)),
    "footstep_wood": _many("movement", (R("metal", 185, attack=0.001, hold=0.008, release=0.10, lowpass=1500), 0, 1),
                           (R("sine", 130, slide=-6, attack=0.001, hold=0.01, release=0.07), 0, 0.8), (_TICK, 0, 0.15)),
    "footstep_metal": _many("movement", (R("metal", 420, attack=0.001, hold=0.01, release=0.24), 0, 0.8), (_TICK, 0, 0.4), (_THUMP, 0, 0.35), space="room", amount=0.2),
    "footstep_snow": _many("movement", *((R("noise", 5200 + k * 700, attack=0.003, hold=0.006, release=0.03, highpass=1500, lowpass=7500, seed=k + 3), k * 0.021, 0.9 - 0.12 * k) for k in range(5)),
                           (R("brown", 200, attack=0.01, hold=0.05, release=0.06, lowpass=700), 0, 0.5)),
    "splash": _many("movement", (R("pink", 2000, attack=0.004, hold=0.05, release=0.55, highpass=500, lowpass=8000, lowpass_end=1500), 0, 1),
                    *((R("sine", 500 + 170 * k, slide=16, attack=0.002, hold=0.012, release=0.05), 0.12 + 0.07 * k, 0.4) for k in range(5)), space="room", amount=0.15),
    # --- fighting ---
    "hit": _many("combat", (R("noise", 1400, slide=-18, attack=0.001, hold=0.015, release=0.10, punch=0.8, lowpass=6500, drive=0.2), 0, 0.8), (_THUMP, 0, 1)),
    "heavy_hit": _many("combat", (R("noise", 900, slide=-20, attack=0.001, hold=0.03, release=0.20, punch=1, lowpass=5200, drive=0.4), 0, 0.8),
                       (R("sine", 100, slide=-22, attack=0.001, hold=0.06, release=0.32, drive=0.25), 0, 1.1), (_TICK, 0, 0.5), space="room", amount=0.18),
    "critical": _many("combat", (R("noise", 1400, slide=-18, attack=0.001, hold=0.02, release=0.12, lowpass=7500, drive=0.3), 0, 0.8), (_THUMP, 0, 1),
                      (R("metal", 1244, attack=0.001, hold=0.02, release=0.7), 0.01, 0.55), (R("sawtooth", 700, slide=14, hold=0.05, release=0.16, lowpass=6500), 0.02, 0.3), space="room", amount=0.2),
    "hurt": _many("combat", (R("sawtooth", 360, slide=-14, hold=0.05, release=0.19, noise=0.2, lowpass=3200), 0, 0.8), (_THUMP, 0, 0.6)),
    "sword": _many("combat", (R("pink", 2400, attack=0.05, hold=0.02, release=0.18, lowpass=2600, lowpass_end=9500, highpass=1100, resonance=0.45), 0, 1),
                   (R("metal", 2300, attack=0.04, hold=0.02, release=0.32), 0.03, 0.18)),
    "sword_hit": _many("combat", (R("metal", 940, attack=0.0005, hold=0.02, release=0.75), 0, 0.8), (R("metal", 1370, attack=0.0005, hold=0.01, release=0.55, seed=4), 0, 0.5),
                       (R("noise", 5000, attack=0.0005, hold=0.008, release=0.06, highpass=2000), 0, 0.8), space="room", amount=0.2),
    "shield_block": _many("combat", (R("metal", 330, attack=0.0005, hold=0.02, release=0.40, lowpass=4200), 0, 1), (_THUMP, 0, 0.8), (_TICK, 0, 0.5), space="room", amount=0.18),
    "bow": _many("combat", (R("pluck", 150, attack=0.0005, hold=0.05, release=0.22), 0, 0.8), (R("pink", 3000, attack=0.015, hold=0.02, release=0.18, highpass=1500), 0.01, 0.6)),
    "arrow_hit": _many("combat", (R("metal", 210, attack=0.0005, hold=0.01, release=0.12, lowpass=2600), 0, 1), (_TICK, 0, 0.6),
                       (R("triangle", 92, attack=0.001, hold=0.02, release=0.30, tremolo=0.9, tremolo_speed=34), 0.01, 0.4)),
    "gunshot": _many("combat", (R("noise", 14000, attack=0.0003, hold=0.008, release=0.09, lowpass=15000, lowpass_end=1800, drive=0.6), 0, 1), (R("sine", 150, slide=-26, attack=0.0005, hold=0.02, release=0.15, drive=0.4), 0, 1),
                     (R("pink", 500, attack=0.005, hold=0.03, release=0.5, lowpass=2600, lowpass_end=500), 0.01, 0.5), space="outside", amount=0.3),
    "laser": _many("combat", (R("sawtooth", 1500, slide=-34, hold=0.05, release=0.17, lowpass=9000, punch=0.3), 0, 0.8), (R("fm", 2400, slide=-40, hold=0.03, release=0.14, fm_ratio=1.5, fm_depth=3), 0, 0.5)),
    "explosion": _many("combat", (R("noise", 5000, attack=0.0005, hold=0.02, release=0.16, lowpass=12000, lowpass_end=1500, drive=0.5), 0, 0.8), (_BOOM, 0, 1.2),
                       (R("brown", 200, attack=0.004, hold=0.16, release=1.3, lowpass=3600, lowpass_end=160, drive=0.4), 0, 1.1), *_debris(14, 0.18, 1.0, pitch=2600, volume=0.22, seed=7), space="outside", amount=0.3),
    # --- magic ---
    "magic": _many("magic", *((R("fm", 660 * 2 ** (s / 12), hold=0.04, release=0.7, fm_ratio=3, fm_depth=1.3, vibrato=0.1), 0.06 * k, 0.8) for k, s in enumerate((0, 7, 12, 19, 24))),
                   (R("pink", 5000, attack=0.18, hold=0.05, release=0.6, highpass=5000), 0, 0.3), space="hall", amount=0.4),
    "heal": _many("magic", *((R("triangle", 523 * 2 ** (s / 12), attack=0.03, hold=0.14, release=0.8, vibrato=0.08), 0.11 * k, 0.9) for k, s in enumerate((0, 4, 7, 12))),
                  (R("sine", 1046, attack=0.3, hold=0.2, release=0.7, unison=3, detune=0.2), 0.1, 0.25), space="hall", amount=0.4),
    "fire_spell": _many("magic", (R("brown", 200, attack=0.05, hold=0.16, release=0.6, lowpass=700, lowpass_end=3600, drive=0.35), 0, 1),
                        (R("pink", 900, attack=0.08, hold=0.05, release=0.45, lowpass=6000, lowpass_end=900, highpass=500), 0, 0.6), *_debris(12, 0.1, 0.6, pitch=5200, volume=0.18, seed=11), (_BOOM, 0.04, 0.5)),
    "ice_spell": _many("magic", *((R("metal", 1500 * 2 ** (s / 12), attack=0.001, hold=0.01, release=0.55, seed=k + 2), 0.035 * k, 0.55) for k, s in enumerate((0, 5, 2, 10, 7, 15))),
                       (R("pink", 7000, attack=0.02, hold=0.1, release=0.6, highpass=3800), 0, 0.5), space="hall", amount=0.35),
    "lightning_spell": _many("magic", *((R("noise", 12000, attack=0.0003, hold=0.012, release=0.05, drive=0.7, highpass=700, seed=k + 1), at, v) for k, (at, v) in enumerate(((0, 1), (0.035, 0.7), (0.09, 0.9), (0.16, 0.5)))),
                             (R("sawtooth", 58, attack=0.002, hold=0.12, release=0.35, noise=0.5, drive=0.6, lowpass=5200, tremolo=0.8, tremolo_speed=47), 0, 0.6), (_BOOM, 0.02, 0.7), space="outside", amount=0.3),
    "teleport": _many("magic", (R("sine", 180, slide=36, attack=0.02, hold=0.18, release=0.08, vibrato=0.8, vibrato_speed=22, unison=3, detune=0.5), 0, 0.8), (R("pink", 900, attack=0.2, hold=0.01, release=0.06, lowpass=1200, lowpass_end=9000), 0, 0.5),
                      (R("fm", 1900, slide=-26, hold=0.02, release=0.5, fm_ratio=1.41, fm_depth=4), 0.27, 0.6), space="hall", amount=0.35),
    "shield_up": _many("magic", (R("sawtooth", 110, slide=12, attack=0.06, hold=0.2, release=0.5, unison=5, detune=0.35, lowpass=500, lowpass_end=4200, resonance=0.4), 0, 0.9), (R("metal", 1174, attack=0.02, hold=0.02, release=0.9), 0.16, 0.3), space="hall", amount=0.25),
    # --- things in the world ---
    "drop": _one("world", "room", 0.25, wave="sine", pitch=420, slide=22, hold=0.02, release=0.09, echo=0.2, echo_time=0.09),
    "door": _many("world", (R("sawtooth", 74, slide=9, attack=0.05, hold=0.45, release=0.2, vibrato=1.6, vibrato_speed=13, noise=0.28, lowpass=1300), 0, 0.7), (R("metal", 150, attack=0.0005, hold=0.02, release=0.22, lowpass=1700), 0.68, 1), (_THUMP, 0.68, 0.9), space="room", amount=0.25),
    "gate": _many("world", (R("sawtooth", 41, slide=5, attack=0.1, hold=1.1, release=0.2, vibrato=2, vibrato_speed=8, noise=0.45, lowpass=900), 0, 0.8), *((R("metal", 260 + 35 * (k % 3), attack=0.001, hold=0.01, release=0.18, seed=k), 0.12 + 0.17 * k, 0.45) for k in range(7)),
                  (_BOOM, 1.35, 0.9), space="hall", amount=0.3),
    "lever": _many("world", (R("metal", 520, attack=0.001, hold=0.006, release=0.09, lowpass=4200), 0, 0.7), (R("metal", 300, attack=0.001, hold=0.01, release=0.18, lowpass=3200), 0.13, 1), (_THUMP, 0.13, 0.6), space="room", amount=0.15),
    "key": _many("world", *((R("metal", p, attack=0.0005, hold=0.004, release=0.22, seed=k + 1), at, v) for k, (at, p, v) in enumerate(((0, 2700, 0.8), (0.04, 3350, 0.6), (0.10, 2950, 0.9), (0.17, 3900, 0.5))))),
    "bell": _one("world", "hall", 0.3, wave="metal", pitch=440, attack=0.001, hold=0.1, release=3.2),
    "glass_break": _many("world", (R("noise", 9000, attack=0.0005, hold=0.01, release=0.10, highpass=2500), 0, 0.9), *((R("metal", 2100 + 610 * k, attack=0.0005, hold=0.004, release=0.20 + 0.04 * (k % 3), seed=k + 1), 0.02 + 0.045 * k, 0.6 - 0.04 * k) for k in range(9))),
    "wood_break": _many("world", (R("metal", 140, attack=0.0005, hold=0.02, release=0.16, lowpass=1800), 0, 1), (R("noise", 2600, attack=0.0005, hold=0.012, release=0.11, lowpass=5200, drive=0.4), 0, 0.8), *_debris(9, 0.05, 0.35, pitch=1400, volume=0.5, seed=21), (_THUMP, 0, 0.8)),
    "stone_break": _many("world", (R("brown", 200, attack=0.001, hold=0.05, release=0.3, lowpass=2400, drive=0.4), 0, 1), (_THUMP, 0, 1), *_debris(14, 0.04, 0.6, pitch=900, volume=0.6, seed=31), space="room", amount=0.12),
    "thunder": _many("world", (R("noise", 9000, attack=0.001, hold=0.03, release=0.25, lowpass=9000, lowpass_end=900, drive=0.5), 0, 0.6), (R("brown", 200, attack=0.05, hold=0.8, release=2.6, lowpass=900, lowpass_end=110, tremolo=0.45, tremolo_speed=5.3), 0.02, 1.3), (_BOOM, 0.05, 0.8), space="outside", amount=0.4),
    # --- creatures ---
    "roar": _many("creature", (R("throat", 92, slide=-7, attack=0.10, hold=0.75, release=0.6, vibrato=0.6, vibrato_speed=19, noise=0.12, drive=0.45), 0, 1), (R("throat", 61, slide=-5, attack=0.08, hold=0.8, release=0.6, drive=0.3, seed=5), 0, 0.7),
                  (R("pink", 900, attack=0.12, hold=0.6, release=0.5, lowpass=2600, highpass=250), 0, 0.35), space="hall", amount=0.22),
    "growl": _many("creature", (R("throat", 55, slide=3, attack=0.15, hold=0.8, release=0.35, tremolo=0.75, tremolo_speed=23, drive=0.4), 0, 1), (R("brown", 200, attack=0.1, hold=0.8, release=0.3, lowpass=700, tremolo=0.6, tremolo_speed=23), 0, 0.5)),
    "slime": _many("creature", *((R("sine", 190 + 70 * k, slide=14 - 5 * k, attack=0.008, hold=0.03, release=0.09, resonance=0.5), 0.06 * k, 0.9) for k in range(4)), (R("brown", 200, attack=0.01, hold=0.05, release=0.2, lowpass=1100), 0, 0.6)),
    "chirp": _many("creature", *((R("sine", 2900 + 250 * (k % 2), slide=(9, -6, 11)[k % 3], attack=0.006, hold=0.02, release=0.05, vibrato=0.7, vibrato_speed=38), 0.11 * k, 0.9) for k in range(4)), space="outside", amount=0.25),
    # --- machines, on and on ---
    "alarm": _one("machine", wave="square", pitch=740, notes=((0.25, -5), (0.50, 0), (0.75, -5)), hold=0.98, release=0.02, duty=0.4, lowpass=5000, loop=True),
    "engine": Sound((Layer(R("sawtooth", 62, attack=0.02, hold=1.98, release=0.02, noise=0.30, lowpass=700, tremolo=0.35, tremolo_speed=24, loop=True)), Layer(R("square", 31, attack=0.02, hold=1.98, release=0.02, lowpass=300, loop=True), volume=0.6)), "machine", volume=0.6),
    "rain": _one("machine", wave="pink", pitch=7000, attack=0.02, hold=3.70, release=0.02, lowpass=8200, highpass=900, loop=True),
    "wind": _one("machine", wave="brown", pitch=1500, attack=0.02, hold=4.70, release=0.02, lowpass=620, highpass=90, tremolo=0.55, tremolo_speed=0.44, loop=True),
}  # fmt: skip


def mixed(sound: Sound, *, stereo: bool) -> Samples:
    """All layers together, in the room, as loud as the sound says."""
    made = []
    for layer in sound.layers:
        samples = voice(layer.recipe)
        peak = audio.peak_of(samples)
        if peak > 1e-9:
            samples = samples / peak * (layer.recipe.volume / 0.8)
        made.append((samples, layer))
    if sound.loop:  # the first voice sets the length, the others go round in it
        size = len(made[0][0])
    else:
        size = max(int(layer.at * RATE) + len(samples) for samples, layer in made)
    out = np.zeros((size, 2))
    for samples, layer in made:
        audio.add(
            out,
            audio.both(samples[:size], layer.pan),
            int(layer.at * RATE),
            layer.volume,
            wrap=sound.loop,
        )
    out = audio.in_space(out, sound.space, sound.amount, wrap=sound.loop)
    out = out if stereo else audio.one(out)
    # Peaks of a few samples say little about how loud something is: hold them back a little.
    out = audio.limited(out / max(audio.peak_of(out), 1e-9) * 1.25, 1.0, wrap=sound.loop)
    return audio.at_peak(out, sound.volume, 0 if sound.loop else int(0.003 * RATE))


def take(sound: Sound, seed: int) -> Sound:
    """The same sound once more, as it never comes out exactly alike. Seed 1 is the sound itself."""
    if seed == 1:
        return sound
    rng = audio.generator(seed)
    tune = float(rng.uniform(-1.6, 1.6))
    layers = []
    for index, layer in enumerate(sound.layers):
        other = varied(layer.recipe, seed * 31 + index)
        # The layers stay in tune with each other.
        recipe = replace(
            other, pitch=layer.recipe.pitch * 2 ** (tune / 12), notes=layer.recipe.notes
        )
        layers.append(replace(layer, recipe=recipe, at=layer.at * float(rng.uniform(0.92, 1.08)),
                              volume=layer.volume * float(rng.uniform(0.85, 1.15))))  # fmt: skip
    return replace(sound, layers=tuple(layers))
