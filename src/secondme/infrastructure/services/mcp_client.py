"""MCP client: use any MCP server's tools as SecondMe tools (remote over HTTP, or a local program over stdio)."""

from __future__ import annotations

import os
import sys
from contextlib import asynccontextmanager

from mcp import ClientSession


@asynccontextmanager
async def _session(config: dict, token: str = ""):
    if config.get("transport") == "stdio":
        from mcp.client.stdio import StdioServerParameters, stdio_client

        params = StdioServerParameters(command=config["command"], args=list(config.get("args") or []),
                                       env={**{k: os.environ[k] for k in ("PATH", "SYSTEMROOT", "PATHEXT", "TEMP", "TMP",
                                                                          "USERPROFILE", "HOME", "APPDATA") if k in os.environ},
                                            **(config.get("env") or {})})
        async with stdio_client(params, errlog=sys.stderr) as (read, write), ClientSession(read, write) as session:
            await session.initialize()
            yield session
    else:
        import httpx2
        from mcp.client.streamable_http import streamable_http_client

        headers = {"Authorization": f"Bearer {token}"} if token else {}
        async with httpx2.AsyncClient(headers=headers, timeout=60) as http, \
                streamable_http_client(config["url"], http_client=http) as streams, \
                ClientSession(streams[0], streams[1]) as session:
            await session.initialize()
            yield session


class McpClient:
    """IMcpClient adapter. One short session per call: simple and robust."""

    async def list_tools(self, config: dict, token: str = "") -> list[dict]:
        async with _session(config, token) as session:
            listed = await session.list_tools()
        return [{"name": t.name, "description": (t.description or "")[:1000],
                 "input_schema": t.input_schema or {"type": "object", "properties": {}}} for t in listed.tools]

    async def call_tool(self, config: dict, token: str, name: str, arguments: dict) -> str:
        async with _session(config, token) as session:
            result = await session.call_tool(name, arguments)
        parts = [getattr(c, "text", None) or str(c) for c in (getattr(result, "content", None) or [])]
        text = "\n".join(parts)[:20000]
        if getattr(result, "is_error", False):
            raise RuntimeError(text or f"{name} failed")
        return text
