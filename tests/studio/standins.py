"""Local stand-ins for the vendors: their sign-in, their APIs and the claude program.

They speak the formats of the official SDKs and documents, and a small script decides what the
"model" says. No test talks to a vendor or uses a real account.
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import io
import json
import secrets
import sys
import textwrap
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from threading import Thread
from typing import Any
from urllib.parse import urlencode

import jwt
import uvicorn
from cryptography.hazmat.primitives.asymmetric import rsa
from PIL import Image
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse, RedirectResponse, Response, StreamingResponse
from starlette.routing import Route

from forge_studio.studio.accounts.chatgpt import Endpoints


@dataclass
class Say:
    """One answer of a model: some text, then maybe tool calls."""

    text: str = ""
    calls: list[tuple[str, dict[str, Any]]] = field(default_factory=list)


# (instructions, the whole request as text, how many answers this turn already had) -> answer
Brain = Callable[[str, str, int], Say]


Refusal = tuple[int, dict[str, Any]]


def quiet(_i: str, _r: str, _n: int) -> Say:
    return Say("Hello from the stand-in.")


class Vendor:
    """Both vendors on one port: /openai/... and /anthropic/..."""

    def __init__(self) -> None:
        self.brain: Brain = quiet
        self.pace = 0.0  # seconds before each piece of an answer
        self.url = ""
        self.requests: list[tuple[str, dict[str, Any], dict[str, str]]] = []
        self.drawings: list[dict[str, Any]] = []
        self.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        self.scope = "openid profile email offline_access resource.invoke chatgpt.tokens.use.direct"
        self.subject = "user-1"
        self.email = "someone@example.com"
        self.denies = False
        self.nonce_override: str | None = None
        self.token_life = 3600
        self.refresh_error: str | None = None
        self.fails_with: tuple[int, dict[str, Any]] | None = None
        self.stream_failure: str | None = None
        # What a request costs to read, as (all tokens, those of them that were kept from before).
        self.reads: Callable[[str], tuple[int, int]] | None = None
        # Status 200: the refusal comes inside the stream, as the plan of ChatGPT does it.
        self.refuses: Callable[[str], Refusal | None] = lambda _request: None
        self.strict = False  # refuses fields that it does not know
        self.names_no_models = False  # its list of models
        self.blind = False  # refuses every picture
        self.hangs_up = 0  # so many of the next answers break off in the middle
        self.garbles = 0  # so many of the next answers of Claude hold a call that is not JSON
        self.one_index = False  # every tool call of an answer has the index 0, as Gemini does it
        self.revoked: list[str] = []
        self.valid_access: set[str] = set()
        self._codes: dict[str, dict[str, str]] = {}
        self._refresh: set[str] = set()

    # --- sign in ---------------------------------------------------------------------------

    @property
    def endpoints(self) -> Endpoints:
        return Endpoints(
            issuer=f"{self.url}/openai", authorize=f"{self.url}/openai/authorize",
            token=f"{self.url}/openai/token", keys=f"{self.url}/openai/jwks",
            discovery=f"{self.url}/openai/discovery", api=f"{self.url}/openai/v1",
        )  # fmt: skip

    async def authorize(self, request: Request) -> Response:
        query = dict(request.query_params)
        self.requests.append(("authorize", query, {}))
        back = {"state": query["state"]}
        if self.denies:
            back["error"] = "access_denied"
        else:
            client = query["client_id"]
            if client == "dynamic_agent_client":
                client = f"oaiapp_{secrets.token_hex(4)}"
                back["client_id"] = client
            code = secrets.token_hex(8)
            self._codes[code] = {**query, "client_id": client}
            back |= {"code": code, "scope": self.scope}
        return RedirectResponse(f"{query['redirect_uri']}?{urlencode(back)}")

    async def token(self, request: Request) -> Response:
        form = {k: str(v) for k, v in (await request.form()).items()}
        self.requests.append(("token", form, {}))
        nonce = ""
        if form["grant_type"] == "authorization_code":
            asked = self._codes.pop(form["code"], None)
            digest = hashlib.sha256(form["code_verifier"].encode()).digest()
            challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode()
            same = ("client_id", "redirect_uri", "resource")
            if (
                asked is None
                or challenge != asked["code_challenge"]
                or any(form[name] != asked[name] for name in same)
            ):
                return JSONResponse({"error": "invalid_grant"}, 400)
            nonce = asked["nonce"]
        elif self.refresh_error or form["refresh_token"] not in self._refresh:
            return JSONResponse({"error": self.refresh_error or "refresh_token_reused"}, 400)
        else:
            self._refresh.discard(form["refresh_token"])
        access, refresh = f"at-{secrets.token_hex(8)}", f"rt-{secrets.token_hex(8)}"
        self.valid_access.add(access)
        self._refresh.add(refresh)
        now = int(time.time())
        claims = {
            "iss": f"{self.url}/openai", "aud": form["client_id"], "sub": self.subject,
            "email": self.email, "iat": now, "exp": now + 3600,
            "nonce": self.nonce_override or nonce,
        }  # fmt: skip
        return JSONResponse(
            {
                "access_token": access, "refresh_token": refresh, "token_type": "Bearer",
                "expires_in": self.token_life, "scope": self.scope,
                "id_token": jwt.encode(claims, self.key, "RS256", headers={"kid": "k1"}),
            }
        )  # fmt: skip

    async def jwks(self, _: Request) -> Response:
        public = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(self.key.public_key()))
        return JSONResponse({"keys": [{**public, "kid": "k1", "alg": "RS256", "use": "sig"}]})

    async def discovery(self, _: Request) -> Response:
        return JSONResponse({"revocation_endpoint": f"{self.url}/openai/revoke"})

    async def revoke(self, request: Request) -> Response:
        self.revoked.append(str((await request.form())["token"]))
        return Response()

    # --- OpenAI ----------------------------------------------------------------------------

    def _token_of(self, request: Request) -> str:
        return request.headers.get("authorization", "").removeprefix("Bearer ")

    async def openai_models(self, request: Request) -> Response:
        if self._token_of(request).startswith("sk-"):
            data = [{"id": i, "object": "model", "created": 1, "owned_by": "x"}
                    for i in ("gpt-9", "tts-1")]  # fmt: skip
            return JSONResponse({"object": "list", "data": data})
        return JSONResponse(
            {
                "models": [
                    {"slug": "plan-a", "display_name": "Plan A", "visibility": "list"},
                    {"slug": "hidden", "display_name": "Hidden", "visibility": "hide"},
                ]
            }
        )

    async def images(self, request: Request) -> Response:
        """A picture of one colour, with the use that the documentation shows."""
        if request.headers["content-type"].startswith("multipart/"):
            form = await request.form()
            asked: dict[str, Any] = {k: v for k, v in form.items() if isinstance(v, str)}
            files = [v for v in form.values() if not isinstance(v, str)]
            asked["sent"] = [(f.filename, (await f.read())[:4]) for f in files]
        else:
            asked = await request.json()
        self.drawings.append(asked)
        if "forbidden" in asked["prompt"]:
            error = {
                "message": "It was refused by the safety system.",
                "code": "moderation_blocked",
            }
            return JSONResponse({"error": error}, status_code=400)
        width, height = (int(n) for n in asked["size"].split("x"))
        out = io.BytesIO()
        Image.new("RGB", (width, height), (200, 40, 40)).save(out, "PNG")
        used = {"input_tokens": 50, "output_tokens": 824, "total_tokens": 874,
                "input_tokens_details": {"text_tokens": 50, "image_tokens": 0}}  # fmt: skip
        data = [{"b64_json": base64.b64encode(out.getvalue()).decode()}]
        return JSONResponse({"created": 1, "data": data, "usage": used})

    async def responses(self, request: Request) -> Response:
        body = await request.json()
        self.requests.append(("responses", body, dict(request.headers)))
        token = self._token_of(request)
        if not token.startswith("sk-good") and token not in self.valid_access:
            return JSONResponse({"error": {"message": "no", "code": "invalid_api_key"}}, 401)
        if self.fails_with:
            return JSONResponse(self.fails_with[1], self.fails_with[0])
        request_text = json.dumps(body["input"])
        failure = self.stream_failure and {"code": self.stream_failure, "message": "limit"}
        if refused := self.refuses(request_text):
            if refused[0] != 200:
                return JSONResponse(refused[1], refused[0])
            failure = refused[1]["error"]
        done = sum(1 for item in body["input"] if item.get("type") == "function_call_output")
        answer = Say() if failure else self.brain(body["instructions"], request_text, done)
        read = self._read(request_text, 100)
        return StreamingResponse(
            self._line(self._openai_stream(answer, read, failure or None)),
            media_type="text/event-stream",
        )

    async def _line(self, pieces: Any) -> Any:
        """The connection to a service, which can break."""
        breaks, self.hangs_up = self.hangs_up > 0, max(self.hangs_up - 1, 0)
        number = 0
        async for piece in pieces:
            await asyncio.sleep(self.pace)
            yield piece
            number += 1
            if breaks and number == 4:
                raise ConnectionResetError

    def _read(self, request_text: str, usual: int) -> tuple[int, int]:
        return self.reads(request_text) if self.reads else (usual, 0)

    async def _openai_stream(
        self, answer: Say, read: tuple[int, int], failure: dict[str, Any] | None
    ) -> Any:
        number = 0

        def event(kind: str, **data: Any) -> bytes:
            nonlocal number
            number += 1
            body = {"type": kind, "sequence_number": number, **data}
            return f"event: {kind}\ndata: {json.dumps(body)}\n\n".encode()

        output: list[dict[str, Any]] = []
        base = {"id": "resp_1", "object": "response", "created_at": 1, "model": "m",
                "parallel_tool_calls": True, "tool_choice": "auto", "tools": []}  # fmt: skip
        yield event("response.created", response={**base, "status": "in_progress", "output": []})
        if failure:
            yield event("response.failed",
                        response={**base, "status": "failed", "output": [], "error": failure})  # fmt: skip
            return
        if answer.text:
            for piece in textwrap.wrap(
                answer.text, 12, drop_whitespace=False, replace_whitespace=False
            ):
                yield event("response.output_text.delta", item_id="msg_1", output_index=0,
                            content_index=0, delta=piece, logprobs=[])  # fmt: skip
            item = {"id": "msg_1", "type": "message", "role": "assistant", "status": "completed",
                    "content": [{"type": "output_text", "text": answer.text, "annotations": []}]}  # fmt: skip
            output.append(item)
        for name, arguments in answer.calls:
            call = {"id": f"fc_{secrets.token_hex(3)}", "type": "function_call", "name": name,
                    "namespace": "forge", "call_id": f"call_{secrets.token_hex(3)}",
                    "arguments": json.dumps(arguments), "status": "completed"}  # fmt: skip
            output.append(call)
        for index, item in enumerate(output):
            yield event("response.output_item.done", output_index=index, item=item)
        usage = {"input_tokens": read[0], "output_tokens": 20, "total_tokens": read[0] + 20,
                 "input_tokens_details": {"cached_tokens": read[1]},
                 "output_tokens_details": {"reasoning_tokens": 0}}  # fmt: skip
        yield event("response.completed",
                    response={**base, "status": "completed", "output": output, "usage": usage})  # fmt: skip

    # --- those who copy Chat Completions -----------------------------------------------------

    async def chat_models(self, _: Request) -> Response:
        if self.names_no_models:
            return JSONResponse({"error": {"message": "Not found"}}, 404)
        data = [{"id": i, "object": "model", "created": 1, "owned_by": "x"}
                for i in ("big", "small:free")]  # fmt: skip
        return JSONResponse({"object": "list", "data": data})

    async def chat(self, request: Request) -> Response:
        body = await request.json()
        self.requests.append(("chat", body, dict(request.headers)))
        if self.fails_with:
            return JSONResponse(self.fails_with[1], self.fails_with[0])
        if self.blind and "image_url" in json.dumps(body["messages"]):
            return JSONResponse({"error": {"message": "image input is not supported"}}, 400)
        if self.strict and "stream_options" in body:
            return JSONResponse({"error": {"message": "stream_options: unknown field"}}, 400)
        request_text = json.dumps(body["messages"][1:])
        if refused := self.refuses(request_text):
            return JSONResponse(refused[1], refused[0])
        done = sum(1 for m in body["messages"] if m["role"] == "tool")
        answer = self.brain(body["messages"][0]["content"], request_text, done)
        left = {"x-ratelimit-limit-requests": "30", "x-ratelimit-remaining-requests": "2",
                "x-ratelimit-reset-requests": "2m59.5s"}  # fmt: skip
        return StreamingResponse(
            self._line(self._chat_stream(answer, self._read(request_text, 70))),
            media_type="text/event-stream", headers=left,
        )  # fmt: skip

    async def _chat_stream(self, answer: Say, read: tuple[int, int]) -> Any:
        def chunk(delta: dict[str, Any], reason: str | None = None) -> bytes:
            body = {"id": "c1", "object": "chat.completion.chunk", "created": 1, "model": "big",
                    "choices": [{"index": 0, "delta": delta, "finish_reason": reason}]}  # fmt: skip
            return f"data: {json.dumps(body)}\n\n".encode()

        yield chunk({"role": "assistant", "content": "", "reasoning_content": "Let me "})
        yield chunk({"reasoning_content": "think."})
        for piece in textwrap.wrap(
            answer.text, 12, drop_whitespace=False, replace_whitespace=False
        ):
            yield chunk({"content": piece})
        for index, (name, arguments) in enumerate(answer.calls):
            text, place = json.dumps(arguments), 0 if self.one_index else index
            first = {"index": place, "id": f"call_{index}", "type": "function",
                     "function": {"name": name, "arguments": text[:5]},
                     "extra_content": {"google": {"thought_signature": "sig"}}}  # fmt: skip
            yield chunk({"tool_calls": [first]})
            yield chunk({"tool_calls": [{"index": place, "function": {"arguments": text[5:]}}]})
        yield chunk({}, "tool_calls" if answer.calls else "stop")
        usage: dict[str, Any] = {
            "prompt_tokens": read[0], "completion_tokens": 7, "total_tokens": read[0] + 7,
        }  # fmt: skip
        if read[1]:  # many of them never say it
            usage["prompt_tokens_details"] = {"cached_tokens": read[1]}
        body = {"id": "c1", "object": "chat.completion.chunk", "created": 1, "model": "big",
                "choices": [], "usage": usage}  # fmt: skip
        yield f"data: {json.dumps(body)}\n\ndata: [DONE]\n\n".encode()

    # --- Anthropic -------------------------------------------------------------------------

    async def anthropic_models(self, _: Request) -> Response:
        model = {"type": "model", "id": "claude-x", "display_name": "Claude X",
                 "created_at": "2026-01-01T00:00:00Z"}  # fmt: skip
        return JSONResponse({"data": [model], "has_more": False, "first_id": "claude-x",
                             "last_id": "claude-x"})  # fmt: skip

    async def messages(self, request: Request) -> Response:
        body = await request.json()
        self.requests.append(("messages", body, dict(request.headers)))
        sent = request.headers.get("x-api-key") or self._token_of(request)
        if not sent.startswith("sk-ant-good"):
            error = {"type": "authentication_error", "message": "invalid x-api-key"}
            return JSONResponse({"type": "error", "error": error}, 401)
        done = sum(
            1 for message in body["messages"] if isinstance(message["content"], list)
            for block in message["content"] if block.get("type") == "tool_result"
        )  # fmt: skip
        system = body.get("system", "")
        request_text = json.dumps(body["messages"])
        if refused := self.refuses(request_text):
            return JSONResponse(refused[1], refused[0])
        answer = self.brain(
            system if isinstance(system, str) else json.dumps(system), request_text, done
        )
        prefix = "mcp__forge__" if any(
            t.get("name", "").startswith("mcp__forge__") for t in body.get("tools", [])
        ) else ""  # fmt: skip
        garbled, self.garbles = self.garbles > 0, max(self.garbles - 1, 0)
        return StreamingResponse(
            self._line(
                anthropic_stream(
                    answer, prefix, body["model"], self._read(request_text, 100), garbled
                )
            ),
            media_type="text/event-stream",
        )


async def anthropic_stream(
    answer: Say, prefix: str, model: str, read: tuple[int, int], garbled: bool = False
) -> Any:
    def event(kind: str, **data: Any) -> bytes:
        return f"event: {kind}\ndata: {json.dumps({'type': kind, **data})}\n\n".encode()

    usage = {"input_tokens": read[0] - read[1], "cache_read_input_tokens": read[1],
             "output_tokens": 1}  # fmt: skip
    yield event("message_start", message={
        "id": f"msg_{secrets.token_hex(4)}", "type": "message", "role": "assistant", "content": [],
        "model": model, "stop_reason": None, "stop_sequence": None, "usage": usage})  # fmt: skip
    index = 0
    if answer.text:
        yield event("content_block_start", index=0, content_block={"type": "text", "text": ""})
        for piece in textwrap.wrap(
            answer.text, 12, drop_whitespace=False, replace_whitespace=False
        ):
            yield event("content_block_delta", index=0, delta={"type": "text_delta", "text": piece})
        yield event("content_block_stop", index=0)
        index = 1
    for name, arguments in answer.calls:
        block = {"type": "tool_use", "id": f"toolu_{secrets.token_hex(6)}", "name": prefix + name,
                 "input": {}}  # fmt: skip
        yield event("content_block_start", index=index, content_block=block)
        said = '{"query" oh no' if garbled else json.dumps(arguments)
        delta = {"type": "input_json_delta", "partial_json": said}
        yield event("content_block_delta", index=index, delta=delta)
        yield event("content_block_stop", index=index)
        index += 1
    reason = "tool_use" if answer.calls else "end_turn"
    yield event("message_delta", delta={"stop_reason": reason, "stop_sequence": None},
                usage={"output_tokens": 20})  # fmt: skip
    yield event("message_stop")


@contextmanager
def vendor_running(port: int) -> Iterator[Vendor]:
    vendor = Vendor()
    vendor.url = f"http://127.0.0.1:{port}"
    app = Starlette(
        routes=[
            Route("/openai/authorize", vendor.authorize),
            Route("/openai/token", vendor.token, methods=["POST"]),
            Route("/openai/jwks", vendor.jwks),
            Route("/openai/discovery", vendor.discovery),
            Route("/openai/revoke", vendor.revoke, methods=["POST"]),
            Route("/openai/v1/models", vendor.openai_models),
            Route("/openai/v1/responses", vendor.responses, methods=["POST"]),
            Route("/openai/v1/images/generations", vendor.images, methods=["POST"]),
            Route("/openai/v1/images/edits", vendor.images, methods=["POST"]),
            Route("/chat/v1/models", vendor.chat_models),
            Route("/chat/v1/chat/completions", vendor.chat, methods=["POST"]),
            Route("/anthropic/v1/models", vendor.anthropic_models),
            Route("/anthropic/v1/messages", vendor.messages, methods=["POST"]),
        ]
    )
    server = uvicorn.Server(uvicorn.Config(app, port=port, log_level="error"))
    thread = Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.01)
    try:
        yield vendor
    finally:
        server.should_exit = True
        thread.join(5)


# --- the claude program -------------------------------------------------------------------------

PROGRAM = '''\
#!{python} -X utf8
"""Stand-in for Claude Code: same flags, same output lines, real MCP calls, scripted answers."""
import asyncio, json, os, sys
from pathlib import Path

HERE = Path({folder!r})
def out(**message):
    print(json.dumps(message), flush=True)

if sys.argv[1:] == ["--version"]:
    print("2.1.354 (Claude Code)"); sys.exit()
if sys.argv[1:] == ["auth", "status", "--json"]:
    print(json.dumps({{"loggedIn": (HERE / "signed-in").exists(), "authMethod": "claude.ai"}}))
    sys.exit()

def value(flag):
    return sys.argv[sys.argv.index(flag) + 1]

async def main():
    import httpx2
    from mcp.client.session import ClientSession
    from mcp.client.streamable_http import streamable_http_client
    prompt = sys.stdin.read()
    (HERE / "last.json").write_text(json.dumps({{
        "settings": json.load(open(value("--settings"))) if "--settings" in sys.argv else None,
        "argv": sys.argv[1:], "prompt": prompt, "cwd": os.getcwd(),
        "instructions": Path(value("--system-prompt-file")).read_text()}}))
    script = json.loads((HERE / "script.json").read_text())
    if script.get("error"):
        out(type="assistant", message={{"content": []}}, error=script["error"])
        out(type="result", subtype="success", is_error=True, result=script.get("text", ""))
        sys.exit(1)
    if script.get("hang"):
        await asyncio.sleep(60)
    server = json.loads(Path(value("--mcp-config")).read_text())["mcpServers"]["forge"]
    header = os.path.expandvars(server["headers"]["Authorization"])
    async with httpx2.AsyncClient(headers={{"Authorization": header}}, timeout=60) as http:
        async with streamable_http_client(server["url"], http_client=http) as streams:
            async with ClientSession(streams[0], streams[1]) as session:
                await session.initialize()
                names = [t.name for t in (await session.list_tools()).tools]
                (HERE / "tools.json").write_text(json.dumps(names))
                out(type="system", subtype="init", model="claude-stand-in",
                    mcp_servers=[{{"name": "forge", "status": "connected"}}])
                results = []
                for step in script["steps"]:
                    if step.get("error"):
                        out(type="assistant", message={{"content": []}}, error=step["error"])
                        continue
                    out(type="stream_event", parent_tool_use_id=None, event={{
                        "type": "message_start", "message": {{"usage": {{
                            "input_tokens": 50, "cache_read_input_tokens": step.get("kept", 0)}}}}}})
                    if step.get("text"):
                        out(type="stream_event", parent_tool_use_id=None, event={{
                            "type": "content_block_delta",
                            "delta": {{"type": "text_delta", "text": step["text"]}}}})
                    out(type="stream_event", parent_tool_use_id=None, event={{
                        "type": "message_delta", "usage": {{"output_tokens": 9}}}})
                    for name, arguments in step.get("calls", []):
                        got = await session.call_tool(name, arguments)
                        results.append({{"error": got.is_error,
                                        "kinds": [c.type for c in got.content],
                                        "text": got.content[0].text}})
                (HERE / "results.json").write_text(json.dumps(results))
    out(type="result", subtype="success", is_error=False, result="done", total_cost_usd=0.01)

asyncio.run(main())
'''


class ClaudeProgram:
    def __init__(self, folder: Path) -> None:
        folder.mkdir(parents=True, exist_ok=True)
        self.folder = folder
        self.path = folder / "claude"
        # On Windows the maker below puts the interpreter's path in; it knows only the plain name.
        python = "python" if sys.platform == "win32" else sys.executable
        self.path.write_text(PROGRAM.format(python=python, folder=str(folder)), encoding="utf-8")
        self.path.chmod(0o755)
        if sys.platform == "win32":  # it starts no scripts, so wrap it the way pip does
            from pip._vendor.distlib.scripts import ScriptMaker

            source = folder / "source"
            source.mkdir(exist_ok=True)
            self.path.replace(source / "claude.py")
            maker = ScriptMaker(str(source), str(folder))
            maker.variants, maker.clobber = {""}, True
            made = maker.make("claude.py")
            self.path = next(Path(m) for m in made if m.endswith(".exe"))
        self.sign_in()
        self.steps({"text": "Hello from the program."})

    def sign_in(self, yes: bool = True) -> None:
        marker = self.folder / "signed-in"
        marker.touch() if yes else marker.unlink(missing_ok=True)

    def steps(self, *steps: dict[str, Any], **extra: Any) -> None:
        (self.folder / "script.json").write_text(json.dumps({"steps": steps, **extra}))

    def saw(self, name: str) -> Any:
        return json.loads((self.folder / f"{name}.json").read_text())
