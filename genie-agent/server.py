"""Genie web app backend: session bootstrap + SSE chat streaming. Serves the
static chat UI and bridges it to the Twiggy MCP server via agent.py /
mcp_bridge.py.

Stateless by design (no in-memory session dict): the client holds the
running `messages` list (the Anthropic Messages API history, which is
already a plain JSON-serializable list of role/content dicts -- see
agent.py's ChatState) and resends it with every turn; the server opens a
fresh McpBridge connection per request and closes it when the turn is done.
This is deliberate, not incidental: a serverless host (e.g. Vercel) gives no
guarantee that two requests from the same browser session land on the same
process, so anything kept only in this process's memory between requests
(a session dict, a long-lived MCP connection) would silently break there.
Keeping genie-agent fully stateless-per-request means the exact same code
path works locally and on a serverless host.

Run: python server.py   (serves on 0.0.0.0:8002)
Requires the Commerce API + MCP server already running (see README.md), and
ANTHROPIC_API_KEY set for the real agent (otherwise runs in DEMO_MODE).
"""
from __future__ import annotations

import json
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from agent import ChatState, run_turn
from mcp_bridge import McpBridge

MCP_URL = os.environ.get("TWIGGY_MCP_URL", "http://127.0.0.1:8001/mcp")

app = FastAPI(title="Genie - Twiggy Agent")


class SessionRequest(BaseModel):
    token: str


class SessionResponse(BaseModel):
    demo_mode: bool


@app.post("/api/session", response_model=SessionResponse)
async def create_session(body: SessionRequest):
    """Validates the token against the MCP server up front (so a bad token
    fails fast with a clear error) and reports whether the server is
    running in DEMO_MODE. Nothing is kept server-side; the client just
    needs the token (which it already has) for every /api/chat/stream call."""
    bridge = McpBridge(MCP_URL, body.token)
    try:
        await bridge.connect()
    except Exception as e:
        raise HTTPException(400, f"Could not connect to Twiggy MCP server with that token: {e}")
    else:
        await bridge.close()
    return SessionResponse(demo_mode=not bool(os.environ.get("ANTHROPIC_API_KEY")))


class ChatRequest(BaseModel):
    token: str
    message: str
    messages: list = []  # the conversation so far, as returned in the previous turn's "state" event


@app.post("/api/chat/stream")
async def chat_stream(body: ChatRequest):
    bridge = McpBridge(MCP_URL, body.token)
    try:
        await bridge.connect()
    except Exception as e:
        raise HTTPException(400, f"Could not connect to Twiggy MCP server with that token: {e}")
    state = ChatState(messages=list(body.messages))

    async def event_gen():
        try:
            async for event in run_turn(bridge, state, body.message):
                yield f"data: {json.dumps(event)}\n\n"
            # Last event of every turn: the updated history, for the client
            # to store and resend on the next turn (see ChatRequest.messages).
            yield f"data: {json.dumps({'type': 'state', 'messages': state.messages})}\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'type': 'error', 'message': str(e)})}\n\n"
        finally:
            await bridge.close()

    return StreamingResponse(event_gen(), media_type="text/event-stream")


static_dir = Path(__file__).resolve().parent / "static"
app.mount("/", StaticFiles(directory=str(static_dir), html=True), name="static")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8002)
