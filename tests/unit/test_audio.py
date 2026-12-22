"""The audio engine: loudness, presets, places, instruments, scores and composed tunes."""

from __future__ import annotations

import io
import json
import struct
import wave
from pathlib import Path

import numpy as np
import pytest
from pydantic import ValidationError

from forge_studio.context import AppContext
from forge_studio.media import ambience, audio, music, score, sounds
from forge_studio.media.instruments import DRUMS, INSTRUMENTS, pitch_of
from forge_studio.models.audio import ComposeSongInput, CreateMusicInput, CreateSoundInput
from forge_studio.services import audio_making
from tests.conftest import make_settings
from tests.helpers import call


def tone(pitch: float, seconds: float = 3.0) -> audio.Samples:
    return np.asarray(np.sin(2 * np.pi * pitch * np.arange(int(seconds * audio.RATE)) / audio.RATE))


def test_loudness_is_measured_after_the_standard() -> None:
    """BS.1770: a 997 Hz sine at full scale in one of two channels reads -3.01 LUFS."""
    left = np.stack([tone(997), np.zeros(len(tone(997)))], axis=1)
    assert audio.loudness(left) == pytest.approx(-3.01, abs=0.05)
    assert audio.loudness(left * 0.1) == pytest.approx(-23.01, abs=0.05)
    assert audio.loudness(tone(60)) < audio.loudness(tone(2500)) - 3, "low tones count less"


def test_the_limiter_never_lets_a_peak_by() -> None:
    loud = tone(80, 0.5) * 0.5
    loud[9000:9040] = 3.0
    held = audio.limited(loud, 0.8)
    assert audio.peak_of(held) <= 0.8
    assert np.allclose(held[:8000], loud[:8000]), "what is quiet and far away stays as it is"


def test_a_room_adds_a_tail_and_a_loop_keeps_its_length() -> None:
    knock = np.zeros(4000)
    knock[0] = 1.0
    assert len(audio.in_space(knock, "hall", 0.5)) > 5 * len(knock)
    assert audio.in_space(knock, "hall", 0.5, wrap=True).shape == (4000, 2)
    assert np.array_equal(audio.in_space(knock, "dry", 1.0), audio.both(knock))


@pytest.mark.parametrize("name", sounds.SOUNDS)
def test_every_preset_is_heard_does_not_clip_and_ends_quietly(name: str) -> None:
    made = sounds.SOUNDS[name]
    samples = sounds.mixed(made, stereo=False)
    assert samples.ndim == 1 and np.isfinite(samples).all()
    assert 0.35 < audio.peak_of(samples) <= 0.9
    assert audio.loudness(samples) > -30
    if made.loop:
        assert abs(samples[0] - samples[-1]) < 0.35, "the end has to run into the start"
    else:
        assert abs(samples[-1]) < 0.02, "a sound that stops suddenly clicks"
        started = int(np.argmax(np.abs(samples) > 0.02)) / audio.RATE
        assert started < 0.03, "a sound that begins late feels like lag"


def test_the_same_input_gives_the_same_sound_and_takes_differ() -> None:
    params = CreateSoundInput(preset="sword_hit", seed=4)
    first, _ = audio_making.sound(params)
    assert np.array_equal(first, audio_making.sound(params)[0])
    second, _ = audio_making.sound(params, take=1)
    assert len(first) != len(second) or not np.allclose(first, second)


def test_settings_move_the_whole_sound() -> None:
    plain = audio_making.sound_of(CreateSoundInput(preset="coin"))
    high = audio_making.sound_of(CreateSoundInput(preset="coin", settings={"pitch": 1976}))
    assert [b.recipe.pitch / a.recipe.pitch for a, b in zip(plain.layers, high.layers, strict=True)] == [2, 2]  # fmt: skip
    more = audio_making.sound_of(
        CreateSoundInput(preset="coin", layers=[{"wave": "sine", "pitch": 60, "at": 0.1}])
    )
    assert len(more.layers) == 3 and more.layers[2].at == 0.1
    looping = audio_making.sound_of(CreateSoundInput(preset="magic", settings={"loop": True}))
    assert all(layer.recipe.loop for layer in looping.layers)


@pytest.mark.parametrize("place", ambience.PLACES)
def test_a_place_repeats_without_a_seam(place: str) -> None:
    samples = ambience.ambience(ambience.PLACES[place], 6, 2)
    assert samples.shape == (6 * audio.RATE, 2)
    assert audio.loudness(samples) == pytest.approx(-23, abs=1)
    step = np.abs(np.diff(samples, axis=0))
    assert np.abs(samples[0] - samples[-1]).max() <= step.max() * 1.01


@pytest.mark.parametrize("name", INSTRUMENTS)
def test_an_instrument_plays_the_note_it_is_asked_for(name: str) -> None:
    player = INSTRUMENTS[name]
    for part in (0.3, 0.6):
        pitch = pitch_of(round(player.low + (player.high - player.low) * part))
        made = audio.one(player.play(pitch, 1.0, audio.generator(1)))[: audio.RATE]
        assert np.isfinite(made).all()
        size = 1 << 18
        found = np.abs(np.fft.rfft(made * np.hanning(len(made)), size))
        f = np.fft.rfftfreq(size, 1 / audio.RATE)
        near = (f > pitch * 0.97) & (f < pitch * 1.03)
        # The middle of what sounds around the note; several voices beat around it.
        heard = float((f[near] * found[near] ** 2).sum() / (found[near] ** 2).sum())
        assert abs(1200 * np.log2(heard / pitch)) < 12, "more than an eighth of a semitone off"
        assert found[near].max() > 0.1 * found.max()


def test_every_drum_is_short_and_heard() -> None:
    for make, volume, _ in DRUMS.values():
        made = make(audio.generator(3))
        assert np.isfinite(made).all() and audio.peak_of(made) > 0.1 and volume > 0
        assert len(made) < 2.5 * audio.RATE


# --- scores -------------------------------------------------------------------------------------


def test_reading_a_part() -> None:
    notes, long = score.read_part("C4:1 E4:.5! R G4:1/2~ | [C4 Eb4]:2 (Am7/G):4?")
    assert long == 9 - 0.5
    assert [(n.at, n.midi) for n in notes[:5]] == [(0, 60), (1, 64), (2, 67), (2.5, 60), (2.5, 63)]
    assert notes[1].loud > notes[0].loud > notes[-1].loud
    assert notes[2].long == pytest.approx(0.5 * 0.45)
    assert sorted(n.midi % 12 for n in notes[5:]) == sorted([9, 0, 4, 7, 7])
    assert min(notes[5:], key=lambda n: n.midi).midi % 12 == 7, "the note after / is the lowest"


@pytest.mark.parametrize(
    ("text", "says"),
    [("H4:1", "cannot read"), ("C4:0", "out of range"), ("(Cfoo):1", "not a chord"), ("[C]:1", "not a note"),
     ("C4:1/0", "not a length"), ("C44:1", "cannot read"), ("C4,E4", "cannot read")],
)  # fmt: skip
def test_mistakes_in_a_part_are_explained(text: str, says: str) -> None:
    with pytest.raises(score.BadScore, match=says):
        score.read_part(text)


def test_steps_repeat_and_have_three_strengths() -> None:
    hits = score.read_steps("kick", "X..o", 2)
    assert [(h.at, h.loud) for h in hits] == [(0, 1.0), (0.75, 0.42), (1, 1.0), (1.75, 0.42)]
    with pytest.raises(score.BadScore, match="not a drum"):
        score.read_steps("moo", "x", 1)
    with pytest.raises(score.BadScore, match="only have"):
        score.read_steps("kick", "xq", 1)


def song(**changes: object) -> ComposeSongInput:
    plain = {
        "name": "t", "tempo": 120, "tracks": [{"name": "m", "instrument": "marimba"}],
        "sections": [{"name": "a", "bars": 2, "parts": {"m": "C4:1 D4 E4 F4"}}],
    }  # fmt: skip
    return ComposeSongInput.model_validate({**plain, **changes})


def test_a_written_song_plays_its_sections_in_order() -> None:
    sections = [
        {"name": "a", "bars": 2, "parts": {"m": "C4:1 D4 E4 F4"}},
        {"name": "b", "bars": 1, "parts": {"m": "G4:4"}, "drums": {"kick": "x..."}},
    ]
    made = audio_making.written(song(sections=sections, order=["a", "b", "a"]))
    assert made.bars == 5 and [s[1] for s in made.sections] == [0, 2, 3]
    assert [n.midi for n in made.tracks[0].notes] == [60, 62, 64, 65] * 2 + [67] + [
        60,
        62,
        64,
        65,
    ] * 2
    assert made.tracks[1].hits[0].at == 8 and len(made.tracks[1].hits) == 4
    mix, stems, facts = audio_making.played(made)
    assert len(mix) == round(5 * 2 * audio.RATE)
    assert set(stems) == {"melody", "drums"} and facts["sections"][1]["at"] == 4.0
    assert facts["loudness_lufs"] == pytest.approx(-16, abs=1)


@pytest.mark.parametrize(
    ("changes", "says"),
    [
        ({"sections": [{"name": "a", "bars": 1, "parts": {"m": "C4:3"}}]}, "do not fill"),
        ({"sections": [{"name": "a", "bars": 1, "parts": {"m": "C4:5"}}]}, "take 5 beats"),
        ({"sections": [{"name": "a", "bars": 1, "parts": {"x": "C4:4"}}]}, "the tracks are"),
        ({"sections": [{"name": "a", "bars": 1, "parts": {"m": "Z"}}]}, "cannot read"),
        ({"sections": [{"name": "a", "bars": 1}]}, "no section has"),
        ({"order": ["b"]}, "order names"),
        ({"order": ["a"] * 48, "tempo": 40, "sections": [{"name": "a", "bars": 32, "parts": {"m": "C4:4"}}]}, "five minutes"),
        ({"tracks": [{"name": "m", "instrument": "harp"}] * 2}, "same name"),
    ],
)  # fmt: skip
def test_a_song_that_cannot_be_played_is_explained(changes: dict[str, object], says: str) -> None:
    with pytest.raises(ValidationError, match=says):
        song(**changes)


def test_the_midi_file_has_the_notes() -> None:
    data = audio_making.in_midi(audio_making.written(song()))
    kind, tracks, ticks = struct.unpack(">HHH", data[8:14])
    assert data.startswith(b"MThd") and (kind, tracks, ticks) == (1, 2, 480)
    at, sizes = 14, []
    while at < len(data):
        assert data[at : at + 4] == b"MTrk"
        sizes.append(struct.unpack(">I", data[at + 4 : at + 8])[0])
        at += 8 + sizes[-1]
        assert data[at - 4 : at] == b"\x00\xff\x2f\x00"
    assert at == len(data) and len(sizes) == 2
    assert data.count(b"\x90\x3c") == 2, "middle C begins twice in two bars"


# --- composed tunes -----------------------------------------------------------------------------


@pytest.mark.parametrize("style", music.STYLES)
def test_a_tune_stays_in_its_key_and_in_the_range_of_its_players(style: str) -> None:
    for mood in music.MOODS:
        made = music.arrange(mood, style=style, key="D", bars=16, seed=7)
        scale = {(2 + step) % 12 for step in music.SCALES[music.MOODS[mood].scale]}
        for track in made.tracks:
            if track.instrument == "drums":
                assert all(0 <= h.at < 64 for h in track.hits)
                continue
            player = INSTRUMENTS[track.instrument]
            assert all(player.low <= n.midi <= player.high for n in track.notes)
            assert all(0 <= n.at < 64 for n in track.notes)
            free = {"power", "walk"} & {music.STYLES[style].comping, music.STYLES[style].bassline}
            if track.stem == "melody" or not free:
                strange = [n for n in track.notes if n.midi % 12 not in scale]
                # A fifth above the root of a bass may leave the scale.
                assert track.stem == "bass" or not strange


@pytest.mark.parametrize("mood", music.MOODS)
def test_a_loop_has_the_length_of_its_bars(mood: str) -> None:
    made = music.arrange(mood, bars=4, tempo=200)
    samples, stems = score.render(made)
    assert len(samples) / audio.RATE == pytest.approx(4 * 4 * 60 / 200, abs=0.001)
    assert audio.loudness(samples) == pytest.approx(-16, abs=1.5)
    assert audio.peak_of(samples) <= 0.9
    assert {"melody", "chords", "bass"} <= set(stems)


def test_a_whole_piece_has_a_beginning_and_an_end() -> None:
    made = music.arrange("happy", form="full", bars=16, seed=2)
    assert [s[0] for s in made.sections] == ["intro", "verse", "chorus", "ending"]
    samples, _ = score.render(made)
    assert len(samples) > made.seconds * audio.RATE, "the last note rings out"
    assert audio.peak_of(samples[-200:]) < 0.02
    lead = next(t for t in made.tracks if t.name == "lead")
    assert min(n.at for n in lead.notes) >= 16, "the tune waits for the intro"


def test_other_seeds_are_other_tunes_and_forms_are_checked() -> None:
    assert music.arrange("shop", seed=1) == music.arrange("shop", seed=1)
    assert music.arrange("shop", seed=1).tracks != music.arrange("shop", seed=2).tracks
    with pytest.raises(ValidationError, match="do not work"):
        CreateMusicInput(mood="calm", form="full", bars=4)


# --- the files ----------------------------------------------------------------------------------


@pytest.fixture
async def app(forge_home: Path) -> AppContext:
    return AppContext(make_settings(forge_home))


def channels(path: Path) -> int:
    with wave.open(io.BytesIO(path.read_bytes())) as file:
        assert (file.getsampwidth(), file.getframerate()) == (2, 44_100)
        return file.getnchannels()


async def test_takes_become_files_and_stems_stand_beside(app: AppContext) -> None:
    made = await call(app, "forge_create_sound", preset="footstep_wood", name="step", takes=3)
    assert made.ok, made.summary
    assert [Path(a.path).name for a in made.artifacts] == ["step_1.wav", "step_2.wav", "step_3.wav"]
    assert channels(Path(made.artifacts[0].path)) == 1

    made = await call(app, "forge_create_music", mood="victory", bars=4, name="won", stems=True)
    assert made.ok, made.summary
    path = Path(made.data.file.path)
    beside = path.with_suffix(".files")
    assert sorted(p.name for p in beside.iterdir()) == [
        "bass.wav", "chords.wav", "drums.wav", "melody.wav", "score.mid",
    ]  # fmt: skip
    assert channels(path) == 2
    recipe = json.loads(path.with_suffix(".json").read_text())
    assert recipe["style"] == "orchestral" or recipe["style"] is None
    assert len((await call(app, "forge_list_media", kind="music")).data.files) == 1

    app.media.throw_away("music", "won")
    assert not beside.exists() and (path.parents[1] / ".bin" / "music won.files").is_dir()


async def test_a_place_and_a_score_through_the_tools(app: AppContext) -> None:
    made = await call(app, "forge_create_ambience", place="cave", elements={"wind": 0.2}, seconds=6)
    assert made.ok, made.summary
    assert made.data.file.info["elements"] == {"deep": 0.6, "drips": 0.8, "wind": 0.2}
    made = await call(app, "forge_compose_song", **song().model_dump())
    assert made.ok, made.summary
    assert made.data.file.info["score"]["sections"][0]["parts"] == {"m": "C4:1 D4 E4 F4"}
