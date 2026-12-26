"""Vercel entrypoint for the Twiggy MCP server (mcp-server/server.py).

The MCP SDK's streamable_http_app() hard-codes its own route at "/mcp" (see
mcp-server/server.py's docstring: "serves on 0.0.0.0:8001/mcp by default").
Locally that's fine -- uvicorn serves the whole app on one port and the
client connects to http://host:8001/mcp. On Vercel this file is served at
/api/mcp by default, but the brief's required public path is exactly /mcp,
so vercel.json rewrites "/mcp" -> this function. To make sure the inner app
still sees the path it expects to route on (whichever path Vercel's rewrite
hands the function), this wraps it in a tiny ASGI shim that pins
scope["path"] to "/mcp" before delegating -- cheap insurance against relying
on undocumented rewrite-path-passthrough behavior.

Requires DATABASE_URL (Postgres) in the Vercel project's environment, same
as api/commerce.py -- both read/write the exact same tables.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _load import load_module

_inner_app = load_module("mcp-server", "server.py").mcp.streamable_http_app()


async def app(scope, receive, send):
    if scope["type"] == "http":
        scope = dict(scope)
        scope["path"] = "/mcp"
        scope["raw_path"] = b"/mcp"
    await _inner_app(scope, receive, send)
