# TekAyet — Backend (`server`)

Python 3.12 + FastAPI API featuring a **grounded Gemini tool-calling agent** (`server/app/agent.py`), a **2-stage local retrieval engine** (`server/app/retrieval/`), a dry-run WhatsApp template payload validator, an MCP stdio server, and an evaluation harness.

## Architecture

### Primary Path: Grounded Gemini Agent (`server/app/agent.py`)
Enabled automatically when `GEMINI_API_KEY` is set in `server/.env` (default model: `gemini-3.1-flash-lite`).
- Runs a bounded multi-turn tool-calling loop over local tools:
  - `search_verses(query, top_k)` — Stage-1 recall across 6,236 Diyanet verses
  - `get_verse(surah_no, ayah_no)` — Exact verse lookup & verification
  - `select_verse(surah_no, ayah_no, reason)` — Commits one verified verse ID
  - `abstain(reason)` — Declines out-of-domain questions (**Bakara suresi 232. ayet**)
- **Zero hallucinated text:** The LLM never writes verse text; final `answer` always comes verbatim from `data/verses.json`.

### Fallback Path: Pure 2-Stage Local Retrieval (`server/app/retrieval/engine.py`)
Used automatically when `GEMINI_API_KEY` is unset, `AGENT_ENABLED=false`, or the API times out / hits rate limits (`429`).
1. **Stage 1 (Recall):** `intfloat/multilingual-e5-large` (1024-dim ONNX via `fastembed`, cached in `data/.cache/`) + lightweight general Turkish BM25 (`rank-bm25`) gathers the top-`RERANK_TOP_K` (`40`) candidates.
2. **Stage 2 (Precision Reranking):** `BAAI/bge-reranker-v2-m3-int8` cross-encoder scores each `(query, verse)` pair with token-by-token cross-attention.
3. **Abstention:** Below `ABSTAIN_THRESHOLD` (`0.40`), returns `abstained: true`, `method: "abstain"`, and **Bakara suresi 232. ayet** (`"…Allah bilir, siz bilmezsiniz."`).

## Environment Variables

See `.env.example` (never commit secrets — keep `GEMINI_API_KEY` only in gitignored `server/.env`):
- `PORT` (default `3001`)
- `GEMINI_API_KEY` (optional; enables the tool-calling agent)
- `GEMINI_MODEL` (default `gemini-3.1-flash-lite`)
- `AGENT_ENABLED` (`auto` | `true` | `false`, default `auto`)
- `EMBEDDINGS_MODE` (`auto` | `required` | `off`, default `auto`)
- `EMBEDDING_MODEL` (default `intfloat/multilingual-e5-large`)
- `RERANKER_ENABLED` (`auto` | `true` | `false`, default `auto`)
- `RERANKER_MODEL` (default `BAAI/bge-reranker-v2-m3-int8`)
- `RERANK_TOP_K` (default `40`)
- `ABSTAIN_THRESHOLD` (default `0.40`)
- `CORS_ORIGINS` (comma-separated allowed origins)

## Commands

Use the [Makefile](./Makefile) shortcuts from `server/`:

```bash
make dev        # Run API server (Gemini agent + embeddings + reranker)
make dev-lite   # Run API server in low-RAM mode (EMBEDDINGS_MODE=off, RERANKER_ENABLED=false)
make mcp        # Run MCP stdio server
make lint       # Run ruff check on app, eval, and tests
make test       # Run pytest -q
make eval       # Run retrieval eval gate (lexical CI mode)
```

Or run the underlying commands directly:

```bash
# Run API server
.venv/bin/uvicorn app.main:app --reload --host 127.0.0.1 --port 3001

# Run full semantic retrieval evaluation
.venv/bin/python -m eval.evaluate --embeddings-mode required

# Optional: refresh Diyanet verses from api.alquran.cloud
.venv/bin/python -m app.retrieval.ingest
```

## Endpoints

- `GET /api/health` — Readiness & active subsystems (`agent_enabled`, `embedding_enabled`, `reranker_enabled`, `llm_calls_enabled`)
- `GET /api/metrics` — Request count, abstention rate, p50/p95 latency, method breakdown
- `POST /api/chat` — Single-verse retrieval (`answer` holds ONLY the verse text, no duplicate reference) or Bakara 2/232 abstention, plus `tool_calls` trace
- `GET /api/verses/{surah_no}/{ayah_no}` — Direct verse lookup
- `POST /api/channels/whatsapp/preview` — Dry-run Meta WhatsApp Cloud API template & message payload validator
