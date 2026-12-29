"""ChatGPT through OpenAI's Responses API, with the user's plan or with an API key.

The plan accepts fewer request fields than a key (developers.openai.com/siwc, "Preview
limitations"), so both use only those: no stored state, always streamed, tools in a namespace.
"""

from __future__ import annotations

import base64
import json
from collections.abc import Awaitable, Callable, Iterable
from typing import TYPE_CHECKING, Any

import openai

from forge_studio.adapters_nonmcp.schemas import to_openai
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
from forge_studio.studio.reasoning import PRICES, nearest, openai_levels
from forge_studio.studio.turn import Image, ToolOutcome, Turn
from forge_studio.tools.registry import ToolDefinition

if TYPE_CHECKING:
    from openai.types.responses import ResponseFunctionToolCall, ResponseOutputItem

log = get_logger("studio.openai")
NAMESPACE = "forge"
NAMESPACE_ABOUT = "Tools that build, inspect, render and export 3D objects in the user's Blender."
LIMIT_REACHED = "subscription_sharing_usage_limit_exceeded"
NOT_ELIGIBLE = "subscription_sharing_user_not_eligible"
OUT_OF_CREDIT = "insufficient_quota"
OVERLOADED_CODES = ("server_error", "server_is_overloaded", "slow_down")
# Used only when the account does not list its models.
DEFAULT_MODEL = "gpt-6.2-sol"

Token = Callable[[], Awaitable[str]]


class OpenAIEngine:
    def __init__(self, token: Token, *, plan: bool, base_url: str | None = None) -> None:
        self._token = token
        self._plan = plan
        self._base_url = base_url

    async def _client(self) -> openai.AsyncOpenAI:
        return openai.AsyncOpenAI(
            api_key=await self._token(),
            base_url=self._base_url,
            max_retries=0 if self._plan else 2,  # as OpenAI's examples for the plan do
        )

    # --- models ---------------------------------------------------------------------------

    async def models(self) -> list[dict[str, str]]:
        async with await self._client() as client:
            try:
                if self._plan:  # the plan's list has its own shape
                    answer = await client.get("/models", cast_to=object)
                    listed = answer.get("models", []) if isinstance(answer, dict) else []
                    return [
                        {"id": str(m["slug"]), "name": str(m.get("display_name") or m["slug"])}
                        for m in listed
                        if isinstance(m, dict) and m.get("visibility") == "list" and "slug" in m
                    ]
                found = [model.id async for model in client.models.list()]
            except openai.OpenAIError as exc:
                raise explain(exc, self._plan) from exc
        chat = [id_ for id_ in found if id_.startswith("gpt-")]
        return [{"id": id_, "name": id_} for id_ in sorted(chat, reverse=True)]

    async def _default_model(self) -> str:
        if self._plan:
            listed = await self.models()
            if listed:
                return listed[0]["id"]  # OpenAI's own order
        return DEFAULT_MODEL

    async def thinking(self, model: str | None) -> Thinking:
        model = model or await self._default_model()
        price = None if self._plan else PRICES.get(model)
        return Thinking(model, openai_levels(model), price)

    # --- a turn ---------------------------------------------------------------------------

    async def run(self, brief: Brief, turn: Turn) -> None:
        model = brief.model or await self._default_model()
        turn.message.model = model
        turn.takes_more = True
        known = len(turn.tools)
        request: dict[str, Any] = {
            "model": model, "instructions": brief.instructions, "tools": _tools(brief.tools),
        }  # fmt: skip
        effort = nearest(openai_levels(model), brief.level)
        if effort is not None:
            turn.message.level = effort[0]
            request["reasoning"] = {"effort": effort[1]}
        asked = [
            *(_picture(p) for p in brief.pictures),
            {"type": "input_text", "text": brief.prompt},
        ]
        history: list[Any] = [{"role": "user", "content": asked}]
        while True:
            if len(turn.tools) > known:  # it opened some
                known, request["tools"] = len(turn.tools), _tools(turn.tools.values())
            items = await self._answer(request, history, turn)
            history += [item.to_dict(mode="json") for item in items]
            calls: list[ResponseFunctionToolCall] = [i for i in items if i.type == "function_call"]
            if not calls:
                return
            for call in calls:
                outcome = await self._call(call, turn)
                history.append(
                    {
                        "type": "function_call_output",
                        "call_id": call.call_id,
                        "output": _output(outcome),
                    }
                )
            turn.next_answer()
            if turn.full:
                raise too_long()

    async def _answer(
        self, request: dict[str, Any], history: list[Any], turn: Turn
    ) -> list[ResponseOutputItem]:
        """One response, complete. Only ``response.completed`` means that it is."""
        items: list[ResponseOutputItem] = []
        try:
            async with (
                await self._client() as client,
                await client.responses.create(
                    **request, input=history, store=False, stream=True,
                    include=["reasoning.encrypted_content"],
                ) as stream,
            ):  # fmt: skip
                turn.tell_limits(windows_in(stream.response.headers))
                async for event in stream:
                    if event.type == "response.output_text.delta":
                        turn.add_text(event.delta)
                    elif event.type == "response.output_item.done":
                        items.append(event.item)
                    elif event.type == "response.completed":
                        usage = event.response.usage
                        if usage is not None:
                            again = usage.input_tokens_details
                            turn.add_usage(
                                usage.input_tokens, usage.output_tokens,
                                (again.cached_tokens or 0) if again else 0,
                            )  # fmt: skip
                        return items
                    elif event.type == "response.failed":
                        error = event.response.error
                        raise _from_code(
                            error.code if error else "", error.message if error else "", self._plan
                        )
                    elif event.type == "response.incomplete":
                        details = event.response.incomplete_details
                        reason = details.reason if details else None
                        raise AccountError(
                            f"ChatGPT stopped early ({reason or 'unknown'}).",
                            hint="Ask it to continue, or ask for a smaller step.",
                            code=DECLINED if declines(reason) else UNFINISHED,
                        )
                    elif event.type == "error":
                        raise _from_code(event.code or "", event.message, self._plan)
        except openai.OpenAIError as exc:
            raise explain(exc, self._plan) from exc
        raise AccountError("The connection to ChatGPT ended early.", hint="Try again.",
                           code=NO_CONNECTION)  # fmt: skip

    @staticmethod
    async def _call(call: ResponseFunctionToolCall, turn: Turn) -> ToolOutcome:
        try:
            arguments = json.loads(call.arguments or "{}")
            if not isinstance(arguments, dict):
                raise ValueError
        except ValueError:
            return ToolOutcome("The arguments were not a JSON object. Try again.", ok=False)
        return await turn.call_tool(call.name, arguments)


def _tools(tools: Iterable[ToolDefinition]) -> list[dict[str, Any]]:
    listed = [to_openai(tool) for tool in tools]
    if not listed:
        return []
    return [
        {"type": "namespace", "name": NAMESPACE, "description": NAMESPACE_ABOUT, "tools": listed}
    ]


def _output(outcome: ToolOutcome) -> str | list[dict[str, str]]:
    if not outcome.images:
        return outcome.text
    return [{"type": "input_text", "text": outcome.text}, *(_picture(i) for i in outcome.images)]


def _picture(image: Image) -> dict[str, str]:
    data = base64.b64encode(image.data).decode()
    return {
        "type": "input_image",
        "detail": "auto",
        "image_url": f"data:{image.mime};base64,{data}",
    }


def _from_code(code: str, message: str, plan: bool) -> AccountError:
    if code == LIMIT_REACHED:
        return AccountError(
            "You reached a ChatGPT usage limit.",
            hint="It can be your plan's limit or the one set for this app. Review it in ChatGPT.",
            action="manage_usage", code="USAGE_LIMIT",
        )  # fmt: skip
    if code == NOT_ELIGIBLE:
        return AccountError(
            "Your ChatGPT plan or workspace does not allow use in other apps.",
            hint="Connect an OpenAI API key instead; that is billed separately.",
        )
    if code == OUT_OF_CREDIT:
        return AccountError(
            "This OpenAI API key has no credit left.", hint="Add credit at platform.openai.com.",
            code="USAGE_LIMIT",
        )  # fmt: skip
    if says_too_long(f"{code} {message}"):
        return too_long()
    log.warning("OpenAI answered with %s", code or "an unnamed error")
    who = "ChatGPT" if plan else "OpenAI"
    return AccountError(f"{who} could not answer: {(message or code or 'unknown error')[:300]}",
                        code=DECLINED if declines(code)
                        else OVERLOADED if code in OVERLOADED_CODES else None)  # fmt: skip


def explain(exc: openai.OpenAIError, plan: bool) -> AccountError:
    if isinstance(exc, openai.APIConnectionError):
        return AccountError("OpenAI cannot be reached.", hint="Check the internet connection.",
                                code=NO_CONNECTION)  # fmt: skip
    if not isinstance(exc, openai.APIStatusError):
        return AccountError("OpenAI's answer could not be read.", hint="Try again.")
    body = exc.body if isinstance(exc.body, dict) else {}
    code = str(exc.code or body.get("code") or "")
    message = str(body.get("message") or body.get("detail") or exc.message)
    if isinstance(exc, openai.AuthenticationError) and not code.startswith("subscription_"):
        if plan:
            return AccountError("ChatGPT did not accept your sign-in.", hint="Sign in again.",
                                action="connect")  # fmt: skip
        return AccountError("OpenAI did not accept this API key.", hint="Check or replace it.",
                            action="connect")  # fmt: skip
    error = _from_code(code, message, plan)
    if isinstance(exc, openai.RateLimitError):  # whatever it calls it, it is used up for now
        error.code, error.back_at = "USAGE_LIMIT", back_at(exc.response.headers)
    elif exc.status_code >= SERVER_TROUBLE:
        error.code = OVERLOADED
    return error
