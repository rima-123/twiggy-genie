"""Shared helper for the api/*.py Vercel entrypoints: loads one of the
original service modules (commerce-api/main.py, mcp-server/server.py,
genie-agent/server.py) by file path rather than by package import, because
their directory names contain hyphens and are not valid Python package
names (`commerce-api` can't be `import`ed as `commerce_api`).

Vercel's Python runtime auto-detects a module-level `app` (or `handler`)
object in each api/*.py file and serves it as one serverless function, so
each wrapper just needs to end up with that name bound to the right ASGI
app -- see api/commerce.py, api/mcp.py, api/genie.py.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def load_module(subdir: str, filename: str, extra_syspath: bool = False):
    """Imports <REPO_ROOT>/<subdir>/<filename> as a fresh module and returns
    it. `extra_syspath=True` also puts that subdirectory on sys.path first --
    needed for genie-agent/server.py, which does `from agent import ...` /
    `from mcp_bridge import ...` assuming its own directory is importable."""
    sys.path.insert(0, str(REPO_ROOT))  # so the module's own `from core...` imports resolve
    service_dir = REPO_ROOT / subdir
    if extra_syspath:
        sys.path.insert(0, str(service_dir))
    mod_name = f"_vercel_{subdir.replace('-', '_')}_{filename.replace('.py', '')}"
    spec = importlib.util.spec_from_file_location(mod_name, service_dir / filename)
    module = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = module  # register before exec so internal relative state works
    spec.loader.exec_module(module)
    return module
