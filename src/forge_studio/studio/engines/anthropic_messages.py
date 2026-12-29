"""Claude through Anthropic's Messages API, with the user's own API key."""

from __future__ import annotations

import base64
from typing import TYPE_CHECKING, Any

import anthropic

from forge_studio.adapters_nonmcp.schemas import to_anthropic
from forge_studio.errors import AccountError
from forge_studio.studio.accounts.reach import NO_CONNECTION
from forge_studio.studio.engines.base import (
    DECLINED,
    OVERLOADED,
    SERVER_TROUBLE,
    UNFINISHED,
    Brief,
    Thinking,
    says_too_long,
    too_long,
)
from forge_studio.studio.limits import back_at, windows_in
from forge_studio.studio.reasoning import PRICES, Levels, claude_levels, from_efforts, nearest
from forge_studio.studio.turn import Image, ToolOutcome, Turn

if TYPE_CHECKING:
    from anthropic.types.beta import BetaMessage

DEFAULT_MODEL = "claude-opus-5-6"
MAX_OUTPUT_TOKENS = 32_000
BROKEN_CALLS_ALLOWED = 2
TOO_MANY_BYTES = 413  # the pictures of long work can weigh more than a request may
FALLBACK_BETA = "server-side-fallback-2026-07-01"
# Models whose requests may name a fallback for a declined request.
WITH_FALLBACK = ("claude-fable-5-2", "claude-fable-5-1", "claude-opus-5-6", "claude-opus-5-5",
                 "claude-opus-5", "claude-sonnet-5-6", "claude-sonnet-5-5")  # fmt: skip

_LEVELS: dict[str, Levels] = {}


class AnthropicEngine:
    def __init__(self, key: str, *, base_url: str | None = None) -> None:
        self._key = key
        self._base_url = base_url

    def _client(self) -> anthropic.AsyncAnthropic:
        return anthropic.AsyncAnthropic(api_key=self._key, base_url=self._base_url)

    async def models(self) -> list[dict[str, str]]:
        async with self._client() as client:
            try:
                return [{"id": m.id, "name": m.display_name} async for m in client.models.list()]
            except anthropic.AnthropicError as exc:
                raise _explain(exc) from exc

    async def thinking(self, model: str | None) -> Thinking:
        model = model or DEFAULT_MODEL
        return Thinking(model, await self._levels(model), PRICES.get(model))

    async def _levels(self, model: str) -> Levels:
        if model not in _LEVELS:
            _LEVELS[model] = claude_levels(model) or await self._ask_levels(model)
        return _LEVELS[model]

    async def _ask_levels(self, model: str) -> Levels:
        """A model that is newer than this app: Anthropic says what it can do."""
        async with self._client() as client:
            try:
                found = await client.models.retrieve(model)
            except anthropic.AnthropicError:
                return {}  # then nothing is sent, and the message itself tells what is wrong
        effort = found.capabilities.effort if found.capabilities else None
        if effort is None or not effort.supported:
            return {}
        names = ("low", "medium", "high", "xhigh", "max")
        said = {name: getattr(effort, name, None) for name in names}
        return from_efforts(name for name, support in said.items() if support and support.supported)

    async def run(self, brief: Brief, turn: Turn) -> None:
        model = brief.model or DEFAULT_MODEL
        turn.message.model = model
        request: dict[str, Any] = {
            "model": model,
            "max_tokens": MAX_OUTPUT_TOKENS,
            "system": brief.instructions,
            "tools": [
                {**to_anthropic(tool), "eager_input_streaming": True} for tool in brief.tools
            ],
            "cache_control": {"type": "ephemeral"},
        }
        if model in WITH_FALLBACK:
            request |= {"betas": [FALLBACK_BETA], "fallbacks": "default"}
        effort = nearest(await self._levels(model), brief.level)
        if effort is not None:
            turn.message.level = effort[0]
            request["output_config"] = {"effort": effort[1]}
            if model != "claude-opus-4-5":  # older than adaptive thinking
                request["thinking"] = {"type": "adaptive"}
        asked = [*(_picture(p) for p in brief.pictures), {"type": "text", "text": brief.prompt}]
        history: list[Any] = [{"role": "user", "content": asked}]
        broken = 0
        async with self._client() as client:
            while True:
                try:
                    answer = await self._answer(client, request, history, turn)
                except anthropic.AnthropicError as exc:
                    raise _explain(exc) from exc
                except ValueError as exc:  # a tool call that is not JSON: ask for the turn again
                    turn.take_back()
                    broken += 1
                    if broken > BROKEN_CALLS_ALLOWED:
                        raise AccountError("Claude's tool call could not be read.",
                                           hint="Try again.") from exc  # fmt: skip
                    continue
                broken = 0
                history.append({"role": "assistant", "content": answer.content})
                if answer.stop_reason != "tool_use":
                    _check_end(answer)
                    return
                results = []
                for block in answer.content:
                    if block.type == "tool_use":
                        outcome = await turn.call_tool(block.name, dict(block.input))
                        results.append(_result(block.id, outcome))
                history.append({"role": "user", "content": results})
                turn.next_answer()
                if turn.full:
                    raise too_long()

    @staticmethod
    async def _answer(
        client: anthropic.AsyncAnthropic, request: dict[str, Any], history: list[Any], turn: Turn
    ) -> BetaMessage:
        async with client.beta.messages.stream(**request, messages=history) as stream:
            turn.tell_limits(windows_in(stream.response.headers))
            async for event in stream:
                if event.type == "text":
                    turn.add_text(event.text)
            answer = await stream.get_final_message()
        usage = answer.usage
        again = usage.cache_read_input_tokens or 0
        turn.add_usage(
            usage.input_tokens + (usage.cache_creation_input_tokens or 0) + again,
            usage.output_tokens,
            again,
        )
        return answer


def _check_end(answer: BetaMessage) -> None:
    if answer.stop_reason == "refusal":
        raise AccountError("Claude declined this request.", hint="Say it differently.",
                           code=DECLINED)  # fmt: skip
    if answer.stop_reason not in ("end_turn", "stop_sequence"):
        raise AccountError(
            f"Claude stopped early ({answer.stop_reason}).",
            hint="Ask it to continue, or ask for a smaller step.", code=UNFINISHED,
        )  # fmt: skip


def _picture(image: Image) -> dict[str, Any]:
    data = base64.b64encode(image.data).decode()
    return {"type": "image", "source": {"type": "base64", "media_type": image.mime, "data": data}}


def _result(call_id: str, outcome: ToolOutcome) -> dict[str, Any]:
    content: list[dict[str, Any]] = [{"type": "text", "text": outcome.text}]
    if outcome.ok:  # an error result may only hold text
        content += [_picture(image) for image in outcome.images]
    return {
        "type": "tool_result", "tool_use_id": call_id, "content": content,
        "is_error": not outcome.ok,
    }  # fmt: skip


def _explain(exc: anthropic.AnthropicError) -> AccountError:
    if isinstance(exc, anthropic.APIConnectionError):
        return AccountError("Anthropic cannot be reached.", hint="Check the internet connection.",
                                code=NO_CONNECTION)  # fmt: skip
    if isinstance(exc, anthropic.AuthenticationError):
        return AccountError("Anthropic did not accept this API key.", hint="Check or replace it.",
                            action="connect")  # fmt: skip
    if isinstance(exc, anthropic.RateLimitError):
        return AccountError("Your Anthropic account reached its rate limit.",
                            hint="Wait a little and try again.", code="USAGE_LIMIT",
                            back_at=back_at(exc.response.headers))  # fmt: skip
    if isinstance(exc, anthropic.APIStatusError):
        body = exc.body if isinstance(exc.body, dict) else {}
        error = body.get("error")
        said = error.get("message") if isinstance(error, dict) else None
        message = str(said or exc.message)
        if exc.status_code == TOO_MANY_BYTES or says_too_long(message):
            return too_long()
        return AccountError(f"Claude could not answer: {message[:300]}",
                            code=OVERLOADED if exc.status_code >= SERVER_TROUBLE else None)  # fmt: skip
    return AccountError("Anthropic's answer could not be read.", hint="Try again.")
