# TekAyet — Backend (`server`)

Python 3.12 + FastAPI API, **no-LLM** hybrid semantic retrieval engine, WhatsApp template payload validator, MCP server, and evaluation harness.

## Retrieval Architecture

1. **Direct reference parser:** `25:63`, `Mümtehine suresi 11. ayet`, `Ayetel Kürsi`.
2. **Explicit surah lookup:** Only when the user explicitly writes `suresi` or a single surah name.
3. **Hybrid scoring (no `topics.json` override by default):**
   - Turkish-stemmed BM25 (`rank-bm25`, exact + ASCII-folded)
   - Character n-gram TF-IDF (`scikit-learn`, `char_wb` 3–5 grams)
   - Dense multilingual sentence embeddings (`fastembed` ONNX `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`, cached in `data/.cache/`)
   - Exact phrase / bigram match bonus
4. **Calibrated abstention:** Requires multi-term/coverage evidence or strong semantic similarity. Below `ABSTAIN_THRESHOLD` (`0.40`), returns `abstained: true` and `method: "abstain"`.

## Environment Variables

See `.env.example`. Notable options:
- `PORT` (default `3001`)
- `EMBEDDINGS_MODE` (`auto` | `required` | `off`, default `auto`)
- `TOPIC_PRIOR_WEIGHT` (default `0.0` — disables `topics.json` boosting)
- `ABSTAIN_THRESHOLD` (default `0.40`)

## Commands

```bash
# Run API server
.venv/bin/uvicorn app.main:app --reload --port 3001

# Run MCP stdio server
.venv/bin/python -m app.mcp_server

# Lint, test, and evaluate
.venv/bin/ruff check app eval tests
.venv/bin/pytest -q
.venv/bin/python -m eval.evaluate --embeddings-mode off --min-hit1 0.65 --min-ood-abstain 0.80
.venv/bin/python -m eval.evaluate --compare-topics

# Optional: refresh Diyanet verses from api.alquran.cloud
.venv/bin/python -m app.retrieval.ingest
```

## Endpoints

- `GET /api/health` — Readiness & retrieval mode (`llm_calls_enabled: false`)
- `GET /api/metrics` — Request count, abstention rate, p50/p95 latency, method breakdown
- `POST /api/chat` — Single-verse retrieval (`answer` holds ONLY `text_tr`, no duplicate reference) or explicit abstention
- `GET /api/verses/{surah_no}/{ayah_no}` — Direct verse lookup
- `POST /api/channels/whatsapp/preview` — Dry-run Meta WhatsApp Cloud API template & message payload validator
