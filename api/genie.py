"""Vercel entrypoint for the Genie web agent (genie-agent/server.py) --
the chat UI, /api/session and /api/chat/stream, serving the static assets
too. Needs extra_syspath=True because server.py does `from agent import
...` / `from mcp_bridge import ...` assuming its own directory is on
sys.path (true when you `python server.py` from inside genie-agent/, not
true by default when loaded from here).

genie-agent/server.py is already stateless-per-request (no in-memory
session dict -- see its module docstring) specifically so it works
correctly on a serverless host like this one: every request reconnects to
the MCP server fresh and the client resends the running conversation.

Set TWIGGY_MCP_URL to this deployment's own /mcp path (e.g.
https://your-app.vercel.app/mcp) in the Vercel project's environment, and
ANTHROPIC_API_KEY for the real agent (otherwise DEMO_MODE).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _load import load_module

app = load_module("genie-agent", "server.py", extra_syspath=True).app
