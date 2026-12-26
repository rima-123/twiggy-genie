"""Thin async wrapper around an MCP ClientSession connected to the Twiggy
MCP server, used by the Genie agent. Genie talks to Twiggy ONLY through
these same MCP tools -- no direct database or core/ import here -- so it is
a faithful demonstration of "Genie, Twiggy's own web agent, uses the same
MCP tools" rather than a shortcut that happens to share a process.
"""
from __future__ import annotations

import json
from contextlib import AsyncExitStack

try:
    import httpx  # standard PyPI package -- what a real install of this project will have
except ImportError:
    import httpx2 as httpx  # this sandbox's proxy-routed shim of the same API
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


def mcp_tool_to_anthropic(tool) -> dict:
    """Converts an MCP Tool definition to the Anthropic Messages API tool
    schema. The two are close enough (JSON Schema input) that this is a
    near-identity mapping -- the only renamed field is inputSchema."""
    return {"name": tool.name, "description": tool.description or "", "input_schema": tool.input_schema}


class McpBridge:
    def __init__(self, mcp_url: str, token: str):
        self.mcp_url = mcp_url
        self.token = token
        self._stack: AsyncExitStack | None = None
        self.session: ClientSession | None = None
        self.anthropic_tools: list[dict] = []

    async def connect(self):
        self._stack = AsyncExitStack()
        http_client = httpx.AsyncClient(headers={"Authorization": f"Bearer {self.token}"}, timeout=30)
        read, write = await self._stack.enter_async_context(streamable_http_client(self.mcp_url, http_client=http_client))
        self.session = await self._stack.enter_async_context(ClientSession(read, write))
        await self.session.initialize()
        tools = await self.session.list_tools()
        self.anthropic_tools = [mcp_tool_to_anthropic(t) for t in tools.tools]

    async def close(self):
        if self._stack:
            await self._stack.aclose()

    async def call_tool(self, name: str, arguments: dict) -> dict:
        """Calls an MCP tool and returns its JSON payload as a dict. Every
        Twiggy tool returns exactly one JSON text content block (see
        mcp-server/server.py's return-type convention), so this parse is
        reliable regardless of which MCP client library reads it."""
        result = await self.session.call_tool(name, arguments)
        if not result.content:
            return {"error": "empty_response"}
        text = result.content[0].text
        try:
            return json.loads(text)
        except (json.JSONDecodeError, AttributeError):
            return {"error": "unparseable_response", "raw": str(text)}
