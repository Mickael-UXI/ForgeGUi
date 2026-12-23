"""Can an AI service be reached from here, and if not, what is in the way.

A sign-in says nothing about the connection: Claude Code stays "signed in" while its address points
to a program that is switched off. So this looks at the way itself: the address in use, who set it,
the proxy in between, and whether something answers there. Nothing secret is sent, and what an
address holds besides host and port (a password, a path) is never shown.

Which settings Claude Code follows was tried with version 2.1.357: ``env`` in its settings file wins
over the environment, and HTTPS_PROXY, HTTP_PROXY, ALL_PROXY and NO_PROXY count for every address.
"""

from __future__ import annotations

import asyncio
import json
import os
import socket
import ssl
import sys
import urllib.request
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import SplitResult, urlsplit

import httpx2

from forge_studio.logging_setup import get_logger

log = get_logger("studio.reach")
KNOCK_S = 6
ANSWER_S = 12
NO_CONNECTION = "NO_CONNECTION"
ANTHROPIC = "https://api.anthropic.com"
ANTHROPIC_VARIABLE = "ANTHROPIC_BASE_URL"
PROXY_VARIABLES = ("HTTPS_PROXY", "HTTP_PROXY", "ALL_PROXY")
# With one of these Claude Code asks a cloud of the user's company, whose address is not ours.
OTHER_CLOUDS = ("CLAUDE_CODE_USE_BEDROCK", "CLAUDE_CODE_USE_VERTEX", "CLAUDE_CODE_USE_FOUNDRY")
PORTS = {"http": 80, "https": 443, "socks5": 1080, "socks5h": 1080, "socks4": 1080}
PROXY_WANTS_LOGIN = 407


@dataclass(frozen=True)
class Set:
    """An address that somebody set, and where."""

    address: str
    name: str = ""  # the variable; empty: nobody set it, it is the usual one
    place: str = ""  # the file that holds the variable; empty: the environment

    @property
    def parts(self) -> SplitResult:
        return urlsplit(self.address if "://" in self.address else f"http://{self.address}")

    @property
    def host(self) -> str:
        return self.parts.hostname or ""

    @property
    def readable(self) -> bool:
        try:
            return bool(self.host) and (self.parts.port is None or self.parts.port > 0)
        except ValueError:
            return False

    @property
    def port(self) -> int:
        return self.parts.port or PORTS.get(self.parts.scheme, 80)

    @property
    def shown(self) -> str:
        """Host and port, never a name and password in front of them."""
        usual = self.port == PORTS.get(self.parts.scheme) and self.parts.scheme in ("http", "https")
        return self.host if usual else f"{self.host}:{self.port}"

    @property
    def origin(self) -> str:
        host = f"[{self.host}]" if ":" in self.host else self.host
        return f"{self.parts.scheme}://{host}:{self.port}/"

    def whose(self) -> str:
        if self.place:
            return f"{self.name} in the file {self.place} sets it."
        if self.name:
            return f"The variable {self.name} of this computer sets it."
        return "The proxy settings of this computer set it."


@dataclass(frozen=True)
class Way:
    """How a program gets to its service."""

    service: str
    to: Set
    proxy: Set | None = None

    @property
    def unusual(self) -> list[str]:
        """What a user should know even while it works."""
        said = []
        if self.to.name:
            said.append(f"Uses the address {self.to.shown}.\n{self.to.whose()}")
        if self.proxy:
            said.append(f"Goes through the proxy {self.proxy.shown}.\n{self.proxy.whose()}")
        return said


@dataclass
class Finding:
    ok: bool
    message: str = ""
    hint: str = ""
    notes: list[str] = field(default_factory=list)
    setting: bool = False  # a setting of this computer is in the way, which the app can ignore

    def shown(self) -> dict[str, Any]:
        return {"ok": self.ok, "message": self.message or None, "hint": self.hint or None,
                "notes": self.notes, "setting": self.setting}  # fmt: skip


# --- which way a program takes --------------------------------------------------------------------


def _claude_settings() -> list[Path]:
    """The later one wins."""
    own = os.environ.get("CLAUDE_CONFIG_DIR")
    managed = {
        "win32": Path(r"C:\Program Files\ClaudeCode"),
        "darwin": Path("/Library/Application Support/ClaudeCode"),
    }.get(sys.platform, Path("/etc/claude-code"))
    return [
        (Path(own) if own else Path.home() / ".claude") / "settings.json",
        managed / "managed-settings.json",
    ]


def _bypassed(host: str, no_proxy: str) -> bool:
    names = (name.strip().lower().lstrip(".") for name in no_proxy.replace(" ", ",").split(","))
    return any(name in ("*", host) or host.endswith(f".{name}") for name in names if name)


def way_of_claude_code() -> Way | None:
    """None when it goes to another cloud."""
    found: dict[str, Set] = {}
    wanted = {ANTHROPIC_VARIABLE, *PROXY_VARIABLES, "NO_PROXY", *OTHER_CLOUDS}

    def take(values: Mapping[str, Any], place: str) -> None:
        for name, value in values.items():
            if name.upper() in wanted and isinstance(value, str | int):
                found[name.upper()] = Set(str(value).strip(), name, place)

    take(os.environ, "")
    for file in _claude_settings():
        try:
            settings = json.loads(file.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            continue
        values = settings.get("env") if isinstance(settings, dict) else None
        if isinstance(values, dict):
            take(values, str(file))
    found = {name: one for name, one in found.items() if one.address}
    if any(found[n].address.lower() not in ("0", "false") for n in OTHER_CLOUDS if n in found):
        return None
    to = found.get(ANTHROPIC_VARIABLE) or Set(ANTHROPIC)
    proxy = next((found[name] for name in PROXY_VARIABLES if name in found), None)
    if proxy and "NO_PROXY" in found and _bypassed(to.host, found["NO_PROXY"].address):
        proxy = None
    return Way("Claude", to, proxy)


def way_of_app(service: str, address: str, name: str = "") -> Way:
    """The way of the requests that this app makes itself, as httpx2 chooses it: on Windows and
    macOS it also follows the proxy settings of the system, and only NO_PROXY makes exceptions."""
    to = Set(address, name)
    proxies = urllib.request.getproxies()
    scheme = next((s for s in (to.parts.scheme, "all") if proxies.get(s)), None)
    if scheme is None or _bypassed(to.host, proxies.get("no", "")):
        return Way(service, to)
    names = [n for n in os.environ if n.upper() == f"{scheme.upper()}_PROXY" and os.environ[n]]
    return Way(service, to, Set(proxies[scheme], names[0] if names else ""))


class Detour:
    """Lets the app and the programs it starts ignore the proxies and addresses that are set on this
    computer. Nothing outside of this process changes."""

    def __init__(self) -> None:
        self._kept: dict[str, str] | None = None

    @property
    def ignored(self) -> bool:
        return self._kept is not None

    def ignore(self, on: bool) -> None:
        if on and self._kept is None:
            names = {ANTHROPIC_VARIABLE, *PROXY_VARIABLES, "NO_PROXY"}
            self._kept = {n: v for n, v in os.environ.items() if n.upper() in names}
            for name in self._kept:
                del os.environ[name]
            os.environ["NO_PROXY"] = (
                "*"  # with it, the proxy settings of Windows do not count either
            )
        elif not on and self._kept is not None:
            os.environ.pop("NO_PROXY", None)
            os.environ.update(self._kept)
            self._kept = None

    def settings_of_claude_code(self) -> dict[str, dict[str, str]] | None:
        """What Claude Code gets as ``--settings``, which wins over the user's file."""
        if not self.ignored:
            return None
        values = {
            ANTHROPIC_VARIABLE: ANTHROPIC,
            **dict.fromkeys(PROXY_VARIABLES, ""),
            "NO_PROXY": "*",
        }
        way = way_of_claude_code()
        if (way and way.to.name) or ANTHROPIC_VARIABLE in (self._kept or {}):
            # Made for that other address, so it must not go to this one.
            values |= {"ANTHROPIC_AUTH_TOKEN": "", "ANTHROPIC_API_KEY": ""}
        return {"env": values}


# --- trying it ------------------------------------------------------------------------------------


async def _knock(host: str, port: int) -> OSError | None:
    """Open a connection and close it again. None when somebody opened."""
    try:
        places = await asyncio.wait_for(
            asyncio.get_running_loop().getaddrinfo(host, port, type=socket.SOCK_STREAM), KNOCK_S
        )
    except (OSError, UnicodeError, TimeoutError) as exc:
        return exc if isinstance(exc, OSError) else OSError(str(exc))
    problems: list[OSError] = []
    for *_, place in places[:4]:
        try:
            _, writer = await asyncio.wait_for(
                asyncio.open_connection(str(place[0]), port), KNOCK_S
            )
        except OSError as exc:  # TimeoutError is one too
            problems.append(exc)
            continue
        writer.close()
        return None
    refused = [p for p in problems if isinstance(p, ConnectionRefusedError)]
    return (refused or problems or [OSError("no address")])[0]


def _closed_door(way: Way, exc: OSError) -> Finding:
    door = way.proxy or way.to
    at = door.shown
    if isinstance(exc, socket.gaierror):
        if door.name:
            return Finding(False, f"The address {at} does not exist.",
                           f"{door.whose()}\nCorrect or remove it, then try again.")  # fmt: skip
        return Finding(False, f"The address {at} was not found.",
                       "Check the internet connection. If other pages open, the DNS or a filter "
                       "blocks this one.")  # fmt: skip
    if door is way.proxy:
        return Finding(
            False, f"{way.service} should go through the proxy {at}, but nothing answers there.",
            f"{door.whose()}\nOpen the program of this proxy, or remove the setting, then try again.",
        )  # fmt: skip
    if door.name:
        return Finding(
            False, f"{way.service} should use the address {at}, but nothing answers there.",
            f"{door.whose()}\nOpen the program that works there, or remove the setting, then try "
            "again.",
        )  # fmt: skip
    if isinstance(exc, ConnectionRefusedError):
        return Finding(False, f"The connection to {at} is refused.",
                       "A firewall, an antivirus or a VPN on this computer or network does that. "
                       "Allow Forge Studio there, then try again.")  # fmt: skip
    return Finding(False, f"{at} does not answer.",
                   "Check the internet connection. A firewall or VPN can also swallow it.")  # fmt: skip


async def look(way: Way) -> Finding:
    """Knock at the first door on the way, then ask the service for any answer at all."""
    door = way.proxy or way.to
    unreadable = next((one for one in (way.proxy, way.to) if one and not one.readable), None)
    if unreadable is not None:
        return Finding(False, f"The address of {way.service} cannot be read.",
                       f"{unreadable.whose()}\nCorrect or remove it, then try again.",
                       setting=True)  # fmt: skip
    closed = await _knock(door.host, door.port)
    if closed is not None:
        log.warning("no way to %s: %s", way.service, type(closed).__name__)
        found = _closed_door(way, closed)
        found.setting = door is way.proxy or bool(door.name)
        return found
    at, notes = way.to.shown, way.unusual
    try:
        proxy = None
        if way.proxy:
            proxy = way.proxy.address if "://" in way.proxy.address else way.proxy.origin
        async with httpx2.AsyncClient(proxy=proxy, trust_env=False, timeout=ANSWER_S,
                                      verify=_certificates()) as http:  # fmt: skip
            answer = await http.get(way.to.origin)
    except ImportError:  # a SOCKS proxy: the program itself can use it, this check cannot
        return Finding(True, notes=notes)
    except httpx2.ProxyError:
        return _refused_by_proxy(way, notes)
    except httpx2.TimeoutException:
        return Finding(False, f"{at} does not answer.",
                       "Check the internet connection. A firewall or VPN can also swallow it.",
                       notes)  # fmt: skip
    except httpx2.HTTPError as exc:
        if _about_certificate(exc):
            return Finding(
                False, f"The certificate of {at} is not accepted.",
                "An antivirus or a company network may be opening the connection. Turn off its "
                "HTTPS inspection for this address, and check this computer's date.", notes,
            )  # fmt: skip
        return Finding(False, f"The connection to {at} breaks off.",
                       "A firewall, an antivirus or a VPN can do that. Try again without it.",
                       notes)  # fmt: skip
    if way.proxy and answer.status_code == PROXY_WANTS_LOGIN:
        return _refused_by_proxy(way, notes)
    return Finding(True, notes=notes)


def _refused_by_proxy(way: Way, notes: list[str]) -> Finding:
    assert way.proxy is not None
    return Finding(
        False, f"The proxy {way.proxy.shown} does not let {way.to.shown} through.",
        f"{way.proxy.whose()}\nAllow the address there, or remove the setting, then try again.",
        notes, setting=True,
    )  # fmt: skip


def _certificates() -> ssl.SSLContext:
    """The same ones as the requests of the app: those of the system."""
    return httpx2.create_ssl_context()


def _about_certificate(exc: BaseException | None) -> bool:
    while exc is not None:
        if isinstance(exc, ssl.SSLCertVerificationError) or "CERTIFICATE_VERIFY" in str(exc):
            return True
        exc = exc.__cause__ or exc.__context__
    return False
