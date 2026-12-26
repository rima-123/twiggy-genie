"""Vercel entrypoint for the Twiggy Commerce API (commerce-api/main.py),
unchanged -- same FastAPI app, same routes (/api/eval/token, /api/auth/*,
/api/restaurants*, /api/cart*, /api/orders*). vercel.json rewrites every
/api/* path that isn't genie-agent's own /api/session or /api/chat/stream
to this function.

Requires DATABASE_URL (Postgres) set in the Vercel project's environment --
see README.md's "Deploying to Vercel" section. Without it, core/db.py falls
back to a SQLite file, which does not persist between invocations here.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _load import load_module

app = load_module("commerce-api", "main.py").app
