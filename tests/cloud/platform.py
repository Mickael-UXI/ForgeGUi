"""A small Supabase on this computer: a real PostgreSQL with the project's migrations, a real
PostgREST, the real Edge Function in a real Deno, and stand-ins for sign-in, storage and Discord.

Needs ``initdb`` (PostgreSQL 15 or newer), ``postgrest`` and ``deno``. FORGE_TEST_POSTGREST and
FORGE_TEST_DENO name programs that are not on the PATH.
"""

from __future__ import annotations

import base64
import contextlib
import hashlib
import json
import os
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from collections.abc import AsyncIterator, Iterator
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import httpx2
import jwt
import uvicorn
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse, RedirectResponse, Response, StreamingResponse
from starlette.routing import Route

from tests.protocol.test_transports import free_port

ROOT = Path(__file__).parents[2]
SUPABASE = ROOT / "supabase"
SECRET, PUBLIC = "sb_secret_only-for-tests", "sb_publishable_only-for-tests"
SIGNS = "a secret of at least thirty-two characters"
GUILD, ROLE, BOT = "1584818442412752989", "1584835871616798792", "bot-token"


def postgres_program(name: str) -> str | None:
    folders = sorted(Path("/usr/lib/postgresql").glob("*/bin"), reverse=True)
    return shutil.which(name, path=os.pathsep.join([*map(str, folders), os.environ["PATH"]]))


PROGRAMS = {
    "initdb": postgres_program("initdb"),
    "postgrest": os.environ.get("FORGE_TEST_POSTGREST") or shutil.which("postgrest"),
    "deno": os.environ.get("FORGE_TEST_DENO") or shutil.which("deno"),
}
MISSING = [name for name, found in PROGRAMS.items() if not found]


class Refused(Exception):
    """The database said no."""


class Database:
    def __init__(self, folder: Path) -> None:
        self.folder, self.port = folder, free_port()
        # PostgreSQL does not run as root.
        self._as = ["runuser", "-u", "postgres", "--"] if os.geteuid() == 0 else []

    def _program(self, name: str) -> str:
        found = postgres_program(name)
        assert found, name
        return found

    def start(self) -> None:
        if self._as:
            shutil.chown(self.folder, "postgres")
        data = str(self.folder / "data")
        run = lambda *args: subprocess.run([*self._as, *args], check=True, capture_output=True)  # noqa: E731
        run(self._program("initdb"), "-D", data, "-U", "postgres", "-A", "trust", "-E", "UTF8",
            "--locale=C.UTF-8", "--no-sync")  # fmt: skip
        options = f"-p {self.port} -k {self.folder} -c listen_addresses=127.0.0.1 -c fsync=off"
        run(self._program("pg_ctl"), "-D", data, "-w", "-l", str(self.folder / "log"),
            "-o", options, "start")  # fmt: skip
        self.file(Path(__file__).with_name("platform.sql"))
        for migration in sorted((SUPABASE / "migrations").glob("*.sql")):
            self.file(migration)

    def stop(self) -> None:
        subprocess.run(
            [*self._as, self._program("pg_ctl"), "-D", str(self.folder / "data"), "-m",
             "immediate", "stop"], check=False, capture_output=True,
        )  # fmt: skip

    def _psql(self, *args: str, words: str) -> str:
        done = subprocess.run(
            [self._program("psql"), "-h", "127.0.0.1", "-p", str(self.port), "-U", "postgres",
             "-X", "-q", "-At", "-v", "ON_ERROR_STOP=1", *args],
            input=words, capture_output=True, text=True, check=False,
        )  # fmt: skip
        if done.returncode:
            raise Refused(done.stderr.strip())
        return done.stdout.strip()

    def file(self, path: Path) -> None:
        self._psql("-1", "-f", "-", words=path.read_text(encoding="utf-8"))

    def sql(self, words: str) -> str:
        return self._psql(words=words)

    def as_person(self, person: str | None, words: str) -> str:
        """As the API runs it for somebody who is signed in, or for a visitor."""
        role = "authenticated" if person else "anon"
        claims = json.dumps({"sub": person or "", "role": role})
        return self.sql(
            f"begin; set local role {role}; select set_config('request.jwt.claims', '{claims}', "
            f"true) \\g /dev/null\n{words}; commit;"
        )

    def person(self, name: str = "Somebody", **told: Any) -> str:
        id_ = str(uuid.uuid4())
        self.sign_up(id_, {"full_name": name, **told})
        return id_

    def sign_up(self, id_: str, told: dict[str, Any]) -> None:
        text = json.dumps(told).replace("'", "''")
        self.sql(f"insert into auth.users (id, raw_user_meta_data) values ('{id_}', '{text}')")


class Platform:
    """The addresses that the app and the Edge Function call."""

    def __init__(self, database: Database, rest: int, function: int) -> None:
        self.db, self._rest, self._function = database, rest, function
        self.url = ""
        self.people: dict[str, dict[str, Any]] = {}  # who signs in with Discord: id -> identity
        self.next_person: str | None = None
        self.discord_id = "300000000000000001"
        self.told: dict[str, Any] = {"full_name": "Mika"}
        self.denies = False
        self.switched_on = True  # Discord, in the project's settings
        self.picture: bytes | None = None  # the avatar, at Discord's picture address
        self.scopes: list[str] = []
        self.codes: dict[str, tuple[str, str]] = {}
        self.refresh: dict[str, str] = {}
        self.token_life = 3600
        self.files: dict[str, tuple[bytes, str]] = {}
        # Discord
        self.members: dict[str, set[str]] = {}
        self.discord_says: tuple[int, int] | None = None
        self.discord_saw: list[dict[str, Any]] = []
        # the AI behind the function
        self.ai_saw: list[dict[str, Any]] = []
        self.ai_usage: dict[str, int] | None = {"prompt_tokens": 40, "completion_tokens": 7}

    def token(self, person: str) -> str:
        return jwt.encode(
            {"sub": person, "role": "authenticated", "exp": int(time.time()) + self.token_life},
            SIGNS, "HS256",
        )  # fmt: skip

    def _who(self, request: Request) -> tuple[str, str | None]:
        """The role and the person of a call, as the gateway finds them."""
        bearer = request.headers.get("authorization", "").removeprefix("Bearer ")
        if bearer:
            try:
                return "authenticated", jwt.decode(bearer, SIGNS, ["HS256"])["sub"]
            except jwt.PyJWTError:
                return "nobody", None
        key = request.headers.get("apikey")
        return {SECRET: "service_role", PUBLIC: "anon"}.get(key or "", "nobody"), None

    # --- sign-in ----------------------------------------------------------------------------

    async def settings(self, request: Request) -> Response:
        if request.headers.get("apikey") != PUBLIC:
            return JSONResponse({"message": "Invalid API key"}, 401)
        return JSONResponse({"external": {"discord": self.switched_on, "email": False}})

    async def authorize(self, request: Request) -> Response:
        query = request.query_params
        assert query["provider"] == "discord"
        assert query["code_challenge_method"] == "s256"
        self.scopes = query.get("scopes", "").split()
        back = query["redirect_to"]
        if self.denies:
            more = {"error": "access_denied", "error_description": "The user denied it"}
            return RedirectResponse(f"{back}{'&' if '?' in back else '?'}{urlencode(more)}")
        person = self.next_person or next(
            (p for p, i in self.people.items() if i["id"] == self.discord_id), None
        )
        if person is None:
            person = str(uuid.uuid4())
            self.db.sign_up(person, self.told)
        self.people[person] = {"id": self.discord_id}
        code = secrets.token_urlsafe(16)
        self.codes[code] = (person, query["code_challenge"])
        return RedirectResponse(f"{back}{'&' if '?' in back else '?'}code={code}")

    def _session(self, person: str, **more: Any) -> dict[str, Any]:
        renew = secrets.token_urlsafe(12)
        self.refresh[renew] = person
        return {
            "access_token": self.token(person), "token_type": "bearer", "expires_in": 3600,
            "expires_at": int(time.time()) + self.token_life, "refresh_token": renew,
            "user": self._user(person), **more,
        }  # fmt: skip

    def _user(self, person: str) -> dict[str, Any]:
        identity = self.people.get(person)
        found = [] if identity is None else [
            {"id": identity["id"], "provider": "discord", "identity_data":
             {"sub": identity["id"], "provider_id": identity["id"]}}
        ]  # fmt: skip
        return {"id": person, "email": "somebody@example.com", "identities": found}

    async def get_token(self, request: Request) -> Response:
        body = await request.json()
        if request.query_params["grant_type"] == "pkce":
            person, challenge = self.codes.pop(body["auth_code"], ("", ""))
            digest = hashlib.sha256(body["code_verifier"].encode()).digest()
            if base64.urlsafe_b64encode(digest).rstrip(b"=").decode() != challenge:
                return JSONResponse({"error_code": "bad_code_verifier"}, 400)
            return JSONResponse(self._session(person, provider_token=f"discord-{person}"))
        person = self.refresh.pop(body["refresh_token"], "")
        if not person:
            return JSONResponse({"error_code": "refresh_token_not_found"}, 400)
        return JSONResponse(self._session(person))

    async def user(self, request: Request) -> Response:
        role, person = self._who(request)
        if role != "authenticated" or not person or request.headers.get("apikey") != PUBLIC:
            return JSONResponse({"msg": "invalid JWT"}, 403)
        return JSONResponse(self._user(person))

    async def logout(self, request: Request) -> Response:
        _, person = self._who(request)
        self.refresh = {k: p for k, p in self.refresh.items() if p != person}
        return Response(status_code=204)

    async def remove_user(self, request: Request) -> Response:
        if self._who(request)[0] != "service_role":
            return JSONResponse({}, 403)
        self.db.sql(f"delete from auth.users where id = '{request.path_params['id']}'")
        return JSONResponse({})

    # --- data and functions -----------------------------------------------------------------

    async def _pass_on(self, request: Request, address: str, headers: dict[str, str]) -> Response:
        http = httpx2.AsyncClient(timeout=60)
        sent = http.build_request(
            request.method, address, params=list(request.query_params.multi_items()),
            headers=headers, content=await request.body(),
        )  # fmt: skip
        got = await http.send(sent, stream=True)

        async def body() -> AsyncIterator[bytes]:
            try:
                async for part in got.aiter_raw():
                    yield part
            finally:
                await got.aclose()
                await http.aclose()

        kept = {k: v for k, v in got.headers.items() if k in ("content-type", "content-range")}
        return StreamingResponse(body(), got.status_code, kept)

    async def rest(self, request: Request) -> Response:
        role, person = self._who(request)
        if role == "nobody":
            return JSONResponse({"message": "Invalid API key"}, 401)
        names = ("content-type", "accept", "prefer", "range", "accept-profile")
        headers = {k: v for k, v in request.headers.items() if k in names}
        if role != "anon":
            claims = {"role": role, "sub": person or "", "exp": int(time.time()) + 60}
            headers["authorization"] = f"Bearer {jwt.encode(claims, SIGNS, 'HS256')}"
        path = request.path_params["path"]
        return await self._pass_on(request, f"http://127.0.0.1:{self._rest}/{path}", headers)

    async def function(self, request: Request) -> Response:
        if self._who(request)[0] == "nobody":
            return JSONResponse({"code": 401, "message": "Invalid JWT"}, 401)
        address = f"http://127.0.0.1:{self._function}/forge/{request.path_params['path']}"
        headers = {k: v for k, v in request.headers.items() if k in ("authorization", "apikey")}
        return await self._pass_on(request, address, headers)

    # --- storage ----------------------------------------------------------------------------

    def _storage(self, role: str, person: str | None, words: str) -> str:
        if role == "service_role":
            return self.db.sql(words)
        return self.db.as_person(person, words)

    async def upload(self, request: Request) -> Response:
        role, person = self._who(request)
        path = request.path_params["path"]
        type_ = request.headers.get("content-type", "")
        body = await request.body()
        most, types = json.loads(self.db.sql(
            "select json_build_array(file_size_limit, allowed_mime_types) from storage.buckets"
        ))  # fmt: skip
        if len(body) > most or type_ not in types:
            return JSONResponse({"error": "invalid_mime_type"}, 400)
        try:
            self._storage(role, person, "insert into storage.objects (bucket_id, name) values "
                          f"('market', '{path}')")  # fmt: skip
        except Refused as exc:
            return JSONResponse({"error": "Unauthorized", "message": str(exc)}, 400)
        self.files[path] = (body, type_)
        return JSONResponse({"Key": f"market/{path}"})

    async def read(self, request: Request) -> Response:
        role, person = self._who(request)
        path = request.path_params["path"].removeprefix("authenticated/").removeprefix("market/")
        seen = self._storage(role, person, "select count(*) from storage.objects where bucket_id = "
                             f"'market' and name = '{path}'")  # fmt: skip
        if seen != "1" or path not in self.files:
            return JSONResponse({"error": "not_found"}, 400)
        body, type_ = self.files[path]
        wanted = request.headers.get("range")
        if wanted:
            first, last = (int(n) for n in wanted.removeprefix("bytes=").split("-"))
            part = body[first : last + 1]
            headers = {"Content-Range": f"bytes {first}-{first + len(part) - 1}/{len(body)}"}
            return Response(part, 206, headers, type_)
        return Response(body, media_type=type_)

    async def remove(self, request: Request) -> Response:
        role, person = self._who(request)
        for path in (await request.json())["prefixes"]:
            gone = self._storage(role, person, f"delete from storage.objects where name = '{path}' "
                                 "returning 1")  # fmt: skip
            if gone:
                self.files.pop(path, None)
        return JSONResponse([])

    # --- Discord ----------------------------------------------------------------------------

    async def discord(self, request: Request) -> Response:
        path = request.path_params
        body = json.loads(await request.body() or b"{}")
        self.discord_saw.append({"path": request.url.path, "body": body})
        if request.headers["authorization"] != f"Bot {BOT}" or path["guild"] != GUILD:
            return JSONResponse({"code": 0}, 401)
        if self.discord_says:
            status, code = self.discord_says
            return JSONResponse({"code": code, "message": "no"}, status)
        member = path["member"]
        if "role" in path:
            self.members[member].add(path["role"])
            return Response(status_code=204)
        owner = next(p for p, i in self.people.items() if i["id"] == member)
        if body["access_token"] != f"discord-{owner}":
            return JSONResponse({"code": 50025}, 403)
        if member in self.members:
            return Response(status_code=204)
        self.members[member] = set(body["roles"])
        return JSONResponse({"user": {"id": member}}, 201)

    async def avatar(self, _: Request) -> Response:
        return Response(self.picture or b"", 200 if self.picture else 404)

    # --- the AI behind the function -----------------------------------------------------------

    async def ai(self, request: Request) -> Response:
        body = await request.json()
        self.ai_saw.append(body)
        assert request.headers["authorization"] == "Bearer ai-key"
        if not body["stream"]:
            said = {"choices": [{"index": 0, "message": {"role": "assistant", "content": "Hello."},
                                 "finish_reason": "stop"}], "usage": self.ai_usage}  # fmt: skip
            return JSONResponse(said)

        async def stream() -> AsyncIterator[str]:
            for word in ("Hello", " from the server."):
                piece = {"index": 0, "delta": {"content": word}, "finish_reason": None}
                yield f"data: {json.dumps({'model': body['model'], 'choices': [piece]})}\n\n"
            end = {"index": 0, "delta": {}, "finish_reason": "stop"}
            yield f"data: {json.dumps({'choices': [end]})}\n\n"
            if self.ai_usage:
                yield f"data: {json.dumps({'choices': [], 'usage': self.ai_usage})}\n\n"
            yield "data: [DONE]\n\n"

        return StreamingResponse(stream(), media_type="text/event-stream")

    def app(self) -> Starlette:
        member = "/discord/guilds/{guild}/members/{member}"
        every = ["GET", "POST", "PATCH", "DELETE", "HEAD"]
        return Starlette(routes=[
            Route("/auth/v1/settings", self.settings),
            Route("/auth/v1/authorize", self.authorize),
            Route("/auth/v1/token", self.get_token, methods=["POST"]),
            Route("/auth/v1/user", self.user),
            Route("/auth/v1/logout", self.logout, methods=["POST"]),
            Route("/auth/v1/admin/users/{id}", self.remove_user, methods=["DELETE"]),
            Route("/rest/v1/{path:path}", self.rest, methods=every),
            Route("/functions/v1/forge/{path:path}", self.function, methods=every),
            Route("/storage/v1/object/market/{path:path}", self.upload, methods=["POST"]),
            Route("/storage/v1/object/market", self.remove, methods=["DELETE"]),
            Route("/storage/v1/object/{path:path}", self.read),
            Route(member, self.discord, methods=["PUT"]),
            Route(member + "/roles/{role}", self.discord, methods=["PUT"]),
            Route("/pictures/{path:path}", self.avatar),
            Route("/ai/chat/completions", self.ai, methods=["POST"]),
        ])  # fmt: skip


def _until(address: str, program: subprocess.Popen[bytes], log: Path) -> None:
    for _ in range(200):
        with contextlib.suppress(httpx2.HTTPError):
            httpx2.get(address, timeout=2)
            return
        if program.poll() is not None:
            break
        time.sleep(0.05)
    raise AssertionError(f"{address} did not start: {log.read_text()[-2000:]}")


@contextlib.contextmanager
def _program(
    args: list[str], environment: dict[str, str], address: str, log: Path
) -> Iterator[None]:
    with log.open("wb") as out:
        running = subprocess.Popen(
            args, env=os.environ | environment, stdout=out, stderr=subprocess.STDOUT
        )
        try:
            _until(address, running, log)
            yield
        finally:
            running.terminate()
            running.wait(10)


@contextlib.contextmanager
def platform_running() -> Iterator[Platform]:
    folder = Path(tempfile.mkdtemp(prefix="forge-cloud-"))  # short: sockets have a longest path
    folder.chmod(0o755)
    own, rest, function = free_port(), free_port(), free_port()
    url = f"http://127.0.0.1:{own}"
    database = Database(folder)
    platform = Platform(database, rest, function)
    platform.url = url
    server = uvicorn.Server(
        uvicorn.Config(platform.app(), port=own, log_level="error", lifespan="off")
    )
    thread = threading.Thread(target=server.run, daemon=True)
    postgrest = {
        "PGRST_DB_URI": f"postgres://authenticator@127.0.0.1:{database.port}/postgres",
        "PGRST_DB_SCHEMAS": "public", "PGRST_DB_ANON_ROLE": "anon", "PGRST_JWT_SECRET": SIGNS,
        "PGRST_SERVER_PORT": str(rest), "PGRST_SERVER_HOST": "127.0.0.1",
    }  # fmt: skip
    deno = {
        "DENO_SERVE_ADDRESS": f"tcp:127.0.0.1:{function}", "DENO_DIR": str(folder / "deno"),
        "NO_COLOR": "1", "NO_PROXY": "127.0.0.1", "SUPABASE_URL": url,
        "SUPABASE_SECRET_KEYS": json.dumps({"default": SECRET}),
        "SUPABASE_PUBLISHABLE_KEYS": json.dumps({"default": PUBLIC}),
        "DISCORD_BOT_TOKEN": BOT, "DISCORD_GUILD_ID": GUILD, "DISCORD_ROLE_ID": ROLE,
        "DISCORD_API": f"{url}/discord", "AI_BASE_URL": f"{url}/ai", "AI_API_KEY": "ai-key",
        "AI_MODELS": "small-one, large-one",
    }  # fmt: skip
    code = str(SUPABASE / "functions" / "forge" / "index.ts")
    try:
        database.start()
        thread.start()
        with (
            _program([str(PROGRAMS["postgrest"])], postgrest, f"http://127.0.0.1:{rest}",
                     folder / "postgrest.log"),
            _program([str(PROGRAMS["deno"]), "run", "--allow-net", "--allow-env", "--no-check",
                      code], deno, f"http://127.0.0.1:{function}", folder / "deno.log"),
        ):  # fmt: skip
            yield platform
    finally:
        server.should_exit = True
        thread.join(5)
        for log in ("deno.log", "postgrest.log"):
            if (folder / log).is_file():
                print((folder / log).read_text()[-3000:], file=sys.stderr)
        database.stop()
        shutil.rmtree(folder, ignore_errors=True)
