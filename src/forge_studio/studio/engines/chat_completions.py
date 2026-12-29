"""Every provider that copies OpenAI's Chat Completions API: Groq, Gemini, Ollama and others.

They copy it with small differences, so this engine sends only what all of them know, takes the
odd extras of an answer along, and gives those back when the provider wants to see them again.
"""

from __future__ import annotations

import base64
import json
from collections.abc import Iterable
from typing import Any

import openai

from forge_studio.adapters_nonmcp.schemas import to_openai_chat
from forge_studio.errors import AccountError
from forge_studio.logging_setup import get_logger
from forge_studio.studio.accounts.reach import NO_CONNECTION
from forge_studio.studio.engines.base import (
    DECLINED,
    OVERLOADED,
    SERVER_TROUBLE,
    UNFINISHED,
    Brief,
    Thinking,
    declines,
    says_too_long,
    too_long,
)
from forge_studio.studio.limits import back_at, windows_in
from forge_studio.studio.providers import Provider
from forge_studio.studio.reasoning import Level, Price, from_efforts, nearest, other_levels
from forge_studio.studio.turn import Image, ToolOutcome, Turn
from forge_studio.tools.registry import ToolDefinition

log = get_logger("studio.chat")
# Thinking that some providers (DeepSeek, Kimi, OpenRouter) want back with the tool results.
KEPT_THINKING = ("reasoning_content", "reasoning_details")
UNSEEN_PICTURE = "\n[The user sees the picture; you cannot. Use the inspection tools instead.]"
SHOWN_PICTURE = "\n[The picture comes in the next message.]"
OLD_PICTURE = "\n[The picture was shown to you then.]"
LAST_SHOWN = "What the last tools showed."
MOST_PICTURES = 4  # in one request; Groq takes five
# A model that cannot see refuses the whole request, each provider in its own way.
_REFUSALS = (400, 404, 413, 415, 422, 500, 501)
EVERYTHING, ATTACHED, NOTHING = 2, 1, 0
# What a model takes in, by address and name, until the app is closed. Some see what the user
# attached but no message of the user right after a tool (Mistral), and that is where pictures of
# tools have to go, because the answer of a tool can only hold text.
_SEES: dict[tuple[str, str], int] = {}

_OPENROUTER: dict[str, Thinking] = {}  # its list of models is long and changes slowly


def _of_openrouter(model: str, about: dict[str, Any]) -> Thinking:
    """Its list says which models think, at which levels, and what a token costs."""
    reasoning = about.get("reasoning")
    efforts = reasoning.get("supported_efforts") if isinstance(reasoning, dict) else None
    if not isinstance(efforts, list):
        efforts = ["low", "medium", "high"] if "reasoning" in (
            about.get("supported_parameters") or []) else []  # fmt: skip
    price: Price | None = None
    pricing = about.get("pricing")
    if isinstance(pricing, dict):
        try:
            price = (float(pricing["prompt"]) * 1e6, float(pricing["completion"]) * 1e6)
        except (KeyError, TypeError, ValueError):
            price = None
    return Thinking(model, from_efforts(efforts), price)


class ChatEngine:
    def __init__(self, provider: Provider, address: str, key: str | None) -> None:
        self._provider = provider
        self._address = address
        self._key = key
        self._counts = True  # ask for the token count; a few servers refuse the question

    def _client(self) -> openai.AsyncOpenAI:
        return openai.AsyncOpenAI(
            api_key=self._key or "none", base_url=self._address, max_retries=1
        )

    async def models(self) -> list[dict[str, str]]:
        async with self._client() as client:
            try:
                found = [model.id async for model in client.models.list()]
            except openai.OpenAIError as exc:
                raise self._explain(exc) from exc
        # The free ones first, because the difference costs money.
        return [
            {"id": id_, "name": id_.removeprefix("models/")}
            for id_ in sorted(found, key=lambda id_: (not id_.endswith(":free"), id_))
        ]

    async def thinking(self, model: str | None) -> Thinking:
        if model is None:
            return Thinking(None, {})
        if self._provider.id != "openrouter":
            return Thinking(model, other_levels(self._provider.id, model))
        if not _OPENROUTER:
            async with self._client() as client:
                try:
                    async for found in client.models.list():
                        _OPENROUTER[found.id] = _of_openrouter(found.id, found.model_extra or {})
                except openai.OpenAIError as exc:
                    raise self._explain(exc) from exc
        return _OPENROUTER.get(model, Thinking(model, {}))

    async def _effort(self, model: str, wanted: Level, turn: Turn) -> dict[str, Any]:
        found = nearest((await self.thinking(model)).levels, wanted)
        if found is None:
            return {}
        turn.message.level = found[0]
        if self._provider.id == "openrouter":
            return {"extra_body": {"reasoning": {"effort": found[1]}}}
        if self._provider.id == "deepseek":  # its models only think when they are told to
            return {"extra_body": {"thinking": {"type": "enabled"}, "reasoning_effort": found[1]}}
        return {"extra_body": {"reasoning_effort": found[1]}}

    # --- a turn ---------------------------------------------------------------------------

    async def run(self, brief: Brief, turn: Turn) -> None:
        if not brief.model:
            raise AccountError(f"Choose a model for {self._provider.name} first.",
                               hint="Accounts lists those it offers.", action="connect")  # fmt: skip
        turn.message.model = brief.model
        effort = await self._effort(brief.model, brief.level, turn)
        turn.takes_more = True
        known = len(turn.tools)
        request: dict[str, Any] = {"model": brief.model, **effort, **_tools(brief.tools)}
        history: list[dict[str, Any]] = [
            {"role": "system", "content": brief.instructions},
            {"role": "user", "content": brief.prompt},
        ]
        this = (self._address, brief.model)
        if brief.pictures and _SEES.get(this, EVERYTHING) == NOTHING:
            history[1]["content"] += UNSEEN_PICTURE
        elif brief.pictures:
            history[1]["content"] = _with_pictures(brief.prompt, brief.pictures[-MOST_PICTURES:])
        async with self._client() as client:
            while True:
                if len(turn.tools) > known:  # it opened some
                    known = len(turn.tools)
                    request |= _tools(turn.tools.values())
                answer = await self._answer(client, request, history, turn)
                history.append(answer)
                if not answer.get("tool_calls"):
                    return
                answers, shown = [], []
                sees = _SEES.get(this, EVERYTHING) == EVERYTHING
                for call in answer["tool_calls"]:
                    outcome = await _call(call["function"], turn)
                    note = SHOWN_PICTURE if sees else UNSEEN_PICTURE
                    text = outcome.text + (note if outcome.images else "")
                    answers.append({"role": "tool", "tool_call_id": call["id"], "content": text})
                    shown += outcome.images if sees else []
                if shown:  # the older ones have done their work
                    _hide_pictures_of_tools(history, OLD_PICTURE)
                    newest = _with_pictures(LAST_SHOWN, shown[-MOST_PICTURES:])
                    answers.append({"role": "user", "content": newest})
                history += answers
                turn.next_answer()
                if turn.full:
                    raise too_long()

    async def _answer(
        self, client: openai.AsyncOpenAI, request: dict[str, Any], history: list[Any], turn: Turn
    ) -> dict[str, Any]:
        extra: dict[str, Any] = {"stream_options": {"include_usage": True}} if self._counts else {}
        try:
            async with await client.chat.completions.create(
                **request, **extra, messages=history, stream=True
            ) as stream:
                turn.tell_limits(windows_in(stream.response.headers))
                return await self._read(stream, turn)
        except (openai.BadRequestError, openai.UnprocessableEntityError) as exc:
            if self._counts and "stream_options" in str(exc):
                self._counts = False
                return await self._answer(client, request, history, turn)
            return await self._without_pictures(exc, client, request, history, turn)
        except openai.APIStatusError as exc:
            return await self._without_pictures(exc, client, request, history, turn)
        except openai.OpenAIError as exc:
            raise self._explain(exc) from exc

    async def _without_pictures(
        self, exc: openai.APIStatusError, client: openai.AsyncOpenAI, request: dict[str, Any],
        history: list[Any], turn: Turn,
    ) -> dict[str, Any]:  # fmt: skip
        """Ask once more, if pictures may be why the provider refused."""
        if exc.status_code not in _REFUSALS or says_too_long(str(exc)):
            raise self._explain(exc) from exc
        if _hide_pictures_of_tools(history, UNSEEN_PICTURE):
            sees = ATTACHED
        elif isinstance(history[1]["content"], list):
            history[1]["content"] = history[1]["content"][0]["text"] + UNSEEN_PICTURE
            sees = NOTHING
        else:
            raise self._explain(exc) from exc
        answer = await self._answer(client, request, history, turn)
        if exc.status_code < 500:  # it was the pictures, and no trouble of the server
            this = (self._address, request["model"])
            _SEES[this] = min(sees, _SEES.get(this, EVERYTHING))
        return answer

    async def _read(self, stream: Any, turn: Turn) -> dict[str, Any]:
        text = ""
        calls: list[dict[str, Any]] = []
        newest: dict[int, dict[str, Any]] = {}  # by the index that the service gives them
        extras: dict[str, Any] = {}
        ended: str | None = None
        used = (0, 0, 0)
        async for chunk in stream:
            if chunk.usage is not None:  # some send a running total with every piece
                again = chunk.usage.prompt_tokens_details
                used = (chunk.usage.prompt_tokens or 0, chunk.usage.completion_tokens or 0,
                        (again.cached_tokens or 0) if again else 0)  # fmt: skip
            if not chunk.choices:
                continue
            choice = chunk.choices[0]
            ended = choice.finish_reason or ended
            delta = choice.delta
            if delta is None:
                continue
            if delta.content:
                text += delta.content
                turn.add_text(delta.content)
            for name in KEPT_THINKING:
                piece = (delta.model_extra or {}).get(name)
                if piece:
                    extras[name] = extras[name] + piece if name in extras else piece
            for piece in delta.tool_calls or []:
                _collect(calls, newest, piece)
        turn.add_usage(*used)
        if ended == "length":
            raise AccountError(f"{self._provider.name} stopped early (length).",
                               hint="Ask it to continue, or ask for a smaller step.",
                               code=UNFINISHED)  # fmt: skip
        if ended == "content_filter":
            raise AccountError(f"{self._provider.name} declined this request.",
                               hint="Say it differently.", code=DECLINED)  # fmt: skip
        if ended is None and not text and not calls:
            raise AccountError(f"The connection to {self._provider.name} ended early.",
                               hint="Try again.", code=NO_CONNECTION)  # fmt: skip
        answer: dict[str, Any] = {"role": "assistant", "content": text or None, **extras}
        if calls:
            answer["tool_calls"] = calls
        return answer

    def _explain(self, exc: openai.OpenAIError) -> AccountError:
        name = self._provider.name
        if isinstance(exc, openai.APIConnectionError):
            if self._provider.kind == "local":
                return AccountError(f"{name} is not running on this computer.",
                                    hint=f"Start it, then try again. Address: {self._address}",
                                    action="retry")  # fmt: skip
            return AccountError(f"{name} cannot be reached.", hint="Check the internet connection.",
                                code=NO_CONNECTION)  # fmt: skip
        if says_too_long(str(exc)):
            return too_long()
        if not isinstance(exc, openai.APIStatusError):
            return AccountError(f"{name}'s answer could not be read.", hint="Try again.")
        if exc.status_code in (401, 403):
            return AccountError(f"{name} did not accept this API key.",
                                hint="Check or replace it.", action="connect")  # fmt: skip
        if exc.status_code in (402, 429):
            wait = exc.response.headers.get("retry-after", "")
            return AccountError(
                f"You reached a limit of {name}.", code="USAGE_LIMIT",
                back_at=back_at(exc.response.headers),
                hint=f"Try again in {wait} seconds." if wait.isdecimal()
                else "Wait a little, or go on with another provider.",
            )  # fmt: skip
        body = exc.body if isinstance(exc.body, dict) else {}
        error = body.get("error", body)
        said = error.get("message") if isinstance(error, dict) else error
        log.warning("%s answered with status %s", name, exc.status_code)
        return AccountError(
            f"{name} could not answer: {str(said or exc.message)[:300]}",
            hint="Not every model can use tools or read this much. Try another model, or give it "
            "fewer tools under Accounts.",
            code=DECLINED
            if declines(exc.code)
            else OVERLOADED
            if exc.status_code >= SERVER_TROUBLE
            else None,
        )


def _tools(tools: Iterable[ToolDefinition]) -> dict[str, Any]:
    listed = [to_openai_chat(tool) for tool in tools]
    return {"tools": listed} if listed else {}


def _with_pictures(text: str, pictures: list[Image]) -> list[dict[str, Any]]:
    shown = [
        {"type": "image_url", "image_url": {
            "url": f"data:{p.mime};base64,{base64.b64encode(p.data).decode()}"}}
        for p in pictures
    ]  # fmt: skip
    return [{"type": "text", "text": text}, *shown]


def _hide_pictures_of_tools(history: list[dict[str, Any]], note: str) -> bool:
    """Take their messages out and say so in the answers of the tools. Whether there were any."""
    found = [m for m in history[2:] if m["role"] == "user"]
    for message in found:
        history.remove(message)
    for message in history:
        if found and message["role"] == "tool":
            message["content"] = message["content"].replace(SHOWN_PICTURE, note)
    return bool(found)


def _collect(calls: list[dict[str, Any]], newest: dict[int, dict[str, Any]], piece: Any) -> None:
    """Put the tool calls together again from their pieces."""
    index = piece.index if piece.index is not None else len(calls)
    call = newest.get(index)
    named = piece.id and piece.function is not None and piece.function.name
    if call is None or (named and piece.id != call["id"]):  # Gemini numbers them all with 0
        call = {"id": "", "type": "function", "function": {"name": "", "arguments": ""}}
        newest[index] = call
        calls.append(call)
    call["id"] = piece.id or call["id"] or f"call_{len(calls) - 1}"
    if piece.function is not None:
        call["function"]["name"] = call["function"]["name"] or piece.function.name or ""
        call["function"]["arguments"] += piece.function.arguments or ""
    for name, value in (piece.model_extra or {}).items():  # Gemini's thought signature
        call[name] = value


async def _call(function: dict[str, str], turn: Turn) -> ToolOutcome:
    try:
        arguments = json.loads(function["arguments"] or "{}")
        if not isinstance(arguments, dict):
            raise ValueError
    except ValueError:
        return ToolOutcome("The arguments were not a JSON object. Try again.", ok=False)
    return await turn.call_tool(function["name"], arguments)
