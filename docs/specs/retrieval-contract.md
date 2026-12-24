# TekAyet Retrieval & API Specification

## 1. Core Product Contract

- **Input:** Turkish natural-language query, topic, or verse reference (e.g. `25:63`, `Mümtehine suresi 11. ayet`, `Ayetel Kürsi`).
- **Output:** Either:
  - A **single exact verse** from `data/verses.json` (`abstained: false`, `sources.length === 1`), OR
  - An **explicit abstention** (`abstained: true`, `method: "abstain"`, `sources.length === 0`, `reference: null`).
- **Prohibited:** External LLM calls, fabricated verse text, duplicate reference text inside `answer`.

## 2. Duplicate-Reference Regression Guard

`answer` MUST equal `verse.text_tr`.

- **Valid:** `answer: "Ey mümin erkekler!..."`, `reference: "Mümtehine suresi 11. ayet"`, `sources[0].reference: "Mümtehine suresi 11. ayet"`.
- **Invalid:** `answer: "Ey mümin erkekler!...\n\nMümtehine suresi 11. ayet"`.

## 3. Retrieval Pipeline

1. Direct verse reference parser (`25:63`, `Furkan suresi 63. ayet`, `Ayetel Kürsi`).
2. Explicit surah lookup (only when user explicitly writes `suresi` or a single surah name).
3. Hybrid scoring across all 6,236 verses:
   - Turkish-stemmed BM25 (exact + ASCII-folded)
   - Character n-gram TF-IDF (`char_wb`, 3–5 grams)
   - Dense multilingual sentence embeddings (`fastembed` ONNX `paraphrase-multilingual-MiniLM-L12-v2`, cached in `data/.cache/`)
   - Exact phrase / bigram match bonus
   - Optional `topic_prior_weight` (default `0.0` — disabled so `topics.json` does not cause memorization)
4. Absolute confidence calibration and abstention check against `ABSTAIN_THRESHOLD`.

## 4. API Endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/api/health` | Readiness probe (`verse_count`, `embedding_enabled`, `llm_calls_enabled: false`) |
| `GET` | `/api/metrics` | In-memory latency percentiles (`p50`, `p95`), request count, abstention rate, method distribution |
| `POST` | `/api/chat` | Single-verse retrieval or explicit abstention |
| `GET` | `/api/verses/{surah_no}/{ayah_no}` | Exact verse lookup |
| `POST` | `/api/channels/whatsapp/preview` | Dry-run Meta WhatsApp Cloud API template & message payload validator |

## 5. MCP Tools (`server/app/mcp_server.py`)

- `search_verse(query)`
- `get_verse(surah_no, ayah_no)`
- `explain_retrieval(query, top_k=5)`
- `check_index_status()`
- `build_whatsapp_payload(query, recipient_phone, template_name)`
