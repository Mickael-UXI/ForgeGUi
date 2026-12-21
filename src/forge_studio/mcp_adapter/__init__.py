"""The only package that imports the MCP SDK (so an SDK change touches only this folder)."""

from forge_studio.mcp_adapter.server import build_gateway_app, build_server, run_http, run_stdio

__all__ = ["build_gateway_app", "build_server", "run_http", "run_stdio"]
