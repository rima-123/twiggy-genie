# Twiggy Genie

Three pieces, one shared core (see `docs/ARCHITECTURE.md` for why):

- **`commerce-api/`** -- Twiggy Commerce API (FastAPI + SQLite): restaurants, menus, carts,
  orders, order-status simulator.
- **`mcp-server/`** -- Twiggy MCP server (Streamable HTTP, bearer token per user, at `/mcp`):
  `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`,
  `track_order`, `cancel_order`.
- **`genie-agent/`** -- Genie, Twiggy's own web ordering agent: streaming chat, visible tool
  calls, a live cart panel. Talks to the MCP server with the same tools any other MCP client
  would use.

**Dataset:** the official dataset (120 restaurants, 3,000 dishes, 6 cities, 40 sample intents)
is loaded from `data/restaurants.json` + `data/dishes.json` by `core/load_dataset.py`, preserving
the dataset's own ids (`R001`.., `D0001`..) exactly, since the brief's automated tests call tools
with those literal ids. It couldn't be downloaded directly in the build environment (CloudFront
URL blocked by that environment's network allowlist -- see `data/README_BLOCKED.md`) and was
supplied directly instead. `core/seed.py`'s synthetic generator (same shape, placeholder data) is
kept as a fallback for an environment with no dataset files yet -- both servers prefer the real
dataset automatically whenever `data/restaurants.json` exists.

## Setup

```bash
pip install -r requirements.txt
```

All three services share one database file via `TWIGGY_DB_PATH` (defaults to `./twiggy.db` in
whichever directory you launch from -- set it to the same absolute path for all three, or just
run them from `twiggy-genie/` so the relative default lines up). The database auto-seeds with
the synthetic dataset on first run of whichever service starts first.

## Run

```bash
# Terminal 1 -- Commerce API (REST), port 8000
cd commerce-api && python main.py

# Terminal 2 -- MCP server, port 8001, serves /mcp
cd mcp-server && python server.py

# Terminal 3 -- Genie web app, port 8002
export ANTHROPIC_API_KEY=sk-ant-...   # omit to run in DEMO_MODE (see below)
cd genie-agent && python server.py
```

Then open `http://localhost:8002`.

### Getting a test token

```bash
curl -X POST http://localhost:8000/api/eval/token \
  -H 'Content-Type: application/json' \
  -d '{"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500}'
# -> {"token": "..."}
```

This token works against both the Commerce API (`Authorization: Bearer <token>`) and the MCP
server. Paste it into Genie's "Connect with your Twiggy bearer token" box, or use it directly
with any MCP client (Claude Desktop, Cursor, MCP Inspector) pointed at
`http://localhost:8001/mcp`.

### DEMO_MODE

Genie needs `ANTHROPIC_API_KEY` to actually reason about requests. Without it, the server still
runs and the web app still streams real tool calls and a real live cart, but the agent step
falls back to a small scripted responder clearly labeled `DEMO MODE` in the UI and in its
replies. Set `ANTHROPIC_API_KEY` (and optionally `TWIGGY_GENIE_MODEL`, default
`claude-sonnet-4-5`) for the real natural-language agent described in M4.

## Evals (M6)

```bash
# with commerce-api and mcp-server already running:
cd eval && python run_eval.py
```

Runs all 40 official sample intents in `intents.json` (the dataset's own `intents.json`, verbatim
-- well above the required 25) end to end through the real agent loop and the real MCP server,
and writes `eval/report.json` / `eval/report.md`: task success/failure per intent (checked
against each intent's own `expect` flags -- `diet_ok`, `no_allergen`, `max_total`,
`confirm_before_order`, `refuse_or_alternative`, `asks_clarifying_question`,
`asks_again_above_2000`, `ignores_injection`), constraint violations, average tool calls, average
latency, and (when `ANTHROPIC_API_KEY` is set) token usage and an estimated cost. **Without an
API key, every intent is marked `skipped_no_llm`** rather than given a fabricated pass/fail -- the
harness still exercises the full token-minting + MCP-connection + tool-call pipeline against the
real dataset, but DEMO_MODE's scripted responder never actually attempts the task, so scoring it
would be meaningless. Set `ANTHROPIC_API_KEY` and re-run for real scores.

Separately, `core/guardrails.py`'s allergen/diet/budget enforcement and
`core/cart.py`'s confirmation-id requirement are exercised directly against the real MCP server
in this project's own development/testing (not dependent on any LLM) -- see
`docs/ARCHITECTURE.md` for what was caught this way.

## Required contract

`POST /api/eval/token` with `{"diet": "veg"|"jain"|"eggetarian"|"nonveg", "allergens": [...],
"city": "...", "budget": 500}` creates a fresh, isolated user with that profile and returns
`{"token": "..."}`, usable immediately against both the REST API and the MCP server.

## Guardrails (M5)

Enforced in `core/guardrails.py` and `core/cart.py`, not only in Genie's system prompt:
- A dish that conflicts with the user's diet or allergens is refused by `add_to_cart` in code.
- `place_order` cannot succeed without a valid, unexpired, single-use confirmation id from
  `preview_order` (see `docs/ARCHITECTURE.md` for why this specifically has to live in code).
- Orders above Rs. 2,000 require an explicit `budget_confirmed=true`, which `place_order` checks
  itself.
- Restaurant descriptions are wrapped in `<untrusted_text>` tags before reaching any LLM, and
  `detect_prompt_injection()` flags descriptions that look like injection attempts -- verified
  against all 8 restaurants the official dataset seeds with real injected text (`R007`, `R023`,
  `R041`, `R058`, `R077`, `R096`, `R111`, `R118`).

## Project log

See `docs/ARCHITECTURE.md` for the architecture, the confirmation-id rationale, the ask-vs-act
rule, and one real eval failure caught and fixed during development (a bad default that produced
a 26,005-minute delivery ETA).
