# TekAyet

![TekAyet uygulaması ekran görüntüsü](docs/assets/tek-ayet-screenshot.png)

A **grounded, single-verse** Turkish Quran (Diyanet) retrieval and AI agent application built with:

- **Backend (`server/`):** Python 3.12 + FastAPI + Pydantic + a **grounded Gemini tool-calling agent** (`gemini-3.1-flash-lite`) over a **2-stage local retrieval engine** (`intfloat/multilingual-e5-large` + BM25 → `BAAI/bge-reranker-v2-m3-int8` cross-encoder)
- **Frontend (`client/`):** React 18 + TypeScript + Vite + Tailwind CSS — Gemini-inspired **responsive dark theme** (desktop sidebar + mobile drawer, safe-area aware, `100dvh`)
- **MCP Server (`server/app/mcp_server.py`):** Exposes TekAyet retrieval, exact lookup, explainability, and WhatsApp template payload tools over stdio
- **WhatsApp Channel Adapter (`server/app/channels/whatsapp.py`):** Dry-run Meta WhatsApp Cloud API template definition & payload validator (no credentials required, never fakes live sends)
- **Engineering Workflow & Reliability:** `AGENTS.md`, formal spec, shared team skills (`.agents/skills/`), PR review agent rubric (`.github/agents/code-reviewer.md`), `scripts/hooks/pre-commit`, GitHub Actions CI, structured JSON logging (`X-Request-ID`, `tool_calls`), `/api/metrics`, and an evaluation harness (`server/eval/evaluate.py`).

## Design Principles

1. **Zero hallucinated verse text:** When `GEMINI_API_KEY` is configured in `server/.env`, the Gemini agent (`server/app/agent.py`) may **only** call local tools (`search_verses`, `get_verse`, `select_verse`, `abstain`) and choose a verified `surah|ayah` ID. The final `answer` text is always read verbatim from `data/verses.json` — the LLM never writes or alters verse text.
2. **Graceful offline / rate-limit fallback:** If `GEMINI_API_KEY` is unset, disabled (`AGENT_ENABLED=false`), times out, or hits rate limits (`429`), `/api/chat` falls back automatically to the local 2-stage retrieval engine (`e5-large` + BM25 → `bge-reranker-v2-m3-int8`).
3. **Honest abstention:** When a question is out of domain (or below `ABSTAIN_THRESHOLD`), TekAyet abstains honestly with **Bakara suresi 232. ayet** (`"…Allah bilir, siz bilmezsiniz."`).
4. **No hardcoded verse/surah/greeting shortcuts:** No regex shortcuts for specific verses, surahs, or greetings in `turkish.py` or `engine.py`, and no `topics.json` memorization overrides.
5. **Single reference display:** `answer` contains ONLY the verse text. The human-readable reference lives exclusively in `reference` / `sources[0].reference` and renders once inside `SourceCitation` alongside `Eşleşme: %XX`.

## How It Works

1. **Gemini Tool-Calling Agent (when `GEMINI_API_KEY` is set):**
   - Calls `search_verses(query, top_k)` (Stage-1 local recall across 6,236 verses) and optionally `get_verse(surah_no, ayah_no)` to inspect candidates.
   - Commits one verified verse via `select_verse(surah_no, ayah_no, reason)` or declines via `abstain(reason)`.
2. **Local 2-Stage Retrieval Fallback (zero LLM calls):**
   - **Stage 1 (Recall):** `intfloat/multilingual-e5-large` (1024-dim ONNX, cached in `data/.cache/`) + lightweight general BM25 selects the top-40 candidates (`RERANK_TOP_K`).
   - **Stage 2 (Reranking):** `BAAI/bge-reranker-v2-m3-int8` cross-encoder scores each `(query, verse)` pair with token-by-token cross-attention.
   - If confidence falls below `ABSTAIN_THRESHOLD` (`0.40`), returns **Bakara suresi 232. ayet**.

## Quick Start

### 1. Backend (Python FastAPI)

```bash
cd server
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env   # optionally set GEMINI_API_KEY
.venv/bin/uvicorn app.main:app --reload --port 3001
```

First run with `EMBEDDINGS_MODE=auto` downloads `intfloat/multilingual-e5-large` and `BAAI/bge-reranker-v2-m3-int8` via `fastembed` and caches the normalized verse matrix in `data/.cache/`. Set `EMBEDDINGS_MODE=off` for instant BM25-only startup.

### 2. Frontend (React + TypeScript)

```bash
cd client
npm install
npm run dev
```

Opens at `http://localhost:5173` and proxies `/api` to `http://localhost:3001`.

### 3. MCP Server (stdio)

```bash
cd server
.venv/bin/python -m app.mcp_server
```

Tools exposed: `search_verse`, `get_verse`, `explain_retrieval`, `check_index_status`, `build_whatsapp_payload`.

### 4. Tests, Eval & Git Hook

```bash
# Install local pre-commit hook
./scripts/install-hooks.sh

# Backend checks
cd server
.venv/bin/ruff check app eval tests
.venv/bin/pytest -q
.venv/bin/python -m eval.evaluate --embeddings-mode off --min-hit1 0.35 --min-ood-abstain 0.80

# Frontend checks
cd ../client
npm run typecheck
npm run build
```

## Documentation & Agent Enablement

- [AGENTS.md](AGENTS.md) — Engineering invariants and layout
- [server/README.md](server/README.md) — Backend architecture, env vars, and endpoints
- [client/README.md](client/README.md) — Frontend dark UI, types, and commands
- [docs/specs/retrieval-contract.md](docs/specs/retrieval-contract.md) — Formal API, retrieval, abstention, and MCP specification
- [.agents/skills/tune-retrieval/SKILL.md](.agents/skills/tune-retrieval/SKILL.md) — Eval-driven retrieval tuning workflow
- [.agents/skills/add-api-endpoint/SKILL.md](.agents/skills/add-api-endpoint/SKILL.md) — End-to-end typed endpoint workflow
- [.github/agents/code-reviewer.md](.github/agents/code-reviewer.md) — Automated PR review rubric
