"""From the tools' input to samples: sounds, ambiences and music."""

from __future__ import annotations

from dataclasses import fields, replace
from typing import Any

from forge_studio.media import ambience, audio, midi, music, score, sounds, synth
from forge_studio.media.audio import Samples
from forge_studio.models.audio import (
    ComposeSongInput,
    CreateAmbienceInput,
    CreateMusicInput,
    CreateSoundInput,
    SoundSettings,
)

_KNOBS = {f.name for f in fields(synth.Recipe)}


def _changes(settings: SoundSettings) -> dict[str, Any]:
    found = settings.model_dump(exclude_none=True)
    if "notes" in found:
        found["notes"] = tuple((n["at"], n["semitones"]) for n in found["notes"])
    return {k: v for k, v in found.items() if k in _KNOBS}


def sound_of(params: CreateSoundInput, take: int = 0) -> sounds.Sound:
    made = sounds.SOUNDS[params.preset]
    changes = _changes(params.settings)
    main = made.layers[0].recipe
    moved = changes.pop("pitch", main.pitch) / main.pitch
    volume, loop = changes.pop("volume", made.volume), changes.pop("loop", None)
    layers = []
    for index, layer in enumerate(made.layers):
        recipe = replace(layer.recipe, pitch=layer.recipe.pitch * moved)
        if loop is not None:
            recipe = replace(recipe, loop=loop)
        layers.append(replace(layer, recipe=replace(recipe, **changes) if index == 0 else recipe))
    looping = layers[0].recipe.loop
    for extra in params.layers:
        recipe = replace(synth.Recipe(**_changes(extra)), loop=looping)
        layers.append(sounds.Layer(recipe, extra.at, extra.level, extra.pan))
    space = params.space or made.space
    amount = params.space_amount
    if amount is None:
        amount = made.amount if made.amount or space == "dry" else 0.25
    whole = replace(made, layers=tuple(layers), space=space, amount=amount, volume=volume)
    return sounds.take(whole, params.seed if take == 0 else params.seed * 1000 + take)


def sound(params: CreateSoundInput, take: int = 0) -> tuple[Samples, dict[str, Any]]:
    made = sound_of(params, take)
    samples = sounds.mixed(made, stereo=params.stereo)
    return samples, {
        "preset": params.preset, "group": made.group, "seed": params.seed, "loop": made.loop,
        **audio.facts(samples), "recipe": synth.as_dict(made.layers[0].recipe),
        "layers": len(made.layers), "space": made.space, "space_amount": made.amount,
        "made_from": params.model_dump(mode="json", exclude={"name"}, exclude_defaults=True),
    }  # fmt: skip


def ambience_of(params: CreateAmbienceInput) -> tuple[Samples, dict[str, Any]]:
    mixture = {**ambience.PLACES.get(params.place or "", {}), **params.elements}
    samples = ambience.ambience(mixture, params.seconds, params.seed)
    return samples, {
        "place": params.place, "elements": {k: v for k, v in mixture.items() if v},
        "seed": params.seed, "loop": True, **audio.facts(samples),
    }  # fmt: skip


def arranged(params: CreateMusicInput) -> score.Song:
    return music.arrange(
        params.mood, style=params.style, key=params.key, tempo=params.tempo, bars=params.bars,
        form=params.form, drums=params.drums, seed=params.seed,
    )  # fmt: skip


def written(params: ComposeSongInput) -> score.Song:
    """The song as it was written down, section after section."""
    by_name = {s.name: s for s in params.sections}
    order = params.order or list(by_name)
    notes: dict[str, list[score.Note]] = {t.name: [] for t in params.tracks}
    hits: list[score.Hit] = []
    places, bar = [], 0
    for name in order:
        section = by_name[name]
        start, beats = bar * params.beats, section.bars * params.beats
        for track in params.tracks:
            text = section.parts.get(track.name)
            if text is None:
                continue
            found, long = score.read_part(text, octave=track.octave)
            for again in range(round(beats / long)):
                shift = start + again * long
                notes[track.name] += [replace(n, at=n.at + shift) for n in found]
        for drum, steps in section.drums.items():
            hits += [replace(h, at=h.at + start) for h in score.read_steps(drum, steps, beats)]
        places.append((name, bar, section.bars))
        bar += section.bars
    tracks = [
        score.Track(t.name, t.instrument, t.stem, tuple(notes[t.name]), volume=t.volume, pan=t.pan,
                    space=params.space_amount * (0.3 if t.stem == "bass" else 1))
        for t in params.tracks
    ]  # fmt: skip
    if hits:
        tracks.append(score.Track("drums", "drums", "drums", hits=tuple(hits), volume=0.45 * params.drums_volume,
                                  space=params.space_amount * 0.45))  # fmt: skip
    return score.Song(
        params.tempo, params.beats, bar, tuple(tracks), loop=params.loop, swing=params.swing,
        loose=params.human, space=params.space, seed=params.seed, sections=tuple(places),
    )  # fmt: skip


def played(song: score.Song) -> tuple[Samples, dict[str, Samples], dict[str, Any]]:
    mix, stems = score.render(song)
    second = song.beats * 60 / song.tempo
    return mix, stems, {
        **audio.facts(mix), "loop": song.loop, "tempo": song.tempo, "beats": song.beats, "bars": song.bars,
        "sections": [
            {"name": name, "bar": bar, "bars": bars, "at": round(bar * second, 3)}
            for name, bar, bars in song.sections
        ],
        "instruments": {t.name: t.instrument for t in song.tracks},
    }  # fmt: skip


def in_midi(song: score.Song) -> bytes:
    return midi.to_midi(song)
