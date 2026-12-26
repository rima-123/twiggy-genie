"""Genie web app backend: session management + SSE chat streaming. Serves
the static chat UI and bridges it to the Twiggy MCP server via agent.py /
mcp_bridge.py.

Run: python server.py   (serves on 0.0.0.0:8002)
Requires the Commerce API + MCP server already running (see README.md), and
ANTHROPIC_API_KEY set for the real agent (otherwise runs in DEMO_MODE).
"""
from __future__ import annotations

import json
import os
import uuid
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from agent import ChatState, run_turn
from mcp_bridge import McpBridge

MCP_URL = os.environ.get("TWIGGY_MCP_URL", "http://127.0.0.1:8001/mcp")

app = FastAPI(title="Genie - Twiggy Agent")

_sessions: dict[str, tuple[McpBridge, ChatState]] = {}


class SessionRequest(BaseModel):
    token: str


class SessionResponse(BaseModel):
    session_id: str
    demo_mode: bool


@app.post("/api/session", response_model=SessionResponse)
async def create_session(body: SessionRequest):
    bridge = McpBridge(MCP_URL, body.token)
    try:
        await bridge.connect()
    except Exception as e:
        raise HTTPException(400, f"Could not connect to Twiggy MCP server with that token: {e}")
    session_id = uuid.uuid4().hex
    _sessions[session_id] = (bridge, ChatState())
    return SessionResponse(session_id=session_id, demo_mode=not bool(os.environ.get("ANTHROPIC_API_KEY")))


@app.get("/api/chat/stream")
async def chat_stream(session_id: str, message: str):
    if session_id not in _sessions:
        raise HTTPException(404, "Unknown session_id -- call /api/session first.")
    bridge, state = _sessions[session_id]

    async def event_gen():
        try:
            async for event in run_turn(bridge, state, message):
                yield f"data: {json.dumps(event)}\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'type': 'error', 'message': str(e)})}\n\n"

    return StreamingResponse(event_gen(), media_type="text/event-stream")


@app.on_event("shutdown")
async def _shutdown():
    for bridge, _ in _sessions.values():
        await bridge.close()


static_dir = Path(__file__).resolve().parent / "static"
app.mount("/", StaticFiles(directory=str(static_dir), html=True), name="static")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8002)
