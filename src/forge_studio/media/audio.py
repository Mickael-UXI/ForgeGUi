"""Stereo sound as numbers: mixing, filters, rooms, loudness and WAV files."""

from __future__ import annotations

import io
import math
import wave
from functools import lru_cache
from typing import Any

import numpy as np
import numpy.typing as npt

RATE = 44_100
Samples = npt.NDArray[np.float64]  # (n,) for one channel, (n, 2) for left and right

# seconds until a room is silent, how bright it stays, seconds before the first answer
SPACES: dict[str, tuple[float, float, float]] = {
    "room": (0.45, 5200, 0.004), "studio": (0.9, 6500, 0.010), "hall": (2.2, 4600, 0.022),
    "cathedral": (4.2, 3400, 0.035), "cave": (3.0, 2400, 0.045), "outside": (0.8, 2600, 0.070),
}  # fmt: skip


def generator(seed: int) -> np.random.Generator:
    return np.random.Generator(np.random.PCG64(seed))


def both(samples: Samples, pan: float = 0.0) -> Samples:
    """One channel placed between left (-1) and right (1), equally loud everywhere."""
    if samples.ndim == 2:
        left, right = min(1.0, 1 - pan), min(1.0, 1 + pan)
        return np.asarray(samples * np.array([left, right]))
    angle = (min(1.0, max(-1.0, pan)) + 1) * math.pi / 4
    return np.outer(samples, [math.cos(angle) * math.sqrt(2), math.sin(angle) * math.sqrt(2)])


def one(samples: Samples) -> Samples:
    return samples if samples.ndim == 1 else samples.mean(axis=1)


def add(
    track: Samples, sound: Samples, at: int, volume: float = 1.0, *, wrap: bool = False
) -> None:
    """Mix ``sound`` in. With ``wrap`` what rings past the end is heard at the start."""
    size = len(track)
    at = at % size if wrap else at
    while len(sound) and at < size:
        part = sound[: size - at]
        track[at : at + len(part)] += part * volume
        if not wrap:
            return
        sound, at = sound[len(part) :], 0


@lru_cache(maxsize=256)
def _quick(size: int) -> int:
    """The next size that a Fourier transform handles fast: only 2, 3 and 5 divide it."""
    best = 1 << (size - 1).bit_length()
    five = 1
    while five < best:
        three = five
        while three < best:
            two = three
            while two < size:
                two *= 2
            best = min(best, two)
            three *= 3
        five *= 5
    return best


def _response(size: int, low: float | None, high: float | None, order: int) -> Samples:
    f = np.fft.rfftfreq(size, 1 / RATE)
    keep = np.ones_like(f)
    if low is not None:  # lets the low ones through
        keep = keep / np.sqrt(1 + (f / low) ** (2 * order))
    if high is not None:
        keep = keep / np.sqrt(1 + (high / np.maximum(f, 1e-6)) ** (2 * order))
    return keep


def passing(
    samples: Samples, *, below: float | None = None, above: float | None = None, order: int = 2,
    wrap: bool = False,
) -> Samples:  # fmt: skip
    """Only what is ``below`` and ``above`` these frequencies."""
    lead = 0
    count = len(samples)
    if wrap:  # what is before the start is the end
        lead = min(count, 8192)
        samples = np.concatenate([samples[count - lead :], samples, samples[:lead]])
    size = _quick(len(samples) + 2048)
    keep = _response(size, below, above, order)
    if samples.ndim == 2:
        keep = keep[:, None]
    out = np.fft.irfft(np.fft.rfft(samples, size, axis=0) * keep, size, axis=0)
    return np.asarray(out[lead : lead + count])


@lru_cache(maxsize=16)
def _room(name: str) -> Samples:
    seconds, bright, wait = SPACES[name]
    rng, size = generator(len(name) * 97 + 5), int(seconds * RATE)
    t = np.arange(size) / RATE
    tail = rng.standard_normal((size, 2)) * np.exp(-6.9 * t / seconds)[:, None]
    # High notes die first: a dark copy takes over with time.
    dark = passing(tail, below=bright * 0.35)
    over = np.minimum(1, t / (seconds * 0.5))[:, None]
    tail = passing(tail * (1 - over) + dark * over, below=bright, above=140)
    early = np.zeros((int(0.09 * RATE), 2))
    for k in range(9):
        at = int((0.004 + 0.083 * rng.random()) * RATE)
        early[at] += both(np.ones(1), float(rng.uniform(-0.9, 0.9)))[0] * 0.8 / (1 + k * 0.4)
    out = np.zeros((int(wait * RATE) + size, 2))
    out[int(wait * RATE) :] += tail / np.sqrt((tail**2).sum(axis=0))
    out[: len(early)] += early * 0.35
    return out


def in_space(samples: Samples, space: str, amount: float, *, wrap: bool = False) -> Samples:
    """Put a sound into a room. A looping one keeps its length; others get the tail."""
    dry = both(samples)
    if space == "dry" or amount <= 0:
        return dry
    answer = _room(space)
    whole = len(dry) + len(answer)
    size = _quick(whole)
    wet = np.fft.irfft(
        np.fft.rfft(dry, size, axis=0) * np.fft.rfft(answer, size, axis=0), size, axis=0
    )[:whole]
    if wrap:  # the tail is heard over the start
        turned = np.zeros_like(dry)
        for start in range(0, whole, len(dry)):
            part = wet[start : start + len(dry)]
            turned[: len(part)] += part
        wet = turned
    out = wet * amount
    out[: len(dry)] += dry * (1 - amount * 0.4)
    return out if wrap else trimmed(out)


def trimmed(samples: Samples, quiet: float = 0.0008) -> Samples:
    """Without the silence at the end."""
    loud = np.flatnonzero(np.abs(samples if samples.ndim == 1 else samples.max(axis=1)) > quiet)
    if not len(loud):
        return samples[: RATE // 100]
    size = min(len(samples), int(loud[-1]) + RATE // 100)
    out = samples[:size].copy()
    fade = min(size, RATE // 100)
    slope = np.linspace(1, 0, fade)
    out[size - fade :] *= slope if out.ndim == 1 else slope[:, None]
    return out


def peak_of(samples: Samples) -> float:
    return float(np.max(np.abs(samples), initial=0.0))


def limited(samples: Samples, ceiling: float = 0.89, *, wrap: bool = False) -> Samples:
    """Hold back what is louder than ``ceiling``, slowly enough not to distort."""
    loud = np.abs(samples) if samples.ndim == 1 else np.abs(samples).max(axis=1)
    if np.max(loud, initial=0.0) <= ceiling:
        return samples
    need = np.minimum(1.0, ceiling / np.maximum(loud, 1e-9))
    reach = int(0.004 * RATE)
    # the least gain within the reach, then smoothed over the same reach: it never lets a peak by
    if wrap:
        need = np.concatenate([need[-reach:], need, need[:reach]])
    else:
        need = np.pad(need, reach, constant_values=1.0)
    least = need.copy()
    step = 1
    while step <= reach:
        least = np.minimum(least, np.minimum(np.roll(least, step), np.roll(least, -step)))
        step *= 2
    kernel = np.hanning(reach * 2 + 1)
    smooth = np.convolve(least, kernel / kernel.sum(), "same")[reach:-reach]
    out = samples * (smooth if samples.ndim == 1 else smooth[:, None])
    return np.asarray(np.clip(out, -ceiling, ceiling))


def loudness(samples: Samples) -> float:
    """In LUFS, after ITU-R BS.1770-4 (K-weighting and gating)."""
    sound = both(samples)
    size = len(sound)
    if size < RATE // 100:
        return -70.0
    whole = _quick(size + 4096)
    z = np.exp(-2j * np.pi * np.fft.rfftfreq(whole, 1 / RATE) / RATE)

    def biquad(b: tuple[float, float, float], a: tuple[float, float]) -> npt.NDArray[np.complex128]:
        found = (b[0] + b[1] * z + b[2] * z**2) / (1 + a[0] * z + a[1] * z**2)
        return np.asarray(found, dtype=np.complex128)

    # The two filters of the standard, worked out for this sample rate.
    k = math.tan(math.pi * 1681.974450955533 / RATE)
    gain, q = 10 ** (3.999843853973347 / 20), 0.7071752369554196
    mid = gain**0.4996667741545416
    norm = 1 + k / q + k * k
    shelf = biquad(
        ((gain + mid * k / q + k * k) / norm, 2 * (k * k - gain) / norm, (gain - mid * k / q + k * k) / norm),
        (2 * (k * k - 1) / norm, (1 - k / q + k * k) / norm),
    )  # fmt: skip
    k, q = math.tan(math.pi * 38.13547087602444 / RATE), 0.5003270373238773
    norm = 1 + k / q + k * k
    cut = biquad((1, -2, 1), (2 * (k * k - 1) / norm, (1 - k / q + k * k) / norm))
    heard = np.fft.irfft(np.fft.rfft(sound, whole, axis=0) * (shelf * cut)[:, None], whole, axis=0)[
        :size
    ]
    block, hop = min(size, int(0.4 * RATE)), int(0.1 * RATE)
    power = np.array(
        [(heard[i : i + block] ** 2).mean(axis=0).sum() for i in range(0, size - block + 1, hop)]
    )
    power = power[power > 10 ** ((-70 + 0.691) / 10)]
    if not len(power):
        return -70.0
    power = power[power > power.mean() * 0.1]
    return float(-0.691 + 10 * math.log10(power.mean()))


def at_loudness(samples: Samples, goal: float, *, wrap: bool = False) -> Samples:
    """As loud as ``goal`` in LUFS, with 1 dB of room for the peaks."""
    now = loudness(samples)
    if now <= -69:
        return samples
    return limited(samples * 10 ** ((goal - now) / 20), wrap=wrap)


def at_peak(samples: Samples, volume: float = 1.0, fade: int = 0) -> Samples:
    peak = peak_of(samples)
    out = samples * (volume * 0.89 / peak if peak > 1e-9 else 0.0)
    fade = min(fade, len(out))
    if fade:
        slope = np.linspace(1, 0, fade)
        out[len(out) - fade :] *= slope if out.ndim == 1 else slope[:, None]
    return out


def seamless(samples: Samples, seconds: float) -> Samples:
    """Blend the end into the start, so that a repeat has no click."""
    size = len(samples)
    blend = min(size // 3, int(seconds * RATE))
    if blend < 2:
        return samples
    part: Samples = np.linspace(0, 1, blend, endpoint=False)
    if samples.ndim == 2:
        part = part[:, None]
    out = samples[: size - blend].copy()
    out[:blend] = samples[:blend] * np.sqrt(part) + samples[size - blend :] * np.sqrt(1 - part)
    return out


def to_wav(samples: Samples) -> bytes:
    """16-bit, with one or two channels."""
    pcm = np.clip(np.rint(samples * 32767), -32767, 32767).astype("<i2")
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as file:
        file.setnchannels(1 if samples.ndim == 1 else 2)
        file.setsampwidth(2)
        file.setframerate(RATE)
        file.writeframes(pcm.tobytes())
    return buffer.getvalue()


def facts(samples: Samples) -> dict[str, Any]:
    """Measured, not promised."""
    peak = peak_of(samples)
    return {
        "seconds": round(len(samples) / RATE, 3), "rate": RATE,
        "channels": 1 if samples.ndim == 1 else 2, "loudness_lufs": round(loudness(samples), 1),
        "peak_db": round(20 * math.log10(max(peak, 1e-5)), 1),
    }  # fmt: skip
