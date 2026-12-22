"""How hard a model thinks: which levels it knows, what they are called there, and what they cost.

The user picks one of four levels. A provider gets its own word for it, and only when the model is
known to accept one; for every other model the control is off and nothing is sent.

Where the facts come from (22 December 2026): Claude's effort parameter and prices from
platform.claude.com, OpenAI's from developers.openai.com/api/docs/guides/reasoning and /pricing,
the other providers' from litellm 1.114.2. OpenRouter says it itself in its list of models.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from typing import Any, Literal, get_args

Level = Literal["low", "medium", "high", "max"]
LEVELS: tuple[Level, ...] = get_args(Level)
Levels = dict[Level, str]  # the user's level -> the provider's word

ALL: Levels = {"low": "low", "medium": "medium", "high": "high", "max": "max"}
TO_XHIGH: Levels = {**ALL, "max": "xhigh"}
TO_HIGH: Levels = {"low": "low", "medium": "medium", "high": "high"}
LOW_HIGH_MAX: Levels = {"low": "low", "high": "high", "max": "max"}

_CLAUDE = (
    (r"claude-(fable|mythos)-5", ALL),
    (r"claude-(opus|sonnet)-5", ALL),
    (r"claude-haiku-5-5", ALL),
    (r"claude-opus-4-[678]$", ALL),
    (r"claude-sonnet-4-6$", ALL),
    (r"claude-opus-4-5", TO_HIGH),
)
_OPENAI = (
    (r"gpt-6", ALL),
    (r"gpt-5\.6", ALL),
    (r"gpt-5\.[245](?!.*-pro)", TO_XHIGH),
    (r"gpt-5\.1(?!-)", TO_HIGH),
)
_OTHERS: dict[str, tuple[tuple[str, Levels], ...]] = {
    "groq": ((r"openai/gpt-oss-", TO_HIGH),),
    "cerebras": ((r"gpt-oss-", TO_HIGH),),
    "gemini": ((r"(models/)?gemini-(2\.5|3)(?!.*(image|tts|live|embedding))", TO_HIGH),),
    "deepseek": ((r"deepseek-v4", ALL),),
    "moonshot": ((r"kimi-k3", LOW_HIGH_MAX),),
    "mistral": ((r"mistral-large-(4|latest)", TO_HIGH),),
}


def _match(table: Iterable[tuple[str, Levels]], model: str) -> Levels:
    return next((dict(levels) for form, levels in table if re.match(form, model)), {})


def claude_levels(model: str) -> Levels:
    return _match(_CLAUDE, model)


def openai_levels(model: str) -> Levels:
    return _match(_OPENAI, model)


def other_levels(provider: str, model: str) -> Levels:
    return _match(_OTHERS.get(provider, ()), model)


def from_efforts(efforts: Iterable[object]) -> Levels:
    """From a list of the provider's own words, such as ``["low", "high", "xhigh"]``."""
    known = {str(e) for e in efforts}
    levels: Levels = {level: level for level in LEVELS if level in known}
    if "max" not in levels and "xhigh" in known:
        levels["max"] = "xhigh"
    return levels


def nearest(levels: Levels, wanted: Level) -> tuple[Level, str] | None:
    """The wanted level, or the closest weaker one, or else the weakest that there is."""
    if not levels:
        return None
    weaker = LEVELS[: LEVELS.index(wanted) + 1]
    found = next((level for level in reversed(weaker) if level in levels), None)
    found = found or next(level for level in LEVELS if level in levels)
    return found, levels[found]


# --- cost ---------------------------------------------------------------------------------------

Price = tuple[float, float]  # dollars for a million tokens: read, written
PRICES: dict[str, Price] = {
    "claude-fable-5-2": (8, 40), "claude-fable-5-1": (10, 50), "claude-fable-5": (10, 50),
    "claude-opus-5-6": (4, 20), "claude-opus-5-5": (4, 20), "claude-opus-5": (5, 25),
    "claude-opus-4-8": (5, 25), "claude-opus-4-7": (5, 25), "claude-opus-4-6": (5, 25),
    "claude-sonnet-5-6": (2, 10), "claude-sonnet-5-5": (2, 10), "claude-sonnet-5": (2, 10),
    "claude-sonnet-4-6": (3, 15), "claude-haiku-5-5": (0.1, 0.5), "claude-haiku-4-5": (1, 5),
    "gpt-6.3-astra": (8, 40), "gpt-6.2-astra": (8, 40), "gpt-6-astra": (10, 50),
    "gpt-6.2-sol": (2, 10), "gpt-6.1-sol": (2, 10), "gpt-6-sol": (2, 10),
    "gpt-6.1-terra": (1, 5), "gpt-6-luna": (0.1, 0.5),
    "gpt-5.6-sol": (5, 30), "gpt-5.6-terra": (2, 12), "gpt-5.6-luna": (0.2, 1.2),
    "gpt-5.5": (5, 30), "gpt-5.4": (2.5, 15), "gpt-5.4-mini": (0.75, 4.5),
    "gpt-5.2": (1.75, 14), "gpt-5.1": (1.25, 10),
}  # fmt: skip
ENOUGH_TURNS = 3  # from here on the user's own turns say what a level uses
# Before that: a guess, and shown as one. An agent that thinks harder also calls more tools.
GUESS_READ, GUESS_WRITTEN = 18_000, 2_500
_GUESS: dict[Level, tuple[float, float]] = {
    "low": (0.8, 0.6), "medium": (1, 1), "high": (1.25, 1.6), "max": (1.7, 2.8),
}  # fmt: skip


def estimate(
    level: Level, own: Mapping[str, Mapping[str, int]], price: Price | None
) -> dict[str, Any]:
    """What one answer uses at ``level``. ``own``: the counts of this model so far, by level."""

    def mean(count: Mapping[str, int]) -> tuple[float, float]:
        return count["input_tokens"] / count["turns"], count["output_tokens"] / count["turns"]

    mine = own.get(level)
    measured = mine is not None and mine["turns"] >= ENOUGH_TURNS
    if mine is not None and measured:
        read, written = mean(mine)
    else:
        order: tuple[Level, ...] = ("medium", *LEVELS)
        base = next((b for b in order if b in own and own[b]["turns"] >= ENOUGH_TURNS), None)
        read, written = mean(own[base]) if base else (GUESS_READ, GUESS_WRITTEN)
        to, start = _GUESS[level], _GUESS[base or "medium"]
        read, written = read * to[0] / start[0], written * to[1] / start[1]
    dollars = None if price is None else (read * price[0] + written * price[1]) / 1e6
    return {"tokens": round(read + written), "dollars": dollars, "measured": measured}
