"""Connecting Forge to AI clients: which ones exist, and the command they have to run."""

from __future__ import annotations

from collections.abc import Mapping
from functools import cache
from importlib.metadata import entry_points

from forge_studio.clients.base import ClientAdapter, ServerSpec
from forge_studio.logging_setup import get_logger

ENTRY_POINT_GROUP = "forge_studio.clients"
log = get_logger("clients")


@cache
def all_adapters() -> dict[str, ClientAdapter]:
    """Built-in adapters, then installed plugins. A broken plugin is skipped, never fatal."""
    from forge_studio.clients.builtin import BUILTIN

    found: dict[str, ClientAdapter] = {cls.id: cls() for cls in BUILTIN}
    for point in entry_points(group=ENTRY_POINT_GROUP):
        try:
            adapter = point.load()()
            if not isinstance(adapter, ClientAdapter):
                raise TypeError("it is not a ClientAdapter")
            if adapter.id in found:
                raise ValueError(f"the id {adapter.id!r} is taken")
        except Exception as exc:
            log.warning("client adapter %s was skipped: %s", point.value, exc)
            continue
        found[adapter.id] = adapter
    return found


def server_spec(env: Mapping[str, str], profile: str | None = None) -> ServerSpec:
    """The command that starts this installation, with the Forge settings found in ``env``.

    ``profile`` limits which tools the client is shown (see :mod:`forge_studio.profiles`).
    """
    from forge_studio.install_config import build_server_entry

    entry = build_server_entry(env=env)
    args = [*entry["args"], "--profile", profile] if profile else entry["args"]
    return ServerSpec(entry["command"], tuple(args), entry.get("env", {}))
