# Twiggy Genie

AI-powered food delivery assistant using Groq, Model Context Protocol (MCP), FastAPI and PostgreSQL. Users can discover restaurants, explore menus, manage carts and preview simulated orders through a natural-language conversation.

## Live deployment

- Website: https://twiggy-genie-five-livid.vercel.app
- MCP endpoint: https://twiggy-genie-five-livid.vercel.app/mcp
- Test token endpoint: POST https://twiggy-genie-five-livid.vercel.app/api/eval/token
- Repository: https://github.com/rima-123/twiggy-genie

## Technology and architecture

Frontend: HTML, CSS, JavaScript; backend: FastAPI and SQLAlchemy; database: Neon PostgreSQL; AI provider: Groq (default model `openai/gpt-oss-120b`); remote protocol: MCP Streamable HTTP; deployment: Vercel.

User → Genie web app → Groq agent → authenticated MCP server → shared commerce logic → PostgreSQL.

The Commerce API and MCP server share business logic and a database. Genie accesses commerce functionality via MCP tools, not by querying the database directly. On Vercel, `api/commerce.py`, `api/mcp_server.py` and `api/genie.py` wrap the services. Streamable HTTP is configured for stateless operation. See [ARCHITECTURE.md](docs/ARCHITECTURE.md) for design details.

## Official dataset

The supplied dataset includes 120 restaurants and 3,000 dishes in six cities, plus 40 sample intents. Original restaurant/dish IDs are preserved in the JSON dataset.

## Core requirements

### M1 — Authentication and profile

- Signup and login API endpoints: `POST /api/auth/signup`, `POST /api/auth/login`.
- Bearer-token authentication; profile includes city, address, diet, allergens and default budget.
- User-specific cart and order records. The current web interface connects with a bearer token.

### M2 — Commerce API

Restaurant search with filters, menu retrieval, cart management, order previews, closed-restaurant checks, distance-based ETA and a simulated order lifecycle: PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED.

### M3 — Remote MCP server

Authenticated Streamable HTTP at `/mcp`, with these eight tools:

- `search_restaurants`
- `get_menu`
- `add_to_cart`
- `view_cart`
- `preview_order`
- `place_order`
- `track_order`
- `cancel_order`

The confirmation ID must be valid, unexpired and single-use. External MCP-client interoperability remains to be independently tested.

### M4 — Genie agent

Groq-powered natural-language chat, tool-call tracing, conversation history, dietary filtering, live cart updates, clarifying questions and explicit checkout confirmation. Cart swaps and removal are not currently exposed as MCP tools and remain incomplete.

### M5 — Guardrails

The backend implements dietary and allergen checks, unavailable-dish and closed-restaurant checks, confirmation ID validation and additional confirmation above ₹2,000. Restaurant text is wrapped as untrusted data, rather than used as instructions. The agent requests explicit confirmation after showing an order preview. Full hidden-test coverage remains unverified.

### M6 — Evaluation

`eval/intents.json` contains the official sample intents. The live runner `eval/run_live_eval.py` uses fresh test users and calls the deployed session and chat-stream endpoints. It targets 25 completed intents, with up to 40 attempts. It reports task success, failed constraint checks, review cases, errors, average visible tool calls, latency and qualified cost estimate. A review case is inconclusive, not a pass. Semantic prompt-injection and recommendation quality can require human review.

Run **Twiggy Genie Live Evaluation** from GitHub → Actions → Run workflow. No API key is required by the runner: the deployed server uses its configured Groq key. Reports are available under the run summary and the `twiggy-genie-evaluation` artifact:

- `eval/live_report.json`
- `eval/live_report.md`

Alternatively, run `pip install httpx` and then `python eval/run_live_eval.py --target 25 --pause 45 --free-tier` from the repository root. The legacy evaluator `eval/run_eval.py` is Anthropic-specific; the new live runner supersedes it for the Groq deployment.

## Live evaluation results

Pending execution of the GitHub Actions workflow. No automated success score is claimed before the real evaluation completes. Free-tier cost is an assumption rather than verified billing; the existing live SSE endpoint does not expose token usage.

### Manual smoke tests

The live application has been exercised for token generation, MCP connection, Groq replies, restaurant and menu retrieval, multi-turn conversation, adding a dish to the cart, final price preview and recognizing a preview that exceeds the requested budget. Full order placement, tracking, cancellation and hidden-test coverage remain unverified.

## Generate a test token

Send a POST request to `https://twiggy-genie-five-livid.vercel.app/api/eval/token` with content type `application/json`:

```json
{
  "diet": "veg",
  "allergens": ["peanut"],
  "city": "Bengaluru",
  "budget": 500
}
```

Example with curl:

```bash
curl -X POST https://twiggy-genie-five-livid.vercel.app/api/eval/token \
  -H 'Content-Type: application/json' \
  -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
```

The API returns an opaque `token`. Copy its value into Genie's bearer-token box and click Start chatting. For an external MCP client, configure the live MCP endpoint with `Authorization: Bearer YOUR_TOKEN`. Never publish credentials.

## Example prompts

- Find spicy vegetarian dishes under ₹300.
- Show the menu of restaurant R025.
- Add one Kadai Paneer to my cart.
- Preview my order and wait for confirmation.
- Track my order.

## Local development

Use Python and install dependencies from the repository root:

```bash
pip install -r requirements.txt
```

Set `TWIGGY_DB_PATH` to the same absolute SQLite path for all three services, or set `DATABASE_URL` to the same PostgreSQL database. Set `GROQ_API_KEY` in the Genie process environment. From the repository root, run each in a separate terminal with the shared database configuration:

```bash
python commerce-api/main.py
python mcp-server/server.py
python genie-agent/server.py
```

Genie is available at `http://localhost:8002`; local Commerce API runs on port 8000 and MCP runs on port 8001. By default Genie connects to `http://127.0.0.1:8001/mcp`.

## Vercel configuration

Use the repository root, its existing `vercel.json` and the Other application preset. Set:

- `DATABASE_URL` — Neon PostgreSQL connection string
- `GROQ_API_KEY` — Groq API key
- `TWIGGY_MCP_URL` — https://twiggy-genie-five-livid.vercel.app/mcp (or your deployment domain)
- `GROQ_MODEL` — optional model override

Store secrets in Vercel environment variables, not in GitHub. Redeploy after environment changes.

## Structure

- `api/` — Vercel serverless entrypoints
- `commerce-api/` — Commerce REST API
- `core/` — Shared models and business logic
- `mcp-server/` — Authenticated MCP tools
- `genie-agent/` — Groq agent and chat interface
- `data/` — Official datasets
- `eval/` — Evaluation scripts and official intents
- `docs/` — Architecture documentation
- `.github/workflows/` — Manual GitHub Actions workflow

## Engineering decisions

The confirmation ID is enforced in code to ensure a model cannot place a simulated order without a valid preview. Genie's ask-versus-act policy seeks clarification for ambiguity, consults tools for availability and pricing, and waits for checkout approval. During earlier development, an unreasonable ETA caused by a location default (26,005 minutes) was caught and the default was corrected; see the architecture notes. This is a simulated food-ordering project, not a real delivery or payment service.
