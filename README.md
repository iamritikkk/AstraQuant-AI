# AstraQuant — Portfolio Analyzer

A conversational, agent-driven analyzer for Indian equity portfolios. Upload a CSV/XLSX, ask anything in plain English, and watch a dynamic dashboard answer you. The AI orchestrates; deterministic Python tools compute.

## Highlights

- **Golden Rule by architecture.** The LLM never does math. Every number the user sees comes from a typed Python tool in `backend/app/tools/`.
- **Conversational + Canvas.** Chat on the left, a dynamic chart canvas on the centre, insights + what-if on the right. The chart swaps based on the conversation's intent. An always-visible **portfolio summary strip** at the top shows holdings count, top sector, largest position, and how long ago the snapshot was loaded.
- **LangGraph orchestrator.** A 5-node state machine: intent classifier → tool planner (provider-agnostic function-calling) → tool executor → canvas resolver → response synthesizer.
- **Pluggable LLM provider.** `BaseLLMProvider` abstraction with **Groq** as the default (Llama 3.3 70B) and **OpenAI** as a fully-supported alternate. Switching providers is a config flip (`LLM_PROVIDER=groq|openai`); orchestration is independent of the SDK.
- **Conversational memory.** The last 6 chat turns are threaded into the LLM prompts so follow-ups like *"and against Nifty Bank?"* resolve naturally — bounded to keep tokens predictable.
- **9 deterministic tools.** Returns, volatility, Sharpe, max drawdown, VaR/CVaR, sector exposure, correlation matrix, benchmark comparison, what-if rebalancing.
- **Proactive insights.** Concentration, sector over-exposure, HHI, benchmark underperformance, volatility alerts — each with a one-click follow-up prompt.
- **Production posture.** Structured JSON logging with request/session IDs, bounded retries with backoff on market data, single error envelope, in-memory session store with TTL behind a swappable `SessionStore` Protocol, full pytest suite.

## Repository layout

```
AstraQuantAI/
├── backend/        # FastAPI + LangGraph agent + tool registry (Python 3.11)
├── frontend/       # Next.js 14 chat + dynamic canvas (TypeScript, Tailwind, shadcn-style UI)
├── samples/        # Sample portfolios (CSV)
├── docs/           # Architecture, API contracts, demo flow
├── docker-compose.yml
└── README.md
```

See `docs/ARCHITECTURE.md` for the design walkthrough, `docs/API_CONTRACTS.md` for endpoint shapes, and `docs/DEMO_FLOW.md` for the recommended Loom recording flow.

## Quick start (Docker)

```bash
cp backend/.env.example backend/.env   # then set GROQ_API_KEY (default) or OPENAI_API_KEY
docker compose up --build
```

The default `LLM_PROVIDER` is `groq`. Get a free key at https://console.groq.com/keys and paste it into `GROQ_API_KEY=`. To use OpenAI instead, set `LLM_PROVIDER=openai` and fill `OPENAI_API_KEY=`.

- Frontend: http://localhost:3000
- Backend Swagger UI: http://localhost:8000/docs
- Health: http://localhost:8000/api/v1/health

### Docker with live reload (development)

The default `docker-compose.yml` bakes a production build. For **hot-reload while editing**, use the dev override instead:

```bash
docker compose -f docker-compose.dev.yml up --build
```

What this does differently:
- Backend: mounts `backend/app/` from your host and runs `uvicorn --reload` — any `.py` save restarts the server in ~1 s.
- Frontend: mounts `frontend/` from your host and runs `next dev` — any `.tsx/.ts/css` save triggers HMR without a page reload.
- `node_modules/` and `.next/` live inside the container so you don't need them installed on the host.

After the first `--build`, subsequent starts are fast because the dependency layer is cached. Rebuild the image only when you change `requirements.txt` or `package.json`.

## Local development (no Docker)

Backend:

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt              # runtime only
# (optional, for `pytest`):
pip install -r requirements-dev.txt          # adds pytest + pytest-asyncio
cp .env.example .env   # set GROQ_API_KEY (or OPENAI_API_KEY + LLM_PROVIDER=openai)
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Frontend:

```bash
cd frontend
cp .env.example .env.local      # NEXT_PUBLIC_API_BASE_URL=http://localhost:8000
npm install
npm run dev                     # http://localhost:3000
```

## Tests

```bash
cd backend
source .venv/bin/activate
pip install -r requirements-dev.txt   # one-time, installs pytest + pytest-asyncio
pytest -q
```

Expected: `23 passed, 1 warning in <1s` (the warning is a macOS LibreSSL/urllib3 note — harmless). No network calls are made: the LLM is stubbed in route tests via `conftest.py`, and the `MarketDataService` is replaced with a deterministic in-memory fake.

The suite covers: every tool with synthetic prices, the canvas resolver, and the full HTTP round-trip through the chat / portfolio / analysis / insights routes.

### Why dev deps are split out

`requirements.txt` is **runtime-only** — that's what the Docker image installs, and that's what the FastAPI server needs to boot. Test plugins (e.g. `pytest-httpx`) sometimes pin different majors of shared libraries like `httpx`, which would force the production image to either downgrade business deps or fail pip's resolver. Keeping `requirements-dev.txt` separate lets reviewers run the suite with `pip install -r requirements-dev.txt` while the production image stays slim and conflict-free.

## How the agent manages portfolio state during a conversational session

State lives in **three coordinated layers**, each with a single, well-defined responsibility. No layer holds more than it needs to.

### 1. Portfolio snapshot (the "what")

When the user uploads a CSV/XLSX (or pastes text):

1. `PortfolioService` parses the file, accepts one of three column shapes (`Symbol + Weight`, `Symbol + Quantity`, `Symbol + Quantity + Price`), validates symbols against a curated NSE universe, and normalises everything into a single `PortfolioSnapshot` Pydantic model.
2. The snapshot — holdings, sector map, derived weights, warnings, and a `captured_at` timestamp — is stored in the backend's `SessionStore` keyed by `session_id`.
3. The same `session_id` is returned in the response and persisted client-side (Zustand store, `localStorage` under `astraquant-portfolio`).

The snapshot is **immutable for the life of the session**. Every subsequent chat turn reads the *same* snapshot — no drift between question 1 and question 10. What-if simulations operate on a *copy* and never mutate the stored snapshot.

### 2. Conversation history (the "what was said")

Every chat turn appends `{role, content, timestamp}` to a `ChatHistory` list attached to the session. The agent doesn't replay the whole thread — that would blow up tokens and bias the model. Instead, **the last 6 turns** are extracted and threaded into the LLM prompts via a small helper:

```python
def _history_block(history: list[ChatTurn]) -> str:
    if not history: return ""
    last = history[-6:]
    return "Recent conversation:\n" + "\n".join(
        f"{t.role}: {t.content}" for t in last
    )
```

This is what makes follow-ups like *"and against Nifty Bank?"* or *"now reduce it to 10%"* resolve correctly — the LLM sees enough context to bind pronouns, but not so much that costs balloon. The bound is hard, not heuristic.

### 3. Agent state machine (the "what is happening right now")

A single chat turn flows through a **LangGraph state machine** with five nodes:

```
intent_classifier → tool_planner → tool_executor → canvas_resolver → response_synthesizer
```

The shared `AgentState` carries:

- `portfolio` (read from `SessionStore` at turn start)
- `chat_history` (read from `SessionStore` at turn start)
- `user_message` (the new turn)
- `intent` (filled by node 1)
- `planned_tool_calls` (filled by node 2 via provider-agnostic function calling)
- `tool_results` (filled by node 3 — **only place numbers come from**)
- `canvas_payload` (filled by node 4 — chosen by deterministic rules, not the LLM)
- `final_message` (filled by node 5)

The graph runs in-memory per request. When it finishes:
- The user message + assistant reply are appended back into the session's `chat_history`.
- The session's `last_accessed_at` is bumped (resets the TTL window).
- The response (`message`, `canvas_payload`, `tool_calls`, `meta`) is returned to the frontend.

### 4. Lifecycle, TTL, and cleanup

- `SessionStore` is an in-memory store fronted by a `Protocol` interface — swap in Redis/SQLite without touching the routes or services.
- A background `asyncio` "janitor" task evicts sessions whose `last_accessed_at` exceeds `SESSION_TTL_SECONDS` (default 24h).
- The frontend explicitly resets the **client-side** chat and canvas stores when a new portfolio is uploaded (`resetClientSession()` in `lib/hooks/usePortfolio.ts`), so opening a second portfolio in the same browser starts cleanly — no stale charts or stale chat messages bleeding across sessions.

### 5. Why this split matters

- **Portfolio = facts.** Stored once, read many times, never mutated by chat.
- **History = grounding.** Bounded window, deterministic format, threaded as prompt text — not as opaque function-call memory.
- **AgentState = ephemeral.** Lives for one request, then is discarded. Nothing the agent "decides" survives unless it lands in `chat_history`.

The result is a session that the user perceives as a continuous conversation, while the backend retains full auditability: every number on the canvas can be traced to a specific tool call in `tool_results`, every follow-up to a specific turn in `chat_history`, and every chart choice to a deterministic rule in the canvas resolver.

## Sample portfolios

The repo ships with three valid uploads under `samples/`:

- `sample_portfolio.csv` — `Symbol + Weight` (allocations sum to 1.0). Fastest path, no market data needed.
- `sample_portfolio_quantities.csv` — `Symbol + Quantity`. Weights derived from the latest close via `yfinance`.
- `sample_portfolio_with_qty.csv` — `Symbol + Quantity + Price`. Broker-statement style; weights derived offline from `qty × price`. Most reliable for demos.

## Demo prompts

Once a portfolio is loaded:

- "What is my portfolio risk vs Nifty 50?"
- "Show my sector diversification"
- "What is my Sharpe ratio over the last year?"
- "How correlated are my holdings?"
- "What's my maximum drawdown?"
- "What happens if I reduce Reliance to 10% and add 15% Gold ETF?"

## Configuration

Backend env vars (see `backend/.env.example`):

- `LLM_PROVIDER` — `groq` (default) or `openai`.
- `LLM_TIMEOUT_SECONDS` — per-request timeout for the LLM call (default `30`).
- `GROQ_API_KEY` — required when `LLM_PROVIDER=groq`. Get one at https://console.groq.com/keys.
- `GROQ_MODEL` — default `llama-3.3-70b-versatile`.
- `OPENAI_API_KEY` — required when `LLM_PROVIDER=openai`.
- `OPENAI_MODEL` — default `gpt-4o-mini`.
- `SESSION_TTL_SECONDS` — default 24h.
- `BACKEND_CORS_ORIGINS` — comma-separated list of allowed origins.
- `MARKET_DATA_CACHE_DIR` — where parquet price caches go (default `app/cache`).
- `MARKET_DATA_MAX_RETRIES` — bounded retries for yfinance fetches.
- `LOG_LEVEL` — default `INFO`.

Frontend env vars (see `frontend/.env.example`):

- `NEXT_PUBLIC_API_BASE_URL` — defaults to `http://localhost:8000`.

