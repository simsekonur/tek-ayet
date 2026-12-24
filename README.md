# TekAyet

![TekAyet uygulaması ekran görüntüsü](docs/assets/tek-ayet-screenshot.png)

A **no-LLM**, single-verse Turkish Quran (Diyanet) retrieval application built with:

- **Backend (`server/`):** Python 3.12 + FastAPI + Pydantic + hybrid retrieval (**Turkish-stemmed BM25** + **character n-gram TF-IDF** + **local ONNX multilingual dense embeddings** via `fastembed`)
- **Frontend (`client/`):** React 18 + TypeScript + Vite + Tailwind CSS
- **MCP Server (`server/app/mcp_server.py`):** Exposes TekAyet retrieval, exact lookup, explainability, and WhatsApp template payload tools over stdio
- **WhatsApp Channel Adapter (`server/app/channels/whatsapp.py`):** Dry-run Meta WhatsApp Cloud API template definition & payload validator (no credentials required, never fakes live sends)
- **Engineering Workflow & Reliability:** `AGENTS.md`, formal retrieval/API spec, shared team skills (`.agents/skills/`), PR review agent rubric (`.github/agents/code-reviewer.md`), `scripts/hooks/pre-commit`, GitHub Actions CI, structured JSON logging, `/api/metrics`, and a held-out evaluation suite (`server/eval/evaluate.py`).

## Design Principles

1. **Zero LLM calls:** No OpenAI/OpenRouter/Anthropic/Gemini API calls. When confidence is below `ABSTAIN_THRESHOLD`, TekAyet explicitly abstains (`abstained: true`, `method: "abstain"`) instead of guessing.
2. **Generalization over memorization:** `TOPIC_PRIOR_WEIGHT` defaults to `0.0` so `data/topics.json` never acts as a hardcoded lookup cheat sheet.
3. **Single reference display:** `answer` contains ONLY `verse.text_tr`. The human-readable reference lives exclusively in `reference` / `sources[0].reference` and renders once inside `SourceCitation` alongside `Eşleşme: %XX`.

## Latest Evaluation Results (`server/eval/evaluate.py`)

Evaluated on `server/eval/eval_cases.json` (20 in-domain reference + unseen Turkish paraphrase cases, 6 out-of-domain abstention cases):

| Mode | `topic_prior_weight` | Hit@1 | Hit@3 | MRR | OOD Abstention | False Abstentions | Duplicate Ref | Avg Latency |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Lexical hybrid (BM25 + char TF-IDF, CI mode) | `0.0` | **0.85** | **0.95** | **0.90** | **1.00** (6/6) | 1 | **0** | 13.6 ms |
| Hybrid semantic (MiniLM ONNX + BM25 + char TF-IDF) | `0.0` | **0.85** | **0.95** | 0.89 | **1.00** (6/6) | 1 | **0** | 19–44 ms |
| Hybrid semantic + `topics.json` prior | `0.35` | 0.90 | 0.90 | 0.90 | 1.00 (6/6) | **2** | 0 | 19.4 ms |

Enabling `topics.json` as a boost hurt `Hit@3` and doubled false abstentions — empirical evidence for keeping `TOPIC_PRIOR_WEIGHT=0.0`.

## Quick Start

### 1. Backend (Python FastAPI)

```bash
cd server
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn app.main:app --reload --port 3001
```

First run with `EMBEDDINGS_MODE=auto` downloads `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` (~250 MB ONNX) and caches the normalized verse matrix in `data/.cache/`. Set `EMBEDDINGS_MODE=off` for instant lexical-only startup.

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
.venv/bin/python -m eval.evaluate --compare-topics

# Frontend checks
cd ../client
npm run typecheck
npm run build
```

## Documentation & Agent Enablement

- [AGENTS.md](AGENTS.md) — Engineering invariants and layout
- [docs/specs/retrieval-contract.md](docs/specs/retrieval-contract.md) — Formal API, retrieval, abstention, and MCP specification
- [.agents/skills/tune-retrieval/SKILL.md](.agents/skills/tune-retrieval/SKILL.md) — Eval-driven retrieval tuning workflow
- [.agents/skills/add-api-endpoint/SKILL.md](.agents/skills/add-api-endpoint/SKILL.md) — End-to-end typed endpoint workflow
- [.github/agents/code-reviewer.md](.github/agents/code-reviewer.md) — Automated PR review rubric
